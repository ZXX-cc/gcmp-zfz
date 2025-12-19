"""
认证路由 - 账号密码登录和Token登录
api/routes/auth.py
"""
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from typing import Optional
import jwt
import secrets
from datetime import datetime, timedelta

router = APIRouter(prefix="/api/auth", tags=["认证"])

# 配置(生产环境应该用环境变量)
SECRET_KEY = "your-secret-key-change-this-in-production"
ALGORITHM = "HS256"

# 模拟用户数据库(生产环境应该用真实数据库)
USERS_DB = {
    "admin": {
        "password": "admin123",
        "role": "admin",
        "username": "管理员"
    },
    "operator": {
        "password": "operator123",
        "role": "operator",
        "username": "操作员"
    }
}

# 临时Token存储(生产环境应该用Redis)
TEMP_TOKENS = {}


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenLoginRequest(BaseModel):
    token: str


class TokenGenerateRequest(BaseModel):
    duration: int = 8  # 默认8小时
    note: str = ""


def create_jwt_token(username: str, role: str, temp: bool = False, hours: int = 8):
    """生成JWT Token"""
    payload = {
        "username": username,
        "role": role,
        "temp": temp,
        "exp": datetime.utcnow() + timedelta(hours=hours)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_jwt_token(token: str) -> dict:
    """验证JWT Token（内部使用）"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token已过期")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="无效的Token")


# ⭐ 添加可导出的验证函数（供 main.py 使用）
def verify_token(token: str) -> Optional[dict]:
    """
    验证Token并返回payload（外部使用）
    返回: 如果有效返回payload字典，否则返回None
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


@router.post("/login")
async def login(request: LoginRequest):
    """账号密码登录"""
    user = USERS_DB.get(request.username)

    if not user or user["password"] != request.password:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    # 生成JWT Token
    token = create_jwt_token(request.username, user["role"])

    return {
        "success": True,
        "token": token,
        "user": {
            "username": user["username"],
            "role": user["role"]
        }
    }


@router.post("/token")
async def token_login(request: TokenLoginRequest):
    """临时Token登录"""
    temp_token = request.token

    token_data = TEMP_TOKENS.get(temp_token)

    if not token_data:
        raise HTTPException(status_code=401, detail="Token不存在")

    if token_data["used"]:
        raise HTTPException(status_code=401, detail="Token已被使用")

    if datetime.now() > token_data["expires"]:
        raise HTTPException(status_code=401, detail="Token已过期")

    # 标记为已使用
    token_data["used"] = True
    token_data["used_at"] = datetime.now()

    # 生成JWT Token(临时用户2小时有效)
    jwt_token = create_jwt_token("临时用户", "operator", temp=True, hours=2)

    return {
        "success": True,
        "token": jwt_token,
        "user": {
            "username": "临时用户",
            "role": "operator"
        }
    }


@router.get("/validate")
async def validate(authorization: Optional[str] = Header(None)):
    """验证Token有效性"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未提供Token")

    token = authorization.split(" ")[1]
    verify_jwt_token(token)  # 如果无效会抛出异常

    return {"valid": True}


@router.post("/generate-token")
async def generate_temp_token(
    request: TokenGenerateRequest,
    authorization: Optional[str] = Header(None)
):
    """生成临时Token(需要管理员权限)"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未授权")

    token = authorization.split(" ")[1]
    payload = verify_jwt_token(token)

    # 检查权限
    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")

    # 生成临时Token
    temp_token = secrets.token_urlsafe(32)
    token_id = secrets.token_hex(8)
    expires = datetime.now() + timedelta(hours=request.duration)

    TEMP_TOKENS[temp_token] = {
        "id": token_id,
        "token": temp_token,
        "expires": expires,
        "used": False,
        "created": datetime.now(),
        "note": request.note,
        "used_at": None
    }

    return {
        "success": True,
        "token": temp_token,
        "expires": expires.isoformat(),
        "id": token_id
    }


@router.get("/tokens")
async def get_tokens(authorization: Optional[str] = Header(None)):
    """获取Token列表(需要管理员权限)"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未授权")

    token = authorization.split(" ")[1]
    payload = verify_jwt_token(token)

    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")

    tokens = []
    for token_key, token_data in TEMP_TOKENS.items():
        tokens.append({
            "id": token_data["id"],
            "token": token_key,
            "created": token_data["created"].isoformat(),
            "expires": token_data["expires"].isoformat(),
            "used": token_data["used"],
            "used_at": token_data["used_at"].isoformat() if token_data["used_at"] else None,
            "note": token_data.get("note", "")
        })

    return {
        "success": True,
        "tokens": tokens
    }


@router.delete("/tokens/{token_id}")
async def revoke_token(token_id: str, authorization: Optional[str] = Header(None)):
    """撤销Token(需要管理员权限)"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未授权")

    token = authorization.split(" ")[1]
    payload = verify_jwt_token(token)

    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")

    # 查找并删除Token
    for token_key, token_data in list(TEMP_TOKENS.items()):
        if token_data["id"] == token_id:
            del TEMP_TOKENS[token_key]
            return {"success": True, "message": "Token已撤销"}

    raise HTTPException(status_code=404, detail="Token不存在")
