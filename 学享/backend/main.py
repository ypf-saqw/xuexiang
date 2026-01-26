from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from apis import user_api, file_api, stats_api  # 新增：导入stats_api
from config import FILE_UPLOAD_PATH

# 创建FastAPI应用（不用改）
app = FastAPI(title="学享系统", version="1.0")

# 挂载本地文件目录（用于访问上传的文件，不用改）
app.mount("/files", StaticFiles(directory=FILE_UPLOAD_PATH), name="files")

# 注册接口路由（新增stats_api路由注册）
app.include_router(user_api.router)
app.include_router(file_api.router)
app.include_router(stats_api.router)  # 新增：注册统计/日志/排行榜路由

# 跨域配置（解决前端访问后端的跨域问题，不用改）
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 作业环境允许所有前端地址访问
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 启动命令（PyCharm中直接运行这个文件，不用改）
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8888, reload=True)

