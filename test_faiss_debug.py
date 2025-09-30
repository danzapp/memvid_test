#!/usr/bin/env python3
"""
Test specifico per debuggare l'errore FAISS "list index out of range"
"""

import requests
import json
import time
import os

BASE_URL = "http://localhost:9000"

def test_faiss_error():
    """Riproduce l'errore FAISS e analizza i log"""
    
    print("🔍 Debugging FAISS indexing error...")
    
    # Crea un dataset minimale
    dataset_id = "faiss-debug"
    
    # 1. Setup
    requests.post(f"{BASE_URL}/api/datasets", json={"dataset_id": dataset_id})
    requests.post(f"{BASE_URL}/api/datasets/{dataset_id}/use-sample")
    
    print("📄 Sample content:")
    os.system(f"docker exec memvid-backend-1 cat /app/data/{dataset_id}/sources/sample.txt")
    
    # 2. Monitora i log del container in tempo reale durante il build
    print(f"\n🔨 Starting build and monitoring logs...")
    
    # Avvia build
    response = requests.post(f"{BASE_URL}/api/build", 
                           json={"dataset_id": dataset_id, "codec": "h264"})
    task_id = response.json()["task_id"]
    
    print(f"Build task: {task_id}")
    
    # Monitora progresso e log
    while True:
        # Check task status
        response = requests.get(f"{BASE_URL}/api/tasks/{task_id}")
        status = response.json()
        print(f"Progress: {status['progress']}% - {status['detail']}")
        
        if status["status"] == "DONE":
            print("✅ Build completed")
            break
        elif status["status"] == "ERROR":
            print(f"❌ Build failed: {status['detail']}")
            break
            
        time.sleep(1)
    
    # 3. Analizza i log per errori specifici
    print(f"\n📋 Analyzing container logs for FAISS errors...")
    os.system("docker logs memvid-backend-1 2>&1 | grep -i -A5 -B5 'faiss\\|embedding\\|index\\|error'")
    
    # 4. Controlla lo stato dell'indice
    print(f"\n📊 Final index state:")
    os.system(f"docker exec memvid-backend-1 ls -la /app/data/{dataset_id}/")
    
    print(f"\n📄 Index content:")
    os.system(f"docker exec memvid-backend-1 head -30 /app/data/{dataset_id}/index.json")
    
    # 5. Test diretto dell'API search per vedere l'errore
    print(f"\n🔍 Testing search API to reproduce error...")
    try:
        response = requests.post(f"{BASE_URL}/api/search", 
                               json={
                                   "dataset_id": dataset_id,
                                   "query": "NASA",
                                   "top_k": 1
                               })
        
        if response.status_code == 200:
            print("✅ Search API works")
            print(f"Results: {response.json()}")
        else:
            print(f"❌ Search API failed: {response.status_code}")
            print(f"Error: {response.text}")
            
    except Exception as e:
        print(f"❌ Search API exception: {e}")
    
    # 6. Cleanup
    requests.post(f"{BASE_URL}/api/datasets/{dataset_id}/reset")

def check_memvid_dependencies():
    """Controlla le dipendenze di memvid nel container"""
    print("🔍 Checking MemVid dependencies in container...")
    
    print("\n📦 Python packages:")
    os.system("docker exec memvid-backend-1 pip list | grep -E 'faiss|sentence|transformers|numpy'")
    
    print("\n🐍 Python version:")
    os.system("docker exec memvid-backend-1 python --version")
    
    print("\n💾 Available memory:")
    os.system("docker exec memvid-backend-1 free -h")
    
    print("\n🔧 Test FAISS import:")
    os.system("docker exec memvid-backend-1 python -c 'import faiss; print(f\"FAISS version: {faiss.__version__}\")'")
    
    print("\n🤖 Test sentence-transformers:")
    os.system("docker exec memvid-backend-1 python -c 'from sentence_transformers import SentenceTransformer; print(\"SentenceTransformers OK\")'")

if __name__ == "__main__":
    print("🚀 FAISS Debug Test")
    
    # Prima controlla le dipendenze
    check_memvid_dependencies()
    
    print("\n" + "="*60)
    
    # Poi testa il processo di indicizzazione
    test_faiss_error()