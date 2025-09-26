import json
import logging
import os
import re
from collections import defaultdict
import textwrap
from pathlib import Path
from typing import List, Optional, Dict, Callable, Any

from dotenv import load_dotenv

from memvid import MemvidEncoder, MemvidRetriever, MemvidChat


load_dotenv()


logger = logging.getLogger(__name__)


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
SAMPLES_DIR = BASE_DIR / "samples"
ORDER_FILENAME = "order.json"


def ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)


def dataset_dir(dataset_id: str) -> Path:
    return DATA_DIR / dataset_id


def dataset_paths(dataset_id: str) -> Dict[str, Path]:
    d = dataset_dir(dataset_id)
    return {
        "root": d,
        "sources": d / "sources",
        "video": d / "memory.mp4",
        "index": d / "index.json",
        "meta": d / "meta.json",
    }


def init_dataset(dataset_id: str) -> Dict[str, Path]:
    ensure_dirs()
    paths = dataset_paths(dataset_id)
    paths["root"].mkdir(parents=True, exist_ok=True)
    paths["sources"].mkdir(parents=True, exist_ok=True)
    return paths


def order_file_path(dataset_id: str) -> Path:
    return dataset_paths(dataset_id)["root"] / ORDER_FILENAME


def load_order(dataset_id: str) -> List[str]:
    order_path = order_file_path(dataset_id)
    if not order_path.exists():
        return []
    try:
        data = json.loads(order_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(item) for item in data]
    except json.JSONDecodeError:
        logger.warning(f"Ordine dataset corrotto per {dataset_id}, verrà ricreato")
    return []


def save_order(dataset_id: str, filenames: List[str]):
    order_path = order_file_path(dataset_id)
    order_path.write_text(json.dumps(filenames, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_order(dataset_id: str, filenames: List[str]) -> List[str]:
    existing_order = load_order(dataset_id)
    if not existing_order:
        save_order(dataset_id, filenames)
        return filenames

    # Keep only files that still exist and append new ones
    ordered = [name for name in existing_order if name in filenames]
    for name in filenames:
        if name not in ordered:
            ordered.append(name)
    save_order(dataset_id, ordered)
    return ordered


def ordered_source_files(dataset_id: str, override: Optional[List[str]] = None) -> List[Path]:
    paths = init_dataset(dataset_id)
    files = [p for p in paths["sources"].glob("**/*") if p.is_file()]
    map_by_name = {p.name: p for p in files}

    desired_order: List[str]
    if override:
        desired_order = [name for name in override if name in map_by_name]
        # Persist override merged with existing files
        remaining = [name for name in map_by_name if name not in desired_order]
        full_order = desired_order + sorted(remaining)
        save_order(dataset_id, full_order)
    else:
        desired_order = load_order(dataset_id)

    ordered_paths: List[Path] = []
    used = set()
    for name in desired_order:
        path = map_by_name.get(name)
        if path:
            ordered_paths.append(path)
            used.add(name)

    # Append remaining not yet added in alphabetical order to keep deterministic
    for name in sorted(n for n in map_by_name.keys() if n not in used):
        ordered_paths.append(map_by_name[name])

    # Ensure order file reflects actual files
    save_order(dataset_id, [p.name for p in ordered_paths])
    return ordered_paths


def read_docx_text(path: Path) -> str:
    """Extract plain text from a DOCX file, with fallback if python-docx is unavailable."""
    try:
        import docx  # type: ignore

        document = docx.Document(str(path))
        paragraphs = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
        # Include text from tables as well
        for table in getattr(document, "tables", []):
            for row in table.rows:
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text:
                        paragraphs.append(cell_text)
        return "\n\n".join(paragraphs)
    except ImportError:
        return read_docx_fallback(path)


def read_docx_fallback(path: Path) -> str:
    """Fallback DOCX reader using zipfile + xml parsing (no external deps)."""
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile

    namespaces = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    try:
        with ZipFile(path) as zf:
            with zf.open("word/document.xml") as doc_xml:
                xml_data = doc_xml.read()
    except (KeyError, FileNotFoundError, OSError) as exc:
        logger.warning(f"DOCX fallback: impossibile leggere XML principale da {path.name}: {exc}")
        return ""

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as exc:
        logger.warning(f"DOCX fallback: parsing XML fallito per {path.name}: {exc}")
        return ""

    paragraphs: List[str] = []
    for para in root.findall('.//w:p', namespaces):
        texts: List[str] = []
        for node in para.findall('.//w:t', namespaces):
            if node.text:
                texts.append(node.text)
        # Handle explicit line breaks (w:br) by inserting newlines
        if para.findall('.//w:br', namespaces):
            texts.append('\n')
        joined = ''.join(texts).strip()
        if joined:
            paragraphs.append(joined)

    return "\n\n".join(paragraphs)


def summarize_topics(encoder: MemvidEncoder, max_topics: int = 10) -> List[Dict[str, str]]:
    """Build a lightweight topic overview per source using chunk metadata."""
    texts_by_source: Dict[str, List[str]] = defaultdict(list)
    for chunk, source in zip(encoder.chunks, getattr(encoder, "chunk_sources", [])):
        if not source:
            continue
        texts_by_source[source].append(chunk)

    topics: List[Dict[str, str]] = []

    def _clean_text(text: str, source_name: str) -> str:
        cleaned = text.replace(f"Fonte: {source_name}", "", 1)
        return cleaned

    for source_name, fragments in texts_by_source.items():
        combined = _clean_text(" \n".join(fragments), source_name).strip()
        if not combined:
            continue

        candidate = None
        for segment in re.split(r"\n+", combined):
            segment = segment.strip()
            if not segment:
                continue
            sentences = re.split(r"(?<=[\.\!\?])\s+", segment)
            for sentence in sentences:
                sentence = sentence.strip()
                if len(sentence) >= 40:
                    candidate = sentence
                    break
            if candidate:
                break

        if not candidate:
            words = combined.split()
            candidate = " ".join(words[:30]) if words else combined

        summary = textwrap.shorten(candidate, width=180, placeholder="…")
        topics.append({"source": source_name, "summary": summary})

    # Prioritise sources with more content
    topics.sort(key=lambda item: -len(texts_by_source[item["source"]]))
    return topics[:max_topics]


def write_sample(dataset_id: str):
    paths = init_dataset(dataset_id)
    sample = (
        "La NASA, l'agenzia spaziale statunitense, è stata fondata nel 1958 per coordinare i programmi civili di esplorazione e ricerca nello spazio.\n"
        "La missione Apollo 11 è atterrata sulla Luna il 20 luglio 1969 con Armstrong e Aldrin.\n"
        "La Stazione Spaziale Internazionale (ISS) è stata avviata nel 1998 come progetto congiunto internazionale.\n"
    )
    filename = "sample.txt"
    (paths["sources"] / filename).write_text(sample, encoding="utf-8")
    save_order(dataset_id, [filename])
    return paths


def add_file_to_dataset(dataset_id: str, filename: str, content: bytes) -> Path:
    paths = init_dataset(dataset_id)
    dest = paths["sources"] / filename
    dest.write_bytes(content)
    current_files = [p.name for p in paths["sources"].glob("*") if p.is_file()]
    ensure_order(dataset_id, current_files)
    return dest


def list_files(dataset_id: str) -> List[str]:
    paths = init_dataset(dataset_id)
    files = [p.name for p in paths["sources"].glob("*") if p.is_file()]
    ordered = ensure_order(dataset_id, files)
    return ordered


def remove_file(dataset_id: str, filename: str) -> bool:
    paths = init_dataset(dataset_id)
    safe_name = Path(filename).name
    target = paths["sources"] / safe_name
    if not target.exists() or not target.is_file():
        return False
    try:
        target.unlink()
        remaining = [p.name for p in paths["sources"].glob("*") if p.is_file()]
        ensure_order(dataset_id, remaining)
        return True
    except OSError:
        return False


def reset_dataset(dataset_id: str) -> Dict[str, str]:
    """Remove all sources and artifacts for a dataset and recreate folders."""
    import shutil

    paths = dataset_paths(dataset_id)
    if paths["root"].exists():
        shutil.rmtree(paths["root"], ignore_errors=True)
    init_dataset(dataset_id)
    return {"dataset_id": dataset_id, "status": "reset"}


def build_memory(dataset_id: str, codec: str = "mp4v", show_progress: bool = False,
                 progress_cb: Optional[Callable[[int, str], None]] = None,
                 ordered_sources: Optional[List[str]] = None) -> Dict:
    init_dataset(dataset_id)
    source_files = ordered_source_files(dataset_id, override=ordered_sources)
    encoder = MemvidEncoder()

    if progress_cb:
        progress_cb(10, "Preparazione sorgenti")

    for src in source_files:
        if not src.is_file():
            continue
        low = src.name.lower()
        try:
            if low.endswith(".txt") or low.endswith(".md"):
                content = src.read_text(encoding="utf-8")
                prefixed = f"Fonte: {src.name}\n{content.strip()}"
                encoder.add_text(prefixed, source=src.name)
            elif low.endswith(".pdf"):
                encoder.add_pdf(str(src))
            elif low.endswith(".docx"):
                doc_text = read_docx_text(src)
                if doc_text.strip():
                    prefixed = f"Fonte: {src.name}\n{doc_text.strip()}"
                    encoder.add_text(prefixed, source=src.name)
                    logger.info(f"Caricato DOCX {src.name}: {len(doc_text)} caratteri")
                else:
                    logger.warning(f"Nessun contenuto estratto da DOCX: {src.name}")
            elif low.endswith(".doc"):
                logger.warning(f"Formato DOC legacy non supportato: {src.name}")
            else:
                logger.warning(f"Formato non supportato ignorato: {src.name}")
        except Exception as exc:
            logger.warning(f"Impossibile processare {src.name}: {exc}")

    if progress_cb:
        progress_cb(35, "Encoding video & indicizzazione")
    paths = dataset_paths(dataset_id)
    stats = encoder.build_video(str(paths["video"]), str(paths["index"]), codec=codec, show_progress=show_progress)
    stats["topics"] = summarize_topics(encoder)
    if progress_cb:
        progress_cb(90, "Salvataggio metadati")
    (paths["meta"]).write_text(
        f"{{\n  \"dataset_id\": \"{dataset_id}\", \n  \"codec\": \"{codec}\", \n  \"total_chunks\": {stats.get('total_chunks', 0)}\n}}",
        encoding="utf-8",
    )
    return stats


def search(dataset_id: str, query: str, top_k: int = 5) -> List[str]:
    paths = dataset_paths(dataset_id)
    retriever = MemvidRetriever(str(paths["video"]), str(paths["index"]))
    return retriever.search(query, top_k)


def chat(dataset_id: str, message: str, provider: Optional[str], model: Optional[str], api_key: Optional[str]) -> str:
    paths = dataset_paths(dataset_id)

    # provider default
    provider_eff = provider or "google"
    # allow .env fallback if api_key not provided
    if not api_key:
        env_map = {
            "google": "GOOGLE_API_KEY",
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
        }
        ev = env_map.get(provider_eff)
        if ev:
            api_key = os.getenv(ev)

    chat = MemvidChat(
        str(paths["video"]),
        str(paths["index"]),
        llm_provider=provider_eff,
        llm_model=model,
        llm_api_key=api_key,
    )
    return chat.chat(message)


def video_file_path(dataset_id: str) -> Path:
    return dataset_paths(dataset_id)["video"]


def search_citations(dataset_id: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Return simplified citation metadata for UI rendering."""
    paths = dataset_paths(dataset_id)
    retriever = MemvidRetriever(str(paths["video"]), str(paths["index"]))
    raw_results = retriever.search_with_metadata(query, top_k=top_k * 3)
    seen_sources = set()
    results: List[Dict[str, Any]] = []

    for r in raw_results:
        metadata = r.get("metadata") or {}
        source_name = metadata.get("source") if isinstance(metadata, dict) else None

        if source_name:
            if source_name in seen_sources and len(results) >= top_k:
                continue
            seen_sources.add(source_name)

        results.append(r)
        if len(results) >= top_k:
            break

    cites: List[Dict[str, Any]] = []

    def _collapse(text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _to_int(value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int):
            return value
        if hasattr(value, "item"):
            try:
                return int(value.item())
            except Exception:
                return value
        return value

    def _to_float(value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, (float, int, bool)):
            return float(value)
        if hasattr(value, "item"):
            try:
                return float(value.item())
            except Exception:
                return value
        return value

    for i, r in enumerate(results, start=1):
        snippet = r.get("text", "")
        chunk_id = r.get("chunk_id")
        metadata = r.get("metadata") or {}
        source_name = metadata.get("source") if isinstance(metadata, dict) else None
        if chunk_id is not None:
            window = retriever.get_context_window(int(chunk_id), window_size=1)
            if window:
                texts = [w.strip() for w in window if isinstance(w, str) and w.strip()]
                if texts:
                    snippet = _collapse(" ".join(texts))
        snippet = _collapse(snippet)
        if len(snippet) > 360:
            sentences = re.split(r"(?<=[\.\!\?])\s+", snippet)
            assembled = []
            for sentence in sentences:
                if not sentence:
                    continue
                candidate = (" ".join(assembled + [sentence])).strip()
                if len(candidate) > 360:
                    break
                assembled.append(sentence)
            if assembled:
                snippet = " ".join(assembled).strip()
            if len(snippet) > 360:
                snippet = snippet[:360].rstrip() + "…"
        frame = metadata.get("frame") if isinstance(metadata, dict) else r.get("frame")
        score = r.get("score")
        cites.append({
            "label": f"[{i}]",
            "chunk_id": _to_int(chunk_id),
            "frame": _to_int(frame),
            "score": _to_float(score),
            "text": snippet,
            "source": source_name,
        })
    return cites
