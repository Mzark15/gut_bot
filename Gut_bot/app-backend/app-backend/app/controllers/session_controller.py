from fastapi import APIRouter, Depends, HTTPException, Request, Response
from app.models.session import Session, SessionContextUpdate, SessionFilter, SessionResponse
from app.services.session_service import create_session, get_session, get_all_sessions, update_context, delete_session
from app.utils.responder import Responder

router = APIRouter()

@router.post("/")
async def create(request: Request, response: Response, session: Session):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, create_session, None, user_id, session)

@router.get("/")
async def read(request: Request, response: Response, filters: SessionFilter = Depends()):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, get_all_sessions, None, user_id, filters)

@router.put("/{session_id}/updateInitialContext")
async def read(request: Request, response: Response, session_id: str, update_data: SessionContextUpdate):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, update_context, None, user_id, session_id, update_data)

@router.put("/{session_id}/updateContext")
async def read(request: Request, response: Response, session_id: str, update_data: SessionContextUpdate):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, update_context, None, user_id, session_id, update_data)

@router.get("/{session_id}")
async def read(request: Request, response: Response, session_id: str):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, get_session, None, user_id, session_id)

@router.delete("/{session_id}")
async def delete(request: Request, response: Response, session_id: str):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, delete_session, "delete", user_id, session_id)


async def _handle_request(response: Response, func, action=None, *args, **kwargs):
    try:
        if action == "delete":
            await func(*args, **kwargs)
            return Responder.deleted(response)
        result = await func(*args, **kwargs)
        if result:
            if type(result) is dict:
                return Responder.success(response, result)
            elif type(result) is list:
                return Responder.success(response, result)
            return Responder.success(response, result.dict())
        else:
            if type(result) is list:
                return Responder.success(response, result)
            return Responder.not_found(response, message="Session not found")
    except HTTPException as err:
        return Responder.operation_failed(response, {'error': err.detail, 'status': err.status_code})
    except Exception as e:
        return Responder.operation_failed(response, {'error': str(e), 'status': 500})
