from typing import Dict, List
from app.utils.db import session_collection
from fastapi import HTTPException
from uuid import UUID

async def get_session_util(user_id: str, session_id: str):
    try:
        print(f"Session Utils : {user_id} {session_id}")
        session = await session_collection.find_one({ "session_id": UUID(session_id), "user_id": UUID(user_id)})
        if session:
            return session
        else:
            raise HTTPException(404, "Session not found")
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def update_session_context_util(user_id: str, session_id: str, conversation_id: str, context: List[Dict[str, str]]):
    try:
        update_result = await session_collection.update_one({ "session_id": UUID(session_id), "user_id": UUID(user_id)},
        {
            "$push": {"conversations": UUID(conversation_id) },
            "$set": {"context": context}
        })
        if update_result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Session not found")
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))
