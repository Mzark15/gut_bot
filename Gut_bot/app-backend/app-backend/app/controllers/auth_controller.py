from fastapi import APIRouter, Depends, Request, Response, HTTPException
from datetime import timedelta
from uuid import uuid4
from fastapi.security import OAuth2PasswordRequestForm
from app.models.user import User
from app.services.auth_service import login_for_access_token, signup_user
from app.utils.responder import Responder
from app.utils.jwt import create_access_token

router = APIRouter()

@router.post("/token")
# async def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
async def login(request: Request, response: Response):
    content_type = request.headers.get('Content-Type')
    if content_type.startswith('application/json'):
        login_data = await request.json()
        return await login_for_access_token(login_data['username'], login_data['password'])
    else :
        form_data = await request.form()
        return await login_for_access_token(form_data['username'], form_data['password'])



@router.post("/guest")
async def create_guest_token():
    guest_id = str(uuid4())
    guest_username = f"guest:{guest_id}"

    access_token = create_access_token(
        data={
            "sub": guest_username,
            "id": guest_id,
            "role": "guest"
        },
        expires_delta=timedelta(minutes=60)
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 3600
    }

@router.post("/signup")
async def signup(response : Response, user: User):
    return await _handle_request(response, signup_user, None, user)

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
        return Responder.operation_failed(response, {'error': str(e), 'status': 500})
