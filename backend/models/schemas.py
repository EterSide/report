from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ResearchRequest(BaseModel):
    topic: str
    language: str = "ko"


class ResearchResponse(BaseModel):
    task_id: str
    status: str
    message: str


class TaskStatusResponse(BaseModel):
    task_id: str
    topic: str
    status: str
    progress: int
    current_agent: Optional[str] = None
    pdf_path: Optional[str] = None
    has_report: bool = False
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class ReportListItem(BaseModel):
    task_id: str
    topic: str
    status: str
    created_at: datetime
    has_pdf: bool


class WebSocketMessage(BaseModel):
    type: str  # "progress" | "completed" | "error"
    task_id: str
    status: str
    progress: int
    current_agent: Optional[str] = None
    message: Optional[str] = None
