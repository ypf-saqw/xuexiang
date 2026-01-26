import os
from fastapi import APIRouter, Depends, HTTPException, Query, Header
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from models import get_db, User, File, ActivityLog
from utils.jwt_util import verify_token
from datetime import datetime, timedelta  # 新增：导入timedelta

# 定义路由，前缀/stats，标签统一为「数据统计&日志」
router = APIRouter(prefix="/stats", tags=["数据统计&日志"])


# 依赖：验证token并获取当前用户ID（和file_api.py保持一致）
def get_current_user_id(token: str = Header(...)) -> int:
    try:
        payload = verify_token(token)
        return payload["user_id"]
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token无效：{str(e)}")


# 1. 获取个人活动日志（带年/月/日筛选）
@router.get("/my-logs")
def get_my_activity_logs(
        user_id: int = Depends(get_current_user_id),
        year: int = Query(None, description="筛选年份（如2025）"),
        month: int = Query(None, description="筛选月份（1-12）"),
        day: int = Query(None, description="筛选日期（1-31）"),
        db: Session = Depends(get_db)
):
    # 基础查询：当前用户的所有日志
    query = db.query(ActivityLog).filter(ActivityLog.user_id == user_id)

    # 时间筛选逻辑
    if year:
        query = query.filter(extract('year', ActivityLog.operation_time) == year)
    if month:
        query = query.filter(extract('month', ActivityLog.operation_time) == month)
    if day:
        query = query.filter(extract('day', ActivityLog.operation_time) == day)

    # 按操作时间倒序排列（最新的日志在前）
    logs = query.order_by(ActivityLog.operation_time.desc()).all()

    # 构造返回数据
    return {
        "code": 200,
        "data": [
            {
                "id": log.id,
                "operation_type": log.operation_type,
                "operation_content": log.operation_content,
                "operation_time": log.operation_time.strftime("%Y-%m-%d %H:%M:%S"),
                "file_name": log.file.file_name if log.file else "无关联文件"
            }
            for log in logs
        ]
    }


# 2. 获取上传/下载排行榜（按数量降序）
@router.get("/rankings")
def get_upload_download_rankings(
        type: str = Query("upload", description="类型：upload=上传榜，download=下载榜"),
        db: Session = Depends(get_db)
):
    # 校验参数合法性
    if type not in ["upload", "download"]:
        raise HTTPException(status_code=400, detail="类型只能是upload（上传榜）或download（下载榜）")

    if type == "upload":
        # 上传榜：统计每个用户的文件上传总数
        rankings = db.query(
            User.id,
            User.username,
            func.count(File.id).label("count")
        ).join(File, User.id == File.user_id).group_by(User.id).order_by(func.count(File.id).desc()).all()
    else:
        # 下载榜：统计每个用户的文件下载次数（从活动日志表）
        rankings = db.query(
            User.id,
            User.username,
            func.count(ActivityLog.id).label("count")
        ).join(ActivityLog, User.id == ActivityLog.user_id).filter(
            ActivityLog.operation_type == "下载文件"
        ).group_by(User.id).order_by(func.count(ActivityLog.id).desc()).all()

    # 构造排行榜数据（带排名）
    return {
        "code": 200,
        "data": [
            {
                "rank": idx + 1,  # 排名（从1开始）
                "user_id": item.id,  # 用户ID
                "username": item.username,  # 用户名
                "count": item.count  # 数量（上传数/下载数）
            }
            for idx, item in enumerate(rankings)
        ]
    }


# 3. 数据可视化接口（按时间维度统计上传/下载次数）
@router.get("/visualization")
def get_visualization_data(
        start_date: str = Query(..., description="开始日期（格式：YYYY-MM-DD）"),
        end_date: str = Query(..., description="结束日期（格式：YYYY-MM-DD）"),
        dimension: str = Query("day", description="维度：year=年，month=月，day=日"),
        type: str = Query("upload", description="类型：upload=上传，download=下载"),
        db: Session = Depends(get_db)
):
    # 1. 校验日期格式 + 修正日期范围（结束日期加1天，避免漏统计当天数据）
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)  # 关键：结束日期加1天
    except Exception:
        raise HTTPException(status_code=400, detail="日期格式错误，需严格遵循YYYY-MM-DD（如2025-12-23）")

    # 2. 校验维度和类型参数
    if dimension not in ["year", "month", "day"]:
        raise HTTPException(status_code=400, detail="维度只能是year（按年）、month（按月）、day（按日）")
    if type not in ["upload", "download"]:
        raise HTTPException(status_code=400, detail="类型只能是upload（上传）、download（下载）")

    # 3. 按类型和维度统计数据（替换date_trunc为MySQL兼容函数）
    if type == "upload":
        # 上传统计（从File表的upload_time字段）
        if dimension == "day":
            stats = db.query(
                func.DATE_FORMAT(File.upload_time, "%Y-%m-%d").label("time"),
                func.count(File.id).label("count")
            ).filter(File.upload_time.between(start, end)).group_by(func.DATE_FORMAT(File.upload_time, "%Y-%m-%d")).all()
        elif dimension == "month":
            stats = db.query(
                func.DATE_FORMAT(File.upload_time, "%Y-%m").label("time"),
                func.count(File.id).label("count")
            ).filter(File.upload_time.between(start, end)).group_by(func.DATE_FORMAT(File.upload_time, "%Y-%m")).all()
        else:  # year
            stats = db.query(
                func.YEAR(File.upload_time).label("time"),
                func.count(File.id).label("count")
            ).filter(File.upload_time.between(start, end)).group_by(func.YEAR(File.upload_time)).all()
    else:
        # 下载统计（从ActivityLog表的operation_time字段，筛选操作类型为「下载文件」）
        if dimension == "day":
            stats = db.query(
                func.DATE_FORMAT(ActivityLog.operation_time, "%Y-%m-%d").label("time"),
                func.count(ActivityLog.id).label("count")
            ).filter(
                ActivityLog.operation_type == "下载文件",
                ActivityLog.operation_time.between(start, end)
            ).group_by(func.DATE_FORMAT(ActivityLog.operation_time, "%Y-%m-%d")).all()
        elif dimension == "month":
            stats = db.query(
                func.DATE_FORMAT(ActivityLog.operation_time, "%Y-%m").label("time"),
                func.count(ActivityLog.id).label("count")
            ).filter(
                ActivityLog.operation_type == "下载文件",
                ActivityLog.operation_time.between(start, end)
            ).group_by(func.DATE_FORMAT(ActivityLog.operation_time, "%Y-%m")).all()
        else:  # year
            stats = db.query(
                func.YEAR(ActivityLog.operation_time).label("time"),
                func.count(ActivityLog.id).label("count")
            ).filter(
                ActivityLog.operation_type == "下载文件",
                ActivityLog.operation_time.between(start, end)
            ).group_by(func.YEAR(ActivityLog.operation_time)).all()

    # 4. 格式化返回数据（适配前端ECharts渲染）
    return {
        "code": 200,
        "data": [
            {
                "time": stat.time,  # 已通过DATE_FORMAT/YEAR格式化，无需二次处理
                "count": stat.count
            }
            for stat in stats
        ]
    }