from fastapi import APIRouter
from app.controllers.session_controller import router as session_router

router = APIRouter()
router.include_router(session_router, prefix="/session", tags=["session"])