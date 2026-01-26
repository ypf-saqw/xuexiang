from passlib.context import CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
# 这里替换成你想要的复杂密码（比如：Admin@12345678）
complex_password = "Admin@12345678"
pwd_hash = pwd_context.hash(complex_password)
print(pwd_hash)  # 复制输出的加密串，比如：$2b$12$xxxxxx...