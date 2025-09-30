#!/usr/bin/env python3
"""
Test sistematico del pipeline MemVid per identificare dove fallisce l'indicizzazione
"""

import requests
import json
import time
import os
from pathlib import Path

BASE_URL = "http://localhost:9000"
TEST_DATASET = "test-pipeline"

def log_step(step, status="START"):
    print(f"{'='*50}")
    print(f"STEP {step} - {status}")
    print(f"{'='*50}")

def test_health():
    """Test 1: Verifica che il backend sia attivo"""
    log_step("1: Health Check")
    
    response = requests.get(f"{BASE_URL}/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] == True
    
    print("✅ Backend is healthy")
    return True

def test_create_dataset():
    """Test 2: Creazione dataset"""
    log_step("2: Create Dataset")
    
    response = requests.post(f"{BASE_URL}/api/datasets", 
                           json={"dataset_id": TEST_DATASET})
    assert response.status_code == 200
    data = response.json()
    assert data["dataset_id"] == TEST_DATASET
    
    print(f"✅ Dataset '{TEST_DATASET}' created")
    return True

def test_add_sample():
    """Test 3: Aggiunta sample data"""
    log_step("3: Add Sample Data")
    
    response = requests.post(f"{BASE_URL}/api/datasets/{TEST_DATASET}/use-sample")
    assert response.status_code == 200
    data = response.json()
    assert data["sample"] == True
    
    print("✅ Sample data added")
    return True

def test_list_files():
    """Test 4: Verifica file caricati"""
    log_step("4: List Files")
    
    response = requests.get(f"{BASE_URL}/api/datasets/{TEST_DATASET}/files")
    assert response.status_code == 200
    data = response.json()
    
    print(f"📁 Files in dataset: {data['files']}")
    assert len(data["files"]) > 0, "No files found in dataset"
    
    print("✅ Files loaded successfully")
    return data["files"]

def test_build_video():
    """Test 5: Build video e indicizzazione"""
    log_step("5: Build Video + Index")
    
    # Avvia build
    response = requests.post(f"{BASE_URL}/api/build", 
                           json={"dataset_id": TEST_DATASET, "codec": "h264"})
    assert response.status_code == 200
    task_data = response.json()
    task_id = task_data["task_id"]
    
    print(f"🔄 Build started, task_id: {task_id}")
    
    # Monitora progresso
    max_attempts = 30
    for attempt in range(max_attempts):
        response = requests.get(f"{BASE_URL}/api/tasks/{task_id}")
        assert response.status_code == 200
        status = response.json()
        
        print(f"   Progress: {status['progress']}% - {status['detail']}")
        
        if status["status"] == "DONE":
            print("✅ Build completed")
            return status["result"]
        elif status["status"] == "ERROR":
            print(f"❌ Build failed: {status['detail']}")
            return None
            
        time.sleep(2)
    
    raise Exception("Build timeout")

def test_check_files():
    """Test 6: Verifica file generati"""
    log_step("6: Check Generated Files")
    
    # Controlla se i file sono stati generati nel container
    files_to_check = [
        "memory.mp4",
        "index.json", 
        "index.faiss",
        "meta.json"
    ]
    
    # Usa docker exec per controllare i file
    for file in files_to_check:
        cmd = f"docker exec memvid-backend-1 ls -la /app/data/{TEST_DATASET}/{file}"
        result = os.system(cmd)
        if result == 0:
            print(f"✅ {file} exists")
        else:
            print(f"❌ {file} missing")

def test_check_index_content():
    """Test 7: Verifica contenuto indice"""
    log_step("7: Check Index Content")
    
    # Leggi il contenuto dell'indice dal container
    cmd = f"docker exec memvid-backend-1 cat /app/data/{TEST_DATASET}/index.json"
    os.system(f"{cmd} > /tmp/index_content.json")
    
    try:
        with open("/tmp/index_content.json", "r") as f:
            index_data = json.load(f)
        
        print(f"📊 Index metadata count: {len(index_data.get('metadata', []))}")
        print(f"📊 Chunk to frame mappings: {len(index_data.get('chunk_to_frame', {}))}")
        print(f"📊 Frame to chunks mappings: {len(index_data.get('frame_to_chunks', {}))}")
        
        if len(index_data.get('metadata', [])) == 0:
            print("❌ Index is empty - this is the problem!")
            return False
        else:
            print("✅ Index contains data")
            return True
            
    except Exception as e:
        print(f"❌ Error reading index: {e}")
        return False

def test_faiss_index():
    """Test 8: Verifica indice FAISS"""
    log_step("8: Check FAISS Index")
    
    # Controlla dimensione file FAISS
    cmd = f"docker exec memvid-backend-1 ls -la /app/data/{TEST_DATASET}/index.faiss"
    result = os.system(cmd)
    
    if result == 0:
        # Ottieni dimensione file
        cmd = f"docker exec memvid-backend-1 stat -c%s /app/data/{TEST_DATASET}/index.faiss"
        size_result = os.popen(cmd).read().strip()
        print(f"📊 FAISS index size: {size_result} bytes")
        
        if int(size_result) > 100:  # File non vuoto
            print("✅ FAISS index exists and has content")
            return True
        else:
            print("❌ FAISS index is too small (likely empty)")
            return False
    else:
        print("❌ FAISS index file missing")
        return False

def test_search_api():
    """Test 9: Test API di ricerca"""
    log_step("9: Test Search API")
    
    try:
        response = requests.post(f"{BASE_URL}/api/search", 
                               json={
                                   "dataset_id": TEST_DATASET,
                                   "query": "space exploration",
                                   "top_k": 3
                               })
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Search API works, found {len(data.get('results', []))} results")
            for i, result in enumerate(data.get('results', [])[:3]):
                print(f"   Result {i+1}: {result[:100]}...")
            return True
        else:
            print(f"❌ Search API failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Search API error: {e}")
        return False

def test_chat_api():
    """Test 10: Test API di chat"""
    log_step("10: Test Chat API")
    
    try:
        response = requests.post(f"{BASE_URL}/api/chat", 
                               json={
                                   "dataset_id": TEST_DATASET,
                                   "message": "What is this document about?",
                                   "provider": "google"
                               })
        
        if response.status_code == 200:
            data = response.json()
            answer = data.get("answer", "")
            citations = data.get("citations", [])
            
            print(f"✅ Chat API works")
            print(f"📝 Answer: {answer[:200]}...")
            print(f"📚 Citations: {len(citations)}")
            
            if "Non ho trovato informazioni" in answer:
                print("⚠️  Chat is using fallback (no semantic search results)")
                return False
            else:
                print("✅ Chat found relevant information")
                return True
        else:
            print(f"❌ Chat API failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Chat API error: {e}")
        return False

def cleanup():
    """Cleanup: Rimuovi dataset di test"""
    log_step("CLEANUP")
    
    try:
        response = requests.post(f"{BASE_URL}/api/datasets/{TEST_DATASET}/reset")
        print("🧹 Test dataset cleaned up")
    except:
        print("⚠️  Cleanup failed (not critical)")

def main():
    """Esegui tutti i test in sequenza"""
    print("🚀 Starting MemVid Pipeline Test")
    print(f"Testing against: {BASE_URL}")
    print(f"Test dataset: {TEST_DATASET}")
    
    tests = [
        test_health,
        test_create_dataset,
        test_add_sample,
        test_list_files,
        test_build_video,
        test_check_files,
        test_check_index_content,
        test_faiss_index,
        test_search_api,
        test_chat_api
    ]
    
    results = {}
    
    try:
        for i, test_func in enumerate(tests, 1):
            try:
                result = test_func()
                results[test_func.__name__] = result
                print(f"✅ Test {i} passed\n")
            except Exception as e:
                print(f"❌ Test {i} failed: {e}\n")
                results[test_func.__name__] = False
                # Continue with other tests to get full picture
                
    finally:
        cleanup()
    
    # Summary
    log_step("SUMMARY")
    passed = sum(1 for r in results.values() if r is True)
    total = len(results)
    
    print(f"Tests passed: {passed}/{total}")
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {test_name}: {status}")
    
    if passed < total:
        print(f"\n🔍 DIAGNOSIS:")
        if not results.get("test_check_index_content", True):
            print("- Index is empty - this is the root cause")
        if not results.get("test_faiss_index", True):
            print("- FAISS index is missing or empty")
        if not results.get("test_search_api", True):
            print("- Search API fails due to empty index")
        if not results.get("test_chat_api", True):
            print("- Chat API falls back due to search failure")

if __name__ == "__main__":
    main()