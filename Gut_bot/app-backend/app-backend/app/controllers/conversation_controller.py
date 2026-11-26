from fastapi import APIRouter, Depends, HTTPException, Request, Response
from app.models.conversation import Conversation, ConversationFeedbackUpdate
from app.services.conversation_service import create_conversation, get_conversation, get_all_conversations, update_conversation_feedback, delete_conversation
from app.utils.responder import Responder

router = APIRouter()

@router.post("/")
async def create(request: Request, response: Response, session_id: str, conversation: Conversation):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, create_conversation, None, user_id, session_id, conversation)

@router.get("/")
async def read(request: Request, response: Response, session_id: str):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, get_all_conversations, None, user_id, session_id)

@router.get("/{conversationid}")
async def read(request: Request, response: Response, session_id: str, conversationid: str):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, get_conversation, None, user_id, session_id, conversationid)

@router.put("/{conversationid}/feedback")
async def update_feedback(request: Request, response: Response, session_id: str, conversationid: str, update_data: ConversationFeedbackUpdate):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, update_conversation_feedback, None, user_id, session_id, conversationid, update_data)

@router.delete("/{conversationid}")
async def delete(request: Request, response: Response, session_id: str, conversationid: str):
    user_id = request.headers.get("user_id")
    return await _handle_request(response, delete_conversation, "delete", user_id, session_id, conversationid)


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
            return Responder.not_found(response, message="Conversation not found")
    except HTTPException as err:
        return Responder.operation_failed(response, {'error': err.detail, 'status': err.status_code})
    except Exception as e:
        return Responder.operation_failed(response, {'error': str(e), 'status': 500})
