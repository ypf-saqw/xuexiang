from sqlalchemy import create_engine, Column, Integer, String, BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from datetime import datetime
from config import MYSQL_CONFIG  # 导入MySQL配置

# ==================== 数据库连接核心逻辑（原db.py内容） ====================
# 1. 创建模型基类
Base = declarative_base()

# 2. 创建数据库引擎
engine = create_engine(
    MYSQL_CONFIG["url"],
    echo=MYSQL_CONFIG["echo"],
    pool_pre_ping=True,  # 检测连接有效性，避免断连
    pool_size=10,        # 连接池大小
    max_overflow=20
)

# 3. 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. 定义获取数据库会话的依赖函数（接口中用Depends调用）
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==================== 数据模型定义（保留所有原有模型，无修改） ====================
# 用户表
class User(Base):
    __tablename__ = "sys_user"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(100), nullable=False)
    email = Column(String(100), nullable=True)
    major = Column(String(50), nullable=True)
    create_time = Column(DateTime, default=datetime.now)
    role = Column(Integer, default=0)  # 0=普通用户 1=管理员 2=最高级管理员
    is_banned = Column(Integer, default=0)  # 0=正常 1=封号
    ban_end_time = Column(DateTime, nullable=True)  # 封号到期时间（null=无期限/已解封）

# 文件表
class File(Base):
    __tablename__ = "sys_file"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    file_name = Column(String(255), nullable=False)
    file_url = Column(String(500), nullable=False)  # 后续存本地绝对路径
    file_type = Column(String(20), nullable=True)
    file_size = Column(BigInteger, nullable=True)
    user_id = Column(BigInteger, ForeignKey("sys_user.id"), nullable=False)
    subject = Column(String(50), nullable=True)
    is_public = Column(Integer, default=1)  # 1=公开 0=私有
    upload_time = Column(DateTime, default=datetime.now)
    is_watermarked = Column(Integer, default=0)  # 1=已加水印 0=未加水印
    is_deleted = Column(Integer, default=0)  # 0=正常 1=下架（逻辑删除）
    download_count = Column(Integer, default=0)  # 下载次数统计
    user = relationship("User", backref="files")

# 举报表
class Report(Base):
    __tablename__ = "sys_report"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    file_id = Column(BigInteger, ForeignKey("sys_file.id"), nullable=False)
    reporter_id = Column(BigInteger, ForeignKey("sys_user.id"), nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(Integer, default=0)  # 0=未处理 1=已处理
    create_time = Column(DateTime, default=datetime.now)
    handle_time = Column(DateTime, nullable=True)
    handler_id = Column(BigInteger, ForeignKey("sys_user.id"), nullable=True)
    file = relationship("File", backref="reports")
    reporter = relationship("User", foreign_keys=[reporter_id], backref="reported")
    handler = relationship("User", foreign_keys=[handler_id], backref="handled_reports")

# 活动日志表
class ActivityLog(Base):
    __tablename__ = "sys_activity_log"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("sys_user.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("sys_file.id"), nullable=True)  # 关联文件ID（可为空）
    operation_type = Column(String(50), nullable=False)  # 操作类型：上传/下载/下架/恢复/举报/处理举报等
    operation_content = Column(Text, nullable=False)  # 操作详情
    operation_time = Column(DateTime, default=datetime.now)

    # 关联关系
    user = relationship("User", backref="activity_logs")
    file = relationship("File", backref="activity_logs")

# ==================== 初始化提示 ====================
print("已连接到homework_system数据库，模型和数据库连接逻辑加载完成！")