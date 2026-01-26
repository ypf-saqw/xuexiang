-- 1. 创建数据库（指定字符集）
CREATE DATABASE IF NOT EXISTS homework_system 
DEFAULT CHARACTER SET utf8mb4 
COLLATE utf8mb4_general_ci;

-- 2. 切换到该库
USE homework_system;

-- 3. 创建用户表
CREATE TABLE IF NOT EXISTS sys_user (
    id BIGINT AUTO_INCREMENT COMMENT '用户ID',
    username VARCHAR(50) NOT NULL COMMENT '用户名',
    password VARCHAR(100) NOT NULL COMMENT '密码',
    email VARCHAR(100) NULL COMMENT '邮箱',
    major VARCHAR(50) NULL COMMENT '专业',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间',
    PRIMARY KEY (id),
    UNIQUE INDEX idx_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. 创建文件表
CREATE TABLE IF NOT EXISTS sys_file (
    id BIGINT AUTO_INCREMENT COMMENT '文件ID',
    file_name VARCHAR(255) NOT NULL COMMENT '文件名',
    file_url VARCHAR(500) NOT NULL COMMENT '文件路径',
    file_type VARCHAR(20) NULL COMMENT '文件类型',
    file_size BIGINT NULL COMMENT '文件大小',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    subject VARCHAR(50) NULL COMMENT '学科',
    is_public TINYINT DEFAULT 1 COMMENT '是否公开',
    upload_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '上传时间',
    PRIMARY KEY (id),
    FOREIGN KEY (user_id) REFERENCES sys_user(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 验证创建结果
SELECT '数据库和表创建成功！' AS result;
SHOW TABLES;


-- 1. 切换到目标数据库
USE homework_system;

-- 2. 给sys_file表新增is_watermarked字段
ALTER TABLE sys_file 
ADD COLUMN is_watermarked TINYINT DEFAULT 0 COMMENT '是否添加水印 1=是 0=否' AFTER is_public;

-- 3. 验证字段是否添加成功
DESC sys_file;

-- 给sys_file表新增逻辑下架字段
USE homework_system;
ALTER TABLE sys_file 
ADD COLUMN is_deleted TINYINT DEFAULT 0 COMMENT '是否下架 1=是 0=否' AFTER is_watermarked;

-- 给sys_user表添加role字段（角色：0=普通用户，1=管理员）
ALTER TABLE sys_user 
ADD COLUMN role TINYINT DEFAULT 0 COMMENT '角色 0=普通用户 1=管理员' 
AFTER major;

-- 给sys_user表添加is_banned字段（是否封禁：0=正常，1=封禁）
ALTER TABLE sys_user 
ADD COLUMN is_banned TINYINT DEFAULT 0 COMMENT '是否封禁 0=正常 1=封禁' 
AFTER role;

-- 密码是123456的bcrypt加密结果，直接执行即可
INSERT INTO sys_user (username, password, role, is_banned) 
VALUES ('admin', '$2b$12$EixZaYb4xU58Gpq1R0yWbeb00LU5qUaK65e2r7v0f/F8Q6Q8y6F7u', 1, 0);

SELECT id, username, password, role, is_banned FROM sys_user WHERE username = 'admin';

-- 删除旧的admin用户（避免重复）
DELETE FROM sys_user WHERE username = 'admin';

-- 插入新管理员（密码是你设置的复杂密码，比如Admin@12345678）
INSERT INTO sys_user (username, password, role, is_banned) 
VALUES (
    'adminypf',  -- 新管理员用户名（可以自定义，比如admin2）
    '$2b$12$UnUc8UaJTMEc/oPf2IPZJOJsvLzIbOQSLdKk1X4sgMdsAqv0w1lwO',  -- 粘贴刚才生成的加密串
    1,  -- 管理员角色
    0   -- 未封禁
);

-- ========== 新增：创建举报表 sys_report ==========
USE homework_system;

CREATE TABLE IF NOT EXISTS sys_report (
    id BIGINT AUTO_INCREMENT COMMENT '举报记录ID',
    file_id BIGINT NOT NULL COMMENT '被举报文件ID',
    reporter_id BIGINT NOT NULL COMMENT '举报者用户ID',
    reason VARCHAR(500) NOT NULL COMMENT '举报理由',
    status TINYINT DEFAULT 0 COMMENT '举报状态 0=待处理 1=已处理 2=已驳回',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '举报时间',
    handle_time DATETIME NULL COMMENT '处理时间',
    handler_id BIGINT NULL COMMENT '处理者ID（管理员用户ID）',
    PRIMARY KEY (id),
    -- 外键关联：被举报文件（文件删除则举报记录也删除）
    FOREIGN KEY (file_id) REFERENCES sys_file(id) ON DELETE CASCADE,
    -- 外键关联：举报者（用户删除则举报记录也删除）
    FOREIGN KEY (reporter_id) REFERENCES sys_user(id) ON DELETE CASCADE,
    -- 外键关联：处理者（管理员删除则处理者ID置空）
    FOREIGN KEY (handler_id) REFERENCES sys_user(id) ON DELETE SET NULL,
    -- 索引优化：按文件/举报者/状态查询
    INDEX idx_file_id (file_id),
    INDEX idx_reporter_id (reporter_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='文件举报记录表';

-- 验证表创建结果
DESC sys_report;
SELECT '举报表 sys_report 创建成功！' AS result;


USE homework_system;
-- 把现有adminypf设为最高级管理员（role=2）
UPDATE sys_user SET role = 2 WHERE username = 'adminypf';
-- 验证修改结果
SELECT id, username, role FROM sys_user WHERE username = 'adminypf';

-- 给sys_user表加ban_end_time字段（datetime类型，null=未封禁/已解封）
ALTER TABLE sys_user ADD COLUMN ban_end_time DATETIME NULL COMMENT '封禁到期时间';
-- 原有is_banned字段保留（1=封禁中，0=正常），和ban_end_time联动

USE homework_system;

-- 给sys_user表的ban_end_time加注释（可选，优化可读性）
ALTER TABLE sys_user 
MODIFY COLUMN ban_end_time DATETIME NULL COMMENT '封禁到期时间（null=未封禁/已解封，不为null=限时封禁）';

-- 新增索引（优化查询）
CREATE INDEX idx_ban_status ON sys_user(is_banned, ban_end_time);

DESC sys_user; -- 确认包含：id、username、password、email、major、role、is_banned、ban_end_time、create_time
DESC sys_file; -- 确认包含：id、file_name、file_url、file_type、file_size、user_id、subject、is_public、is_watermarked、is_deleted、upload_time

USE homework_system;

-- 给sys_file表新增download_count字段（下载次数，默认0）
ALTER TABLE sys_file 
ADD COLUMN download_count BIGINT DEFAULT 0 COMMENT '文件下载次数' AFTER is_deleted;

-- 验证字段是否添加成功（确认包含download_count）
DESC sys_file;

USE homework_system;

-- 创建用户操作日志表（适配现有库的字段类型和命名规范）
CREATE TABLE IF NOT EXISTS sys_activity_log (
    id BIGINT AUTO_INCREMENT COMMENT '日志ID',
    user_id BIGINT NOT NULL COMMENT '操作用户ID',
    file_id BIGINT NULL COMMENT '关联文件ID',
    operation_type VARCHAR(50) NOT NULL COMMENT '操作类型（上传/下载/删除/举报/封禁等）',
    operation_content VARCHAR(500) NULL COMMENT '操作详情（如：下载文件ID=123，举报文件ID=456）',
    operation_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
    PRIMARY KEY (id),
    -- 外键关联：用户删除则日志保留（ON DELETE NO ACTION，避免日志丢失）
    FOREIGN KEY (user_id) REFERENCES sys_user(id) ON DELETE NO ACTION,
    -- 外键关联：文件删除则日志中file_id置空（ON DELETE SET NULL）
    FOREIGN KEY (file_id) REFERENCES sys_file(id) ON DELETE SET NULL,
    -- 索引优化（按用户/操作类型/时间查询）
    INDEX idx_user_id (user_id),
    INDEX idx_operation_type (operation_type),
    INDEX idx_operation_time (operation_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户操作日志表';

-- 验证表创建结果
DESC sys_activity_log;
SHOW TABLES; -- 确认列表中包含sys_activity_log

USE homework_system;
-- 查询ID=11的文件详情
SELECT id, file_name, file_url, user_id, is_public, is_deleted, download_count 
FROM sys_file WHERE id = 11;
