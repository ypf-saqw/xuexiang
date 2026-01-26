import jwt
from datetime import datetime, timedelta
from config import JWT_SECRET, JWT_EXPIRE

# 生成JWT token（新增role字段）
def generate_token(user_id: int, role: int) -> str:
    payload = {
        "user_id": user_id,
        "role": role,  # 新增：携带角色信息
        "exp": datetime.utcnow() + timedelta(seconds=JWT_EXPIRE)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

# 验证并解析token（新增返回role）
def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        raise Exception("Token已过期")
    except jwt.InvalidTokenError:
        raise Exception("Token无效")
