from pydantic import BaseModel
from typing import Generic, TypeVar, Optional

# Define a generic type for the response data
T = TypeVar("T")

# Generic response model
class GenericResponse(BaseModel, Generic[T]):
    success: bool
    data: Optional[T] = None
    error: Optional[dict] = None

    class Config:
        arbitrary_types_allowed = True