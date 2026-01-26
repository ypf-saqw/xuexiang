import os

# ========== MySQL配置（保留你的密码，无需改） ==========
MYSQL_PASSWORD = "a13077327561"
MYSQL_CONFIG = {
    "url": f"mysql+pymysql://root:{MYSQL_PASSWORD}@localhost:3306/homework_system?charset=utf8mb4",
    "echo": False
}

# ========== JWT配置（保留） ==========
JWT_SECRET = "homework_system_python_2025"
JWT_EXPIRE = 86400

# ========== 文件配置（核心修改：移除HTTP路径，固化本地路径） ==========
# 1. 项目根目录（backend目录）的绝对路径（稳定，不受运行目录影响）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# 2. 本地文件上传目录（backend/uploads，绝对路径，稳定）
FILE_UPLOAD_PATH = os.path.join(BASE_DIR, "uploads")
# 3. 【删除HTTP路径】不再用FILE_ACCESS_URL，上传时直接存FILE_UPLOAD_PATH的本地路径
# FILE_ACCESS_URL = "http://localhost:8888/files/"  # 注释/删除这行！
# 4. 最大文件大小（保留）
MAX_FILE_SIZE = 100 * 1024 * 1024

# ========== 常量配置（保留） ==========
# 角色常量
ROLE_USER = 0
ROLE_ADMIN = 1
# 举报状态常量
REPORT_UNHANDLED = 0
REPORT_HANDLED = 1

# ========== 确保上传目录存在（保留） ==========
if not os.path.exists(FILE_UPLOAD_PATH):
    os.makedirs(FILE_UPLOAD_PATH)

# ========== 新增：服务端口（本地默认8888） ==========
PORT = int(os.getenv("PORT", 8888))