from motor.motor_asyncio import AsyncIOMotorClient
from app.config.config import settings

# Create the MongoDB client.
# Connection is established lazily when an async database operation runs.
client = AsyncIOMotorClient(
    settings.MONGODB_URI,
    uuidRepresentation="standard"
)

database = client[settings.DATABASE_NAME]

user_collection = database.get_collection("users")
conversation_collection = database.get_collection("conversations")
session_collection = database.get_collection("sessions")
