import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Header, Body
from fastapi.responses import FileResponse  # 新增：导入文件响应类
from sqlalchemy.orm import Session
from pydantic import BaseModel
from models import File as FileModel, get_db, User, Report, ActivityLog  # 新增：导入ActivityLog
from utils.file_util import upload_file_to_local, delete_local_file, rewatermark_exist_file
from utils.jwt_util import verify_token
from config import MAX_FILE_SIZE, FILE_UPLOAD_PATH
from apis.user_api import check_admin
from datetime import datetime

router = APIRouter(prefix="/file", tags=["文件管理&举报"])


# 请求体模型 - 新增物理删除请求模型
class UpdatePublicRequest(BaseModel):
    file_id: int
    is_public: int


class RemoveFileRequest(BaseModel):
    file_id: int


class RewatermarkFileRequest(BaseModel):
    file_id: int


class ReportRequest(BaseModel):
    file_id: int
    reason: str


class DeleteFileRequest(BaseModel):
    file_id: int
    is_deleted: int


# 新增：物理删除请求模型
class PhysicalDeleteRequest(BaseModel):
    file_id: int


# 修复：补充status字段，默认值1（已处理）
class HandleReportRequest(BaseModel):
    report_id: int
    status: int = 1  # 新增字段，标记举报处理状态


# 新增：恢复上架请求模型（原有已加，保留）
class RestoreFileRequest(BaseModel):
    file_id: int


# 依赖：验证token（优化：支持可选token，用于下载接口兼容）
def get_current_user_id(token: str = Header(None)) -> int:
    """优化：token可选，无token返回None（用于公开文件下载）"""
    if not token:
        return None
    try:
        payload = verify_token(token)
        return payload["user_id"]
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))


# 新增：记录活动日志的工具函数
def add_activity_log(db: Session, user_id: int, file_id: int, operation_type: str, operation_content: str):
    """
    记录用户操作日志
    :param db: 数据库会话
    :param user_id: 操作用户ID（可为None，匿名下载）
    :param file_id: 关联文件ID（可为None）
    :param operation_type: 操作类型（如：上传文件、下载文件、下架文件等）
    :param operation_content: 操作详情
    """
    if user_id is None:
        return  # 匿名下载不记录日志
    log = ActivityLog(
        user_id=user_id,
        file_id=file_id,
        operation_type=operation_type,
        operation_content=operation_content,
        operation_time=datetime.now()
    )
    db.add(log)
    db.commit()


# 文件上传（新增：记录上传日志）
@router.post("/upload")
def upload_file(
        file: UploadFile = File(...),
        subject: str = Query(...),
        is_public: int = Query(1),
        is_watermark: int = Query(0),
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db)
):
    # 上传接口必须登录
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录再上传文件")

    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过限制（100M）")

    try:
        file_url = upload_file_to_local(file, is_watermark, user_id, db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件上传失败：{str(e)}")

    file_type = os.path.splitext(file.filename)[-1].lstrip(".")
    new_file = FileModel(
        file_name=file.filename,
        file_url=file_url,
        file_type=file_type,
        file_size=file_size,
        user_id=user_id,
        subject=subject,
        is_public=is_public,
        is_watermarked=is_watermark,
        is_deleted=0,
        download_count=0  # 初始化下载次数为0
    )
    db.add(new_file)
    db.commit()

    # 新增：记录上传日志
    add_activity_log(
        db,
        user_id=user_id,
        file_id=new_file.id,
        operation_type="上传文件",
        operation_content=f"上传文件：{file.filename}（ID：{new_file.id}），学科：{subject}，公开状态：{'公开' if is_public == 1 else '私有'}"
    )

    return {"code": 200, "msg": "文件上传成功", "file_id": new_file.id}


# 修正：文件下载接口（核心优化：兼容无token、本地路径、中文文件名）
@router.get("/download/{file_id}")
def download_file(
        file_id: int,
        user_id: int = Depends(get_current_user_id),  # 改为可选token
        db: Session = Depends(get_db)
):
    # 1. 查询文件（仅筛选未下架的文件）
    file = db.query(FileModel).filter(FileModel.id == file_id, FileModel.is_deleted == 0).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在或已下架")

    # 2. 权限校验：公开文件所有人可下，私有文件仅所有者可下
    if file.is_public == 0:
        if user_id is None or file.user_id != user_id:
            raise HTTPException(status_code=403, detail="无权限下载私有文件，请先登录")

    # 3. 适配本地路径（核心修复：兼容file_url是本地路径/URL两种格式）
    if os.path.exists(file.file_url):
        # file_url已是本地绝对路径
        local_file_path = file.file_url
    else:
        # 兼容旧的URL格式，提取文件名拼接本地路径
        file_name = file.file_url.split("/")[-1]
        local_file_path = os.path.join(FILE_UPLOAD_PATH, file_name)

    # 4. 校验本地文件是否存在
    if not os.path.exists(local_file_path):
        raise HTTPException(status_code=404, detail="本地文件已被删除，请联系管理员")

    # 5. 更新下载次数
    file.download_count += 1
    db.commit()

    # 6. 记录下载日志（匿名下载不记录）
    if user_id is not None:
        add_activity_log(
            db,
            user_id=user_id,
            file_id=file_id,
            operation_type="下载文件",
            operation_content=f"下载文件：{file.file_name}（ID：{file_id}），当前下载次数：{file.download_count}"
        )

    # 7. 返回文件流（强化：解决中文文件名乱码，适配所有文件类型）
    try:
        # 处理中文文件名：先编码为utf-8，再解码为latin-1（HTTP标准）
        encoded_filename = file.file_name.encode("utf-8").decode("latin-1")
        return FileResponse(
            path=local_file_path,
            filename=encoded_filename,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": f"attachment; filename={encoded_filename}",
                "Access-Control-Expose-Headers": "Content-Disposition"  # 允许前端获取响应头
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件下载失败：{str(e)}")


# 搜索接口（新增：按下载次数排序）
@router.get("/search")
def search_file(
        keyword: str = Query(None),
        file_type: str = Query(None),
        subject: str = Query(None),
        sort_by: str = Query("upload_time", description="排序方式：upload_time=上传时间，download_count=下载次数"),
        sort_order: str = Query("desc", description="排序顺序：asc=升序，desc=降序"),
        db: Session = Depends(get_db)
):
    query = db.query(FileModel).filter(FileModel.is_public == 1, FileModel.is_deleted == 0)
    if keyword:
        query = query.filter(
            FileModel.file_name.like(f"%{keyword}%") | FileModel.subject.like(f"%{keyword}%")
        )
    if file_type:
        query = query.filter(FileModel.file_type == file_type)
    if subject:
        query = query.filter(FileModel.subject == subject)

    # 新增：排序逻辑
    if sort_by == "download_count":
        if sort_order == "desc":
            query = query.order_by(FileModel.download_count.desc())
        else:
            query = query.order_by(FileModel.download_count.asc())
    else:
        if sort_order == "desc":
            query = query.order_by(FileModel.upload_time.desc())
        else:
            query = query.order_by(FileModel.upload_time.asc())

    file_list = query.all()
    return {
        "code": 200,
        "data": [
            {
                "id": f.id,
                "file_name": f.file_name,
                "file_type": f.file_type,
                "file_size": f.file_size,
                "subject": f.subject,
                "upload_time": f.upload_time.strftime("%Y-%m-%d %H:%M:%S"),
                "file_url": f.file_url,
                "is_watermarked": f.is_watermarked,
                "is_deleted": f.is_deleted,
                "download_count": f.download_count  # 新增：返回下载次数
            }
            for f in file_list
        ]
    }


# 我的文件接口（新增：返回下载次数）
@router.get("/my-files")
def get_my_files(
        user_id: int = Depends(get_current_user_id),
        subject: str = Query(None),
        file_type: str = Query(None),
        is_public: int = Query(None),
        is_watermarked: int = Query(None),
        db: Session = Depends(get_db)
):
    # 我的文件接口必须登录
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录查看我的文件")

    query = db.query(FileModel).filter(
        FileModel.user_id == user_id
        # FileModel.is_deleted == 0
    )
    if subject:
        query = query.filter(FileModel.subject == subject)
    if file_type:
        query = query.filter(FileModel.file_type == file_type)
    if is_public is not None:
        query = query.filter(FileModel.is_public == is_public)
    if is_watermarked is not None:
        query = query.filter(FileModel.is_watermarked == is_watermarked)

    file_list = query.all()
    return {
        "code": 200,
        "data": [
            {
                "id": f.id,
                "file_name": f.file_name,
                "file_type": f.file_type,
                "file_size": f.file_size,
                "subject": f.subject,
                "upload_time": f.upload_time.strftime("%Y-%m-%d %H:%M:%S"),
                "file_url": f.file_url,
                "is_public": f.is_public,
                "is_watermarked": f.is_watermarked,
                "is_deleted": f.is_deleted,
                "download_count": f.download_count  # 新增：返回下载次数
            }
            for f in file_list
        ]
    }


# 修改公开状态（新增：记录日志）
@router.post("/update-public")
def update_file_public(
        request: UpdatePublicRequest,
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db)
):
    # 必须登录
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录再操作")

    file = db.query(FileModel).filter(
        FileModel.id == request.file_id,
        FileModel.user_id == user_id,
        FileModel.is_deleted == 0
    ).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在或已下架")

    # 更新公开状态
    file.is_public = request.is_public
    db.commit()

    # 新增：记录修改公开状态日志
    add_activity_log(
        db,
        user_id=user_id,
        file_id=request.file_id,
        operation_type="修改文件公开状态",
        operation_content=f"将文件：{file.file_name}（ID：{request.file_id}）设置为{'公开' if request.is_public == 1 else '私有'}"
    )

    return {"code": 200, "msg": f"文件已{'公开' if request.is_public == 1 else '设为私有'}"}


# 下架文件（新增：记录日志）
@router.post("/remove")
def remove_file(
        request: RemoveFileRequest,
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db)
):
    # 必须登录
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录再操作")

    file = db.query(FileModel).filter(
        FileModel.id == request.file_id,
        FileModel.user_id == user_id
    ).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在")

    # 下架文件
    file.is_deleted = 1
    db.commit()

    # 新增：记录下架日志
    add_activity_log(
        db,
        user_id=user_id,
        file_id=request.file_id,
        operation_type="下架文件",
        operation_content=f"下架文件：{file.file_name}（ID：{request.file_id}）"
    )

    return {"code": 200, "msg": "文件已下架（可恢复）"}


# 重新加水印（新增：记录日志）
@router.post("/rewatermark")
def rewatermark_file(
        request: RewatermarkFileRequest,
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db)
):
    # 必须登录
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录再操作")

    file = db.query(FileModel).filter(
        FileModel.id == request.file_id,
        FileModel.user_id == user_id,
        FileModel.is_deleted == 0
    ).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在或已下架")

    # 适配本地路径：优先使用file_url作为本地路径
    if os.path.exists(file.file_url):
        file_path = file.file_url
    else:
        file_name = file.file_url.split("/")[-1]
        file_path = os.path.join(FILE_UPLOAD_PATH, file_name)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="本地文件不存在")

    user = db.query(User).filter(User.id == user_id).first()
    watermark_text = f"上传者：{user.username}" if user else "学享系统-匿名用户"

    suffix = os.path.splitext(file.file_name)[-1].lower()
    success = rewatermark_exist_file(file_path, suffix, watermark_text)
    if not success:
        raise HTTPException(status_code=500, detail="重新加水印失败")

    # 更新水印状态
    file.is_watermarked = 1
    db.commit()

    # 新增：记录重新加水印日志
    add_activity_log(
        db,
        user_id=user_id,
        file_id=request.file_id,
        operation_type="文件重新加水印",
        operation_content=f"为文件：{file.file_name}（ID：{request.file_id}）重新添加水印，水印内容：{watermark_text}"
    )

    return {"code": 200, "msg": "文件重新加水印成功"}


# 举报相关（核心修复：精准错误处理+拆分异常+补充字段）
@router.post("/report")
def report_file(
        request: ReportRequest,
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db)
):
    # 举报接口必须登录
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录再举报文件")

    # 2. 校验用户状态
    reporter = db.query(User).filter(User.id == user_id).first()
    if not reporter:
        raise HTTPException(status_code=404, detail="用户不存在")
    if reporter.is_banned == 1:
        raise HTTPException(status_code=403, detail="账号已被封禁，无法举报")

    # 3. 校验文件
    file = db.query(FileModel).filter(FileModel.id == request.file_id).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在")

    # 4. 校验重复举报
    if db.query(Report).filter(Report.file_id == request.file_id, Report.reporter_id == user_id).first():
        raise HTTPException(status_code=400, detail="你已举报过该文件，无需重复举报")

    # 5. 保存举报记录（补充默认状态和创建时间）
    new_report = Report(
        file_id=request.file_id,
        reporter_id=user_id,
        reason=request.reason,
        status=0,  # 0=待处理，1=已处理
        create_time=datetime.now()
    )
    db.add(new_report)
    db.commit()

    # 新增：记录举报日志
    add_activity_log(
        db,
        user_id=user_id,
        file_id=request.file_id,
        operation_type="举报文件",
        operation_content=f"举报文件：{file.file_name}（ID：{request.file_id}），举报原因：{request.reason}"
    )

    return {"code": 200, "msg": "举报提交成功，管理员将尽快处理"}


# 管理员下架/恢复文件（新增：记录日志）
@router.post("/delete")
def delete_file(
        request: DeleteFileRequest,
        token: dict = Depends(check_admin),
        db: Session = Depends(get_db)
):
    file = db.query(FileModel).filter(FileModel.id == request.file_id).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在")

    # 更新下架/恢复状态
    file.is_deleted = request.is_deleted
    db.commit()

    # 新增：记录管理员操作日志
    admin_id = token.get("user_id")
    add_activity_log(
        db,
        user_id=admin_id,
        file_id=request.file_id,
        operation_type="管理员操作文件状态",
        operation_content=f"管理员将文件：{file.file_name}（ID：{request.file_id}）{'下架' if request.is_deleted == 1 else '恢复上架'}"
    )

    return {"code": 200, "msg": f"文件已{'下架' if request.is_deleted == 1 else '恢复'}（可恢复）"}


# 举报列表（无修改）
@router.get("/report/list")
def get_report_list(
        token: dict = Depends(check_admin),
        db: Session = Depends(get_db)
):
    reports = db.query(Report).all()
    report_list = [{
        "id": r.id,
        "file_id": r.file_id,
        "file_name": r.file.file_name if r.file else "未知文件",
        "reporter_id": r.reporter_id,
        "reporter_name": r.reporter.username if r.reporter else "未知用户",
        "reason": r.reason,
        "status": r.status,
        "create_time": r.create_time.strftime("%Y-%m-%d %H:%M:%S"),
        "handle_time": r.handle_time.strftime("%Y-%m-%d %H:%M:%S") if r.handle_time else None
    } for r in reports]
    return {"code": 200, "data": report_list}


# 处理举报（新增：记录日志）
@router.post("/report/handle")
def handle_report(
        request: HandleReportRequest,  # 使用修复后的模型
        token: dict = Depends(check_admin),
        db: Session = Depends(get_db)
):
    report = db.query(Report).filter(Report.id == request.report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="举报记录不存在")

    # 更新举报状态
    report.status = request.status  # 使用传入的status（默认1）
    report.handle_time = datetime.now()
    report.handler_id = token.get("user_id")
    db.commit()

    # 新增：记录处理举报日志
    admin_id = token.get("user_id")
    add_activity_log(
        db,
        user_id=admin_id,
        file_id=report.file_id,
        operation_type="处理举报",
        operation_content=f"管理员将举报ID：{request.report_id}（关联文件：{report.file.file_name if report.file else '未知'}）标记为{'已处理' if request.status == 1 else '未处理'}"
    )

    return {"code": 200, "msg": "举报处理完成"}


# 物理删除文件（新增：记录日志）
@router.post("/physical-delete")
def physical_delete_file(
        request: PhysicalDeleteRequest,
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db)
):
    try:
        # 1. 必须登录
        if user_id is None:
            raise HTTPException(status_code=401, detail="请先登录再删除文件")

        # 2. 查询当前用户
        current_user = db.query(User).filter(User.id == user_id).first()
        if not current_user:
            raise HTTPException(status_code=404, detail="当前用户不存在")

        # 3. 查询要删除的文件
        file = db.query(FileModel).filter(FileModel.id == request.file_id).first()
        if not file:
            raise HTTPException(status_code=404, detail="文件不存在")

        # 4. 权限校验：仅文件上传者或管理员可删除
        is_owner = (file.user_id == user_id)
        is_admin = (current_user.role in [1, 2])
        if not is_owner and not is_admin:
            raise HTTPException(status_code=403, detail="仅文件上传者或管理员可删除文件")

        # 5. 先删除关联的举报记录（避免外键约束错误）
        db.query(Report).filter(Report.file_id == file.id).delete()

        # 6. 删除本地文件（适配file_url是本地路径/URL）
        if os.path.exists(file.file_url):
            local_file_path = file.file_url
        else:
            file_name = file.file_url.split("/")[-1]
            local_file_path = os.path.join(FILE_UPLOAD_PATH, file_name)

        if os.path.exists(local_file_path):
            try:
                delete_local_file(local_file_path)
            except Exception:
                os.remove(local_file_path)

        # 7. 删除数据库文件记录
        db.delete(file)
        db.commit()

        # 新增：记录物理删除日志
        add_activity_log(
            db,
            user_id=user_id,
            file_id=request.file_id,
            operation_type="物理删除文件",
            operation_content=f"彻底删除文件：{file.file_name}（ID：{request.file_id}），该操作不可恢复"
        )

        return {"code": 200, "msg": "文件已彻底删除（不可恢复）"}
    except HTTPException as e:
        # 抛出自定义的HTTP错误（如403/404）
        raise e
    except Exception as e:
        # 其他错误精准提示
        raise HTTPException(status_code=500, detail=f"物理删除失败：{str(e)}")


# 恢复上架文件（新增：记录日志）
@router.post("/restore")
def restore_file(
        request: RestoreFileRequest,
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db)
):
    # 必须登录
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录再操作")

    # 1. 查询文件（必须是当前用户的文件）
    file = db.query(FileModel).filter(
        FileModel.id == request.file_id,
        FileModel.user_id == user_id
    ).first()
    if not file:
        raise HTTPException(status_code=404, detail="文件不存在或无权操作")

    # 2. 仅下架文件可恢复
    if file.is_deleted == 0:
        raise HTTPException(status_code=400, detail="文件当前为正常状态，无需恢复")

    # 3. 恢复为正常状态
    file.is_deleted = 0
    db.commit()

    # 新增：记录恢复上架日志
    add_activity_log(
        db,
        user_id=user_id,
        file_id=request.file_id,
        operation_type="恢复文件上架",
        operation_content=f"将下架文件：{file.file_name}（ID：{request.file_id}）恢复上架"
    )

    return {"code": 200, "msg": "文件已恢复上架"}