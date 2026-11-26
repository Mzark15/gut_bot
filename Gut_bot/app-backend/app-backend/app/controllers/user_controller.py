from fastapi import APIRouter, Depends, HTTPException, Request, Response
from app.models.user import User, UserUpdate
from app.services.user_service import create_user, get_user, update_user, delete_user, get_profile
from app.utils.responder import Responder
import traceback

router = APIRouter()

@router.post("/")
async def create(response: Response, user: User):
    return await _handle_request(response, create_user, None, user)

@router.get("/profile")
async def create(request: Request, response: Response):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, get_profile, None, user_id)


@router.get("/{username}")
async def read(response: Response, username: str):
    return await _handle_request(response, get_user, None, username)

@router.put("/{username}")
async def update(response: Response, username: str, update_data: UserUpdate):
    return await _handle_request(response, update_user, None, username, update_data)

@router.delete("/{username}")
async def delete(response: Response, username: str):
    return await _handle_request(response, delete_user, "delete", username)

async def _handle_request(response: Response, func, action=None, *args, **kwargs):
    try:
        if action == "delete":
            await func(*args, **kwargs)
            return Responder.deleted(response)
        result = await func(*args, **kwargs)
        if result:
            return Responder.success(response, result.dict())
        else:
            return Responder.not_found(response, message="User not found")
    except HTTPException as err:
        return Responder.operation_failed(response, {'error': err.detail, 'status': err.status_code})
    except Exception as e:
        traceback.format_exc()
        return Responder.operation_failed(response, {'error': str(e), 'status': 500})
