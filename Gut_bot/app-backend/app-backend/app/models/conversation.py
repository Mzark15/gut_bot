from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal
from datetime import datetime
from bson import ObjectId
from uuid import UUID, uuid4
from app.models.baseModel import MongoBaseModel


class Conversation(MongoBaseModel):
    conversation_id: Optional[UUID] = Field(default_factory=uuid4)
    user_id: Optional[UUID] = None
    session_id : Optional[UUID] = None
    model : Optional[str] = Field(default='gpt-4o-mini') #e.g., 'gpt-4o','gpt-4-turbo','claude','gpt-4o-mini
    question: str
    research_mode: bool = False
    answer: Optional[str] = None
    context: Optional[str] = None
    # context: Optional[List[Dict[Any, Any]]] = None
    metadata: Optional[List[Dict[Any, Any]]] = None
    feedback: Optional[str] = None
    status: Optional[str] = Field(default='initiated') # e.g., 'initiated','inprogress','success','failed'

    class Config:
        arbitrary_types_allowed = True

class ConversationResponse(BaseModel):
    conversation_id: UUID
    session_id: UUID
    user_id: UUID
    question: str
    answer: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    references: Optional[List[Dict[Any,Any]]] = []
    context: Optional[str] = None
    status: str = Field(default='initiated')
    feedback: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ConversationFeedbackUpdate(BaseModel):
    feedback: Optional[str] = None
