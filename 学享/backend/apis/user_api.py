from fastapi import APIRouter, Depends, HTTPException, Body, Header
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from models import User, get_db
from utils.jwt_util import generate_token, verify_token
from datetime import datetime, timezone
import pytz  # 需安装：pip install pytz（处理时区）

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
router = APIRouter(prefix="/user", tags=["用户管理"])

# 时区配置（根据你的地区调整，比如Asia/Shanghai）
LOCAL_TZ = pytz.timezone("Asia/Shanghai")


# 密码加密/验证（无修改）
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# 注册接口（无修改）
@router.post("/register")
def register(
        username: str = Body(...),
        password: str = Body(...),
        email: str = Body(None),
        major: str = Body(None),
        db: Session = Depends(get_db)
):
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    new_user = User(
        username=username,
        password=hash_password(password),
        email=email,
        major=major
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"code": 200, "msg": "注册成功", "user_id": new_user.id}


# 登录接口 - 新增：检查封号时间是否过期
@router.post("/login")
def login(
        username: str = Body(...),
        password: str = Body(...),
        db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(password, user.password):
        raise HTTPException(status_code=400, detail="用户名或密码错误")

    # 新增：自动解封（如果封号时间已过期）
    current_time = datetime.now(LOCAL_TZ)
    if user.is_banned == 1 and user.ban_end_time:
        # 转换ban_end_time到本地时区比较
        ban_end = user.ban_end_time.astimezone(LOCAL_TZ) if user.ban_end_time.tzinfo else LOCAL_TZ.localize(
            user.ban_end_time)
        if ban_end < current_time:
            user.is_banned = 0
            user.ban_end_time = None
            db.commit()

    # 检查是否仍处于封号状态
    if user.is_banned == 1:
        if user.ban_end_time:
            ban_end = user.ban_end_time.astimezone(LOCAL_TZ) if user.ban_end_time.tzinfo else LOCAL_TZ.localize(
                user.ban_end_time)
            raise HTTPException(status_code=403,
                                detail=f"账号已被封禁，到期时间：{ban_end.strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            raise HTTPException(status_code=403, detail="账号已被永久封禁，无法登录")

    # 生成token（无修改）
    token = generate_token(user.id, user.role)
    return {
        "code": 200,
        "msg": "登录成功",
        "token": token,
        "username": user.username,
        "role": user.role,
        "user_id": user.id
    }


# 权限校验 - 新增：检查封号时间
def check_admin(token: str = Header(...), db: Session = Depends(get_db)):
    try:
        payload = verify_token(token)
        user_id = payload.get("user_id")
        user = db.query(User).filter(User.id == user_id).first()

        # 自动解封逻辑
        current_time = datetime.now(LOCAL_TZ)
        if user.is_banned == 1 and user.ban_end_time:
            ban_end = user.ban_end_time.astimezone(LOCAL_TZ) if user.ban_end_time.tzinfo else LOCAL_TZ.localize(
                user.ban_end_time)
            if ban_end < current_time:
                user.is_banned = 0
                user.ban_end_time = None
                db.commit()

        # 权限校验
        if not user or user.role not in [1, 2] or user.is_banned == 1:
            raise HTTPException(status_code=403, detail="无管理员权限或账号已被封禁")
        return payload
    except Exception as e:
        raise HTTPException(status_code=403, detail=str(e))


# 最高级管理员权限校验（无修改）
def check_super_admin(token: str = Header(...), db: Session = Depends(get_db)):
    try:
        payload = verify_token(token)
        user_id = payload.get("user_id")
        user = db.query(User).filter(User.id == user_id).first()
        if not user or user.role != 2 or user.is_banned == 1:
            raise HTTPException(status_code=403, detail="无最高级管理员权限")
        return payload
    except Exception as e:
        raise HTTPException(status_code=403, detail=str(e))


# 修改用户角色（无修改）
@router.post("/update-role")
def update_user_role(
        user_id: int = Body(...),
        new_role: int = Body(...),
        token: dict = Depends(check_super_admin),
        db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == token.get("user_id"):
        raise HTTPException(status_code=400, detail="不能修改自己的角色")
    if new_role not in [0, 1, 2]:
        raise HTTPException(status_code=400, detail="角色值只能是0（普通）、1（普通管理员）、2（最高级）")
    user.role = new_role
    db.commit()
    return {"code": 200, "msg": f"用户{user.username}角色修改为{new_role}成功"}


# 升级封号/解封接口 - 新增ban_end_time参数
@router.post("/ban")
def ban_user(
        user_id: int = Body(...),
        is_banned: int = Body(...),  # 1=封号 0=解封
        ban_end_time: datetime = Body(None),  # 新增：封号到期时间（null=永久封禁）
        token: dict = Depends(check_admin),
        db: Session = Depends(get_db)
):
    # 1. 查询被操作用户
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="用户不存在")

    # 2. 查询当前操作管理员
    current_user_id = token.get("user_id")
    current_user = db.query(User).filter(User.id == current_user_id).first()

    # 3. 禁止操作自己
    if target_user.id == current_user_id:
        raise HTTPException(status_code=400, detail="不能封禁自己")

    # 4. 普通管理员不能操作最高级管理员
    if current_user.role == 1 and target_user.role == 2:
        raise HTTPException(status_code=403, detail="普通管理员无权操作最高级管理员")

    # 5. 最高级管理员之间不能互相封禁
    if current_user.role == 2 and target_user.role == 2:
        raise HTTPException(status_code=403, detail="最高级管理员之间不能互相封禁")

    # 6. 执行封号/解封逻辑
    if is_banned == 1:
        # 封号：设置is_banned=1，同时记录到期时间
        target_user.is_banned = 1
        # 如果传入了ban_end_time，转换为本地时区存储；否则为永久封禁
        if ban_end_time:
            # 确保时间是未来时间
            current_time = datetime.now(LOCAL_TZ)
            ban_end = ban_end_time.astimezone(LOCAL_TZ) if ban_end_time.tzinfo else LOCAL_TZ.localize(ban_end_time)
            if ban_end < current_time:
                raise HTTPException(status_code=400, detail="封号到期时间不能早于当前时间")
            target_user.ban_end_time = ban_end
        else:
            target_user.ban_end_time = None  # 永久封禁
        msg = f"用户{target_user.username}已被封号（{'永久' if not ban_end_time else f'到期时间：{ban_end_time.strftime("%Y-%m-%d %H:%M:%S")}'}）"
    else:
        # 解封：重置is_banned和ban_end_time
        target_user.is_banned = 0
        target_user.ban_end_time = None
        msg = f"用户{target_user.username}已被解封"

    db.commit()
    return {"code": 200, "msg": msg, "username": target_user.username}


# 用户列表接口 - 新增返回ban_end_time
@router.get("/list")
def get_user_list(
        token: dict = Depends(check_admin),
        db: Session = Depends(get_db)
):
    users = db.query(User).all()
    user_list = [{
        "id": u.id,
        "username": u.username,
        "role": u.role,
        "is_banned": u.is_banned,
        "ban_end_time": u.ban_end_time.strftime("%Y-%m-%d %H:%M:%S") if u.ban_end_time else None,  # 新增
        "create_time": u.create_time.strftime("%Y-%m-%d %H:%M:%S")
    } for u in users]
    return {"code": 200, "data": user_list}


# 用户信息接口 - 新增返回ban_end_time
@router.get("/info")
def get_user_info(
        token: str = Header(...),
        db: Session = Depends(get_db)
):
    try:
        payload = verify_token(token)
        user_id = payload.get("user_id")
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="用户不存在")

        # 自动解封逻辑
        current_time = datetime.now(LOCAL_TZ)
        if user.is_banned == 1 and user.ban_end_time:
            ban_end = user.ban_end_time.astimezone(LOCAL_TZ) if user.ban_end_time.tzinfo else LOCAL_TZ.localize(
                user.ban_end_time)
            if ban_end < current_time:
                user.is_banned = 0
                user.ban_end_time = None
                db.commit()

        return {
            "code": 200,
            "data": {
                "id": user.id,
                "username": user.username,
                "role": user.role,
                "is_banned": user.is_banned,
                "ban_end_time": user.ban_end_time.strftime("%Y-%m-%d %H:%M:%S") if user.ban_end_time else None  # 新增
            }
        }
    except Exception as e:
        raise HTTPException(status_code=403, detail=str(e))