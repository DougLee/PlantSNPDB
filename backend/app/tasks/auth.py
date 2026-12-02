"""User authentication: email + password register/login, JWT access token.

Slice1: 邮箱+密码注册/登录,签发 JWT access(长有效期,7 天)。refresh 机制在 Slice2。
密码 bcrypt 哈希;JWT HS256 签名。替换 Slice2 的"注册即拿永久 api_key"模式。
设计依据:docs/adr/0001-auth-jwt-email-password.md
"""
import datetime
import sqlite3

import bcrypt
import jwt
from fastapi import Header, HTTPException

from ..config import PIPELINE_DB_PATH, JWT_SECRET, ACCESS_TOKEN_EXPIRE_DAYS


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(PIPELINE_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def _now() -> datetime.datetime:
    return datetime.datetime.utcnow()


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def sign_access(user_id: int, email: str) -> str:
    """签发 JWT access token。"""
    now = _now()
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + datetime.timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def create_user(email: str, password: str) -> dict:
    """注册:邮箱 + 密码 → user dict。重复邮箱抛 ValueError(调用方转 409)。"""
    conn = _connect()
    if conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
        conn.close()
        raise ValueError("email already registered")
    cur = conn.execute(
        "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
        (email, _hash_password(password), _now().isoformat()),
    )
    conn.commit()
    user_id = cur.lastrowid
    conn.close()
    return {"id": user_id, "email": email}


def verify_user(email: str, password: str) -> dict | None:
    """登录校验:邮箱 + 密码 → user dict 或 None。"""
    conn = _connect()
    row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    conn.close()
    if not row or not _verify_password(password, row["password_hash"]):
        return None
    return dict(row)


async def AuthDependency(authorization: str | None = Header(None)):
    """FastAPI Depends:校验 Bearer JWT,返回 user dict。

    用法:endpoint(..., user=Depends(AuthDependency))
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    token = authorization[7:].strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    conn = _connect()
    row = conn.execute("SELECT * FROM users WHERE id=?", (int(payload["sub"]),)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="User not found")
    return dict(row)
