import json
import logging
import os
import re
from collections import defaultdict
import textwrap
from pathlib import Path
from typing import List, Optional, Dict, Callable, Any

from dotenv import load_dotenv
import spacy

from memvid import MemvidEncoder, MemvidRetriever, MemvidChat
from memvid.utils import expand_to_sentence_boundaries
from memvid.config import DEFAULT_CHUNK_SIZE, DEFAULT_OVERLAP


load_dotenv()


logger = logging.getLogger(__name__)


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
SAMPLES_DIR = BASE_DIR / "samples"
ORDER_FILENAME = "order.json"

# Setup Italian sentence segmentation without full model
_nlp_sentencizer = spacy.blank("it")
_nlp_sentencizer.add_pipe("sentencizer")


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


def summarize_topics(encoder: MemvidEncoder, dataset_id: str, max_topics: int = 10) -> List[Dict[str, str]]:
    """Build intelligent topic overview using LLM for semantic extraction."""
    logger.info(f"🤖 FORZA LLM - chiamata con {len(encoder.chunks)} chunks per dataset {dataset_id}")
    
    if not encoder.chunks:
        return []
    
    # NUOVA LOGICA: Ricostruiamo l'associazione fonte-contenuto
    # Prendiamo la lista dei file caricati
    try:
        file_list = list_files(dataset_id)
        logger.info(f"📁 Files nel dataset: {file_list}")
        
        # Raggruppiamo il contenuto per fonte stimata
        content_by_source = {}
        
        if len(file_list) == 1:
            # Caso semplice: una sola fonte
            all_content = " ".join(encoder.chunks)[:3000]
            content_by_source[file_list[0]] = all_content
        else:
            # Caso complesso: multiple fonti
            # Dividiamo i chunk equamente tra le fonti (approssimazione)
            chunks_per_source = len(encoder.chunks) // len(file_list)
            
            for i, filename in enumerate(file_list):
                start_idx = i * chunks_per_source
                end_idx = start_idx + chunks_per_source if i < len(file_list) - 1 else len(encoder.chunks)
                
                source_chunks = encoder.chunks[start_idx:end_idx]
                content = " ".join(source_chunks)[:2000]  # Limite per fonte
                content_by_source[filename] = content
                
                logger.info(f"📄 {filename}: chunks {start_idx}-{end_idx-1} ({len(source_chunks)} chunks)")
        
    except Exception as e:
        logger.error(f"❌ Errore nel raggruppamento per fonte: {e}")
        # Fallback: contenuto unico
        content_by_source = {"Generale": " ".join(encoder.chunks)[:5000]}
    
    # Usa l'LLM per estrarre topic macro
    try:
        logger.info("🤖 INIZIO ESTRAZIONE TOPIC CON LLM 🤖")
        paths = dataset_paths(dataset_id)
        
        # Verifica che i file esistano
        if not paths["video"].exists() or not paths["index"].exists():
            logger.error(f"❌ Files video/index mancanti per {dataset_id}")
            raise Exception("Files video/index mancanti")
        
        # Setup LLM
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            logger.error("❌ Nessuna GOOGLE_API_KEY trovata")
            raise Exception("Nessuna API key")
        
        logger.info(f"🔑 LLM CONFIG - Google API Key: ✅")
        
        # Crea il chat client 
        chat = MemvidChat(
            str(paths["video"]),
            str(paths["index"]),
            llm_provider="google",
            llm_model=None,  # type: ignore
            llm_api_key=api_key,  # type: ignore
        )
        
        # Prepara il contenuto strutturato per fonte
        structured_content = []
        for source_name, content in content_by_source.items():
            structured_content.append(f"FONTE: {source_name}\n{content[:1000]}...")
        
        combined_content = "\n\n".join(structured_content)
        
        # Prompt MIGLIORATO con associazione fonte-topic
        topic_prompt = f"""Analizza il contenuto di ogni fonte e identifica 1-2 TOPIC MACRO per fonte.

REGOLE:
1. Max 2 topic per fonte
2. Topic MACRO (es: "Filosofia", "Enologia", "Tecnologia")  
3. VIETATO: "Franco Angeli", "Context", "Informazioni", "Linee guida"
4. Max 25 caratteri per topic
5. ASSOCIA ogni topic alla sua fonte originale

ESEMPI OK: "Filosofia post-umana", "Antropologia", "Tecnologia"
ESEMPI NO: "Franco Angeli", "Linee guida", "Informazioni"

Formato JSON (importante: associa topic alla fonte corretta):
[{{"topic": "Nome Topic", "source": "Nome Fonte Esatto"}}]

CONTENUTO DA ANALIZZARE:
{combined_content}

Rispondi SOLO con il JSON, niente altro."""

        logger.info("🚀 CHIAMATA LLM")
        logger.info(f"📝 Contenuto strutturato per {len(content_by_source)} fonti")
        llm_response = chat.chat(topic_prompt)
        logger.info(f"✅ RISPOSTA: {llm_response[:300]}...")
        
        # Parse JSON
        try:
            import json
            json_start = llm_response.find('[')
            json_end = llm_response.rfind(']') + 1
            
            if json_start >= 0 and json_end > json_start:
                json_part = llm_response[json_start:json_end]
                topics_data = json.loads(json_part)
                
                topics = []
                for item in topics_data:
                    if isinstance(item, dict) and 'topic' in item:
                        # Pulisci il nome della fonte per il matching
                        source_name = item.get("source", "Generale")
                        topics.append({
                            "source": source_name,
                            "summary": item["topic"]
                        })
                
                logger.info(f"✅ SUCCESS: {len(topics)} topics dall'LLM")
                return topics[:max_topics]
                
        except Exception as e:
            logger.error(f"❌ Parse error: {e}")
            
    except Exception as e:
        logger.error(f"❌ LLM ERROR: {e}")
    
    # FALLBACK: genera topic basati sui file
    logger.warning("⚠️ USANDO FALLBACK")
    fallback_topics = []
    try:
        file_list = list_files(dataset_id)
        for filename in file_list[:3]:  # Max 3 fonti nel fallback
            # Genera topic basato sul nome del file
            base_name = filename.replace('.pdf', '').replace('_', ' ')
            if 'umano' in base_name.lower():
                topic = "Filosofia"
            elif 'vini' in base_name.lower() or 'carta' in base_name.lower():
                topic = "Enologia"
            elif 'guida' in base_name.lower():
                topic = "Documentazione"
            else:
                topic = "Contenuti"
            
            fallback_topics.append({"source": filename, "summary": topic})
    except:
        fallback_topics = [{"source": "Generale", "summary": "Contenuti"}]
    
    return fallback_topics
    """Build intelligent topic overview using LLM for semantic extraction."""
    logger.info(f"🤖 summarize_topics called with {len(encoder.chunks)} chunks for dataset {dataset_id}")
    
    # Fallback: se non ci sono chunk_sources, raggruppiamo per prefisso "Fonte:"
    chunk_sources = getattr(encoder, "chunk_sources", [])
    logger.info(f"chunk_sources length: {len(chunk_sources)}")
    
    texts_by_source: Dict[str, List[str]] = defaultdict(list)
    
    if chunk_sources and any(source for source in chunk_sources):
        # Caso ideale: abbiamo le fonti trackate
        for chunk, source in zip(encoder.chunks, chunk_sources):
            if source:
                texts_by_source[source].append(chunk)
    else:
        # Fallback: estraiamo le fonti dal testo stesso
        logger.info("Fallback: estrazione fonti dal testo")
        for i, chunk in enumerate(encoder.chunks):
            lines = chunk.split('\n')
            source = "Contenuto generale"
            if lines and lines[0].startswith("Fonte: "):
                source = lines[0][7:]  # Rimuove "Fonte: "
                chunk_content = '\n'.join(lines[1:])  # Rimuove la riga della fonte
                logger.info(f"Chunk {i}: fonte identificata '{source}'")
            else:
                chunk_content = chunk
                logger.warning(f"Chunk {i}: nessuna fonte identificata, finisce in 'Contenuto generale'")
                logger.info(f"Chunk {i} preview (first 150 chars): {chunk[:150]}...")
            texts_by_source[source].append(chunk_content)

    logger.info(f"texts_by_source keys: {list(texts_by_source.keys())}")
    
    if not texts_by_source:
        return []
    
    # Combiniamo tutto il contenuto per l'analisi LLM
    all_content_by_source = {}
    for source_name, fragments in texts_by_source.items():
        combined = " ".join(fragments).replace(f"Fonte: {source_name}", "").strip()
        if combined:
            all_content_by_source[source_name] = combined[:2000]  # Limita per evitare token eccessivi
    
    if not all_content_by_source:
        return []
    
    # Prepara il contenuto per l'LLM
    content_summary = []
    for source, content in all_content_by_source.items():
        content_summary.append(f"FONTE: {source}\n{content[:500]}...")  # Primi 500 caratteri per fonte
    
    combined_content = "\n\n".join(content_summary)
    
    # Usa l'LLM per estrarre topic macro
    try:
        logger.info("🤖 INIZIO ESTRAZIONE TOPIC CON LLM 🤖")
        paths = dataset_paths(dataset_id)
        
        # Verifica che i file esistano
        if not paths["video"].exists() or not paths["index"].exists():
            logger.error(f"❌ Files video/index mancanti per {dataset_id}, uso fallback")
            raise Exception("Files video/index mancanti")
        
        logger.info(f"✅ Files trovati - video: {paths['video'].exists()}, index: {paths['index'].exists()}")
        
        # Setup LLM con parametri di default
        provider_eff = "google"  # default
        model: Optional[str] = None  # Usa modello di default
        api_key: Optional[str] = None
        
        # Prova a determinare provider disponibile
        if os.getenv("OPENAI_API_KEY"):
            provider_eff = "openai"
            model = "gpt-4o-mini" 
            api_key = os.getenv("OPENAI_API_KEY")
        elif os.getenv("GOOGLE_API_KEY"):
            provider_eff = "google"
            model = None  # Usa il modello di default
            api_key = os.getenv("GOOGLE_API_KEY")
        elif os.getenv("ANTHROPIC_API_KEY"):
            provider_eff = "anthropic" 
            model = "claude-3-haiku-20240307"
            api_key = os.getenv("ANTHROPIC_API_KEY")
        
        # Fallback per provider google se nessuna API key specifica
        if not api_key:
            api_key = os.getenv("GOOGLE_API_KEY")
        
        if not api_key:
            logger.error("❌ Nessuna API key trovata, uso fallback")
            raise Exception("Nessuna API key trovata per LLM")
        
        logger.info(f"🔑 LLM CONFIG - Provider: {provider_eff}, Model: {model}, API Key: {'✅' if api_key else '❌'}")
        
        # Crea il chat client 
        chat = MemvidChat(
            str(paths["video"]),
            str(paths["index"]),
            llm_provider=provider_eff,
            llm_model=model,  # type: ignore
            llm_api_key=api_key,  # type: ignore
        )
        
        # Prompt per estrazione topic macro - VERSIONE MIGLIORATA
        topic_prompt = f"""Analizza il seguente contenuto e identifica gli argomenti trattati per ogni fonte.

REGOLE:
- Devi riportare al MASSIMO 2 topic per fonte
- I Topic devono essere MACRO ma leggermente specifici al contenuto della fonte 
- Massimo 35 caratteri per topic

ESEMPI BUONI: 
- "Filosofia della tecnica", "Carta dei vini", "Post-umanesimo", "Critica tecnologica"
- "Enologia piemontese", "Pensiero contemporaneo", "Innovazione digitale"

ESEMPI VIETATI: 
- "Franco Angeli Editore", "Context 1", "Accoglienza", "Tecnologia"

Formato JSON richiesto:
[{{"topic": "Tema Specifico", "source": "Nome Fonte"}}]

CONTENUTO:
{combined_content}

Rispondi SOLO JSON, zero testo aggiuntivo."""

        logger.info("🚀 CHIAMATA LLM - Invocando LLM per estrazione topic...")
        logger.info(f"📝 PROMPT LENGTH: {len(topic_prompt)} characters")
        llm_response = chat.chat(topic_prompt)
        logger.info(f"✅ LLM RISPOSTA RICEVUTA - Length: {len(llm_response)} chars")
        logger.info(f"📄 LLM response preview: {llm_response[:200]}...")
        
        # Prova a parsare la risposta JSON dell'LLM
        try:
            # Cerca il JSON nella risposta (potrebbe esserci altro testo)
            import json
            json_start = llm_response.find('[')
            json_end = llm_response.rfind(']') + 1
            
            if json_start >= 0 and json_end > json_start:
                json_part = llm_response[json_start:json_end]
                topics_data = json.loads(json_part)
                
                # Converti nel formato richiesto
                topics = []
                for item in topics_data:
                    if isinstance(item, dict) and 'topic' in item and 'source' in item:
                        topics.append({
                            "source": item["source"],
                            "summary": item["topic"]
                        })
                
                logger.info(f"✅ Topics estratti dall'LLM: {len(topics)}")
                return topics[:max_topics]
                
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.error(f"❌ Errore parsing JSON LLM: {e}")
            # Fallback alla logica precedente se l'LLM non risponde correttamente
            
    except Exception as e:
        logger.error(f"❌ LLM ERROR - Errore nell'uso dell'LLM: {e}")
        # Fallback alla logica precedente
    
    # FALLBACK: logica semplice se l'LLM fallisce
    logger.warning("⚠️ FALLBACK ATTIVO - Usando logica semplice per topic extraction")
    topics = []
    for source_name, content in all_content_by_source.items():
        # Estrae le prime parole significative come topic
        words = content.split()[:10]
        summary = " ".join(words).replace("\n", " ")
        summary = textwrap.shorten(summary, width=50, placeholder="...")
        topics.append({"source": source_name, "summary": summary})
    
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
                # Safe read text with fallback, ignore invalid UTF-8 bytes
                try:
                    full_text = src.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    raw = src.read_bytes()
                    full_text = raw.decode('utf-8', errors='ignore')
                # Compute sentence spans
                regex = r'[.!?…]["”’\)]*\s+'
                boundaries = [m.end() for m in re.finditer(regex, full_text)]
                spans = [(a, b) for a, b in zip([0] + boundaries, boundaries + [len(full_text)]) if a < b]
                # Chunk by sentences
                N = encoder.config.get("chunking", {}).get("sentences_per_chunk", 4)
                OVER = encoder.config.get("chunking", {}).get("sentences_overlap", 1)
                i = 0
                while i < len(spans):
                    a, b = spans[i][0], spans[min(i+N-1, len(spans)-1)][1]
                    text_chunk = full_text[a:b].strip()
                    metadata = {
                        "doc_id": src.name,
                        "start_char": a,
                        "end_char": b,
                        "sent_idx_start": i,
                        "sent_idx_end": min(i+N-1, len(spans)-1),
                    }
                    # Add chunk with metadata
                    # Add chunk with metadata (positional args: chunks, source, metadata_list)
                    encoder.add_chunks([text_chunk], src.name, [metadata])
                    i += max(1, N - OVER)
            elif low.endswith(".pdf"):
                encoder.add_pdf(str(src))
            elif low.endswith(".docx"):
                doc_text = read_docx_text(src)
                if doc_text.strip():
                    prefixed = f"Fonte: {src.name}\n{doc_text.strip()}"
                    chunk_size = encoder.config.get("chunking", {}).get("chunk_size", 1024)
                    encoder.add_text(prefixed, chunk_size)
                    logger.info(f"Caricato DOCX {src.name}: {len(doc_text)} caratteri")
                else:
                    logger.warning(f"Nessun contenuto estratto da DOCX: {src.name}")
            elif low.endswith(".doc"):
                logger.warning(f"Formato DOC legacy non supportato: {src.name}")
            else:
                logger.warning(f"Formato non supportato ignorato: {src.name}")
        except Exception as err:
            logger.warning(f"Impossibile processare {src.name}: {err}")

    if progress_cb:
        progress_cb(35, "Encoding video & indicizzazione")
    paths = dataset_paths(dataset_id)
    
    if progress_cb:
        progress_cb(50, "Generazione frame QR")
    
    # Ensure ffmpeg is installed for H.264 encoding
    use_docker_fallback = False
    if codec.lower() == 'h264':
        import shutil
        if not shutil.which('ffmpeg'):
            logger.warning("ffmpeg non trovato localmente: utilizzo Docker per l'encoding H.264")
            use_docker_fallback = True
    
    # Force Docker-based H.264 encoding if local ffmpeg not present
    try:
        stats = encoder.build_video(
            str(paths["video"]),
            str(paths["index"]),
            codec=codec,
            show_progress=show_progress,
            auto_build_docker=use_docker_fallback,
        )
    except Exception as e:
        if codec.lower() == 'h264' and 'ffmpeg' in str(e).lower():
            logger.warning(f"Fallback: utilizzo codec MJPEG invece di H.264. Errore: {e}")
            # Fallback to MJPEG if H.264 fails
            stats = encoder.build_video(
                str(paths["video"]),
                str(paths["index"]),
                codec='mjpeg',
                show_progress=show_progress,
                auto_build_docker=False,
            )
        else:
            raise
    # Optimize MP4 for streaming: move moov atom to front
    try:
        import subprocess
        video_path = paths["video"]
        tmp_path = video_path.with_suffix('.tmp.mp4')
        subprocess.run([
            'ffmpeg', '-y', '-i', str(video_path),
            '-c', 'copy', '-movflags', 'faststart', str(tmp_path)
        ], check=True)
        tmp_path.replace(video_path)
    except Exception:
        pass  # If ffmpeg not available, skip optimization
    
    # Optimize MP4 for streaming: move moov atom to front using qtfaststart
    try:
        from qtfaststart import process as qtfaststart_process  # type: ignore
        video_path = str(paths["video"])
        qtfaststart_process(video_path, video_path)
    except Exception:
        # If qtfaststart not installed or fails, ignore
        pass
    
    if progress_cb:
        progress_cb(75, "Estrazione topic semantici")
    
    stats["topics"] = summarize_topics(encoder, dataset_id)
    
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

    try:
        chat = MemvidChat(
            str(paths["video"]),
            str(paths["index"]),
            llm_provider=provider_eff,
            llm_model=model,  # type: ignore
            llm_api_key=api_key,  # type: ignore
        )
        # Migliora il prompt per gestire lingua e rilevanza delle fonti
        enhanced_message = f"""Rispondi alla seguente domanda seguendo queste regole:

1. LINGUA: Rispondi SEMPRE nella stessa lingua della domanda
2. RILEVANZA: Cita SOLO fonti direttamente correlate al contenuto della domanda
3. COMPLETEZZA: Se non ci sono informazioni rilevanti nelle fonti, rispondi "Non ho trovato informazioni specifiche su questo argomento nelle fonti disponibili"
4. NO FONTI IRRILEVANTI: Non citare fonti che non contengono informazioni pertinenti alla domanda

DOMANDA: {message}"""
    
        result = chat.chat(enhanced_message)
        if result is None:
            raise Exception("LLM returned None - likely API failure")
        return result
    except Exception as llm_err:
        logger.warning(f"LLM unavailable or failed ({llm_err}), using context-only fallback")
        # Fallback: retrieve context chunks and return as answer
        from .memvid_service import search  # avoid circular import
        ctx_chunks = search(dataset_id, message, top_k=5)
        if not ctx_chunks:
            return "Non ho trovato informazioni pertinenti nella memoria."
        # Build simple response from context
        response = "Informazioni dalla memoria:\n"
        for i, chunk in enumerate(ctx_chunks, start=1):
            response += f"{i}. {chunk}\n"
        return response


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
        # If metadata has offsets, expand to sentence boundaries
        if chunk_id is not None and isinstance(metadata, dict):
            doc_id = metadata.get("doc_id") or metadata.get("source")
            start_char = metadata.get("start_char")
            end_char = metadata.get("end_char")
            if doc_id and start_char is not None and end_char is not None:
                try:
                    # Load full document text (handle encoding issues)
                    src_path = paths["sources"] / doc_id
                    try:
                        full_text = src_path.read_text(encoding="utf-8")
                    except UnicodeDecodeError:
                        raw = src_path.read_bytes()
                        full_text = raw.decode('utf-8', errors='replace')
                    # Compute sentence spans inline
                    regex = r'[.!?…]["”’\)]*\s+'
                    boundaries = [m.end() for m in re.finditer(regex, full_text)]
                    spans = [(a, b) for a, b in zip([0] + boundaries, boundaries + [len(full_text)]) if a < b]
                    # Expand to full sentences
                    a, b, snip = expand_to_sentence_boundaries(full_text, spans, int(start_char), int(end_char))
                    snippet = snip
                    # If snippet starts with an unrelated sentence fragment, pick the sentence containing the chunk start
                    try:
                        doc2 = _nlp_sentencizer(snippet)
                        orig = r.get("text", "").strip()
                        target = next((sent.text.strip() for sent in doc2.sents if orig and orig in sent.text), None)
                        if target:
                            snippet = target
                    except Exception:
                        pass
                except Exception as e:
                    logger.warning(f"Error expanding snippet for {doc_id}: {e}")
        snippet = _collapse(snippet)
        # Usa spaCy per segmentazione in frasi complete
        doc = _nlp_sentencizer(snippet)
        sentences = [s.text.strip() for s in doc.sents if s.text.strip()]
        if sentences:
            # Prendi la prima frase completa per la citazione
            snippet = sentences[0]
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
