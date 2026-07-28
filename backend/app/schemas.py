from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any
import uuid
from datetime import datetime

class ProjectCreate(BaseModel):
    name: str
    path: str

class ProjectResponse(BaseModel):
    id: uuid.UUID
    name: str
    path: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class SessionCreate(BaseModel):
    title: Optional[str] = None
    project_id: Optional[uuid.UUID] = None

class SessionResponse(BaseModel):
    id: uuid.UUID
    title: str
    project_id: Optional[uuid.UUID] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class MessageResponse(BaseModel):
    id: int
    session_id: uuid.UUID
    sender: str
    content: str
    sources_used: Optional[Dict[str, Any]] = None
    images: Optional[List[str]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ChatRequest(BaseModel):
    content: str
    images: Optional[List[str]] = None # Soporte para imágenes Base64 para AMI Vision

class ScheduledTaskCreate(BaseModel):
    description: str
    prompt: str
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = None

class ScheduledTaskResponse(BaseModel):
    id: uuid.UUID
    description: str
    prompt: str
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = None
    is_active: str
    last_run_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
