from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal
from datetime import datetime
from bson import ObjectId
from uuid import UUID, uuid4
from app.models.baseModel import MongoBaseModel


class Session(MongoBaseModel):
    session_id: Optional[UUID] = Field(default_factory=uuid4)
    user_id: Optional[UUID] = None
    initial_context: Optional[Dict[Any, Any]] = {}
    context: Optional[List[Dict[str, str]]] = []  # Store all messages in the context
    conversations: Optional[List[UUID]] = []  # List of conversation_ids for this session

    class Config:
        arbitrary_types_allowed = True

class SessionFilter(BaseModel):
    user_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    limit: int = 10
    skip: int = 0

class SessionContextUpdate(BaseModel):
    initial_context: Optional[Dict[Any, Any]] = None
    context: Optional[List[Dict[str, str]]] = None

class SessionResponse(BaseModel):
    session_id: UUID
    user_id: UUID
    initial_context: Optional[Dict[Any, Any]] = {}
    context: Optional[List[Dict[str, str]]] = []
    conversations: Optional[List[UUID]] = []
    created_at: datetime
    updated_at: datetime