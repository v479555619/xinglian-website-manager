// ==================== 全局禁用输入框自动填充 ====================
// 现代浏览器常忽略 autocomplete="off"，因此采用多重策略：
// 1. form 元素设置 autocomplete="off"
// 2. 输入框使用 autocomplete="new-password"（Chrome 会放弃历史/密码自动提示）
// 3. 给文本输入框临时添加 readonly，focus 时移除，阻止自动聚焦填充
function disableAutocomplete(root) {
    var k, el, type;
    var forms = root.querySelectorAll('form');
    for (k = 0; k < forms.length; k++) {
        forms[k].setAttribute('autocomplete', 'off');
    }

    var els = root.querySelectorAll('input, textarea');
    for (k = 0; k < els.length; k++) {
        el = els[k];
        // 跳过锁屏密码框，不干扰锁屏功能
        if (el.id === 'lockPasswordInput') continue;
        if (el.getAttribute('data-autocomplete-locked') === '1') continue;
        el.setAttribute('data-autocomplete-locked', '1');

        type = (el.type || 'text').toLowerCase();
        if (type === 'password' || type === 'text' || type === 'search' || type === 'url' || type === 'email' || type === 'tel') {
            // Chrome 对普通文本框会忽略 off，new-password 能更可靠地阻止历史下拉
            el.setAttribute('autocomplete', 'new-password');
            // 初始 readonly，聚焦后恢复可编辑，这是阻止自动填充的常用技巧
            if (!el.hasAttribute('readonly') && !el.disabled) {
                el.setAttribute('readonly', 'readonly');
                var unlock = function(e) { e.target.removeAttribute('readonly'); };
                el.addEventListener('focus', unlock);
                el.addEventListener('mousedown', unlock);
                el.addEventListener('touchstart', unlock, { passive: true });
            }
        } else if (type !== 'hidden' && type !== 'submit' && type !== 'button' && type !== 'reset' && type !== 'image') {
            el.setAttribute('autocomplete', 'off');
        }

        el.setAttribute('autocapitalize', 'off');
        el.setAttribute('autocorrect', 'off');
        el.setAttribute('spellcheck', 'false');
    }
}

// 页面加载时处理已有元素
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
        disableAutocomplete(document);
    });
} else {
    disableAutocomplete(document);
}

// 监听后续动态插入的元素（模态框等）
var _autoFillObserver = new MutationObserver(function(mutations) {
    var i, j, added, node;
    for (i = 0; i < mutations.length; i++) {
        added = mutations[i].addedNodes;
        for (j = 0; j < added.length; j++) {
            node = added[j];
            if (node.nodeType === 1) {
                if (node.tagName === 'FORM' || node.tagName === 'INPUT' || node.tagName === 'TEXTAREA') {
                    disableAutocomplete(document);
                } else if (node.querySelectorAll) {
                    disableAutocomplete(node);
                }
            }
        }
    }
});
if (document.body) {
    _autoFillObserver.observe(document.body, { childList: true, subtree: true });
} else {
    document.addEventListener('DOMContentLoaded', function() {
        _autoFillObserver.observe(document.body, { childList: true, subtree: true });
    });
}

// ==================== Toast 通知 ====================
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    const icons = {
        success: 'fa-circle-check',
        error: 'fa-circle-xmark',
        warning: 'fa-circle-exclamation',
        info: 'fa-circle-info',
    };

    toast.innerHTML = `
        <i class="fas ${icons[type] || icons.info} toast-icon"></i>
        <span class="toast-message">${message}</span>
    `;

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'slideInRight 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

// ==================== 通用 API 调用 ====================
async function apiCall(url, method = 'GET', data = null) {
    try {
        const options = {
            method,
            headers: { 'Content-Type': 'application/json' },
        };
        if (data) options.body = JSON.stringify(data);

        const res = await fetch(url, options);
        // 401 未授权 → 触发锁屏
        if (res.status === 401) {
            lockSystem();
            return null;
        }
        const result = await res.json();
        return result;
    } catch (e) {
        showToast('网络请求失败：' + e.message, 'error');
        return null;
    }
}

// ==================== 安全锁屏 ====================
const LOCK_TIMEOUT = 30 * 60 * 1000; // 30分钟
const LOCK_CHECK_INTERVAL = 10 * 1000; // 每10秒检查一次
let lastActivityTime = Date.now();
let isLocked = false;
let lockCheckTimer = null;

// 记录用户活动时间（节流，避免 mousemove 高频调用）
let _lastActivityUpdate = 0;
function recordActivity() {
    if (isLocked) return;
    var now = Date.now();
    // 节流：至少500ms才更新一次，减少性能开销
    if (now - _lastActivityUpdate < 500) return;
    _lastActivityUpdate = now;
    lastActivityTime = now;
}

// 定时检查是否超时
function checkLockTimeout() {
    if (isLocked) return;
    var idle = Date.now() - lastActivityTime;
    if (idle >= LOCK_TIMEOUT) {
        lockSystem();
    }
}

// 锁定系统
function lockSystem() {
    if (isLocked) return;
    isLocked = true;
    if (lockCheckTimer) { clearInterval(lockCheckTimer); lockCheckTimer = null; }

    // 后台清除会话
    fetch('/api/auth/logout', { method: 'POST', headers: { 'Content-Type': 'application/json' } })
        .catch(() => {});

    const overlay = document.getElementById('lockOverlay');
    if (overlay) {
        overlay.style.display = 'flex';
        var lockCanvas = document.getElementById('lockCanvas');
        if (lockCanvas) lockCanvas.style.display = 'block';
        const pwdInput = document.getElementById('lockPasswordInput');
        if (pwdInput) {
            pwdInput.value = '';
            // 延迟聚焦，等 display 生效
            setTimeout(function() { pwdInput.focus(); }, 50);
        }
        const errEl = document.getElementById('lockError');
        if (errEl) errEl.classList.remove('show');
        if (typeof startLockAnimation === 'function') startLockAnimation();
    }
}

// 解锁系统
async function unlockSystem() {
    const pwdInput = document.getElementById('lockPasswordInput');
    const errEl = document.getElementById('lockError');
    const btn = document.getElementById('lockUnlockBtn');
    if (!pwdInput || !btn) return;

    const password = pwdInput.value;
    if (!password) {
        if (errEl) {
            errEl.textContent = '请输入安全密码';
            errEl.classList.add('show');
        }
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner" style="width:16px;height:16px;border:2px solid rgba(255,255,255,0.3);border-top-color:#fff;border-radius:50%;animation:spin 0.6s linear infinite;"></span> 验证中...';
    if (errEl) errEl.classList.remove('show');
    pwdInput.classList.remove('error');

    try {
        const res = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ password })
        });
        const data = await res.json();

        if (data.success) {
            isLocked = false;
            const overlay = document.getElementById('lockOverlay');
            if (overlay) overlay.style.display = 'none';
            var lockCanvas = document.getElementById('lockCanvas');
            if (lockCanvas) lockCanvas.style.display = 'none';
            if (typeof stopLockAnimation === 'function') stopLockAnimation();
            // 重置活动时间，启动新一轮检测
            lastActivityTime = Date.now();
            if (lockCheckTimer) clearInterval(lockCheckTimer);
            lockCheckTimer = setInterval(checkLockTimeout, LOCK_CHECK_INTERVAL);
            showToast('系统已解锁', 'success');
        } else {
            if (errEl) {
                errEl.textContent = data.message || '密码错误';
                errEl.classList.add('show');
            }
            pwdInput.classList.add('error');
            pwdInput.value = '';
            pwdInput.focus();
        }
    } catch (err) {
        if (errEl) {
            errEl.textContent = '网络错误，请重试';
            errEl.classList.add('show');
        }
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-unlock"></i> 解锁';
    }
}

// 初始化锁屏系统
function initLockSystem() {
    // 监听用户活动
    ['click', 'keydown', 'mousemove', 'scroll', 'touchstart'].forEach(evt => {
        document.addEventListener(evt, recordActivity, { passive: true });
    });

    // 页面从后台切回前台时立即检查
    document.addEventListener('visibilitychange', function() {
        if (!document.hidden && !isLocked) {
            checkLockTimeout();
        }
    });

    // 锁屏按钮事件
    const unlockBtn = document.getElementById('lockUnlockBtn');
    if (unlockBtn) {
        unlockBtn.addEventListener('click', unlockSystem);
    }

    const pwdInput = document.getElementById('lockPasswordInput');
    if (pwdInput) {
        pwdInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') unlockSystem();
        });
    }

    const togglePwd = document.getElementById('lockTogglePwd');
    if (togglePwd) {
        togglePwd.addEventListener('click', function() {
            const input = document.getElementById('lockPasswordInput');
            if (input.type === 'password') {
                input.type = 'text';
                togglePwd.classList.remove('fa-eye-slash');
                togglePwd.classList.add('fa-eye');
            } else {
                input.type = 'password';
                togglePwd.classList.remove('fa-eye');
                togglePwd.classList.add('fa-eye-slash');
            }
        });
    }

    // 启动定时轮询检查
    lastActivityTime = Date.now();
    lockCheckTimer = setInterval(checkLockTimeout, LOCK_CHECK_INTERVAL);
}

// 页面加载完成后初始化锁屏
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initLockSystem);
} else {
    initLockSystem();
}

// ==================== 客户管理 ====================
let editingCustomerId = null;

function showCustomerModal(id = null) {
    editingCustomerId = id;
    const modal = document.getElementById('modalContainer');

    if (id) {
        // 编辑模式 - 获取客户信息
        fetch('/customers')
            .then(res => res.text())
            .then(html => {
                // 从页面表格中获取数据
                const rows = document.querySelectorAll('.data-table tbody tr');
                let customerData = null;
                rows.forEach(row => {
                    const editBtn = row.querySelector('.edit-btn');
                    if (editBtn && editBtn.getAttribute('onclick').includes(`showCustomerModal(${id})`)) {
                        const cells = row.querySelectorAll('td');
                        customerData = {
                            name: cells[0].querySelector('strong')?.textContent || '',
                            website_url: cells[1].querySelector('a')?.textContent.trim() || '',
                            hosting_platform: cells[2].textContent.trim() || '',
                            contact_value: cells[3].querySelector('.contact-tag')?.textContent.trim() || '',
                            maintenance_expiry: '',
                            notes: cells[0].querySelector('.row-notes')?.textContent || '',
                        };
                        // 获取联系方式类型
                        const contactTag = cells[3].querySelector('.contact-tag');
                        if (contactTag) {
                            if (contactTag.classList.contains('wechat')) customerData.contact_type = 'wechat';
                            else if (contactTag.classList.contains('wangwang')) customerData.contact_type = 'wangwang';
                            else if (contactTag.classList.contains('qq')) customerData.contact_type = 'qq';
                            else if (contactTag.classList.contains('phone')) customerData.contact_type = 'phone';
                        }
                        // 获取到期日期
                        const dateText = cells[4].querySelector('.date-text');
                        if (dateText) customerData.maintenance_expiry = dateText.textContent.trim();
                    }
                });

                renderCustomerModal(customerData);
            });
    } else {
        renderCustomerModal(null);
    }
}

function renderCustomerModal(data) {
    const modal = document.getElementById('modalContainer');
    const isEdit = !!data;

    modal.innerHTML = `
        <div class="modal-overlay" onclick="closeModal(event)">
            <div class="modal" onclick="event.stopPropagation()">
                <div class="modal-header">
                    <h2 class="modal-title">${isEdit ? '编辑客户' : '添加客户'}</h2>
                    <button class="modal-close" onclick="closeModal()"><i class="fas fa-times"></i></button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label class="form-label">客户名称 <span style="color:var(--color-red);">*</span></label>
                        <input type="text" class="form-input" id="m_name" value="${data?.name || ''}" placeholder="例如：张三科技有限公司">
                    </div>
                    <div class="form-group">
                        <label class="form-label">网站地址 <span style="color:var(--color-red);">*</span></label>
                        <input type="text" class="form-input" id="m_url" value="${data?.website_url || ''}" placeholder="例如：https://www.example.com">
                        <div class="form-hint">系统将监控此网站的TDK和跳转情况</div>
                    </div>
                    <div class="form-group">
                        <label class="form-label">主机平台</label>
                        <input type="text" class="form-input" id="m_platform" value="${data?.hosting_platform || ''}" placeholder="例如：阿里云/腾讯云/宝塔面板">
                    </div>
                    <div class="form-row">
                        <div class="form-group">
                            <label class="form-label">联系方式类型</label>
                            <select class="form-input" id="m_contact_type">
                                <option value="wechat" ${data?.contact_type === 'wechat' ? 'selected' : ''}>微信</option>
                                <option value="wangwang" ${data?.contact_type === 'wangwang' ? 'selected' : ''}>旺旺</option>
                                <option value="qq" ${data?.contact_type === 'qq' ? 'selected' : ''}>QQ</option>
                                <option value="phone" ${data?.contact_type === 'phone' ? 'selected' : ''}>电话</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label class="form-label">联系方式</label>
                            <input type="text" class="form-input" id="m_contact_value" value="${data?.contact_value || ''}" placeholder="微信号/旺旺号/QQ号/手机号">
                        </div>
                    </div>
                    <div class="form-group">
                        <label class="form-label">维护到期日期</label>
                        <input type="date" class="form-input" id="m_expiry" value="${data?.maintenance_expiry || ''}">
                        <div class="form-hint">按年维护到期日，系统提前30天提醒</div>
                    </div>
                    <div class="form-group">
                        <label class="form-label">备注</label>
                        <textarea class="form-textarea" id="m_notes" rows="3" placeholder="可填写客户的其他信息...">${data?.notes || ''}</textarea>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="closeModal()">取消</button>
                    <button class="btn btn-primary" onclick="saveCustomer()">
                        <i class="fas fa-save"></i> ${isEdit ? '保存修改' : '添加客户'}
                    </button>
                </div>
            </div>
        </div>
    `;
}

function closeModal(event) {
    if (event && event.target !== event.currentTarget) return;
    document.getElementById('modalContainer').innerHTML = '';
    editingCustomerId = null;
}

async function saveCustomer() {
    const name = document.getElementById('m_name').value.trim();
    const url = document.getElementById('m_url').value.trim();

    if (!name) { showToast('请输入客户名称', 'warning'); return; }
    if (!url) { showToast('请输入网站地址', 'warning'); return; }

    const data = {
        name,
        website_url: url,
        hosting_platform: document.getElementById('m_platform').value.trim(),
        contact_type: document.getElementById('m_contact_type').value,
        contact_value: document.getElementById('m_contact_value').value.trim(),
        maintenance_expiry: document.getElementById('m_expiry').value,
        notes: document.getElementById('m_notes').value.trim(),
    };

    const btn = event?.target || document.querySelector('.modal-footer .btn-primary');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<span class="loading-spinner"></span> 保存中...';
    btn.disabled = true;

    let result;
    if (editingCustomerId) {
        result = await apiCall(`/api/customers/${editingCustomerId}`, 'PUT', data);
    } else {
        result = await apiCall('/api/customers', 'POST', data);
    }

    btn.innerHTML = originalHTML;
    btn.disabled = false;

    if (result && result.success) {
        showToast(result.message, 'success');
        closeModal();
        setTimeout(() => location.reload(), 800);
    } else {
        showToast(result?.message || '操作失败', 'error');
    }
}

async function deleteCustomer(id, name) {
    if (!confirm(`确定要删除客户"${name}"吗？\n\n删除后该客户的所有检测记录也将一并删除，此操作不可撤销。`)) return;

    const result = await apiCall(`/api/customers/${id}`, 'DELETE');
    if (result && result.success) {
        showToast(result.message, 'success');
        setTimeout(() => location.reload(), 800);
    } else {
        showToast(result?.message || '删除失败', 'error');
    }
}

// ==================== 网站检测 ====================
async function checkSingle(id, name) {
    showToast(`正在检测 ${name} 的网站...`, 'info');

    const result = await apiCall(`/api/check/${id}`, 'POST');
    if (result && result.success) {
        const r = result.result;
        if (r.status === 'ok') {
            showToast(`${name} 网站正常`, 'success');
        } else if (r.status === 'warning') {
            showToast(`${name} 网站存在警告：${r.issues.join('; ')}`, 'warning');
        } else {
            showToast(`${name} 网站异常：${r.issues.join('; ')}`, 'error');
        }
        setTimeout(() => location.reload(), 2000);
    } else {
        showToast(result?.message || '检测失败', 'error');
    }
}

async function checkAllWebsites() {
    const result = await apiCall('/api/check_all', 'POST');
    if (result && result.success) {
        showToast('批量检测已启动，请稍候...', 'info');
        startCheckPolling();
    } else {
        showToast(result?.message || '启动检测失败', 'warning');
    }
}

function startCheckPolling() {
    let timer = setInterval(async () => {
        try {
            const res = await fetch('/api/check_status');
            const data = await res.json();
            if (!data.in_progress) {
                clearInterval(timer);
                showToast('全部检测完成', 'success');
                setTimeout(() => location.reload(), 1000);
            }
        } catch (e) {}
    }, 3000);
}

// ==================== 检测详情 ====================
async function showCheckDetail(resultId) {
    const result = await apiCall(`/api/check_detail/${resultId}`);
    if (!result || !result.success) {
        showToast('获取详情失败', 'error');
        return;
    }

    const r = result.result;
    const modal = document.getElementById('modalContainer');

    const statusBadge = r.status === 'ok'
        ? '<span class="badge badge-success"><i class="fas fa-circle-check"></i> 正常</span>'
        : r.status === 'warning'
        ? '<span class="badge badge-warning"><i class="fas fa-circle-exclamation"></i> 警告</span>'
        : '<span class="badge badge-error"><i class="fas fa-circle-xmark"></i> 异常</span>';

    const issuesHtml = r.issues && r.issues.length > 0
        ? `<ul class="detail-issues">${r.issues.map(i => `<li>${i}</li>`).join('')}</ul>`
        : '<div class="detail-content" style="color:var(--color-green);">未发现问题</div>';

    const violationHtml = r.violation_keywords && r.violation_keywords.length > 0
        ? r.violation_keywords.map(k => `<span class="violation-tag">${k}</span>`).join(' ')
        : '<span class="text-muted">无</span>';

    modal.innerHTML = `
        <div class="modal-overlay" onclick="closeModal(event)">
            <div class="modal" style="max-width:640px;" onclick="event.stopPropagation()">
                <div class="modal-header">
                    <h2 class="modal-title">检测详情</h2>
                    <button class="modal-close" onclick="closeModal()"><i class="fas fa-times"></i></button>
                </div>
                <div class="modal-body">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:20px;">
                        <div>
                            <div style="font-size:18px;font-weight:700;">${r.customer_name}</div>
                            <div style="font-size:13px;color:var(--text-muted);margin-top:2px;">${r.website_url}</div>
                        </div>
                        ${statusBadge}
                    </div>

                    <div class="detail-section">
                        <div class="detail-section-title">检测时间</div>
                        <div class="detail-content">${r.check_time}</div>
                    </div>

                    <div class="detail-section">
                        <div class="detail-section-title">网站标题 (Title)</div>
                        <div class="detail-content">${r.title || '<span class="text-muted">未获取到标题</span>'}</div>
                    </div>

                    <div class="detail-section">
                        <div class="detail-section-title">网站描述 (Description)</div>
                        <div class="detail-content">${r.description || '<span class="text-muted">未获取到描述</span>'}</div>
                    </div>

                    <div class="detail-section">
                        <div class="detail-section-title">关键词 (Keywords)</div>
                        <div class="detail-content">${r.keywords || '<span class="text-muted">未获取到关键词</span>'}</div>
                    </div>

                    <div class="detail-section">
                        <div class="detail-section-title">跳转检测</div>
                        <div class="detail-content">
                            ${r.has_redirect
                                ? `<span class="badge badge-warning"><i class="fas fa-arrow-right-arrow-left"></i> ${r.redirect_type}</span><br><br>跳转目标：<a href="${r.redirect_to}" target="_blank" style="color:var(--color-cyan);">${r.redirect_to}</a>`
                                : '<span style="color:var(--color-green);"><i class="fas fa-check"></i> 未检测到跳转</span>'}
                        </div>
                    </div>

                    <div class="detail-section">
                        <div class="detail-section-title">违规关键词</div>
                        <div class="detail-content">${violationHtml}</div>
                    </div>

                    <div class="form-row">
                        <div class="detail-section">
                            <div class="detail-section-title">HTTP状态码</div>
                            <div class="detail-content">${r.http_status || '-'}</div>
                        </div>
                        <div class="detail-section">
                            <div class="detail-section-title">响应时间</div>
                            <div class="detail-content">${r.response_time ? r.response_time + 's' : '-'}</div>
                        </div>
                    </div>

                    <div class="detail-section">
                        <div class="detail-section-title">最终URL</div>
                        <div class="detail-content">${r.final_url || '<span class="text-muted">-</span>'}</div>
                    </div>

                    ${r.error_message ? `
                    <div class="detail-section">
                        <div class="detail-section-title">错误信息</div>
                        <div class="detail-content" style="color:var(--color-red);">${r.error_message}</div>
                    </div>
                    ` : ''}

                    <div class="detail-section">
                        <div class="detail-section-title">发现问题</div>
                        ${issuesHtml}
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="closeModal()">关闭</button>
                </div>
            </div>
        </div>
    `;
}

// ==================== 过滤器 ====================
function filterResults(status) {
    document.querySelectorAll('.filter-tab').forEach(t => t.classList.remove('active'));
    event.target.closest('.filter-tab').classList.add('active');

    const rows = document.querySelectorAll('#resultsTable tbody tr');
    rows.forEach(row => {
        if (status === 'all' || row.dataset.status === status) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

// ==================== 设置页面 ====================
async function saveEmailSettings() {
    const data = {
        smtp_server: document.getElementById('smtp_server').value.trim(),
        smtp_port: document.getElementById('smtp_port').value,
        email: document.getElementById('email').value.trim(),
        email_password: document.getElementById('email_password').value.trim(),
        recipient: document.getElementById('recipient').value.trim(),
        use_ssl: document.getElementById('use_ssl').value,
        check_hour: document.getElementById('check_hour').value,
    };

    const result = await apiCall('/api/settings', 'POST', data);
    if (result && result.success) {
        showToast(result.message, 'success');
    } else {
        showToast(result?.message || '保存失败', 'error');
    }
}

async function saveKeywords() {
    const text = document.getElementById('keywordsTextarea').value;
    const keywords = text.split('\n').map(k => k.trim()).filter(k => k);

    const result = await apiCall('/api/settings/keywords', 'POST', { keywords });
    if (result && result.success) {
        showToast(result.message, 'success');
    } else {
        showToast(result?.message || '保存失败', 'error');
    }
}

async function testEmail() {
    const btn = event.target.closest('button');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<span class="loading-spinner"></span> 发送中...';
    btn.disabled = true;

    // 先保存当前配置
    await saveEmailSettings();

    const result = await apiCall('/api/test_email', 'POST');
    btn.innerHTML = originalHTML;
    btn.disabled = false;

    if (result && result.success) {
        showToast(result.message, 'success');
    } else {
        showToast(result?.message || '测试失败', 'error');
    }
}

// ==================== 修改密码 ====================
async function changePassword() {
    const oldPwd = document.getElementById('oldPassword').value;
    const newPwd = document.getElementById('newPassword').value;
    const confirmPwd = document.getElementById('confirmPassword').value;

    if (!oldPwd) { showToast('请输入原密码', 'warning'); return; }
    if (!newPwd) { showToast('请输入新密码', 'warning'); return; }
    if (newPwd.length < 4) { showToast('新密码至少4位', 'warning'); return; }
    if (newPwd !== confirmPwd) { showToast('两次输入的新密码不一致', 'warning'); return; }

    const result = await apiCall('/api/auth/change-password', 'POST', {
        old_password: oldPwd,
        new_password: newPwd
    });

    if (result && result.success) {
        showToast(result.message, 'success');
        document.getElementById('oldPassword').value = '';
        document.getElementById('newPassword').value = '';
        document.getElementById('confirmPassword').value = '';
    } else if (result) {
        showToast(result.message || '修改失败', 'error');
    }
}

// ==================== 键盘快捷键 ====================
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeModal();
    }
});

// ==================== WHOIS 查询 ====================

function quickQuery(url, name) {
    document.getElementById('whoisDomainInput').value = url;
    queryWhois();
}

async function queryWhois() {
    const input = document.getElementById('whoisDomainInput');
    const domain = input.value.trim();
    if (!domain) {
        showToast('请输入域名或网址', 'warning');
        input.focus();
        return;
    }

    const resultArea = document.getElementById('whoisResultArea');
    const btn = document.querySelector('.whois-search-btn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<span class="loading-spinner"></span> 查询中...';
    btn.disabled = true;

    // 显示加载状态
    resultArea.innerHTML = `
        <div class="card">
            <div class="card-body">
                <div class="whois-loading">
                    <div class="whois-loading-spinner"></div>
                    <p>正在查询 ${domain} 的WHOIS信息...</p>
                    <span class="whois-loading-hint">WHOIS查询通常需要3-10秒，请耐心等待</span>
                </div>
            </div>
        </div>
    `;

    const result = await apiCall('/api/whois', 'POST', { domain });

    btn.innerHTML = originalHTML;
    btn.disabled = false;

    if (!result) {
        resultArea.innerHTML = renderWhoisError('网络请求失败，请检查服务是否正常运行');
        return;
    }

    if (!result.success) {
        resultArea.innerHTML = renderWhoisError(result.message || '查询失败');
        return;
    }

    resultArea.innerHTML = renderWhoisResult(result);
}

function renderWhoisError(message) {
    return `
        <div class="card">
            <div class="card-body">
                <div class="whois-error-state">
                    <div class="whois-error-icon">
                        <i class="fas fa-circle-exclamation"></i>
                    </div>
                    <p class="whois-error-title">查询失败</p>
                    <span class="whois-error-desc">${message}</span>
                </div>
            </div>
        </div>
    `;
}

function renderWhoisResult(r) {
    // 到期状态标签
    let expiryBadge = '';
    if (r.expiry_status === 'expired') {
        expiryBadge = `<span class="whois-badge whois-badge-danger"><i class="fas fa-circle-xmark"></i> 已过期 ${Math.abs(r.days_until_expiry)} 天</span>`;
    } else if (r.expiry_status === 'expiring') {
        expiryBadge = `<span class="whois-badge whois-badge-warning"><i class="fas fa-clock"></i> ${r.days_until_expiry} 天后到期</span>`;
    } else if (r.expiry_status === 'active') {
        expiryBadge = `<span class="whois-badge whois-badge-success"><i class="fas fa-circle-check"></i> 剩余 ${r.days_until_expiry} 天</span>`;
    }

    // 域名年龄
    let ageText = '-';
    if (r.domain_age_years !== null && r.domain_age_years !== undefined) {
        ageText = `${r.domain_age_years} 年`;
        if (r.domain_age_days !== null) {
            ageText += ` <span class="whois-sub-text">(${r.domain_age_days} 天)</span>`;
        }
    }

    // DNS服务器列表
    let nameServersHtml = '<span class="whois-value-muted">未获取到</span>';
    if (r.name_servers) {
        const nsList = r.name_servers.split(',').map(s => s.trim()).filter(s => s);
        if (nsList.length > 0) {
            nameServersHtml = nsList.map(ns => `<span class="whois-ns-tag">${ns}</span>`).join('');
        }
    }

    // 域名状态列表
    let statusHtml = '<span class="whois-value-muted">未获取到</span>';
    if (r.status) {
        const statusList = r.status.split(',').map(s => s.trim()).filter(s => s);
        if (statusList.length > 0) {
            statusHtml = statusList.map(s => `<span class="whois-status-tag">${s}</span>`).join('');
        }
    }

    return `
        <div class="card whois-result-card">
            <div class="card-body">
                <!-- 域名标题 -->
                <div class="whois-result-header">
                    <div class="whois-domain-info">
                        <div class="whois-domain-icon"><i class="fas fa-globe"></i></div>
                        <div>
                            <h2 class="whois-domain-name">${r.domain_name || r.domain}</h2>
                            <span class="whois-domain-registrar">${r.registrar || '未知注册商'}</span>
                        </div>
                    </div>
                    ${expiryBadge}
                </div>

                <!-- 关键日期卡片 -->
                <div class="whois-date-cards">
                    <div class="whois-date-card whois-date-creation">
                        <div class="whois-date-icon"><i class="fas fa-flag"></i></div>
                        <div class="whois-date-content">
                            <span class="whois-date-label">注册日期</span>
                            <span class="whois-date-value">${r.creation_date || '-'}</span>
                        </div>
                    </div>
                    <div class="whois-date-card whois-date-expiry">
                        <div class="whois-date-icon"><i class="fas fa-hourglass-end"></i></div>
                        <div class="whois-date-content">
                            <span class="whois-date-label">到期日期</span>
                            <span class="whois-date-value">${r.expiration_date || '-'}</span>
                        </div>
                    </div>
                    <div class="whois-date-card whois-date-updated">
                        <div class="whois-date-icon"><i class="fas fa-rotate"></i></div>
                        <div class="whois-date-content">
                            <span class="whois-date-label">更新日期</span>
                            <span class="whois-date-value">${r.updated_date || '-'}</span>
                        </div>
                    </div>
                    <div class="whois-date-card whois-date-age">
                        <div class="whois-date-icon"><i class="fas fa-calendar-day"></i></div>
                        <div class="whois-date-content">
                            <span class="whois-date-label">域名年龄</span>
                            <span class="whois-date-value">${ageText}</span>
                        </div>
                    </div>
                </div>

                <!-- 详细信息网格 -->
                <div class="whois-detail-grid">
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-building"></i> 注册商</span>
                        <span class="whois-detail-value">${r.registrar || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-user"></i> 注册人</span>
                        <span class="whois-detail-value">${r.registrant_name || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-sitemap"></i> 注册机构</span>
                        <span class="whois-detail-value">${r.registrant_organization || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-flag"></i> 国家/地区</span>
                        <span class="whois-detail-value">${r.registrant_country || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-map-marker-alt"></i> 省/州</span>
                        <span class="whois-detail-value">${r.registrant_state || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-city"></i> 城市</span>
                        <span class="whois-detail-value">${r.registrant_city || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-envelope"></i> 联系邮箱</span>
                        <span class="whois-detail-value">${r.registrant_email || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-server"></i> WHOIS服务器</span>
                        <span class="whois-detail-value">${r.whois_server || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                    <div class="whois-detail-item">
                        <span class="whois-detail-label"><i class="fas fa-shield-halved"></i> DNSSEC</span>
                        <span class="whois-detail-value">${r.dnssec || '<span class="whois-value-muted">未获取到</span>'}</span>
                    </div>
                </div>

                <!-- DNS服务器 -->
                <div class="whois-section">
                    <div class="whois-section-title"><i class="fas fa-dns"></i> DNS域名服务器</div>
                    <div class="whois-tags-wrap">${nameServersHtml}</div>
                </div>

                <!-- 域名状态 -->
                <div class="whois-section">
                    <div class="whois-section-title"><i class="fas fa-circle-info"></i> 域名状态</div>
                    <div class="whois-tags-wrap">${statusHtml}</div>
                </div>
            </div>
        </div>
    `;
}

// ==================== 备忘录 ====================

let memoSearchTimer = null;
let memoCurrentCategory = '';
let memoAllList = [];

// 分类图标映射
const MEMO_CATEGORY_ICONS = {
    '技术方案': 'fa-code',
    '运营策略': 'fa-chart-line',
    '客户沟通': 'fa-comments',
    '问题解决': 'fa-wrench',
    '其他': 'fa-ellipsis',
};

// 分类颜色映射
const MEMO_CATEGORY_COLORS = {
    '技术方案': 'cyan',
    '运营策略': 'green',
    '客户沟通': 'purple',
    '问题解决': 'amber',
    '其他': 'blue',
};

async function loadMemos() {
    const keyword = document.getElementById('memoSearchInput')?.value.trim() || '';
    let url = '/api/memos?';
    if (keyword) url += `q=${encodeURIComponent(keyword)}&`;
    if (memoCurrentCategory) url += `category=${encodeURIComponent(memoCurrentCategory)}&`;

    const result = await apiCall(url);
    if (result && result.success) {
        memoAllList = result.memos;
        renderMemos(memoAllList);
    } else {
        document.getElementById('memoListArea').innerHTML = renderMemoEmpty('加载失败');
    }
}

function debounceSearch() {
    clearTimeout(memoSearchTimer);
    memoSearchTimer = setTimeout(loadMemos, 300);
}

function filterByCategory(cat) {
    memoCurrentCategory = cat;
    document.querySelectorAll('.memo-filter-tab').forEach(t => {
        t.classList.toggle('active', t.dataset.cat === cat);
    });
    loadMemos();
}

function renderMemos(memos) {
    const area = document.getElementById('memoListArea');

    if (!memos || memos.length === 0) {
        area.innerHTML = renderMemoEmpty();
        return;
    }

    area.innerHTML = `<div class="memo-grid">${memos.map(m => renderMemoCard(m)).join('')}</div>`;
}

function renderMemoEmpty(msg) {
    return `
        <div class="card">
            <div class="card-body">
                <div class="memo-empty-state">
                    <div class="memo-empty-icon"><i class="fas fa-bookmark"></i></div>
                    <p class="memo-empty-title">${msg || '暂无备忘录'}</p>
                    <span class="memo-empty-desc">点击右上角"新建备忘"保存你的方案</span>
                </div>
            </div>
        </div>
    `;
}

function renderMemoCard(m) {
    const catIcon = MEMO_CATEGORY_ICONS[m.category] || 'fa-tag';
    const catColor = MEMO_CATEGORY_COLORS[m.category] || 'cyan';

    const tagsHtml = (m.tags || []).map(t =>
        `<span class="memo-tag"><i class="fas fa-hashtag"></i>${t}</span>`
    ).join('');

    // 内容预览（截断）
    const preview = m.content.length > 200
        ? m.content.substring(0, 200) + '...'
        : m.content;

    // 将换行转为 <br>
    const previewHtml = preview.replace(/\n/g, '<br>');

    const pinBtn = m.is_pinned
        ? `<button class="memo-card-action pinned" onclick="togglePin(${m.id})" title="取消置顶"><i class="fas fa-thumbtack"></i></button>`
        : `<button class="memo-card-action" onclick="togglePin(${m.id})" title="置顶"><i class="fas fa-thumbtack"></i></button>`;

    return `
        <div class="memo-card ${m.is_pinned ? 'pinned' : ''}">
            <div class="memo-card-pin-indicator"></div>
            <div class="memo-card-header">
                <div class="memo-card-cat memo-cat-${catColor}">
                    <i class="fas ${catIcon}"></i> ${m.category || '未分类'}
                </div>
                <div class="memo-card-actions">
                    ${pinBtn}
                    <button class="memo-card-action" onclick="showMemoModal(${m.id})" title="编辑"><i class="fas fa-pen"></i></button>
                    <button class="memo-card-action delete" onclick="deleteMemo(${m.id}, '${m.title.replace(/'/g, "\\'")}')" title="删除"><i class="fas fa-trash"></i></button>
                </div>
            </div>
            <h3 class="memo-card-title" onclick="showMemoDetail(${m.id})">${escapeHtml(m.title)}</h3>
            <div class="memo-card-content" onclick="showMemoDetail(${m.id})">${escapeHtml(preview)}</div>
            ${tagsHtml ? `<div class="memo-card-tags">${tagsHtml}</div>` : ''}
            <div class="memo-card-footer">
                <span class="memo-card-date"><i class="far fa-clock"></i> ${m.updated_at}</span>
            </div>
        </div>
    `;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

async function togglePin(id) {
    const result = await apiCall(`/api/memos/${id}/pin`, 'POST');
    if (result && result.success) {
        showToast(result.is_pinned ? '已置顶' : '已取消置顶', 'success');
        loadMemos();
    }
}

let editingMemoId = null;

async function showMemoModal(id = null) {
    editingMemoId = id;
    const modal = document.getElementById('modalContainer');

    let memoData = null;
    if (id) {
        // 从已加载的列表中查找
        memoData = memoAllList.find(m => m.id === id);
    }

    const tagsStr = memoData ? (memoData.tags || []).join(', ') : '';

    modal.innerHTML = `
        <div class="modal-overlay" onclick="closeModal(event)">
            <div class="modal" style="max-width:680px;" onclick="event.stopPropagation()">
                <div class="modal-header">
                    <h2 class="modal-title">${id ? '编辑备忘' : '新建备忘'}</h2>
                    <button class="modal-close" onclick="closeModal()"><i class="fas fa-times"></i></button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label class="form-label">标题 <span style="color:var(--color-red);">*</span></label>
                        <input type="text" class="form-input" id="m_memo_title" value="${memoData ? escapeHtml(memoData.title) : ''}" placeholder="简要概括方案标题">
                    </div>
                    <div class="form-row">
                        <div class="form-group">
                            <label class="form-label">分类</label>
                            <select class="form-input" id="m_memo_category">
                                <option value="" ${!memoData?.category ? 'selected' : ''}>未分类</option>
                                <option value="技术方案" ${memoData?.category === '技术方案' ? 'selected' : ''}>技术方案</option>
                                <option value="运营策略" ${memoData?.category === '运营策略' ? 'selected' : ''}>运营策略</option>
                                <option value="客户沟通" ${memoData?.category === '客户沟通' ? 'selected' : ''}>客户沟通</option>
                                <option value="问题解决" ${memoData?.category === '问题解决' ? 'selected' : ''}>问题解决</option>
                                <option value="其他" ${memoData?.category === '其他' ? 'selected' : ''}>其他</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label class="form-label">标签</label>
                            <input type="text" class="form-input" id="m_memo_tags" value="${tagsStr}" placeholder="多个标签用逗号分隔">
                        </div>
                    </div>
                    <div class="form-group">
                        <label class="form-label">内容 <span style="color:var(--color-red);">*</span></label>
                        <textarea class="form-textarea" id="m_memo_content" rows="12" placeholder="详细记录方案内容、步骤、思路...">${memoData ? escapeHtml(memoData.content) : ''}</textarea>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="closeModal()">取消</button>
                    <button class="btn btn-primary" onclick="saveMemo()">
                        <i class="fas fa-save"></i> ${id ? '保存修改' : '保存备忘'}
                    </button>
                </div>
            </div>
        </div>
    `;
}

async function saveMemo() {
    const title = document.getElementById('m_memo_title').value.trim();
    const content = document.getElementById('m_memo_content').value.trim();

    if (!title) { showToast('请输入标题', 'warning'); return; }
    if (!content) { showToast('请输入内容', 'warning'); return; }

    const tagsStr = document.getElementById('m_memo_tags').value.trim();
    const tags = tagsStr ? tagsStr.split(',').map(t => t.trim()).filter(t => t) : [];

    const data = {
        title,
        content,
        category: document.getElementById('m_memo_category').value,
        tags,
    };

    const btn = event?.target || document.querySelector('.modal-footer .btn-primary');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<span class="loading-spinner"></span> 保存中...';
    btn.disabled = true;

    let result;
    if (editingMemoId) {
        result = await apiCall(`/api/memos/${editingMemoId}`, 'PUT', data);
    } else {
        result = await apiCall('/api/memos', 'POST', data);
    }

    btn.innerHTML = originalHTML;
    btn.disabled = false;

    if (result && result.success) {
        showToast(result.message, 'success');
        closeModal();
        loadMemos();
    } else {
        showToast(result?.message || '保存失败', 'error');
    }
}

async function deleteMemo(id, title) {
    if (!confirm(`确定要删除备忘录"${title}"吗？\n\n此操作不可撤销。`)) return;
    const result = await apiCall(`/api/memos/${id}`, 'DELETE');
    if (result && result.success) {
        showToast(result.message, 'success');
        loadMemos();
    } else {
        showToast(result?.message || '删除失败', 'error');
    }
}

async function showMemoDetail(id) {
    const m = memoAllList.find(x => x.id === id);
    if (!m) return;

    const catIcon = MEMO_CATEGORY_ICONS[m.category] || 'fa-tag';
    const catColor = MEMO_CATEGORY_COLORS[m.category] || 'cyan';
    const contentHtml = m.content.replace(/\n/g, '<br>');
    const tagsHtml = (m.tags || []).map(t =>
        `<span class="memo-tag"><i class="fas fa-hashtag"></i>${t}</span>`
    ).join('');

    const modal = document.getElementById('modalContainer');
    modal.innerHTML = `
        <div class="modal-overlay" onclick="closeModal(event)">
            <div class="modal" style="max-width:680px;" onclick="event.stopPropagation()">
                <div class="modal-header">
                    <div style="display:flex;align-items:center;gap:12px;">
                        <span class="memo-card-cat memo-cat-${catColor}" style="flex-shrink:0;">
                            <i class="fas ${catIcon}"></i> ${m.category || '未分类'}
                        </span>
                        <h2 class="modal-title">${escapeHtml(m.title)}</h2>
                    </div>
                    <button class="modal-close" onclick="closeModal()"><i class="fas fa-times"></i></button>
                </div>
                <div class="modal-body">
                    ${m.is_pinned ? '<div class="memo-detail-pinned"><i class="fas fa-thumbtack"></i> 已置顶</div>' : ''}
                    <div class="memo-detail-content">${contentHtml}</div>
                    ${tagsHtml ? `<div class="memo-detail-tags">${tagsHtml}</div>` : ''}
                    <div class="memo-detail-meta">
                        <span><i class="far fa-clock"></i> 创建：${m.created_at}</span>
                        <span><i class="fas fa-rotate"></i> 更新：${m.updated_at}</span>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="closeModal()">关闭</button>
                    <button class="btn btn-primary" onclick="closeModal(); showMemoModal(${m.id})">
                        <i class="fas fa-pen"></i> 编辑
                    </button>
                </div>
            </div>
        </div>
    `;
}

// 页面加载时自动加载备忘录
if (document.getElementById('memoListArea')) {
    loadMemos();
}

// ==================== 网址导航 ====================

let navCurrentCategory = '';
let navSearchKeyword = '';
let navDebounceTimer = null;

const NAV_CATEGORIES = ['常用工具', '后台管理', '开发文档', '设计资源', '其他'];

const NAV_ICON_OPTIONS = [
    'fa-link', 'fa-globe', 'fa-server', 'fa-database', 'fa-cloud',
    'fa-code', 'fa-palette', 'fa-book', 'fa-toolbox', 'fa-screwdriver-wrench',
    'fa-shield-halved', 'fa-chart-line', 'fa-envelope', 'fa-comments',
    'fa-cart-shopping', 'fa-user', 'fa-lock', 'fa-key', 'fa-bug',
    'fa-rocket', 'fa-magnifying-glass', 'fa-gear', 'fa-terminal', 'fa-cube'
];

function navDebounceSearch() {
    clearTimeout(navDebounceTimer);
    navDebounceTimer = setTimeout(() => {
        navSearchKeyword = document.getElementById('navSearchInput').value.trim();
        loadBookmarks();
    }, 300);
}

function navFilterCategory(cat) {
    navCurrentCategory = cat;
    document.querySelectorAll('.nav-filter-tab').forEach(t => {
        t.classList.toggle('active', t.dataset.cat === cat);
    });
    loadBookmarks();
}

async function loadBookmarks() {
    let url = '/api/bookmarks?';
    if (navSearchKeyword) url += `q=${encodeURIComponent(navSearchKeyword)}&`;
    if (navCurrentCategory) url += `category=${encodeURIComponent(navCurrentCategory)}&`;

    const r = await apiCall(url);
    if (!r || !r.success) {
        document.getElementById('navListArea').innerHTML = '<div class="nav-empty"><i class="fas fa-exclamation-triangle"></i><p>加载失败</p></div>';
        return;
    }

    renderBookmarks(r.bookmarks);
}

function renderBookmarks(bookmarks) {
    const area = document.getElementById('navListArea');

    if (!bookmarks || bookmarks.length === 0) {
        area.innerHTML = `
            <div class="nav-empty">
                <i class="fas fa-compass"></i>
                <p>还没有添加任何网站</p>
                <p class="nav-empty-sub">点击右上角"添加网站"开始收藏</p>
            </div>`;
        return;
    }

    // 按分类分组
    const grouped = {};
    bookmarks.forEach(b => {
        const cat = b.category || '其他';
        if (!grouped[cat]) grouped[cat] = [];
        grouped[cat].push(b);
    });

    // 如果有分类筛选，只显示该分类
    let html = '';
    const cats = navCurrentCategory ? [navCurrentCategory] : Object.keys(grouped);

    cats.forEach(cat => {
        const items = grouped[cat];
        if (!items) return;
        const catIcon = getCatIcon(cat);
        html += `
            <div class="nav-group">
                <div class="nav-group-header">
                    <h3><i class="fas ${catIcon}"></i> ${escapeHtml(cat)} <span class="nav-group-count">${items.length}</span></h3>
                </div>
                <div class="nav-grid">
        `;
        items.forEach(b => {
            const favicon = getFaviconUrl(b.url);
            const domain = extractDomain(b.url);
            html += `
                <div class="nav-card" onclick="window.open('${escapeHtml(b.url)}', '_blank')">
                    <div class="nav-card-top">
                        <div class="nav-card-icon">
                            <img src="${favicon}" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'" alt="">
                            <div class="nav-card-fallback" style="display:none;"><i class="fas ${escapeHtml(b.icon || 'fa-link')}"></i></div>
                        </div>
                        <div class="nav-card-info">
                            <div class="nav-card-name">${escapeHtml(b.name)}</div>
                            <div class="nav-card-domain">${escapeHtml(domain)}</div>
                        </div>
                    </div>
                    ${b.description ? `<div class="nav-card-desc">${escapeHtml(b.description)}</div>` : ''}
                    <div class="nav-card-actions">
                        <button class="nav-action-btn" onclick="event.stopPropagation();showBookmarkModal(${b.id})" title="编辑">
                            <i class="fas fa-pen"></i>
                        </button>
                        <button class="nav-action-btn nav-action-danger" onclick="event.stopPropagation();deleteBookmark(${b.id}, '${escapeHtml(b.name)}')" title="删除">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </div>
            `;
        });
        html += `</div></div>`;
    });

    area.innerHTML = html;
}

function getCatIcon(cat) {
    const icons = {
        '常用工具': 'fa-toolbox',
        '后台管理': 'fa-screwdriver-wrench',
        '开发文档': 'fa-book',
        '设计资源': 'fa-palette',
        '其他': 'fa-ellipsis',
    };
    return icons[cat] || 'fa-folder';
}

function getFaviconUrl(url) {
    try {
        const domain = extractDomain(url);
        return `https://www.google.com/s2/favicons?domain=${domain}&sz=64`;
    } catch {
        return '';
    }
}

function extractDomain(url) {
    try {
        const u = new URL(url.startsWith('http') ? url : 'https://' + url);
        return u.hostname.replace(/^www\./, '');
    } catch {
        return url;
    }
}

async function showBookmarkModal(id = null) {
    const isEdit = id !== null;
    let bookmark = null;

    if (isEdit) {
        const r = await apiCall('/api/bookmarks');
        if (r && r.success) {
            bookmark = r.bookmarks.find(b => b.id === id);
        }
    }

    const iconCheckboxes = NAV_ICON_OPTIONS.map((icon, i) => `
        <label class="nav-icon-pick ${((bookmark && bookmark.icon) || 'fa-link') === icon ? 'selected' : ''}" data-icon="${icon}">
            <i class="fas ${icon}"></i>
            <input type="radio" name="bookmarkIcon" value="${icon}" ${((bookmark && bookmark.icon) || 'fa-link') === icon ? 'checked' : ''} style="display:none;">
        </label>
    `).join('');

    const modal = document.getElementById('modalContainer');
    modal.innerHTML = `
        <div class="modal-overlay" onclick="closeModal(event)">
            <div class="modal-content nav-modal" onclick="event.stopPropagation()">
                <div class="modal-header">
                    <h2>${isEdit ? '编辑网站' : '添加网站'}</h2>
                    <button class="modal-close" onclick="closeModal()">
                        <i class="fas fa-xmark"></i>
                    </button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label class="form-label">网站名称 <span class="required">*</span></label>
                        <input type="text" class="form-input" id="bmName" value="${bookmark ? escapeHtml(bookmark.name) : ''}" placeholder="如：宝塔面板">
                    </div>
                    <div class="form-group">
                        <label class="form-label">网址 <span class="required">*</span></label>
                        <input type="text" class="form-input" id="bmUrl" value="${bookmark ? escapeHtml(bookmark.url) : ''}" placeholder="如：https://bt.cn 或 bt.cn">
                    </div>
                    <div class="form-group">
                        <label class="form-label">描述</label>
                        <input type="text" class="form-input" id="bmDesc" value="${bookmark ? escapeHtml(bookmark.description || '') : ''}" placeholder="简短描述（选填）">
                    </div>
                    <div class="form-group">
                        <label class="form-label">分类</label>
                        <select class="form-input" id="bmCategory">
                            ${NAV_CATEGORIES.map(c => `<option value="${c}" ${bookmark && bookmark.category === c ? 'selected' : ''}>${c}</option>`).join('')}
                        </select>
                    </div>
                    <div class="form-group">
                        <label class="form-label">图标（自动获取网站favicon，此处选备用图标）</label>
                        <div class="nav-icon-picker">${iconCheckboxes}</div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-ghost" onclick="closeModal()">取消</button>
                    <button class="btn btn-primary" onclick="saveBookmark(${id || 'null'})">
                        <i class="fas fa-check"></i> ${isEdit ? '保存' : '添加'}
                    </button>
                </div>
            </div>
        </div>
    `;
    modal.classList.add('active');

    // 图标选择交互
    document.querySelectorAll('.nav-icon-pick').forEach(label => {
        label.addEventListener('click', () => {
            document.querySelectorAll('.nav-icon-pick').forEach(l => l.classList.remove('selected'));
            label.classList.add('selected');
            label.querySelector('input').checked = true;
        });
    });
}

async function saveBookmark(id) {
    const name = document.getElementById('bmName').value.trim();
    const url = document.getElementById('bmUrl').value.trim();
    const description = document.getElementById('bmDesc').value.trim();
    const category = document.getElementById('bmCategory').value;
    const iconEl = document.querySelector('input[name="bookmarkIcon"]:checked');
    const icon = iconEl ? iconEl.value : 'fa-link';

    if (!name) { showToast('请输入网站名称', 'warning'); return; }
    if (!url) { showToast('请输入网址', 'warning'); return; }

    const data = { name, url, description, category, icon };

    if (id) {
        const r = await apiCall(`/api/bookmarks/${id}`, 'PUT', data);
        if (r && r.success) {
            showToast('网站更新成功', 'success');
            closeModal();
            loadBookmarks();
        }
    } else {
        const r = await apiCall('/api/bookmarks', 'POST', data);
        if (r && r.success) {
            showToast('网站添加成功', 'success');
            closeModal();
            loadBookmarks();
        }
    }
}

async function deleteBookmark(id, name) {
    if (!confirm(`确定要删除「${name}」吗？`)) return;
    const r = await apiCall(`/api/bookmarks/${id}`, 'DELETE');
    if (r && r.success) {
        showToast('网站已删除', 'success');
        loadBookmarks();
    }
}

// 页面加载时自动加载书签
if (document.getElementById('navListArea')) {
    loadBookmarks();
}

// ==================== 源码诊断 ====================

let svSourceData = {};   // { pc: {...}, mobile: {...}, baidu: {...} }
let svDiagnoseData = null;
let svExpanded = { pc: false, mobile: false };

async function svAnalyze() {
    const url = document.getElementById('svUrl').value.trim();
    if (!url) { showToast('请输入网址', 'warning'); return; }

    const btn = document.getElementById('svAnalyzeBtn');
    const originalHTML = btn.innerHTML;
    btn.innerHTML = '<span class="loading-spinner"></span> 诊断中...';
    btn.disabled = true;

    document.getElementById('svResultArea').style.display = 'block';
    document.getElementById('svDiagnosisContent').innerHTML = '<div class="sv-loading"><span class="loading-spinner"></span><p>正在抓取源码并诊断安全风险...</p></div>';
    document.getElementById('svBaiduContent').innerHTML = '<div class="sv-loading"><span class="loading-spinner"></span><p>正在查询百度收录...</p></div>';
    document.getElementById('svSourceCodePc').innerHTML = '<code>加载中...</code>';
    document.getElementById('svSourceCodeMobile').innerHTML = '<code>加载中...</code>';
    document.getElementById('svSourceMetaPc').innerHTML = '';
    document.getElementById('svSourceMetaMobile').innerHTML = '';
    document.getElementById('svSourceInfoPc').textContent = '加载中...';
    document.getElementById('svSourceInfoMobile').textContent = '加载中...';
    document.getElementById('svCompareContent').innerHTML = '';

    svSourceData = {};
    svExpanded = { pc: false, mobile: false };
    document.getElementById('svTabPc').textContent = '';
    document.getElementById('svTabMobile').textContent = '';
    document.getElementById('svExpandTextPc').textContent = '展开';
    document.getElementById('svExpandTextMobile').textContent = '展开';
    document.getElementById('svSourceCodePc').classList.remove('sv-source-expanded');
    document.getElementById('svSourceCodeMobile').classList.remove('sv-source-expanded');

    // 提取域名用于百度site:搜索链接
    let domain = url.replace(/^https?:\/\//, '').replace(/^www\./, '').split('/')[0];
    const baiduLink = document.getElementById('svBaiduSpiderLink');
    baiduLink.href = `https://www.baidu.com/s?wd=site:${domain}`;
    baiduLink.style.display = 'inline-flex';

    // 并发: PC源码 + 手机源码 + 百度来路源码(用于诊断) + 百度收录 + 安全诊断
    const tasks = [
        // PC源码
        (async () => {
            const r = await apiCall('/api/fetch-source', 'POST', { url, mode: 'pc' });
            if (r && r.success) {
                svSourceData.pc = r;
                document.getElementById('svTabPc').textContent = r.html_size ? formatSize(r.html_size) : '';
                renderSource('pc');
            } else {
                document.getElementById('svSourceCodePc').innerHTML = '<code>获取失败</code>';
                document.getElementById('svSourceInfoPc').textContent = '获取失败';
            }
        })(),
        // 手机源码
        (async () => {
            const r = await apiCall('/api/fetch-source', 'POST', { url, mode: 'mobile' });
            if (r && r.success) {
                svSourceData.mobile = r;
                document.getElementById('svTabMobile').textContent = r.html_size ? formatSize(r.html_size) : '';
                renderSource('mobile');
            } else {
                document.getElementById('svSourceCodeMobile').innerHTML = '<code>获取失败</code>';
                document.getElementById('svSourceInfoMobile').textContent = '获取失败';
            }
        })(),
        // 百度来路源码（仅用于后台安全诊断，不在前端展示源码框）
        (async () => {
            const r = await apiCall('/api/fetch-source', 'POST', { url, mode: 'baidu' });
            if (r && r.success) {
                svSourceData.baidu = r;
            }
        })(),
        // 百度收录
        (async () => {
            const r = await apiCall('/api/baidu-index', 'POST', { url });
            renderBaiduIndex(r);
        })(),
        // 安全诊断 (三端对比)
        (async () => {
            const r = await apiCall('/api/diagnose', 'POST', { url });
            svDiagnoseData = r;
            renderDiagnosis(r);
            renderCompare(r);
        })(),
    ];

    await Promise.allSettled(tasks);

    btn.innerHTML = originalHTML;
    btn.disabled = false;
}

function renderSource(mode) {
    const data = svSourceData[mode];
    if (!data) return;

    const suffix = mode === 'pc' ? 'Pc' : 'Mobile';
    const codeEl = document.getElementById('svSourceCode' + suffix);
    codeEl.innerHTML = '<code></code>';
    codeEl.querySelector('code').textContent = data.html;

    const metaEl = document.getElementById('svSourceMeta' + suffix);
    metaEl.innerHTML = `
        <div class="sv-meta-item"><span class="sv-meta-label">HTTP状态</span><span class="sv-meta-value">${data.status}</span></div>
        <div class="sv-meta-item"><span class="sv-meta-label">编码</span><span class="sv-meta-value">${data.encoding}</span></div>
        <div class="sv-meta-item"><span class="sv-meta-label">源码大小</span><span class="sv-meta-value">${formatSize(data.html_size)}</span></div>
        <div class="sv-meta-item"><span class="sv-meta-label">最终URL</span><span class="sv-meta-value sv-meta-url" title="${data.final_url}">${data.final_url}</span></div>
        <div class="sv-meta-item"><span class="sv-meta-label">标题</span><span class="sv-meta-value">${escapeHtml(data.tdk.title || '-')}</span></div>
        <div class="sv-meta-item"><span class="sv-meta-label">描述</span><span class="sv-meta-value">${escapeHtml((data.tdk.description || '-').substring(0, 80))}</span></div>
    `;

    document.getElementById('svSourceInfo' + suffix).textContent = `${formatSize(data.html_size)} · ${data.encoding}`;
}

function renderDiagnosis(r) {
    const content = document.getElementById('svDiagnosisContent');
    const badge = document.getElementById('svRiskBadge');

    if (!r || !r.success) {
        badge.className = 'sv-risk-badge sv-risk-info';
        badge.textContent = '诊断失败';
        content.innerHTML = `<div class="sv-error"><i class="fas fa-exclamation-triangle"></i> ${r?.message || '诊断失败'}</div>`;
        return;
    }

    // 取最严重的级别
    const levels = [r.pc?.diagnosis, r.mobile?.diagnosis, r.spider?.diagnosis].filter(Boolean);
    let worstLevel = 'safe';
    let worstText = '安全';
    for (const d of levels) {
        if (d.risk_level === 'danger') { worstLevel = 'danger'; worstText = '高风险'; break; }
        if (d.risk_level === 'warning' && worstLevel !== 'danger') { worstLevel = 'warning'; worstText = '中等风险'; }
        if (d.risk_level === 'info' && worstLevel === 'safe') { worstLevel = 'info'; worstText = '低风险'; }
    }

    badge.className = `sv-risk-badge sv-risk-${worstLevel}`;
    badge.textContent = worstText;

    let html = '';

    // 总览
    html += '<div class="sv-diag-summary">';

    // PC端诊断
    if (r.pc?.diagnosis) {
        html += renderDiagSection('PC端', 'fa-desktop', r.pc.diagnosis, r.pc.html_size, r.pc.status);
    }
    // 手机端诊断
    if (r.mobile?.diagnosis) {
        html += renderDiagSection('手机端', 'fa-mobile-screen', r.mobile.diagnosis, r.mobile.html_size, r.mobile.status);
    }
    // 百度蜘蛛诊断
    if (r.spider?.diagnosis) {
        html += renderDiagSection('百度蜘蛛', 'fa-spider', r.spider.diagnosis, r.spider.html_size, r.spider.status);
    }

    html += '</div>';

    // 详细发现项
    const allFindings = new Map();
    for (const d of levels) {
        for (const f of d.findings) {
            if (!allFindings.has(f.name)) {
                allFindings.set(f.name, { ...f, sources: [] });
            }
            allFindings.get(f.name).sources.push(d === r.pc?.diagnosis ? 'PC' : d === r.mobile?.diagnosis ? '手机' : '蜘蛛');
        }
    }

    if (allFindings.size > 0) {
        html += '<div class="sv-findings-list">';
        html += '<h3 class="sv-findings-title"><i class="fas fa-list-check"></i> 详细发现项</h3>';
        const sorted = [...allFindings.values()].sort((a, b) => {
            const order = { high: 0, medium: 1, low: 2 };
            return order[a.severity] - order[b.severity];
        });
        for (const f of sorted) {
            const sevClass = f.severity === 'high' ? 'danger' : f.severity === 'medium' ? 'warning' : 'info';
            const sevText = f.severity === 'high' ? '高危' : f.severity === 'medium' ? '中危' : '低危';
            html += `
                <div class="sv-finding sv-finding-${sevClass}">
                    <div class="sv-finding-header">
                        <span class="sv-finding-sev sv-sev-${sevClass}">${sevText}</span>
                        <span class="sv-finding-name">${f.name}</span>
                        <span class="sv-finding-count">x${f.count}</span>
                        <span class="sv-finding-sources">来源: ${f.sources.join(', ')}</span>
                    </div>
                    <div class="sv-finding-desc">${f.description}</div>
                    ${f.snippet ? `<div class="sv-finding-snippet">${escapeHtml(f.snippet)}</div>` : ''}
                </div>
            `;
        }
        html += '</div>';
    } else {
        html += '<div class="sv-safe-state"><i class="fas fa-shield-check"></i><p>三端源码均未发现明显攻击痕迹</p></div>';
    }

    content.innerHTML = html;
}

function renderDiagSection(title, icon, diag, htmlSize, status) {
    const riskClass = `sv-risk-${diag.risk_level}`;
    return `
        <div class="sv-diag-section">
            <div class="sv-diag-section-header">
                <span class="sv-diag-icon"><i class="fas ${icon}"></i></span>
                <span class="sv-diag-title">${title}</span>
                <span class="sv-mini-badge ${riskClass}">${diag.risk_text}</span>
                <span class="sv-diag-meta">${formatSize(htmlSize)} · HTTP ${status}</span>
            </div>
            <p class="sv-diag-summary-text">${diag.risk_summary}</p>
            <div class="sv-diag-stats">
                <span class="sv-stat sv-stat-danger">高危 ${diag.stats.high_count}</span>
                <span class="sv-stat sv-stat-warning">中危 ${diag.stats.medium_count}</span>
                <span class="sv-stat sv-stat-info">低危 ${diag.stats.low_count}</span>
                <span class="sv-stat">脚本 ${diag.stats.script_count}</span>
                <span class="sv-stat">iframe ${diag.stats.iframe_count}</span>
            </div>
        </div>
    `;
}

function renderCompare(r) {
    const el = document.getElementById('svCompareContent');
    if (!r || !r.success || !r.comparison) {
        el.innerHTML = '<p class="sv-muted">无对比数据</p>';
        return;
    }

    const c = r.comparison;
    let sizeNote = '';
    if (c.size_diff_percent > 30) {
        sizeNote = '<span class="sv-compare-warn">PC和手机端源码差异较大，可能存在UA差异化挂马</span>';
    } else if (c.size_diff_percent > 10) {
        sizeNote = '<span class="sv-compare-info">PC和手机端存在一定差异，通常为响应式适配</span>';
    } else {
        sizeNote = '<span class="sv-compare-safe">PC和手机端源码基本一致</span>';
    }

    let findingsNote = '';
    if (c.pc_only_findings.length > 0) {
        findingsNote += `<div class="sv-compare-finding"><i class="fas fa-desktop"></i> 仅PC端发现: ${c.pc_only_findings.join(', ')}</div>`;
    }
    if (c.mobile_only_findings.length > 0) {
        findingsNote += `<div class="sv-compare-finding"><i class="fas fa-mobile-screen"></i> 仅手机端发现: ${c.mobile_only_findings.join(', ')}</div>`;
    }

    el.innerHTML = `
        <div class="sv-compare-grid">
            <div class="sv-compare-item">
                <span class="sv-compare-label">PC端源码大小</span>
                <span class="sv-compare-value">${formatSize(r.pc.html_size)}</span>
            </div>
            <div class="sv-compare-item">
                <span class="sv-compare-label">手机端源码大小</span>
                <span class="sv-compare-value">${formatSize(r.mobile.html_size)}</span>
            </div>
            <div class="sv-compare-item">
                <span class="sv-compare-label">差异大小</span>
                <span class="sv-compare-value">${formatSize(c.size_diff)}</span>
            </div>
            <div class="sv-compare-item">
                <span class="sv-compare-label">差异比例</span>
                <span class="sv-compare-value ${c.size_diff_percent > 30 ? 'sv-compare-danger' : ''}">${c.size_diff_percent}%</span>
            </div>
        </div>
        <div class="sv-compare-notes">${sizeNote}${findingsNote}</div>
    `;
}

function renderBaiduIndex(r) {
    const el = document.getElementById('svBaiduContent');
    if (!r || !r.success) {
        el.innerHTML = `<div class="sv-error"><i class="fas fa-exclamation-circle"></i> ${r?.message || '查询失败'}</div>`;
        return;
    }

    document.getElementById('svBaiduDomain').textContent = r.domain;
    document.getElementById('svBaiduLink').href = r.search_url;

    let html = '';

    // 收录总数
    if (r.total_count) {
        html += `
            <div class="sv-baidu-count">
                <div class="sv-baidu-count-num">${r.total_count}</div>
                <div class="sv-baidu-count-label">百度收录页面数</div>
            </div>
        `;
    } else {
        html += `
            <div class="sv-baidu-count sv-baidu-count-zero">
                <div class="sv-baidu-count-num">0</div>
                <div class="sv-baidu-count-label">未查询到收录数据或未被收录</div>
            </div>
        `;
    }

    // 收录的页面列表
    if (r.results && r.results.length > 0) {
        html += '<div class="sv-baidu-results">';
        html += '<h3 class="sv-baidu-results-title"><i class="fas fa-list"></i> 收录页面（前10条）</h3>';
        for (const item of r.results) {
            html += `
                <div class="sv-baidu-result-item">
                    <div class="sv-baidu-result-title">${escapeHtml(item.title)}</div>
                    <div class="sv-baidu-result-url"><i class="fas fa-link"></i> ${escapeHtml(item.url)}</div>
                    ${item.abstract ? `<div class="sv-baidu-result-abs">${escapeHtml(item.abstract)}</div>` : ''}
                </div>
            `;
        }
        html += '</div>';
    }

    el.innerHTML = html;
}

function svCopySource(mode) {
    const suffix = mode === 'pc' ? 'Pc' : 'Mobile';
    const code = document.getElementById('svSourceCode' + suffix).querySelector('code');
    if (code) {
        navigator.clipboard.writeText(code.textContent).then(() => {
            showToast(mode === 'pc' ? 'PC端源码已复制到剪贴板' : '手机端源码已复制到剪贴板', 'success');
        }).catch(() => {
            showToast('复制失败', 'error');
        });
    }
}

function svToggleSourceSize(mode) {
    const suffix = mode === 'pc' ? 'Pc' : 'Mobile';
    svExpanded[mode] = !svExpanded[mode];
    const codeEl = document.getElementById('svSourceCode' + suffix);
    codeEl.classList.toggle('sv-source-expanded', svExpanded[mode]);
    document.getElementById('svExpandText' + suffix).textContent = svExpanded[mode] ? '收起' : '展开';
}

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1048576).toFixed(2) + ' MB';
}
