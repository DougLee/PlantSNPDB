"""Authentication endpoints: register / login (Slice1, JWT access).

邮箱格式正则校验(前后端双重);密码 bcrypt;JWT access。
"""
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..tasks.auth import create_user, verify_user, sign_access

router = APIRouter(prefix="/api/auth", tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(email: str) -> None:
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="邮箱格式不正确")


class AuthRequest(BaseModel):
    email: str
    password: str = Field(min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str


@router.post("/register", response_model=TokenResponse)
def register(req: AuthRequest):
    """注册即登录:邮箱 + 密码 → access token。邮箱格式错 400;重复邮箱 409。"""
    _validate_email(req.email)
    try:
        user = create_user(req.email, req.password)
    except ValueError:
        raise HTTPException(status_code=409, detail="Email already registered")
    return TokenResponse(access_token=sign_access(user["id"], user["email"]), email=user["email"])


@router.post("/login", response_model=TokenResponse)
def login(req: AuthRequest):
    """邮箱 + 密码 → access token。凭证错误 401。"""
    _validate_email(req.email)
    user = verify_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(access_token=sign_access(user["id"], user["email"]), email=user["email"])
