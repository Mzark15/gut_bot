from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List
from datetime import datetime
from bson import ObjectId
from uuid import UUID, uuid4
from app.models.baseModel import MongoBaseModel

class User(MongoBaseModel):
    user_id: Optional[UUID] = Field(default_factory=uuid4)
    username: str
    email: EmailStr
    password: str
    name: str

    class Config:
        arbitrary_types_allowed = True

class UserResponse(BaseModel):
    user_id: UUID
    username: str
    email: EmailStr
    name: str
    created_at: datetime
    updated_at: datetime

class UserProfileResponse(BaseModel):
    user_id: UUID
    username: str
    email: EmailStr
    name: str
    created_at: datetime
    updated_at: datetime

class UserUpdate(BaseModel):
    email: Optional[str] = None
    name: Optional[str] = None
