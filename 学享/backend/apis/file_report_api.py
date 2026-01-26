from fastapi import APIRouter, Depends, HTTPException, Body, Header
from sqlalchemy.orm import Session
from models import File, Report, User, get_db
from utils.jwt_util import verify_token
from datetime import datetime
from apis.user_api import check_admin

router = APIRouter(prefix="/file", tags=["文件举报/管理"])

# 普通用户：举报文件接口
@router.post("/report")
def report_file(
    file_id: int = Body(...),
    reason: str = Body(...),
    token: str = Header(...),
    db: Session = Depends(get_db)
):
    try:
        payload = verify_token(token)
        reporter_id = payload.get("user_id")
        # 检查举报人是否被封号
        reporter = db.query(User).filter(User.id == reporter_id).first()
        if reporter.is_banned == 1:
            raise HTTPException(status_code=403, detail="账号已被封禁，无法举报")
        # 检查文件是否存在
        file = db.query(File).filter(File.id == file_id).first()
        if not file:
            raise HTTPException(status_code=404, detail="文件不存在")
        # 检查是否重复举报（可选）
        if db.query(Report).filter(Report.file_id == file_id, Report.reporter_id == reporter_id).first():
            raise HTTPException(status_code=400, detail="已举报过该文件")
        # 创建举报记录
        new_report = Report(
            file_id=file_id,
            reporter_id=reporter_id,
            reason=reason
        )
        db.add(new_report)
        db.commit()
        return {"code": 200, "msg": "举报提交成功，管理员将尽快处理"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# 管理员：下架/恢复文件接口
@router.post("/delete")
def delete_file(
    file_id: int = Body(...),
    is_deleted: int = Body(...),  # 1=下架 0=恢复
    token: dict = Depends(check_admin),
    db: Session = Depends(get_db)
):
    file = db.query(File).filter(File.id == file_id).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在")
    file.is_deleted = is_deleted
    db.commit()
    return {"code": 200, "msg": "操作成功"}

# 管理员：查看举报列表
@router.get("/report/list")
def get_report_list(
    token: dict = Depends(check_admin),
    db: Session = Depends(get_db)
):
    reports = db.query(Report).join(File, Report.file_id == File.id).join(User, Report.reporter_id == User.id).all()
    report_list = [{
        "id": r.id,
        "file_id": r.file_id,
        "file_name": r.file.file_name,
        "reporter_id": r.reporter_id,
        "reporter_name": r.user.username,
        "reason": r.reason,
        "status": r.status,
        "create_time": r.create_time.strftime("%Y-%m-%d %H:%M:%S"),
        "handle_time": r.handle_time.strftime("%Y-%m-%d %H:%M:%S") if r.handle_time else None
    } for r in reports]
    return {"code": 200, "data": report_list}

# 管理员：处理举报（标记已处理）
@router.post("/report/handle")
def handle_report(
    report_id: int = Body(...),
    token: dict = Depends(check_admin),
    db: Session = Depends(get_db)
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="举报记录不存在")
    report.status = 1
    report.handle_time = datetime.now()
    report.handler_id = token.get("user_id")
    db.commit()
    return {"code": 200, "msg": "举报处理完成"}
