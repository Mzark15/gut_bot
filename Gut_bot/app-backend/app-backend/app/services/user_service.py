from app.models.user import User, UserResponse, UserUpdate, UserProfileResponse
from app.utils.db import user_collection
from fastapi import HTTPException
from uuid import UUID
from datetime import datetime
from typing import Union, Dict, Any

async def create_user(user: User) -> Union[UserResponse, HTTPException]:
    try:
        check_user = await user_collection.find_one({ "$or": [ { "username": user.username }, { "email": user.email} ] })
        if not check_user :
            user_dict = user.dict(by_alias=True)
            if user_dict["_id"] is None:
                del user_dict["_id"]
            new_user = await user_collection.insert_one(user_dict)
            created_user = await user_collection.find_one({"_id": new_user.inserted_id})
            if created_user:
                return UserResponse(**created_user)
            else:
                raise HTTPException(500, "Failed to create user")
        else:
            raise HTTPException("Username or Email Already Exists")
    except HTTPException:
        raise  # Re-raise HTTPException to be caught by the controller
    except Exception as e:
        raise HTTPException(500, str(e))

async def get_profile(user_id: str) -> UserProfileResponse:
    user = await user_collection.find_one({"user_id": UUID(user_id)})
    if user:
        return UserProfileResponse(**user)

async def get_user(username: str) -> UserResponse:
    user = await user_collection.find_one({"username": username})
    if user:
        return UserResponse(**user)

async def update_user(username: str, update_data: UserUpdate) -> UserResponse:
    update_data_dict = update_data.dict(exclude_none=True)
    update_data_dict['updated_at'] = datetime.utcnow()
    await user_collection.update_one({"username": username}, {"$set": update_data_dict})
    updated_user = await user_collection.find_one({"username": username})
    return UserResponse(**updated_user)

async def delete_user(username: str) -> Dict[str, Any]:
    await user_collection.delete_one({"username": username})
    return {"detail": "User deleted"}
