// 后端接口基础地址（根据实际部署地址修改）
const BASE_URL = "http://localhost:8888";

// 1. 封装通用POST请求（支持所有接口，含Token、422错误解析）
function postRequest(url, data, successCallback, errorCallback) {
    const token = localStorage.getItem("token");
    if (!token && !url.includes("login") && !url.includes("register")) {
        errorCallback("请先登录");
        window.location.href = "login.html";
        return;
    }

    const xhr = new XMLHttpRequest();
    xhr.open("POST", BASE_URL + url);
    xhr.setRequestHeader("Content-Type", "application/json");
    if (token) {
        xhr.setRequestHeader("token", token); // 携带Token
    }

    xhr.onload = function() {
        try {
            const resData = JSON.parse(xhr.responseText);
            if (xhr.status >= 200 && xhr.status < 300) {
                successCallback(resData);
            } else {
                // 精准解析422/404等错误
                let errMsg = "请求失败：";
                if (xhr.status === 422 && resData.detail && Array.isArray(resData.detail)) {
                    errMsg += resData.detail.map(item => {
                        const field = item.loc ? item.loc.join(" → ") : "未知字段";
                        return `${field}：${item.msg}`;
                    }).join("；");
                } else {
                    errMsg += resData.detail || resData.msg || "未知错误";
                }
                errorCallback(errMsg);
            }
        } catch (e) {
            // 解析失败时显示原始响应（仅打印，不强制退出）
            console.error("请求解析失败：", e, xhr.responseText);
            errorCallback("请求失败：后端返回格式错误");
        }
    };

    xhr.onerror = function() {
        errorCallback("网络错误，无法连接后端服务器");
    };
    xhr.send(JSON.stringify(data));
}

// 2. 封装带Token的文件上传请求
function uploadFileRequest(url, formData, successCallback, errorCallback) {
    const token = localStorage.getItem("token");
    if (!token) {
        errorCallback("请先登录");
        window.location.href = "login.html";
        return;
    }

    const xhr = new XMLHttpRequest();
    xhr.open("POST", BASE_URL + url);
    xhr.setRequestHeader("token", token); // 携带Token

    xhr.onload = function() {
        try {
            const resData = JSON.parse(xhr.responseText);
            if (xhr.status >= 200 && xhr.status < 300) {
                successCallback(resData);
            } else {
                let errMsg = "上传失败：";
                if (xhr.status === 422 && resData.detail && Array.isArray(resData.detail)) {
                    errMsg += resData.detail.map(item => {
                        const field = item.loc ? item.loc.join(" → ") : "未知字段";
                        return `${field}：${item.msg}`;
                    }).join("；");
                } else {
                    errMsg += resData.detail || resData.msg || "参数错误";
                }
                errorCallback(errMsg);
            }
        } catch (e) {
            errorCallback("上传失败：后端返回格式错误 → " + xhr.responseText);
        }
    };

    xhr.onerror = function() {
        errorCallback("网络错误，无法连接后端服务器");
    };
    xhr.send(formData);
}

// 3. 封装GET请求（搜索/大厅/我的文件用）【核心修改：禁用缓存】
function getRequest(url, params, successCallback, errorCallback) {
    const token = localStorage.getItem("token");
    if (!token && !url.includes("login") && !url.includes("register")) {
        errorCallback("请先登录");
        window.location.href = "login.html";
        return;
    }

    let queryString = new URLSearchParams(params).toString();
    // 核心：加时间戳禁用浏览器缓存，确保每次请求都是最新数据
    queryString += (queryString ? "&" : "") + "t=" + new Date().getTime();
    let fullUrl = BASE_URL + url + (queryString ? "?" + queryString : "");

    const xhr = new XMLHttpRequest();
    xhr.open("GET", fullUrl);
    // 强制禁用缓存（兼容所有浏览器）
    xhr.setRequestHeader("Cache-Control", "no-cache");
    xhr.setRequestHeader("Pragma", "no-cache");
    if (token) {
        xhr.setRequestHeader("token", token); // 携带Token
    }

    xhr.onload = function() {
        try {
            const resData = JSON.parse(xhr.responseText);
            if (xhr.status >= 200 && xhr.status < 300) {
                successCallback(resData);
            } else {
                const errMsg = resData.detail || resData.msg || "请求失败";
                errorCallback(errMsg);
            }
        } catch (e) {
            console.error("GET请求解析失败：", e, xhr.responseText);
            errorCallback("请求失败：后端返回格式错误");
        }
    };

    xhr.onerror = function() {
        errorCallback("网络错误，请检查后端是否启动");
    };
    xhr.send();
}

// 4. 提示框工具
function showMsg(text, isError = false) {
    alert(isError ? "❌ " + text : "✅ " + text);
}

// 5. 验证是否登录
function checkLogin() {
    const token = localStorage.getItem("token");
    const currentPage = window.location.pathname.split("/").pop();
    if (!token) {
        if (currentPage !== "login.html" && currentPage !== "register.html") {
            showMsg("请先登录", true);
            window.location.href = "login.html";
        }
        return false;
    }
    return true;
}

// 6. 退出登录（新增：清除本次登录的公告标记）
function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("username");
    localStorage.removeItem("user_id");
    // 关键：清除「本次登录已关闭公告」的标记
    localStorage.removeItem("hasClosedNoticeInThisLogin");
    showMsg("退出登录成功");
    window.location.href = "login.html";
}

// 7. 文件上传核心函数
function uploadFile() {
    const subjectInput = document.getElementById("subject");
    const fileInput = document.getElementById("file-input");
    const isPublicRadio = document.querySelector('input[name="isPublic"]:checked');
    const isWatermarkRadio = document.querySelector('input[name="isWatermark"]:checked');

    // 基础校验
    if (!subjectInput || !fileInput || !isPublicRadio || !isWatermarkRadio) {
        showMsg("页面元素缺失，请检查页面代码", true);
        return;
    }

    const subjectValue = subjectInput.value.trim();
    const isPublic = parseInt(isPublicRadio.value);
    const isWatermark = parseInt(isWatermarkRadio.value);

    if (!subjectValue) {
        showMsg("所属学科不能为空！", true);
        return;
    }
    if (!fileInput.files || fileInput.files.length === 0) {
        showMsg("请选择要上传的文件！", true);
        return;
    }

    // 构造上传URL（带查询参数）
    const queryParams = new URLSearchParams({
        subject: subjectValue,
        is_public: isPublic,
        is_watermark: isWatermark
    });
    const uploadUrl = `/file/upload?${queryParams.toString()}`;

    // 构造FormData
    const formData = new FormData();
    formData.append("file", fileInput.files[0]);

    // 发起上传请求
    uploadFileRequest(
        uploadUrl,
        formData,
        (res) => {
            showMsg("文件上传成功！");
            // 重置表单
            fileInput.value = "";
            subjectInput.value = "";
            document.getElementById("file-name").textContent = "";
            document.querySelector('input[name="isPublic"][value="1"]').checked = true;
            document.querySelector('input[name="isWatermark"][value="0"]').checked = true;

            // 切回大厅并刷新
            document.querySelector('.menu-item[data-module="file-list-module"]')?.click();
            loadPublicFiles();
        },
        (err) => {
            showMsg(err, true);
            console.error("上传失败详情：", err);
        }
    );
}

// 8. 显示选中的文件名
function showFileName(input) {
    if (input.files && input.files.length > 0) {
        const fileNameEl = document.getElementById("file-name");
        if (fileNameEl) {
            fileNameEl.textContent = `已选择：${input.files[0].name}`;
        }
    }
}

// 9. 加载大厅公开文件（支持筛选 + 角色判断）
function loadPublicFiles(subject = '', fileType = '') {
    if (!checkLogin()) return;

    const params = {};
    if (subject) params.subject = subject;
    if (fileType) params.file_type = fileType;

    getRequest(
        "/file/search",
        params,
        (res) => {
            if (res.code === 200 && res.data) {
                renderFileList(res.data);
            } else {
                showMsg("获取文件列表失败：" + (res.msg || "未知错误"), true);
            }
        },
        (err) => {
            showMsg("获取公开文件失败：" + err, true);
        }
    );
}

// 10. 加载我的文件（支持筛选）【核心修改：强制清空参数，确保查全部】
function loadMyFiles(subject = '', fileType = '', isPublic = '', isWatermarked = '') {
    if (!checkLogin()) return;
    const params = {};
    // 仅当参数有值时才传入，避免空参数干扰查询
    if (subject.trim()) params.subject = subject.trim();
    if (fileType.trim()) params.file_type = fileType.trim();
    if (isPublic !== '' && !isNaN(parseInt(isPublic))) params.is_public = parseInt(isPublic);
    if (isWatermarked !== '' && !isNaN(parseInt(isWatermarked))) params.is_watermarked = parseInt(isWatermarked);

    getRequest(
        "/file/my-files",
        params,
        (res) => {
            if (res.code === 200 && res.data) {
                renderMyFiles(res.data);
            } else {
                showMsg("获取我的文件失败：" + (res.msg || "未知错误"), true);
            }
        },
        (err) => {
            showMsg("获取我的文件失败：" + err, true);
        }
    );
}

// 11. 渲染大厅文件列表（新增下载次数列 + 统计下载接口）
function renderFileList(files) {
    const container = document.getElementById("file-container");
    if (!container) return;

    container.innerHTML = "";
    if (files.length === 0) {
        container.innerHTML = '<div style="padding: 20px; text-align: center; color: #777;">暂无匹配的公开文件</div>';
        return;
    }

    // 获取当前用户角色和封禁状态
    const currentUser = window.currentUser || { role: 0, is_banned: 0 };

    files.forEach(file => {
        // 普通用户看不到已下架文件
        if (file.is_deleted === 1 && currentUser.role !== 1) return;

        const fileItem = document.createElement("div");
        fileItem.className = "file-item";
        const fileSize = formatFileSize(file.file_size);
        // 核心修改：下载链接改为后端统计接口
        const downloadUrl = `${BASE_URL}/file/download/${file.id}`;
        // 新增：下载次数（默认0）
        const downloadCount = file.download_count || 0;

        // 按钮区域：普通用户显示举报，管理员显示下架/恢复
        let btnHtml = `<a href="${downloadUrl}" class="download-btn" target="_blank">下载</a>`;
        if (currentUser.is_banned === 0) {
            if (currentUser.role === 0) {
                // 普通用户：举报按钮
                btnHtml += `<button style="margin-left:8px;padding:4px 8px;font-size:12px;background:#F56C6C;color:white;border:none;border-radius:4px;cursor:pointer;" onclick="openReportModal(${file.id})">举报</button>`;
            } else {
                // 管理员：下架/恢复按钮
                const btnText = file.is_deleted === 0 ? "下架" : "恢复";
                const btnColor = file.is_deleted === 0 ? "#E6A23C" : "#67C23A";
                btnHtml += `<button style="margin-left:8px;padding:4px 8px;font-size:12px;background:${btnColor};color:white;border:none;border-radius:4px;cursor:pointer;" onclick="operateFile(${file.id}, ${file.is_deleted === 0 ? 1 : 0})">${btnText}</button>`;
            }
        }

        // 核心修改：新增下载次数列
        fileItem.innerHTML = `
            <div>${file.file_name || "未知文件名"}</div>
            <div>${file.file_type || "未知类型"}</div>
            <div>${fileSize}</div>
            <div>${file.subject || "未分类"}</div>
            <div>${downloadCount}</div> <!-- 新增：下载次数 -->
            <div>${btnHtml}</div>
        `;
        container.appendChild(fileItem);
    });
}

// 12. 渲染我的文件列表（完整版：包含状态列、物理删除、恢复上架 + 下载次数）
function renderMyFiles(files) {
    const container = document.getElementById("my-file-container");
    if (!container) return;

    container.innerHTML = "";
    if (files.length === 0) {
        container.innerHTML = '<div style="padding: 20px; text-align: center; color: #777;">暂无匹配的文件</div>';
        return;
    }

    const currentUser = window.currentUser || { role: 0, is_banned: 0 };

    files.forEach(file => {
        const fileItem = document.createElement("div");
        fileItem.className = "file-item";
        const fileSize = formatFileSize(file.file_size);
        const publicText = file.is_public === 1 ? "公开" : "私有";
        const watermarkText = file.is_watermarked === 1 ? "已加水印" : "未加水印";
        // 显示文件状态（正常/下架）
        const statusText = file.is_deleted === 1 ? "<span style='color: #F56C6C;'>已下架</span>" : "<span style='color: #67C23A;'>正常</span>";
        // 新增：下载次数
        const downloadCount = file.download_count || 0;

        // 操作按钮：根据文件状态显示「下架」或「恢复上架」
        let operateBtn = `
            <button style="padding: 4px 8px; font-size: 12px; background: #409EFF; color: white; border: none; border-radius: 4px; cursor: pointer;" onclick="showPublicModal(${file.id}, ${file.is_public})">修改公开</button>
            <button style="padding: 4px 8px; font-size: 12px; background: #67C23A; color: white; border: none; border-radius: 4px; cursor: pointer;" onclick="rewatermarkFile(${file.id})">重新加水印</button>
            <button style="padding: 4px 8px; font-size: 12px; background: #FF4949; color: white; border: none; border-radius: 4px; cursor: pointer;" onclick="physicalDeleteFile(${file.id})">删除</button>
        `;

        // 根据is_deleted显示下架/恢复上架
        if (file.is_deleted === 0) {
            operateBtn += `<button style="padding: 4px 8px; font-size: 12px; background: #F56C6C; color: white; border: none; border-radius: 4px; cursor: pointer;" onclick="removeFile(${file.id})">下架</button>`;
        } else {
            operateBtn += `<button style="padding: 4px 8px; font-size: 12px; background: #909399; color: white; border: none; border-radius: 4px; cursor: pointer;" onclick="restoreFile(${file.id})">恢复上架</button>`;
        }

        // 管理员额外显示全局下架/恢复按钮
        if (currentUser.role === 1) {
            const btnText = file.is_deleted === 0 ? "全局下架" : "全局恢复";
            const btnColor = file.is_deleted === 0 ? "#E6A23C" : "#67C23A";
            operateBtn += `<button style="padding: 4px 8px; font-size: 12px; background:${btnColor}; color: white; border: none; border-radius: 4px; cursor: pointer;" onclick="operateFile(${file.id}, ${file.is_deleted === 0 ? 1 : 0})">${btnText}</button>`;
        }

        // 渲染行（新增下载次数列）
        fileItem.innerHTML = `
            <div>${file.file_name || "未知文件名"}</div>
            <div>${file.file_type || "未知类型"}</div>
            <div>${fileSize}</div>
            <div>${file.subject || "未分类"}</div>
            <div>${publicText}</div>
            <div>${watermarkText}</div>
            <div>${statusText}</div>
            <div>${file.upload_time || "未知时间"}</div>
            <div>${downloadCount}</div> <!-- 新增：下载次数 -->
            <div style="display: flex; gap: 8px; justify-content: center;">
                ${operateBtn}
            </div>
        `;
        container.appendChild(fileItem);
    });
}

// 13. 显示修改公开状态弹窗
function showPublicModal(fileId, currentPublic) {
    const modalFileId = document.getElementById("modal-file-id");
    const newPublicRadio = document.getElementById(`new-public-${currentPublic}`);
    const publicModal = document.getElementById("public-modal");
    const modalMask = document.getElementById("modal-mask");

    if (!modalFileId || !newPublicRadio || !publicModal || !modalMask) {
        showMsg("弹窗元素缺失", true);
        return;
    }

    modalFileId.value = fileId;
    newPublicRadio.checked = true;
    publicModal.style.display = "block";
    modalMask.style.display = "block";
}

// 14. 关闭通用弹窗（包含所有弹窗类型）
function closeModal() {
    // 基础弹窗
    const publicModal = document.getElementById("public-modal");
    const modalMask = document.getElementById("modal-mask");
    if (publicModal) publicModal.style.display = "none";
    if (modalMask) modalMask.style.display = "none";

    // 举报/管理员弹窗
    const reportModal = document.getElementById("reportModal");
    const userListModal = document.getElementById("userListModal");
    const reportListModal = document.getElementById("reportListModal");
    const banTimeModal = document.getElementById("banTimeModal");

    if (reportModal) reportModal.style.display = "none";
    if (userListModal) userListModal.style.display = "none";
    if (reportListModal) reportListModal.style.display = "none";
    if (banTimeModal) banTimeModal.style.display = "none";
}

// 15. 确认修改公开状态
function confirmUpdatePublic() {
    const modalFileId = document.getElementById("modal-file-id");
    if (!modalFileId) {
        showMsg("弹窗元素缺失", true);
        closeModal();
        return;
    }

    const fileId = parseInt(modalFileId.value);
    const isPublicRadio = document.querySelector('input[name="new-public"]:checked');
    if (!isPublicRadio) {
        showMsg("请选择公开状态", true);
        return;
    }
    const isPublic = parseInt(isPublicRadio.value);

    postRequest(
        "/file/update-public",
        { file_id: fileId, is_public: isPublic },
        (res) => {
            showMsg(res.msg);
            closeModal();
            // 强制刷新我的文件
            loadMyFiles('', '', '', '');
        },
        (err) => {
            showMsg(err, true);
        }
    );
}

// 16. 下架文件（个人）
function removeFile(fileId) {
    if (!confirm("确定要下架该文件吗？下架后将不再显示（可在我的文件中恢复）")) {
        return;
    }

    postRequest(
        "/file/remove",
        { file_id: fileId },
        (res) => {
            showMsg(res.msg);
            // 强制刷新我的文件
            loadMyFiles('', '', '', '');
        },
        (err) => {
            showMsg(err, true);
        }
    );
}

// 17. 重新加水印
function rewatermarkFile(fileId) {
    if (!confirm("确定要重新给该文件加水印吗？")) {
        return;
    }

    postRequest(
        "/file/rewatermark",
        { file_id: fileId },
        (res) => {
            showMsg(res.msg);
            // 强制刷新我的文件
            loadMyFiles('', '', '', '');
        },
        (err) => {
            showMsg(err, true);
        }
    );
}

// 18. 格式化文件大小
function formatFileSize(bytes) {
    if (!bytes) return "0 B";
    if (bytes >= 1024 * 1024) {
        return (bytes / (1024 * 1024)).toFixed(2) + " MB";
    } else if (bytes >= 1024) {
        return (bytes / 1024).toFixed(2) + " KB";
    } else {
        return bytes + " B";
    }
}

// 19. 搜索文件函数（新增排序参数 + 下载次数列）
function searchFile() {
    const keyword = document.getElementById("keyword")?.value.trim() || "";
    const fileType = document.getElementById("fileType")?.value || "";
    const subject = document.getElementById("search-subject")?.value.trim() || "";
    // 新增：排序参数
    const sortBy = document.getElementById("sort-by")?.value || "upload_time";
    const sortOrder = document.getElementById("sort-order")?.value || "desc";
    const fileList = document.getElementById("search-file-list");

    if (!fileList) {
        showMsg("搜索结果容器缺失", true);
        return;
    }

    // 核心修改：colspan从6改为7
    fileList.innerHTML = '<tr class="no-data"><td colspan="7">正在搜索...</td></tr>';

    getRequest(
        "/file/search",
        {
            keyword: keyword,
            fileType: fileType,
            subject: subject,
            sort_by: sortBy,  // 新增：排序字段
            sort_order: sortOrder  // 新增：排序顺序
        },
        function(res) {
            const data = res.data || [];
            if (data.length === 0) {
                // 核心修改：colspan从6改为7
                fileList.innerHTML = '<tr class="no-data"><td colspan="7">未找到匹配的文件</td></tr>';
                return;
            }

            let html = "";
            data.forEach(file => {
                const fileSize = formatFileSize(file.file_size);
                // 核心修改：下载链接改为统计接口
                const downloadUrl = `${BASE_URL}/file/download/${file.id}`;
                // 新增：下载次数
                const downloadCount = file.download_count || 0;

                html += `
                    <tr>
                        <td>${file.file_name || "未知文件名"}</td>
                        <td>${file.file_type || "未知"}</td>
                        <td>${file.subject || "未分类"}</td>
                        <td>${fileSize}</td>
                        <td>${file.upload_time || "未知时间"}</td>
                        <td>${downloadCount}</td> <!-- 新增：下载次数 -->
                        <td><a href="${downloadUrl}" class="download-btn" target="_blank">下载</a></td>
                    </tr>
                `;
            });
            fileList.innerHTML = html;
        },
        function(err) {
            showMsg(err, true);
            // 核心修改：colspan从6改为7
            fileList.innerHTML = '<tr class="no-data"><td colspan="7">搜索失败，请重试</td></tr>';
        }
    );
}

// ========== 举报/管理员相关函数 ==========
// 20. 获取当前用户信息（角色/封禁状态）
function getUserInfo() {
    getRequest(
        "/user/info",
        {},
        function(res) {
            window.currentUser = res.data || { role: 0, is_banned: 0 };
            // 更新用户名显示（带角色）
            if (document.getElementById("username")) {
                let roleText = "";
                if (window.currentUser.role === 2) roleText = "【最高级管理员】";
                else if (window.currentUser.role === 1) roleText = "【普通管理员】";
                document.getElementById("username").textContent = `欢迎回来，${roleText}${window.currentUser.username}`;
            }
            // 显示左侧管理员菜单（role=1/2都显示）
            if (window.currentUser.role === 1 || window.currentUser.role === 2) {
                document.querySelectorAll('.admin-only').forEach(item => {
                    item.style.display = 'block';
                });
            }
            // 检查封禁状态
            if (window.currentUser.is_banned === 1) {
                showMsg("您的账号已被封禁，即将退出登录", true);
                setTimeout(logout, 2000);
            }
            // 强制刷新文件列表（带角色权限）
            loadPublicFiles('', '');
            loadMyFiles('', '', '', '');
        },
        function(err) {
            showMsg("获取用户信息失败：" + err, true);
            // 模拟普通用户，保证基础功能可用
            window.currentUser = { role: 0, is_banned: 0 };
            loadPublicFiles('', '');
            loadMyFiles('', '', '', '');
        }
    );
}

// 21. 打开举报弹窗
function openReportModal(fileId) {
    const reportFileId = document.getElementById("reportFileId");
    const reportReason = document.getElementById("reportReason");
    const reportModal = document.getElementById("reportModal");
    const modalMask = document.getElementById("modal-mask");

    if (!reportFileId || !reportReason || !reportModal || !modalMask) {
        showMsg("举报弹窗元素缺失", true);
        return;
    }

    reportFileId.value = fileId;
    reportReason.value = "";
    reportModal.style.display = "block";
    modalMask.style.display = "block";
}

// 22. 提交举报（核心修复：参数校验+错误区分）
function submitReport() {
    const reportFileIdEl = document.getElementById("reportFileId");
    const reportReasonEl = document.getElementById("reportReason");
    if (!reportFileIdEl || !reportReasonEl) {
        showMsg("举报弹窗元素缺失", true);
        return;
    }

    // 1. 严格校验参数
    const fileId = parseInt(reportFileIdEl.value.trim());
    const reason = reportReasonEl.value.trim();
    if (isNaN(fileId)) {
        showMsg("无效的文件ID，请刷新页面重试", true);
        return;
    }
    if (reason.length < 5) {
        showMsg("举报原因至少填写5个字（说明举报依据）", true);
        return;
    }

    // 2. 提交请求，精准处理错误
    postRequest(
        "/file/report",
        { file_id: fileId, reason: reason },
        function(res) {
            showMsg(res.msg);
            closeModal();
        },
        function(err) {
            // 区分重复举报、token失效等错误
            if (err.includes("已举报过该文件")) {
                showMsg("你已举报过该文件，无需重复操作", true);
            } else if (err.includes("账号已被封禁")) {
                showMsg("你的账号已被封禁，无法进行举报操作", true);
            } else if (err.includes("Token无效") || err.includes("请先登录")) {
                showMsg("登录状态失效，请重新登录", true);
                window.location.href = "login.html";
            } else {
                showMsg("举报提交失败：" + err, true);
            }
        }
    );
}

// 23. 管理员：下架/恢复文件（全局）
function operateFile(fileId, isDeleted) {
    const tip = isDeleted === 1 ? "下架" : "恢复";
    if (!confirm(`确认${tip}该文件吗？`)) return;

    postRequest(
        "/file/delete",
        { file_id: fileId, is_deleted: isDeleted },
        function(res) {
            showMsg(res.msg);
            // 强制刷新所有列表
            loadPublicFiles('', '');
            loadMyFiles('', '', '', '');
        },
        function(err) {
            showMsg(`操作失败：${err}`, true);
        }
    );
}

// 24. 管理员：打开封号时间选择弹窗/直接解封
function banUser(userId, isBanned) {
    if (isBanned === 0) {
        // 解封：直接调用接口
        if (!confirm("确认解封该用户吗？")) return;
        postRequest(
            "/user/ban",
            { user_id: userId, is_banned: 0 },
            function(res) {
                showMsg(res.msg);
                openUserListModal();
            },
            function(err) {
                showMsg(`解封失败：${err}`, true);
            }
        );
    } else {
        // 封号：打开时间选择弹窗
        document.getElementById("banTargetUserId").value = userId;
        // 默认选中当前时间+1小时
        const now = new Date();
        now.setHours(now.getHours() + 1);
        const formattedTime = now.toISOString().slice(0, 16);
        document.getElementById("banEndTime").value = formattedTime;

        // 显示弹窗
        document.getElementById("banTimeModal").style.display = "block";
        document.getElementById("modal-mask").style.display = "block";
    }
}

// 25. 确认封号（带时间）
function confirmBanWithTime() {
    const userId = document.getElementById("banTargetUserId").value;
    const banEndTime = document.getElementById("banEndTime").value;

    // 构造请求参数
    const reqData = {
        user_id: parseInt(userId),
        is_banned: 1
    };
    if (banEndTime) {
        reqData.ban_end_time = banEndTime;
    }

    postRequest(
        "/user/ban",
        reqData,
        function(res) {
            showMsg(res.msg);
            closeModal();
            openUserListModal(); // 刷新用户列表
        },
        function(err) {
            showMsg(`封号失败：${err}`, true);
        }
    );
}

// 26. 管理员：打开用户列表弹窗
function openUserListModal() {
    const userListBody = document.getElementById("userListBody");
    if (!userListBody) {
        showMsg("用户列表容器缺失", true);
        return;
    }

    getRequest(
        "/user/list",
        {},
        function(res) {
            const data = res.data || [];
            userListBody.innerHTML = "";

            if (data.length === 0) {
                userListBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">暂无用户数据</td></tr>';
                return;
            }

            const isSuperAdmin = window.currentUser.role === 2;
            const isNormalAdmin = window.currentUser.role === 1;
            const currentUserId = window.currentUser.id;

            data.forEach(user => {
                let roleText = "";
                if (user.role === 2) roleText = "最高级管理员";
                else if (user.role === 1) roleText = "普通管理员";
                else roleText = "普通用户";

                // 显示状态（含封禁时间）
                let statusText = user.is_banned === 1
                    ? `已封号${user.ban_end_time ? "（到期：" + user.ban_end_time + "）" : "（永久）"}`
                    : "正常";

                // 操作按钮
                let operateBtn = "-";
                if (user.id !== currentUserId) {
                    if (isSuperAdmin) {
                        operateBtn = user.is_banned === 1
                            ? `<button onclick="banUser(${user.id}, 0)">解封</button>`
                            : `<button onclick="banUser(${user.id}, 1)">封号</button>`;
                    } else if (isNormalAdmin && user.role === 0) {
                        operateBtn = user.is_banned === 1
                            ? `<button onclick="banUser(${user.id}, 0)">解封</button>`
                            : `<button onclick="banUser(${user.id}, 1)">封号</button>`;
                    }
                }

                // 角色修改下拉框（仅超级管理员）
                let roleSelectHtml = "";
                if (isSuperAdmin && user.id !== currentUserId) {
                    roleSelectHtml = `
                        <select onchange="updateUserRole(${user.id}, this.value)" style="margin-left:8px;padding:4px;">
                            <option value="0" ${user.role === 0 ? "selected" : ""}>普通用户</option>
                            <option value="1" ${user.role === 1 ? "selected" : ""}>普通管理员</option>
                            <option value="2" ${user.role === 2 ? "selected" : ""}>最高级管理员</option>
                        </select>
                    `;
                }

                // 渲染行（包含封禁到期时间列）
                userListBody.innerHTML += `
                    <tr>
                        <td>${user.id}</td>
                        <td>${user.username}</td>
                        <td>${roleText}</td>
                        <td>${statusText}</td>
                        <td>${user.ban_end_time || "无"}</td>
                        <td>${isSuperAdmin ? `${operateBtn} ${roleSelectHtml}` : operateBtn}</td>
                    </tr>
                `;
            });

            document.getElementById("userListModal").style.display = "block";
            document.getElementById("modal-mask").style.display = "block";
        },
        function(err) {
            showMsg("获取用户列表失败：" + err, true);
        }
    );
}

// 27. 管理员：打开举报列表弹窗（核心修复：调用后端真实接口）
function openReportListModal() {
    const reportListBody = document.getElementById("reportListBody");
    if (!reportListBody) {
        showMsg("举报列表容器缺失", true);
        return;
    }

    // 加载中提示
    reportListBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">正在加载举报数据...</td></tr>';

    // 调用后端真实的举报列表接口
    getRequest(
        "/file/report/list",
        {},
        function(res) {
            const data = res.data || [];
            if (data.length === 0) {
                reportListBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">暂无举报数据</td></tr>';
                return;
            }

            // 渲染真实举报记录
            let html = "";
            data.forEach(report => {
                const statusText = report.status === 0 ? "待处理" : "已处理";
                const handleBtn = report.status === 0
                    ? `<button onclick="handleReport(${report.id})">标记为已处理</button>`
                    : "已处理";
                html += `
                    <tr>
                        <td>${report.id}</td>
                        <td>${report.file_id}（${report.file_name}）</td>
                        <td>${report.reporter_id}（${report.reporter_name}）</td>
                        <td>${report.reason}</td>
                        <td>${statusText}</td>
                        <td>${handleBtn}</td>
                    </tr>
                `;
            });
            reportListBody.innerHTML = html;
        },
        function(err) {
            showMsg("获取举报列表失败：" + err, true);
            reportListBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">获取举报数据失败</td></tr>';
        }
    );

    document.getElementById("reportListModal").style.display = "block";
    document.getElementById("modal-mask").style.display = "block";
}

// 28. 管理员：处理举报（标记为已处理）
function handleReport(reportId) {
    if (!confirm("确认将该举报标记为「已处理」吗？")) return;

    postRequest(
        "/file/report/handle",
        { report_id: reportId },
        function(res) {
            showMsg(res.msg);
            openReportListModal(); // 刷新举报列表
        },
        function(err) {
            showMsg("处理举报失败：" + err, true);
        }
    );
}

// 29. 物理删除文件（不可恢复）
function physicalDeleteFile(fileId) {
    if (!confirm("⚠️ 警告：该操作将彻底删除文件（数据库+本地文件），不可恢复！\n确认删除吗？")) {
        return;
    }

    postRequest(
        "/file/physical-delete",
        { file_id: fileId },
        function(res) {
            showMsg(res.msg);
            // 强制刷新所有列表
            loadMyFiles('', '', '', ''); // 刷新我的文件列表
            loadPublicFiles('', ''); // 刷新大厅列表
        },
        function(err) {
            showMsg(`删除失败：${err}`, true);
        }
    );
}

// 30. 恢复下架文件
function restoreFile(fileId) {
    if (!confirm("确认将该文件恢复上架吗？")) return;

    postRequest(
        "/file/restore",
        { file_id: fileId },
        function(res) {
            showMsg(res.msg);
            // 强制刷新我的文件列表
            loadMyFiles('', '', '', '');
        },
        function(err) {
            showMsg(`恢复失败：${err}`, true);
        }
    );
}

// 31. 管理员：更新用户角色（需后端接口支持）
function updateUserRole(userId, role) {
    if (!confirm(`确认将用户ID${userId}的角色修改为：${role === "0" ? "普通用户" : role === "1" ? "普通管理员" : "最高级管理员"}吗？`)) {
        return;
    }

    postRequest(
        "/user/update-role",
        { user_id: userId, role: parseInt(role) },
        function(res) {
            showMsg(res.msg);
            openUserListModal(); // 刷新用户列表
        },
        function(err) {
            showMsg(`修改角色失败：${err}`, true);
        }
    );
}

// ========== 合并后的页面加载逻辑（含「每次登录弹一次」公告） ==========
window.onload = function() {
    // ========== 1. 公告弹窗逻辑（优先执行） ==========
    const noticeModal = document.getElementById("notice-modal");
    const closeNoticeBtn = document.getElementById("close-notice");
    const confirmNoticeBtn = document.getElementById("confirm-notice");

    // 只有登录后的页面才显示公告弹窗
    const currentPage = window.location.pathname.split("/").pop();
    if (currentPage !== "login.html" && currentPage !== "register.html" && noticeModal) {
        // 关键：判断「本次登录是否已关闭公告」
        const hasClosedNoticeInThisLogin = localStorage.getItem("hasClosedNoticeInThisLogin");
        // 有登录token + 本次登录未关闭过公告 → 弹出
        if (localStorage.getItem("token") && !hasClosedNoticeInThisLogin) {
            noticeModal.style.display = "flex";
        }

        // 关闭弹窗函数（记录「本次登录已关闭」）
        function closeNoticeModal() {
            noticeModal.style.display = "none";
            localStorage.setItem("hasClosedNoticeInThisLogin", "1");
        }

        // 绑定关闭事件
        if (closeNoticeBtn) closeNoticeBtn.onclick = closeNoticeModal;
        if (confirmNoticeBtn) confirmNoticeBtn.onclick = closeNoticeModal;

        // 点击遮罩层关闭
        noticeModal.onclick = function(e) {
            if (e.target === noticeModal) closeNoticeModal();
        };
    }

    // ========== 2. 原有页面加载逻辑 ==========
    if (currentPage !== "login.html" && currentPage !== "register.html") {
        if (!checkLogin()) return;

        // 显示用户名
        if (document.getElementById("username")) {
            const username = localStorage.getItem("username");
            if (username) {
                document.getElementById("username").textContent = `欢迎回来，${username}`;
            }
        }

        // 初始化大厅文件列表（强制清空参数）
        if (document.getElementById("file-container")) {
            loadPublicFiles('', '');
        }

        // 获取用户信息（角色/封禁状态）
        getUserInfo();

        // 侧边栏模块切换（仅绑定一次）【核心修改：强制刷新我的文件】
        if (!window.sidebarEventBinded) {
            document.querySelectorAll('.menu-item[data-module]').forEach(item => {
                item.addEventListener('click', function() {
                    document.querySelectorAll('.menu-item').forEach(li => li.classList.remove('active'));
                    this.classList.add('active');

                    const targetModule = this.getAttribute('data-module');
                    document.querySelectorAll('.content-module').forEach(module => {
                        module.classList.remove('active');
                    });
                    document.getElementById(targetModule).classList.add('active');

                    const titleMap = {
                        'file-list-module': '公开文件大厅',
                        'upload-module': '上传作业/文档',
                        'search-module': '搜索公开文件',
                        'my-files-module': '我的文件空间',
                        'ranking-module': '上传/下载排行榜' // 新增：排行榜标题
                    };
                    document.getElementById('module-title').textContent = titleMap[targetModule] || targetModule;

                    // 核心修改：强制清空参数，获取最新数据
                    if (targetModule === 'file-list-module') {
                        loadPublicFiles('', '');
                    } else if (targetModule === 'my-files-module') {
                        loadMyFiles('', '', '', ''); // 传空参数，强制查全部最新数据
                    }
                });
            });
            window.sidebarEventBinded = true;
        }

        // 额外：页面加载完成后，强制刷新我的文件（防止缓存）
        if (document.getElementById("my-file-container")) {
            setTimeout(() => {
                loadMyFiles('', '', '', '');
            }, 300);
        }
    }
};

// ========== 新增：适配排行榜/可视化的辅助函数 ==========
// 加载排行榜数据（复用getRequest）
function loadRanking(type) {
    getRequest(
        "/stats/rankings",
        { type: type },
        function(res) {
            const rankingContent = document.getElementById('ranking-content');
            if (res.code === 200 && res.data.length > 0) {
                rankingContent.innerHTML = `
                    <table class="ranking-table">
                        <thead>
                            <tr>
                                <th>排名</th>
                                <th>用户名</th>
                                <th>${type === 'upload' ? '上传数量' : '下载数量'}</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${res.data.map(item => `
                                <tr>
                                    <td>${item.rank}</td>
                                    <td>${item.username}</td>
                                    <td>${item.count}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                `;
            } else {
                rankingContent.innerHTML = `<div class="no-data">暂无${type === 'upload' ? '上传' : '下载'}数据</div>`;
            }
        },
        function(err) {
            showMsg("加载排行榜失败：" + err, true);
            document.getElementById('ranking-content').innerHTML = '<div class="no-data">加载失败</div>';
        }
    );
}

// 加载个人活动日志
function loadMyLogs(year, month, day) {
    const params = {};
    if (year) params.year = year;
    if (month) params.month = month;
    if (day) params.day = day;

    getRequest(
        "/stats/my-logs",
        params,
        function(res) {
            const logList = document.getElementById('my-logs-list');
            if (res.code === 200 && res.data.length > 0) {
                logList.innerHTML = res.data.map(log => `
                    <div class="log-item">
                        <strong>${log.operation_type}</strong>
                        <div class="content">${log.operation_content}</div>
                        <div class="time">${log.operation_time} | ${log.file_name}</div>
                    </div>
                `).join('');
            } else {
                logList.innerHTML = '<div class="no-data">暂无操作日志</div>';
            }
        },
        function(err) {
            showMsg("加载日志失败：" + err, true);
            document.getElementById('my-logs-list').innerHTML = '<div class="no-data">加载日志失败</div>';
        }
    );
}

// 加载可视化数据（适配ECharts）
function loadVisualData(startDate, endDate, dimension, type) {
    if (!startDate || !endDate) {
        showMsg("请选择开始和结束日期", true);
        return;
    }

    getRequest(
        "/stats/visualization",
        {
            start_date: startDate,
            end_date: endDate,
            dimension: dimension,
            type: type
        },
        function(res) {
            if (res.code === 200 && res.data.length > 0) {
                return res.data; // 返回数据给hall.html的ECharts渲染
            } else {
                showMsg("暂无统计数据", false);
                return [];
            }
        },
        function(err) {
            showMsg("加载统计数据失败：" + err, true);
            return [];
        }
    );
}