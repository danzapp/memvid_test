import os
import logging
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from typing import List

from .models import (
    CreateDatasetRequest,
    BuildRequest,
    SearchRequest,
    ChatRequest,
    TaskStatus,
    SampleDataset,
    UpdateOrderRequest,
)
from .tasks import task_manager
from . import corrected_memvid_service as mv

logger = logging.getLogger(__name__)


app = FastAPI(title="Memvid Demo API", version="0.1.0")

# CORS: in dev allow the frontend origin; using '*' with credentials can drop headers.
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:4000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4000", "http://localhost:3000", "*"],  # Explicit origins
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Range", "Accept-Ranges", "Content-Length"],
)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/samples", response_model=List[SampleDataset])
def samples():
    return [
        SampleDataset(
            id="sample-space",
            name="Spazio (demo)",
            description="Piccolo dataset di esempio con tre frasi (NASA, Apollo 11, ISS)",
        )
    ]


@app.post("/api/datasets")
def create_dataset(req: CreateDatasetRequest):
    mv.init_dataset(req.dataset_id)
    return {"dataset_id": req.dataset_id}


@app.post("/api/datasets/{dataset_id}/use-sample")
def use_sample(dataset_id: str):
    mv.write_sample(dataset_id)
    return {"dataset_id": dataset_id, "sample": True}


@app.get("/api/datasets/{dataset_id}/files")
def list_dataset_files(dataset_id: str):
    return {"dataset_id": dataset_id, "files": mv.list_files(dataset_id)}


@app.post("/api/datasets/{dataset_id}/order")
def update_dataset_order(dataset_id: str, req: UpdateOrderRequest):
    ordered = mv.ordered_source_files(dataset_id, override=req.order)
    return {"dataset_id": dataset_id, "files": [p.name for p in ordered]}


@app.delete("/api/datasets/{dataset_id}/files/{filename}")
def delete_dataset_file(dataset_id: str, filename: str):
    if not mv.remove_file(dataset_id, filename):
        raise HTTPException(status_code=404, detail="File non trovato")
    return {"dataset_id": dataset_id, "deleted": filename}


@app.post("/api/datasets/{dataset_id}/reset")
def reset_dataset(dataset_id: str):
    return mv.reset_dataset(dataset_id)


@app.post("/api/upload")
async def upload(dataset_id: str, files: List[UploadFile] = File(...)):
    if not files:
        raise HTTPException(status_code=400, detail="Nessun file caricato")
    saved = []
    for f in files:
        content = await f.read()
        dest = mv.add_file_to_dataset(dataset_id, f.filename, content)
        saved.append(dest.name)
    return {"dataset_id": dataset_id, "saved": saved}


@app.post("/api/build", response_model=TaskStatus)
def build(req: BuildRequest):
    task_id = task_manager.create("build")

    def run():
        try:
            task_manager.start(task_id)
            task_manager.update(task_id, detail="preparing", progress=5)

            def cb(progress: int, detail: str):
                task_manager.update(task_id, progress=progress, detail=detail)

            codec = req.codec or "h264"
            stats = mv.build_memory(
                req.dataset_id,
                codec=codec,
                show_progress=False,
                progress_cb=cb,
                ordered_sources=req.ordered_sources,
            )
            task_manager.finish(task_id, result={"stats": stats})
        except Exception as e:
            task_manager.error(task_id, str(e))

    import threading
    threading.Thread(target=run, daemon=True).start()
    t = task_manager.get(task_id)
    return TaskStatus(task_id=task_id, status=t["status"], progress=t["progress"], detail=t["detail"])  # type: ignore


@app.get("/api/tasks/{task_id}", response_model=TaskStatus)
def task_status(task_id: str):
    t = task_manager.get(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")
    return TaskStatus(task_id=task_id, status=t["status"], progress=t["progress"], detail=t.get("detail"), result=t.get("result"))


@app.post("/api/search")
def search(req: SearchRequest):
    try:
        results = mv.search(req.dataset_id, req.query, req.top_k)
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/chat")
def chat(req: ChatRequest):
    logger.info(f"Chat request received: dataset_id={req.dataset_id}, message='{req.message[:50]}...', provider={req.provider}")
    
    # Attempt to get citations
    try:
        citations = mv.search_citations(req.dataset_id, req.message, top_k=req.top_k or 5)
        logger.info(f"Citations retrieved: {len(citations)} items")
    except Exception as cite_err:
        logger.warning(f"search_citations failed: {cite_err}")
        citations = []
    
    # Attempt to get answer via MemvidChat (with internal fallback)
    try:
        logger.info("Starting chat request to LLM...")
        answer = mv.chat(req.dataset_id, req.message, req.provider, req.model, req.api_key)
        logger.info(f"Chat response received: {len(answer) if answer else 0} characters")
        
        if not answer or answer.strip() == "":
            answer = "Si è verificato un problema con il servizio AI. Riprova più tardi."
    except Exception as chat_err:
        logger.error(f"mv.chat failed: {chat_err}")
        # Provide more specific error messages based on the error type
        if "API" in str(chat_err) or "quota" in str(chat_err).lower():
            answer = "Servizio temporaneamente non disponibile. Riprova tra qualche minuto."
        elif "key" in str(chat_err).lower():
            answer = "Problema di configurazione del servizio AI."
        else:
            answer = "Si è verificato un errore interno. Per favore riprova più tardi."
    
    logger.info("Chat request completed")
    return {"answer": answer, "citations": citations}


@app.get("/api/video/{dataset_id}")
def get_video(dataset_id: str):
    p = mv.video_file_path(dataset_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Video non trovato")
    # Use built-in FileResponse which supports byte-range requests
    return FileResponse(str(p), media_type="video/mp4")
