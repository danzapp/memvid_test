from typing import Optional, List
from pydantic import BaseModel


class CreateDatasetRequest(BaseModel):
    dataset_id: str


class BuildRequest(BaseModel):
    dataset_id: str
    codec: Optional[str] = "h264"
    ordered_sources: Optional[List[str]] = None


class SearchRequest(BaseModel):
    dataset_id: str
    query: str
    top_k: int = 5


class ChatRequest(BaseModel):
    dataset_id: str
    message: str
    provider: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    top_k: Optional[int] = 5


class TaskStatus(BaseModel):
    task_id: str
    status: str
    progress: int
    detail: Optional[str] = None
    result: Optional[dict] = None


class SampleDataset(BaseModel):
    id: str
    name: str
    description: str


class UpdateOrderRequest(BaseModel):
    order: List[str]
