import threading
import uuid
from typing import Dict, Optional


class TaskManager:
    def __init__(self):
        self._tasks: Dict[str, Dict] = {}
        self._lock = threading.Lock()

    def create(self, description: str = "") -> str:
        task_id = str(uuid.uuid4())
        with self._lock:
            self._tasks[task_id] = {
                "status": "PENDING",
                "progress": 0,
                "detail": description,
                "result": None,
            }
        return task_id

    def start(self, task_id: str):
        self.update(task_id, status="RUNNING", progress=1)

    def update(self, task_id: str, status: Optional[str] = None, progress: Optional[int] = None, detail: Optional[str] = None, result: Optional[dict] = None):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            if status is not None:
                task["status"] = status
            if progress is not None:
                task["progress"] = max(0, min(100, progress))
            if detail is not None:
                task["detail"] = detail
            if result is not None:
                task["result"] = result

    def finish(self, task_id: str, result: Optional[dict] = None):
        self.update(task_id, status="DONE", progress=100, result=result)

    def error(self, task_id: str, detail: str):
        self.update(task_id, status="ERROR", progress=100, detail=detail)

    def get(self, task_id: str) -> Optional[Dict]:
        with self._lock:
            return self._tasks.get(task_id)


task_manager = TaskManager()
