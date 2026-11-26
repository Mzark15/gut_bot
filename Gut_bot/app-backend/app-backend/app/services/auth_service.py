import traceback
from typing import Union, Dict, Any
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from app.models.user import User, UserResponse
from app.utils.db import user_collection
from app.utils.hashing import verify_password, get_password_hash
from app.utils.jwt import create_access_token
from app.services.user_service import create_user

async def authenticate_user(username: str, password: str) -> Union[UserResponse, bool]:
    user = await user_collection.find_one({"username": username})
    if not user:
        return False
    if not verify_password(password, user['password']):
        return False
    return UserResponse(**user)

async def login_for_access_token(username:str, password:str) -> Dict[str, Any]:
    user = await authenticate_user(username, password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    access_token = create_access_token(data={"sub": user.username, "id": str(user.user_id)})
    return {"access_token": access_token, "token_type": "bearer", "status":"success"}

async def signup_user(user: User):
    try:
        user.password = get_password_hash(user.password)
        return await create_user(user)
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))
