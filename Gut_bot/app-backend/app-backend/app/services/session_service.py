import traceback
from app.models.session import Session, SessionContextUpdate, SessionFilter, SessionResponse
from app.utils.db import session_collection
from fastapi import HTTPException
from uuid import UUID
from datetime import datetime
from typing import Dict, Any, Union, List

async def create_session(user_id: str, session: Session) -> Union[SessionResponse, HTTPException]:
    try:
        session_dict = session.dict(by_alias=True)
        session_dict.pop("_id", None)  # Remove '_id' if it is None
        session_dict['user_id'] = UUID(user_id)
        new_session = await session_collection.insert_one(session_dict)
        created_session = await session_collection.find_one({"_id": new_session.inserted_id})
        if not created_session:
            raise HTTPException(500, "Failed to create the session")
        return SessionResponse(**created_session)

    except HTTPException as e:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        traceback.format_exc()
        raise HTTPException(500, str(e))

async def get_all_sessions(user_id: str, filters: SessionFilter) -> Union[List[SessionResponse], HTTPException]:
    try:
        # Always scope queries to the authenticated identity.
        query = {"user_id": UUID(user_id)}

        if filters.session_id:
            query["session_id"] = UUID(filters.session_id)
        if filters.created_at:
            query["created_at"] = {"$gte": filters.created_at}
        if filters.updated_at:
            query["updated_at"] = {"$gte": filters.updated_at}

        sessions_cursor = session_collection.find(query).skip(filters.skip).limit(filters.limit)
        sessions = await sessions_cursor.to_list(None)
        sessions_data = []
        if sessions:
            for session in sessions:
                sessions_data.append(SessionResponse(**session))
            return sessions_data
        else:
            return sessions_data
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def get_session(user_id: str, session_id: str)  -> Union[SessionResponse, HTTPException]:
    try:
        print(f"Session : USER {session_id} {user_id}")
        session = await session_collection.find_one({"user_id": UUID(user_id), "session_id": UUID(session_id)})
        if session:
            return SessionResponse(**session)
        else:
            raise HTTPException(404, "Session not found")
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def update_context(user_id:str, session_id: str, update_data: SessionContextUpdate)  -> Union[SessionResponse, HTTPException]:
    try:
        session = await session_collection.find_one({"user_id": UUID(user_id), "session_id": UUID(session_id)})
        if not session:
            raise HTTPException(404, "Session not found")
        else:
            update_data_dict = update_data.dict(exclude_none=True)
            update_data_dict['updated_at'] = datetime.utcnow()
            await session_collection.update_one(
                {"user_id": UUID(user_id), "session_id": UUID(session_id)},
                {"$set": update_data_dict}
            )
            updated_session = await session_collection.find_one({"user_id": UUID(user_id), "session_id": UUID(session_id)})
            return SessionResponse(**updated_session)
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def delete_session(user_id: str, session_id: str)  -> Union[Dict[str, Any], HTTPException]:
    try:
        result = await session_collection.delete_one(
            {"user_id": UUID(user_id), "session_id": UUID(session_id)}
        )
        if result.deleted_count == 1:
            return {"detail": "Session deleted"}
        else:
            raise HTTPException(404, "Session not found")
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))
