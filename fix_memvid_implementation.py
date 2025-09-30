#!/usr/bin/env python3
"""
Implementazione corretta di MemVid seguendo la documentazione ufficiale
Risolve il bug dell'indicizzazione e implementa l'approccio corretto
"""

import os
import sys
import json
import requests
from pathlib import Path

# Aggiungi il path di memvid
sys.path.insert(0, str(Path(__file__).parent / "memvid"))

def test_official_memvid_approach():
    """Test dell'approccio ufficiale MemVid"""
    
    print("🚀 Testing Official MemVid Approach")
    print("=" * 50)
    
    try:
        from memvid import MemvidEncoder, MemvidRetriever, MemvidChat
        print("✅ MemVid imports successful")
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False
    
    # 1. Crea encoder seguendo la documentazione
    print("\n📝 Creating MemVid encoder...")
    
    try:
        encoder = MemvidEncoder()
        print("✅ Encoder created successfully")
    except Exception as e:
        print(f"❌ Encoder creation failed: {e}")
        return False
    
    # 2. Aggiungi chunks come da documentazione
    print("\n📄 Adding chunks...")
    
    chunks = [
        "La NASA, l'agenzia spaziale statunitense, è stata fondata nel 1958 per coordinare i programmi civili di esplorazione e ricerca nello spazio.",
        "La missione Apollo 11 è atterrata sulla Luna il 20 luglio 1969 con Armstrong e Aldrin.",
        "La Stazione Spaziale Internazionale (ISS) è stata avviata nel 1998 come progetto congiunto internazionale.",
        "Il telescopio spaziale Hubble ha fornito immagini straordinarie dell'universo dal 1990.",
        "SpaceX ha rivoluzionato l'industria spaziale con i razzi riutilizzabili Falcon 9."
    ]
    
    try:
        encoder.add_chunks(chunks)
        print(f"✅ Added {len(chunks)} chunks")
        
        # Ottieni statistiche
        stats = encoder.get_stats()
        print(f"   Total chunks: {stats['total_chunks']}")
        print(f"   Total characters: {stats['total_characters']}")
        print(f"   Average chunk size: {stats['avg_chunk_size']:.1f} chars")
        
    except Exception as e:
        print(f"❌ Adding chunks failed: {e}")
        return False
    
    # 3. Build video seguendo la documentazione
    print("\n🎬 Building video memory...")
    
    output_dir = Path("output_official")
    output_dir.mkdir(exist_ok=True)
    
    video_file = output_dir / "memory.mp4"
    index_file = output_dir / "memory_index.json"
    
    try:
        build_stats = encoder.build_video(
            str(video_file), 
            str(index_file), 
            show_progress=True
        )
        
        print("✅ Video build completed")
        print(f"   Duration: {build_stats['duration_seconds']:.1f} seconds")
        print(f"   Size: {build_stats['video_size_mb']:.2f} MB")
        print(f"   Total frames: {build_stats['total_frames']}")
        
        # Controlla l'indice
        if index_file.exists():
            with open(index_file) as f:
                index_data = json.load(f)
            
            print(f"   Index metadata: {len(index_data.get('metadata', []))} items")
            print(f"   Chunk mappings: {len(index_data.get('chunk_to_frame', {}))}")
            
            if len(index_data.get('metadata', [])) > 0:
                print("✅ Index contains data - FAISS should work!")
            else:
                print("❌ Index is still empty - bug persists")
                return False
        
    except Exception as e:
        print(f"❌ Video build failed: {e}")
        return False
    
    # 4. Test retrieval
    print("\n🔍 Testing retrieval...")
    
    try:
        retriever = MemvidRetriever(str(video_file), str(index_file))
        print("✅ Retriever created")
        
        # Test search
        results = retriever.search("Apollo 11", top_k=3)
        print(f"✅ Search successful - found {len(results)} results")
        
        for i, result in enumerate(results[:2]):
            print(f"   Result {i+1}: {result[:100]}...")
        
    except Exception as e:
        print(f"❌ Retrieval failed: {e}")
        return False
    
    # 5. Test chat (se disponibile API key)
    print("\n💬 Testing chat...")
    
    api_key = os.getenv('GOOGLE_API_KEY')
    if api_key:
        try:
            chat = MemvidChat(
                str(video_file), 
                str(index_file),
                llm_provider="google",
                llm_api_key=api_key
            )
            
            response = chat.chat("Quando è stata fondata la NASA?")
            print("✅ Chat successful")
            print(f"   Response: {response[:200]}...")
            
        except Exception as e:
            print(f"⚠️  Chat failed: {e}")
            print("   (This might be expected if API key issues)")
    else:
        print("⚠️  No GOOGLE_API_KEY - skipping chat test")
    
    print("\n🎉 Official MemVid approach test completed successfully!")
    return True

def create_corrected_backend_service():
    """Crea un servizio backend corretto che usa l'approccio ufficiale MemVid"""
    
    print("\n🔧 Creating corrected backend service...")
    
    service_code = '''
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

# Add memvid to path
sys.path.insert(0, str(Path(__file__).parent.parent / "memvid"))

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
    
    def build_memory(self, dataset_id: str, codec: str = "h264") -> Dict[str, Any]:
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
            for file_path in sources_dir.glob("*"):
                if file_path.is_file():
                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()
                        encoder.add_text(
                            content,
                            chunk_size=512,
                            overlap=50,
                            metadata={"source": file_path.name}
                        )
                        total_files += 1
            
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
                with open(paths["index"]) as f:
                    index_data = json.load(f)
                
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
                    return f"Informazioni trovate:\\n\\n" + "\\n\\n".join(results[:3])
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
                    return f"Informazioni trovate (LLM non disponibile):\\n\\n" + "\\n\\n".join(results[:3])
                else:
                    return "Non ho trovato informazioni rilevanti per la tua domanda."
            except:
                return f"Errore nel servizio chat: {str(e)}"

# Istanza globale del servizio
corrected_service = CorrectedMemvidService()
'''
    
    # Salva il servizio corretto
    service_file = Path("backend/server/corrected_memvid_service.py")
    with open(service_file, "w") as f:
        f.write(service_code)
    
    print(f"✅ Created corrected service: {service_file}")
    return service_file

def main():
    """Test completo dell'approccio corretto"""
    
    print("🔍 MemVid Correct Implementation Test")
    print("=" * 60)
    
    # Test 1: Approccio ufficiale
    success = test_official_memvid_approach()
    
    if success:
        print("\n✅ Official approach works!")
        
        # Test 2: Crea servizio corretto
        create_corrected_backend_service()
        
        print("\n📋 Next Steps:")
        print("1. Update backend to use corrected_memvid_service.py")
        print("2. Rebuild Docker containers")
        print("3. Test the corrected implementation")
        
    else:
        print("\n❌ Official approach failed - need to investigate further")
        print("\nPossible issues:")
        print("- MemVid library version mismatch")
        print("- Missing dependencies")
        print("- Environment configuration")

if __name__ == "__main__":
    main()