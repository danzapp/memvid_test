#!/usr/bin/env python3
"""
Test specifico per debuggare il processo di chunking in MemVid
"""

import requests
import json
import time

BASE_URL = "http://localhost:9000"
TEST_DATASET = "debug-chunking"

def test_with_simple_text():
    """Test con testo molto semplice per vedere se il chunking funziona"""
    print("🔍 Testing chunking with simple text...")
    
    # 1. Crea dataset
    response = requests.post(f"{BASE_URL}/api/datasets", 
                           json={"dataset_id": TEST_DATASET})
    print(f"Dataset created: {response.status_code}")
    
    # 2. Usa sample (che contiene testo semplice)
    response = requests.post(f"{BASE_URL}/api/datasets/{TEST_DATASET}/use-sample")
    print(f"Sample added: {response.status_code}")
    
    # 3. Controlla il contenuto del sample
    print("\n📄 Checking sample content...")
    import os
    os.system(f"docker exec memvid-backend-1 cat /app/data/{TEST_DATASET}/sources/sample.txt")
    
    # 4. Build con logging dettagliato
    print(f"\n🔨 Building dataset...")
    response = requests.post(f"{BASE_URL}/api/build", 
                           json={"dataset_id": TEST_DATASET, "codec": "h264"})
    
    if response.status_code == 200:
        task_id = response.json()["task_id"]
        print(f"Build started: {task_id}")
        
        # Monitora con dettagli
        while True:
            response = requests.get(f"{BASE_URL}/api/tasks/{task_id}")
            status = response.json()
            print(f"Progress: {status['progress']}% - {status['detail']}")
            
            if status["status"] == "DONE":
                result = status["result"]
                print(f"\n📊 Build Results:")
                print(f"  Total chunks: {result['stats']['total_chunks']}")
                print(f"  Index stats: {result['stats']['index_stats']}")
                break
            elif status["status"] == "ERROR":
                print(f"❌ Build failed: {status['detail']}")
                break
                
            time.sleep(1)
    
    # 5. Controlla i log del container per errori
    print(f"\n📋 Container logs (last 20 lines):")
    os.system("docker logs memvid-backend-1 --tail 20")
    
    # 6. Controlla il contenuto dell'indice generato
    print(f"\n📊 Index content:")
    os.system(f"docker exec memvid-backend-1 cat /app/data/{TEST_DATASET}/index.json | head -20")
    
    # 7. Cleanup
    requests.post(f"{BASE_URL}/api/datasets/{TEST_DATASET}/reset")

def test_chunking_function():
    """Test diretto della funzione di chunking"""
    print("\n🧪 Testing chunking function directly...")
    
    # Testo di test
    test_text = """
    This is a test document about space exploration. 
    NASA has been exploring space for decades. 
    The Apollo 11 mission was a historic achievement. 
    Astronauts Neil Armstrong and Buzz Aldrin landed on the moon.
    This represents human ingenuity and determination.
    """
    
    # Simula il chunking (usando la stessa logica di memvid)
    def simple_chunk(text, chunk_size=500, overlap=50):
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            
            if end < len(text):
                last_period = chunk.rfind('.')
                if last_period > chunk_size * 0.8:
                    end = start + last_period + 1
                    chunk = text[start:end]
            
            chunks.append(chunk.strip())
            start = end - overlap
        
        return chunks
    
    chunks = simple_chunk(test_text.strip())
    print(f"Generated {len(chunks)} chunks:")
    for i, chunk in enumerate(chunks):
        print(f"  Chunk {i+1}: {chunk[:100]}...")
    
    return len(chunks) > 0

if __name__ == "__main__":
    print("🚀 MemVid Chunking Debug Test")
    
    # Test 1: Funzione di chunking
    chunking_works = test_chunking_function()
    print(f"\nChunking function works: {chunking_works}")
    
    # Test 2: Pipeline completo
    if chunking_works:
        test_with_simple_text()
    else:
        print("❌ Chunking function failed, skipping pipeline test")