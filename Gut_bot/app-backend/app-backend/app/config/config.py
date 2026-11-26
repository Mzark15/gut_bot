import os
import json
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # Environment
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development").lower()

    # Database
    MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    DATABASE_NAME = os.getenv("DATABASE_NAME", "diet_chat_app")

    # JWT
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    ALGORITHM = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "180")
    )

    # AI providers
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

    # CORS
    ORIGINS = os.getenv("ORIGINS", "[]")

    # Pinecone
    PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
    PINECONE_INDEX = os.getenv("PINECONE_INDEX")

    # Milvus
    MILVUS_COLLECTION_NAME = os.getenv(
        "MILVUS_COLLECTION_NAME", "text_embeddings_4"
    )
    GUTBOT_RESEARCH_COLLECTION_NAME = os.getenv(
        "GUTBOT_RESEARCH_COLLECTION_NAME", "gutbot_research_test_v2"
    )
    MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
    MILVUS_PORT = os.getenv("MILVUS_PORT", "19530")

    # Reverse-proxy deployment prefix
    ROOT_PATH = os.getenv("ROOT_PATH", "/mayur/gutbot-api")

    def validate(self):
        if self.ENVIRONMENT == "production":
            if len(self.SECRET_KEY) < 32:
                raise ValueError("Production SECRET_KEY must be at least 32 characters.")
            if self.SECRET_KEY == "your-secret-key":
                raise ValueError("Default SECRET_KEY is not allowed in production.")
            if not self.MONGODB_URI:
                raise ValueError("MONGODB_URI is required in production.")

        try:
            origins = json.loads(self.ORIGINS)
            if not isinstance(origins, list):
                raise ValueError("ORIGINS must be a JSON list.")
            if any(not isinstance(origin, str) or not origin.strip() for origin in origins):
                raise ValueError("Every CORS origin must be a non-empty string.")
        except json.JSONDecodeError as exc:
            raise ValueError("ORIGINS must contain valid JSON.") from exc

        if self.ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive.")

settings = Settings()
settings.validate()
