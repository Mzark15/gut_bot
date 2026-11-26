from fastapi import FastAPI
from app.blueprints.auth import router as auth_router
from app.blueprints.user import router as user_router
from app.blueprints.session import router as session_router
from app.blueprints.conversation import router as conversation_router
from app.middlewares.auth_middleware import AuthMiddleware
from fastapi.middleware.cors import CORSMiddleware
from app.config.config import settings
import json

app = FastAPI(root_path=settings.ROOT_PATH, redirect_slashes=False)

excluded_paths = ["/api/v1/auth/token", "/api/v1/auth/guest", "/api/v1/docs", "/openapi.json", "/docs", "/api/v1/auth/signup"]
app.add_middleware(AuthMiddleware, excluded_paths=excluded_paths)

# List of allowed origins
origins = json.loads(settings.ORIGINS)

# Adding CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins, #origins,  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(user_router, prefix="/api/v1")
app.include_router(session_router, prefix="/api/v1")
app.include_router(conversation_router, prefix="/api/v1")
