import os
import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

# Add project root to path so local memvid package is imported
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from memvid import MemvidEncoder, MemvidRetriever, MemvidChat

logger = logging.getLogger(__name__)

class CorrectedMemvidService:
    """Servizio MemVid corretto che segue l'approccio ufficiale"""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
    
    def dataset_paths(self, dataset_id: str) -> Dict[str, Path]:
        """Ottieni i path per un dataset"""
        base_path = self.data_dir / dataset_id
        base_path.mkdir(exist_ok=True)
        
        return {
            "base": base_path,
            "sources": base_path / "sources",
            "video": base_path / "memory.mp4",
            "index": base_path / "memory_index.json"
        }
    
    def init_dataset(self, dataset_id: str):
        """Inizializza un nuovo dataset"""
        paths = self.dataset_paths(dataset_id)
        paths["sources"].mkdir(exist_ok=True)
        return {"dataset_id": dataset_id}
    
    def add_sample_data(self, dataset_id: str):
        """Aggiungi dati di esempio"""
        paths = self.dataset_paths(dataset_id)
        
        sample_text = """La NASA, l'agenzia spaziale statunitense, è stata fondata nel 1958 per coordinare i programmi civili di esplorazione e ricerca nello spazio.
La missione Apollo 11 è atterrata sulla Luna il 20 luglio 1969 con Armstrong e Aldrin.
La Stazione Spaziale Internazionale (ISS) è stata avviata nel 1998 come progetto congiunto internazionale."""
        
        sample_file = paths["sources"] / "sample.txt"
        with open(sample_file, "w", encoding="utf-8") as f:
            f.write(sample_text)
        
        return {"dataset_id": dataset_id, "sample": True}
    
    def build_memory(self, dataset_id: str, codec: str = "h264", show_progress: bool = False, 
                     progress_cb=None, ordered_sources=None) -> Dict[str, Any]:
        """Build memory usando l'approccio ufficiale MemVid"""
        
        paths = self.dataset_paths(dataset_id)
        
        try:
            # 1. Crea encoder
            encoder = MemvidEncoder()
            
            # 2. Carica tutti i file sorgente
            sources_dir = paths["sources"]
            if not sources_dir.exists():
                raise Exception("No sources directory found")
            
            total_files = 0
            # Only process supported file types
            supported_ext = {'.txt', '.md', '.pdf', '.docx'}
            for file_path in sources_dir.iterdir():
                if not file_path.is_file():
                    continue
                ext = file_path.suffix.lower()
                if ext not in supported_ext:
                    logger.info(f"Skipping unsupported file: {file_path.name}")
                    continue
                # Process supported file types
                if ext in ['.txt', '.md']:
                    try:
                        # Read text, replacing invalid UTF-8 sequences
                        text = file_path.read_text(encoding='utf-8', errors='replace')
                        # Add text with automatic chunking
                        encoder.add_text(text)
                        total_files += 1
                    except Exception as e:
                        logger.warning(f"Error processing text file {file_path.name}: {e}")
                elif ext == '.pdf':
                    try:
                        encoder.add_pdf(str(file_path))
                        total_files += 1
                    except Exception as e:
                        logger.warning(f"Error processing PDF {file_path.name}: {e}")
                else:
                    logger.warning(f"Unsupported file format ignored: {file_path.name}")
            
            if total_files == 0:
                raise Exception("No source files found")
            
            # 3. Ottieni statistiche pre-build
            stats = encoder.get_stats()
            logger.info(f"Pre-build stats: {stats}")
            
            # 4. Build video e indice
            build_stats = encoder.build_video(
                str(paths["video"]),
                str(paths["index"]),
                show_progress=True
            )
            
            logger.info(f"Build completed: {build_stats}")
            
            # 5. Verifica che l'indice sia stato creato correttamente
            if paths["index"].exists():
                # Read index JSON, ignore invalid UTF-8 bytes
                try:
                    with open(paths["index"], "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                        index_data = json.loads(content)
                except Exception as err:
                    logger.warning(f"Cannot read index JSON: {err}")
                    index_data = {}
                metadata_count = len(index_data.get("metadata", []))
                if metadata_count == 0:
                    logger.warning("Index metadata is empty - this indicates a bug")
                else:
                    logger.info(f"Index created successfully with {metadata_count} items")
            
            return {
                "success": True,
                "stats": build_stats,
                "files_processed": total_files
            }
            
        except Exception as e:
            logger.error(f"Build failed: {e}")
            raise
    
    def search_memory(self, dataset_id: str, query: str, top_k: int = 5) -> List[str]:
        """Cerca nella memoria usando l'approccio ufficiale"""
        
        paths = self.dataset_paths(dataset_id)
        
        if not paths["video"].exists() or not paths["index"].exists():
            raise Exception("Memory not built yet")
        
        try:
            retriever = MemvidRetriever(str(paths["video"]), str(paths["index"]))
            results = retriever.search(query, top_k=top_k)
            return results
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise
    
    def chat_with_memory(self, dataset_id: str, message: str, 
                        provider: str = "google", api_key: Optional[str] = None) -> str:
        """Chat con la memoria usando l'approccio ufficiale"""
        
        paths = self.dataset_paths(dataset_id)
        
        if not paths["video"].exists() or not paths["index"].exists():
            raise Exception("Memory not built yet")
        
        # Fallback se non c'è API key
        if not api_key:
            api_key = os.getenv("GOOGLE_API_KEY")
        
        if not api_key:
            # Usa solo retrieval senza LLM
            try:
                results = self.search_memory(dataset_id, message, top_k=3)
                if results:
                    return f"Informazioni trovate:\n\n" + "\n\n".join(results[:3])
                else:
                    return "Non ho trovato informazioni rilevanti per la tua domanda."
            except Exception as e:
                return f"Errore nella ricerca: {str(e)}"
        
        try:
            chat = MemvidChat(
                str(paths["video"]),
                str(paths["index"]),
                llm_provider=provider,
                llm_api_key=api_key
            )
            
            response = chat.chat(message)
            return response
            
        except Exception as e:
            logger.error(f"Chat failed: {e}")
            # Fallback to search-only
            try:
                results = self.search_memory(dataset_id, message, top_k=3)
                if results:
                    return f"Informazioni trovate (LLM non disponibile):\n\n" + "\n\n".join(results[:3])
                else:
                    return "Non ho trovato informazioni rilevanti per la tua domanda."
            except:
                return f"Errore nel servizio chat: {str(e)}"

# Istanza globale del servizio
corrected_service = CorrectedMemvidService()

# Istanza globale del servizio
_service = CorrectedMemvidService()

# Esporta i metodi come funzioni per compatibilità con il backend esistente
def init_dataset(dataset_id: str):
    return _service.init_dataset(dataset_id)

def write_sample(dataset_id: str):
    return _service.add_sample_data(dataset_id)

def build_memory(dataset_id: str, codec: str = "h264", show_progress: bool = False, 
                progress_cb=None, ordered_sources=None):
    return _service.build_memory(dataset_id, codec, show_progress, progress_cb, ordered_sources)

def search(dataset_id: str, query: str, top_k: int = 5):
    return _service.search_memory(dataset_id, query, top_k)

def chat(dataset_id: str, message: str, provider: str = "google", model: Optional[str] = None, api_key: Optional[str] = None):
    # model parameter is ignored; pass only provider and api_key
    return _service.chat_with_memory(dataset_id, message, provider, api_key)

def list_files(dataset_id: str):
    paths = _service.dataset_paths(dataset_id)
    sources_dir = paths["sources"]
    if not sources_dir.exists():
        return []
    return [f.name for f in sources_dir.iterdir() if f.is_file()]

def video_file_path(dataset_id: str):
    return _service.dataset_paths(dataset_id)["video"]

def search_citations(dataset_id: str, query: str, top_k: int = 5):
    # Implementazione semplificata per le citazioni
    try:
        results = _service.search_memory(dataset_id, query, top_k)
        citations = []
        for i, result in enumerate(results):
            citations.append({
                "id": i,
                "text": result[:200] + "..." if len(result) > 200 else result,
                "source": "memory",
                "score": 1.0 - (i * 0.1)  # Score simulato
            })
        return citations
    except:
        return []

def reset_dataset(dataset_id: str):
    """Reset di un dataset"""
    import shutil
    paths = _service.dataset_paths(dataset_id)
    if paths["base"].exists():
        shutil.rmtree(paths["base"])
    return {"dataset_id": dataset_id, "reset": True}

def remove_file(dataset_id: str, filename: str):
    """Rimuovi un file dal dataset"""
    paths = _service.dataset_paths(dataset_id)
    file_path = paths["sources"] / filename
    if file_path.exists():
        file_path.unlink()
        return True
    return False

def ordered_source_files(dataset_id: str, override=None):
    """Ottieni l'ordine dei file sorgente"""
    files = list_files(dataset_id)
    return {"files": files, "order": override or files}

def add_file_to_dataset(dataset_id: str, filename: str, content: bytes):
    """Aggiungi un file al dataset"""
    paths = _service.dataset_paths(dataset_id)
    file_path = paths["sources"] / filename
    
    # Scrivi il contenuto del file
    with open(file_path, "wb") as f:
        f.write(content)
    
    return file_path