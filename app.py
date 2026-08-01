# -*- coding: utf-8 -*-
"""
星涟网络科技管理系统 - 主应用
功能：客户管理、网站TDK检测、跳转检测、邮件告警、维护到期提醒
"""
import os
import json
import sqlite3
import hashlib
import threading
import urllib3
from datetime import datetime, timedelta
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from checker import WebsiteChecker, DEFAULT_VIOLATION_KEYWORDS
from notifier import EmailNotifier
from apscheduler.schedulers.background import BackgroundScheduler
import whois as whois_lib
from urllib.parse import urlparse, urljoin

# 禁用SSL警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)
app.secret_key = 'xinglian_tech_2024_secure_key_lxy_0327'
app.permanent_session_lifetime = timedelta(hours=24)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data.db')

# 默认密码的SHA-256哈希 (lxy0327vae!)
DEFAULT_PASSWORD_HASH = hashlib.sha256('lxy0327vae!'.encode('utf-8')).hexdigest()

# 注册 Jinja2 过滤器
@app.template_filter('from_json')
def from_json_filter(value):
    if not value:
        return []
    try:
        return json.loads(value)
    except Exception:
        return []

# 全局状态
check_in_progress = False
last_check_time = None


# ==================== 数据库操作 ====================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            website_url TEXT NOT NULL,
            hosting_platform TEXT DEFAULT '',
            contact_type TEXT DEFAULT 'wechat',
            contact_value TEXT DEFAULT '',
            maintenance_expiry TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS check_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            customer_name TEXT DEFAULT '',
            website_url TEXT DEFAULT '',
            check_time TEXT NOT NULL,
            status TEXT NOT NULL,
            title TEXT DEFAULT '',
            description TEXT DEFAULT '',
            keywords TEXT DEFAULT '',
            final_url TEXT DEFAULT '',
            has_redirect INTEGER DEFAULT 0,
            redirect_type TEXT DEFAULT '',
            redirect_to TEXT DEFAULT '',
            violation_keywords TEXT DEFAULT '[]',
            error_message TEXT DEFAULT '',
            response_time REAL DEFAULT 0,
            http_status INTEGER DEFAULT 0,
            issues TEXT DEFAULT '[]',
            FOREIGN KEY (customer_id) REFERENCES customers (id)
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS memos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT DEFAULT '',
            tags TEXT DEFAULT '[]',
            is_pinned INTEGER DEFAULT 0,
            color TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            url TEXT NOT NULL,
            description TEXT DEFAULT '',
            category TEXT DEFAULT '常用工具',
            icon TEXT DEFAULT 'fa-link',
            sort_order INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    # 网站URL提取记录
    c.execute('''
        CREATE TABLE IF NOT EXISTS site_urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER DEFAULT NULL,
            customer_name TEXT DEFAULT '',
            site_domain TEXT NOT NULL,
            url TEXT NOT NULL,
            url_path TEXT DEFAULT '',
            push_status TEXT DEFAULT 'pending',
            pushed_at TEXT DEFAULT '',
            push_result TEXT DEFAULT '',
            extracted_at TEXT DEFAULT (datetime('now','localtime')),
            UNIQUE(url)
        )
    ''')

    # 百度推送Token配置
    c.execute('''
        CREATE TABLE IF NOT EXISTS baidu_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            site_domain TEXT NOT NULL,
            token TEXT NOT NULL,
            push_type TEXT DEFAULT 'daily',
            remain_count INTEGER DEFAULT -1,
            last_push_at TEXT DEFAULT '',
            last_push_result TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime')),
            UNIQUE(site_domain)
        )
    ''')

    # 网站风险检测记录
    c.execute('''
        CREATE TABLE IF NOT EXISTS risk_scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            domain TEXT DEFAULT '',
            risk_score INTEGER DEFAULT 0,
            risk_level TEXT DEFAULT '',
            risk_text TEXT DEFAULT '',
            ssl_info TEXT DEFAULT '',
            security_headers TEXT DEFAULT '',
            content_analysis TEXT DEFAULT '',
            domain_reputation TEXT DEFAULT '',
            external_checks TEXT DEFAULT '',
            redirect_info TEXT DEFAULT '',
            recommendations TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')
    
    # 迁移：添加内容分类、备案号、服务器IP字段（v2）
    try:
        conn.execute('ALTER TABLE risk_scans ADD COLUMN content_category TEXT DEFAULT ""')
    except:
        pass
    try:
        conn.execute('ALTER TABLE risk_scans ADD COLUMN icp_info TEXT DEFAULT ""')
    except:
        pass
    try:
        conn.execute('ALTER TABLE risk_scans ADD COLUMN server_ip_info TEXT DEFAULT ""')
    except:
        pass
    
    # 插入默认设置
    defaults = {
        'smtp_server': '',
        'smtp_port': '465',
        'email': '',
        'email_password': '',
        'recipient': '',
        'use_ssl': '1',
        'check_hour': '9',
        'violation_keywords': json.dumps(DEFAULT_VIOLATION_KEYWORDS, ensure_ascii=False),
        'system_password': DEFAULT_PASSWORD_HASH,
    }
    for key, value in defaults.items():
        c.execute('INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)', (key, value))

    conn.commit()
    conn.close()


def get_setting(key, default=''):
    conn = get_db()
    row = conn.execute('SELECT value FROM settings WHERE key = ?', (key,)).fetchone()
    conn.close()
    return row['value'] if row else default


def get_all_settings():
    conn = get_db()
    rows = conn.execute('SELECT key, value FROM settings').fetchall()
    conn.close()
    return {row['key']: row['value'] for row in rows}


def save_setting(key, value):
    conn = get_db()
    conn.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
    conn.commit()
    conn.close()


def get_violation_keywords():
    kw = get_setting('violation_keywords', '')
    if kw:
        try:
            return json.loads(kw)
        except Exception:
            pass
    return DEFAULT_VIOLATION_KEYWORDS


# ==================== 邮件通知 ====================

def get_notifier():
    settings = get_all_settings()
    return EmailNotifier(
        smtp_server=settings.get('smtp_server', ''),
        smtp_port=int(settings.get('smtp_port', 465)),
        email=settings.get('email', ''),
        password=settings.get('email_password', ''),
        recipient=settings.get('recipient', ''),
        use_ssl=settings.get('use_ssl', '1') == '1',
    )


# ==================== 网站检测 ====================

def run_single_check(customer_id):
    """检测单个客户网站"""
    global check_in_progress
    conn = get_db()
    customer = conn.execute('SELECT * FROM customers WHERE id = ?', (customer_id,)).fetchone()
    if not customer:
        conn.close()
        return None

    keywords = get_violation_keywords()
    checker = WebsiteChecker(violation_keywords=keywords)
    result = checker.check_website(customer['website_url'])

    # 保存结果
    conn.execute('''
        INSERT INTO check_results
        (customer_id, customer_name, website_url, check_time, status, title,
         description, keywords, final_url, has_redirect, redirect_type, redirect_to,
         violation_keywords, error_message, response_time, http_status, issues)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        customer['id'], customer['name'], customer['website_url'],
        result['check_time'], result['status'], result['title'],
        result['description'], result['keywords'], result['final_url'],
        1 if result['has_redirect'] else 0, result['redirect_type'],
        result['redirect_to'],
        json.dumps(result['violation_keywords_found'], ensure_ascii=False),
        result['error_message'], result['response_time'],
        result['http_status'],
        json.dumps(result['issues'], ensure_ascii=False),
    ))
    conn.commit()
    conn.close()

    # 发送邮件告警
    if result['status'] in ('error', 'warning') and result['issues']:
        notifier = get_notifier()
        if notifier.is_configured():
            notifier.send_alert(
                customer['name'], customer['website_url'],
                result['issues'], result['check_time']
            )

    return result


def run_all_checks():
    """检测所有客户网站"""
    global check_in_progress, last_check_time
    if check_in_progress:
        return

    check_in_progress = True
    try:
        conn = get_db()
        customers = conn.execute('SELECT * FROM customers').fetchall()
        conn.close()

        for customer in customers:
            try:
                run_single_check(customer['id'])
            except Exception as e:
                print(f"检测客户 {customer['name']} 时出错：{e}")

        last_check_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    finally:
        check_in_progress = False


# ==================== 安全认证 ====================

def verify_password(plain_password):
    """验证密码是否正确"""
    stored_hash = get_setting('system_password', DEFAULT_PASSWORD_HASH)
    input_hash = hashlib.sha256(plain_password.encode('utf-8')).hexdigest()
    return input_hash == stored_hash


@app.before_request
def require_auth():
    """全局认证拦截：未登录用户无法访问任何功能"""
    # 放行：静态资源、登录页、认证API
    if request.endpoint == 'static':
        return None
    if request.path == '/login':
        return None
    if request.path.startswith('/api/auth/'):
        return None

    # 检查是否已认证
    if not session.get('authed'):
        # API请求返回401
        if request.path.startswith('/api/'):
            return jsonify({'success': False, 'message': '未登录或会话已过期', 'need_auth': True}), 401
        # 页面请求重定向到登录页
        return redirect(f'/login?next={request.path}')

    return None


# ==================== 导航栏自定义名称 ====================

DEFAULT_MOTTO_TEXT = '戒骄戒躁，坚持奋进，创新增长，开疆扩土'

DEFAULT_NAV_LABELS = {
    'dashboard':    '仪表盘',
    'customers':    '客户管理',
    'monitor':      '监控中心',
    'whois':        'WHOIS查询',
    'memos':        '备忘录',
    'source-viewer':'源码诊断',
    'url-push':     '百度推送',
    'risk-scan':    '风险检测',
    'nav':          '网址导航',
    'settings':     '系统设置',
}

def get_nav_labels():
    """获取导航栏自定义名称，合并默认值"""
    raw = get_setting('nav_labels', '')
    labels = dict(DEFAULT_NAV_LABELS)
    if raw:
        try:
            custom = json.loads(raw)
            labels.update(custom)
        except Exception:
            pass
    return labels


@app.context_processor
def inject_nav_labels():
    """将导航栏名称和顶部名言注入所有模板"""
    return {
        'nav_labels': get_nav_labels(),
        'motto_text': get_setting('motto_text', DEFAULT_MOTTO_TEXT),
    }


@app.route('/api/settings/nav-labels', methods=['GET', 'POST'])
def api_nav_labels():
    if request.method == 'GET':
        return jsonify({'success': True, 'labels': get_nav_labels()})
    data = request.get_json()
    labels = data.get('labels', {})
    # 只保留有值的项，过滤掉非法key
    cleaned = {}
    for key in DEFAULT_NAV_LABELS:
        val = labels.get(key, '').strip()
        cleaned[key] = val if val else DEFAULT_NAV_LABELS[key]
    save_setting('nav_labels', json.dumps(cleaned, ensure_ascii=False))
    return jsonify({'success': True, 'message': '导航名称已保存', 'labels': cleaned})


@app.route('/api/settings/nav-labels/reset', methods=['POST'])
def api_nav_labels_reset():
    save_setting('nav_labels', json.dumps(DEFAULT_NAV_LABELS, ensure_ascii=False))
    return jsonify({'success': True, 'message': '已恢复默认名称', 'labels': DEFAULT_NAV_LABELS})


@app.route('/api/settings/motto', methods=['GET', 'POST'])
def api_motto():
    if request.method == 'GET':
        return jsonify({'success': True, 'motto': get_setting('motto_text', DEFAULT_MOTTO_TEXT)})
    data = request.get_json()
    motto = (data.get('motto') or '').strip()
    if not motto:
        motto = DEFAULT_MOTTO_TEXT
    save_setting('motto_text', motto)
    return jsonify({'success': True, 'message': '名言已保存', 'motto': motto})


@app.route('/login', methods=['GET'])
def login_page():
    """登录页面"""
    # 已登录则跳转主页
    if session.get('authed'):
        return redirect('/')
    return render_template('login.html')


@app.route('/api/auth/login', methods=['POST'])
def api_auth_login():
    """登录验证"""
    data = request.get_json()
    password = data.get('password', '')
    if not password:
        return jsonify({'success': False, 'message': '请输入密码'})

    if verify_password(password):
        session.permanent = True
        session['authed'] = True
        return jsonify({'success': True, 'message': '登录成功'})
    else:
        return jsonify({'success': False, 'message': '密码错误，请重新输入'})


@app.route('/api/auth/logout', methods=['POST'])
def api_auth_logout():
    """退出登录 / 锁定"""
    session.clear()
    return jsonify({'success': True, 'message': '已锁定'})


@app.route('/api/auth/status')
def api_auth_status():
    """检查登录状态"""
    return jsonify({'authed': bool(session.get('authed'))})


@app.route('/api/auth/change-password', methods=['POST'])
def api_auth_change_password():
    """修改密码"""
    if not session.get('authed'):
        return jsonify({'success': False, 'message': '未登录'}), 401

    data = request.get_json()
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')

    if not old_password or not new_password:
        return jsonify({'success': False, 'message': '请输入原密码和新密码'})

    if len(new_password) < 4:
        return jsonify({'success': False, 'message': '新密码长度不能少于4位'})

    if not verify_password(old_password):
        return jsonify({'success': False, 'message': '原密码错误'})

    new_hash = hashlib.sha256(new_password.encode('utf-8')).hexdigest()
    save_setting('system_password', new_hash)
    return jsonify({'success': True, 'message': '密码修改成功'})


# ==================== 路由 - 页面 ====================

@app.route('/')
def dashboard():
    conn = get_db()

    total_customers = conn.execute('SELECT COUNT(*) as c FROM customers').fetchone()['c']
    total_websites = total_customers  # 每个客户一个网站

    # 异常数量（最近一次检测）
    latest_issues = conn.execute('''
        SELECT COUNT(*) as c FROM check_results
        WHERE status IN ('error', 'warning')
        AND id IN (SELECT MAX(id) FROM check_results GROUP BY customer_id)
    ''').fetchone()['c']

    # 即将到期（30天内）
    thirty_days_later = (datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d')
    today = datetime.now().strftime('%Y-%m-%d')
    expiring = conn.execute('''
        SELECT COUNT(*) as c FROM customers
        WHERE maintenance_expiry != '' AND maintenance_expiry IS NOT NULL
        AND maintenance_expiry <= ? AND maintenance_expiry >= ?
    ''', (thirty_days_later, today)).fetchone()['c']

    # 已过期
    expired = conn.execute('''
        SELECT COUNT(*) as c FROM customers
        WHERE maintenance_expiry != '' AND maintenance_expiry IS NOT NULL
        AND maintenance_expiry < ?
    ''', (today,)).fetchone()['c']

    # 最近检测结果
    recent_checks = conn.execute('''
        SELECT cr.*, c.hosting_platform, c.contact_type, c.contact_value,
               c.maintenance_expiry
        FROM check_results cr
        LEFT JOIN customers c ON cr.customer_id = c.id
        ORDER BY cr.id DESC
        LIMIT 10
    ''').fetchall()

    # 即将到期的客户
    expiring_customers = conn.execute('''
        SELECT * FROM customers
        WHERE maintenance_expiry != '' AND maintenance_expiry IS NOT NULL
        AND maintenance_expiry <= ? AND maintenance_expiry >= ?
        ORDER BY maintenance_expiry ASC
    ''', (thirty_days_later, today)).fetchall()

    # 已过期的客户
    expired_customers = conn.execute('''
        SELECT * FROM customers
        WHERE maintenance_expiry != '' AND maintenance_expiry IS NOT NULL
        AND maintenance_expiry < ?
        ORDER BY maintenance_expiry ASC
    ''', (today,)).fetchall()

    conn.close()

    return render_template('dashboard.html',
                           total_customers=total_customers,
                           total_websites=total_websites,
                           latest_issues=latest_issues,
                           expiring=expiring,
                           expired=expired,
                           recent_checks=recent_checks,
                           expiring_customers=expiring_customers,
                           expired_customers=expired_customers,
                           check_in_progress=check_in_progress,
                           last_check_time=last_check_time)


@app.route('/customers')
def customers_page():
    conn = get_db()
    customers = conn.execute('SELECT * FROM customers ORDER BY id DESC').fetchall()

    # 为每个客户获取最新检测状态
    customer_list = []
    for c in customers:
        latest = conn.execute(
            'SELECT * FROM check_results WHERE customer_id = ? ORDER BY id DESC LIMIT 1',
            (c['id'],)
        ).fetchone()
        customer_list.append({
            'customer': c,
            'latest_check': latest,
        })

    conn.close()
    return render_template('customers.html', customer_list=customer_list)


@app.route('/monitor')
def monitor_page():
    conn = get_db()
    results = conn.execute('''
        SELECT cr.*, c.hosting_platform, c.contact_type, c.contact_value,
               c.maintenance_expiry
        FROM check_results cr
        LEFT JOIN customers c ON cr.customer_id = c.id
        ORDER BY cr.id DESC
        LIMIT 200
    ''').fetchall()
    conn.close()
    return render_template('monitor.html', results=results,
                           check_in_progress=check_in_progress,
                           last_check_time=last_check_time)


@app.route('/settings')
def settings_page():
    settings = get_all_settings()
    keywords = get_violation_keywords()
    return render_template('settings.html', settings=settings, keywords=keywords)


@app.route('/whois')
def whois_page():
    conn = get_db()
    customers = conn.execute('SELECT id, name, website_url FROM customers ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('whois.html', customers=customers)


@app.route('/memos')
def memos_page():
    conn = get_db()
    # 获取所有分类（去重）
    categories = [r['category'] for r in conn.execute(
        'SELECT DISTINCT category FROM memos WHERE category != "" ORDER BY category'
    ).fetchall()] if conn.execute('SELECT COUNT(*) as c FROM memos').fetchone()['c'] > 0 else []
    conn.close()
    return render_template('memos.html', categories=categories)


@app.route('/source-viewer')
def source_viewer_page():
    conn = get_db()
    customers = conn.execute('SELECT id, name, website_url FROM customers ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('source_viewer.html', customers=customers)


@app.route('/nav')
def nav_page():
    conn = get_db()
    categories = [r['category'] for r in conn.execute(
        'SELECT DISTINCT category FROM bookmarks WHERE category != "" ORDER BY category'
    ).fetchall()] if conn.execute('SELECT COUNT(*) as c FROM bookmarks').fetchone()['c'] > 0 else []
    conn.close()
    return render_template('nav.html', categories=categories)


# ==================== API ====================

@app.route('/api/customers', methods=['POST'])
def api_add_customer():
    data = request.get_json()
    conn = get_db()
    conn.execute('''
        INSERT INTO customers (name, website_url, hosting_platform, contact_type,
                              contact_value, maintenance_expiry, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        data.get('name', '').strip(),
        data.get('website_url', '').strip(),
        data.get('hosting_platform', '').strip(),
        data.get('contact_type', 'wechat'),
        data.get('contact_value', '').strip(),
        data.get('maintenance_expiry', '').strip(),
        data.get('notes', '').strip(),
    ))
    conn.commit()
    customer_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    conn.close()
    return jsonify({'success': True, 'id': customer_id, 'message': '客户添加成功'})


@app.route('/api/customers/<int:cid>', methods=['PUT'])
def api_update_customer(cid):
    data = request.get_json()
    conn = get_db()
    conn.execute('''
        UPDATE customers SET
            name = ?, website_url = ?, hosting_platform = ?,
            contact_type = ?, contact_value = ?, maintenance_expiry = ?,
            notes = ?, updated_at = datetime('now','localtime')
        WHERE id = ?
    ''', (
        data.get('name', '').strip(),
        data.get('website_url', '').strip(),
        data.get('hosting_platform', '').strip(),
        data.get('contact_type', 'wechat'),
        data.get('contact_value', '').strip(),
        data.get('maintenance_expiry', '').strip(),
        data.get('notes', '').strip(),
        cid,
    ))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '客户信息更新成功'})


@app.route('/api/customers/<int:cid>', methods=['DELETE'])
def api_delete_customer(cid):
    conn = get_db()
    conn.execute('DELETE FROM check_results WHERE customer_id = ?', (cid,))
    conn.execute('DELETE FROM customers WHERE id = ?', (cid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '客户已删除'})


@app.route('/api/check/<int:cid>', methods=['POST'])
def api_check_single(cid):
    if check_in_progress:
        return jsonify({'success': False, 'message': '批量检测正在进行中，请稍后再试'}), 400
    result = run_single_check(cid)
    if result is None:
        return jsonify({'success': False, 'message': '客户不存在'}), 404
    return jsonify({'success': True, 'result': result, 'message': '检测完成'})


@app.route('/api/check_all', methods=['POST'])
def api_check_all():
    global check_in_progress
    if check_in_progress:
        return jsonify({'success': False, 'message': '检测正在进行中'}), 400
    thread = threading.Thread(target=run_all_checks)
    thread.daemon = True
    thread.start()
    return jsonify({'success': True, 'message': '批量检测已启动'})


@app.route('/api/check_status')
def api_check_status():
    return jsonify({
        'in_progress': check_in_progress,
        'last_check_time': last_check_time,
    })


@app.route('/api/settings', methods=['POST'])
def api_save_settings():
    data = request.get_json()
    for key, value in data.items():
        save_setting(key, str(value))
    return jsonify({'success': True, 'message': '设置已保存'})


@app.route('/api/settings/keywords', methods=['POST'])
def api_save_keywords():
    data = request.get_json()
    keywords = data.get('keywords', [])
    save_setting('violation_keywords', json.dumps(keywords, ensure_ascii=False))
    return jsonify({'success': True, 'message': '关键词已保存'})


@app.route('/api/test_email', methods=['POST'])
def api_test_email():
    notifier = get_notifier()
    if not notifier.is_configured():
        return jsonify({'success': False, 'message': '请先完整配置邮件信息'})
    success, msg = notifier.send_test()
    return jsonify({'success': success, 'message': msg})


@app.route('/api/check_detail/<int:result_id>')
def api_check_detail(result_id):
    conn = get_db()
    row = conn.execute('SELECT * FROM check_results WHERE id = ?', (result_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({'success': False, 'message': '记录不存在'}), 404
    result = dict(row)
    result['violation_keywords'] = json.loads(result.get('violation_keywords') or '[]')
    result['issues'] = json.loads(result.get('issues') or '[]')
    return jsonify({'success': True, 'result': result})


# ==================== WHOIS 查询 ====================

def _extract_domain(url):
    """从URL或域名中提取纯域名"""
    url = url.strip()
    if not url:
        return ''
    # 去掉协议
    if '://' in url:
        url = urlparse(url).netloc or url.split('://')[1].split('/')[0]
    else:
        url = url.split('/')[0]
    # 去掉端口
    url = url.split(':')[0]
    # 去掉www前缀（whois查询通常不需要www）
    # 但保留子域名，因为有些域名注册在子域名上
    return url.lower().strip()


def _format_date(date_val):
    """格式化日期"""
    if not date_val:
        return ''
    if isinstance(date_val, list):
        date_val = date_val[0] if date_val else ''
    if isinstance(date_val, datetime):
        return date_val.strftime('%Y-%m-%d')
    return str(date_val)


def _format_value(val):
    """格式化WHOIS字段值，处理列表等情况"""
    if val is None:
        return ''
    if isinstance(val, list):
        return ', '.join(str(v) for v in val)
    if isinstance(val, datetime):
        return val.strftime('%Y-%m-%d %H:%M:%S')
    return str(val)


def _to_naive_datetime(dt):
    """将datetime转为无时区信息的naive datetime，避免时区计算冲突"""
    if dt is None:
        return None
    if isinstance(dt, list):
        dt = dt[0] if dt else None
    if dt is None:
        return None
    if isinstance(dt, datetime):
        # 如果是带时区的datetime，转换为无时区
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    return None


def query_whois(domain):
    """
    查询域名WHOIS信息
    返回格式化的WHOIS信息字典
    """
    domain = _extract_domain(domain)
    if not domain:
        return {'success': False, 'message': '请输入有效的域名'}

    try:
        w = whois_lib.whois(domain)

        # 判断是否查询成功
        if not w.domain_name and not w.registrar:
            return {
                'success': False,
                'message': f'未查询到 {domain} 的WHOIS信息，可能是域名不存在或WHOIS服务器暂不可用'
            }

        # 计算域名到期天数
        expiry_date = _to_naive_datetime(w.expiration_date)
        days_until_expiry = None
        expiry_status = 'unknown'
        if expiry_date:
            delta = expiry_date - datetime.now()
            days_until_expiry = delta.days
            if days_until_expiry < 0:
                expiry_status = 'expired'
            elif days_until_expiry <= 30:
                expiry_status = 'expiring'
            else:
                expiry_status = 'active'

        # 计算域名年龄
        creation_date = _to_naive_datetime(w.creation_date)
        domain_age_days = None
        domain_age_years = None
        if creation_date:
            domain_age_days = (datetime.now() - creation_date).days
            domain_age_years = round(domain_age_days / 365.25, 1)

        result = {
            'success': True,
            'domain': domain,
            'domain_name': _format_value(w.domain_name),
            'registrar': _format_value(w.registrar),
            'registrant_name': _format_value(getattr(w, 'registrant_name', '') or getattr(w, 'org', '') or ''),
            'registrant_organization': _format_value(getattr(w, 'org', '') or getattr(w, 'organization', '') or ''),
            'registrant_country': _format_value(getattr(w, 'country', '') or getattr(w, 'registrant_country', '') or ''),
            'registrant_state': _format_value(getattr(w, 'state', '') or getattr(w, 'registrant_state', '') or ''),
            'registrant_city': _format_value(getattr(w, 'city', '') or getattr(w, 'registrant_city', '') or ''),
            'registrant_email': _format_value(getattr(w, 'emails', '') or getattr(w, 'registrant_email', '') or ''),
            'creation_date': _format_date(w.creation_date),
            'expiration_date': _format_date(w.expiration_date),
            'updated_date': _format_date(w.updated_date),
            'days_until_expiry': days_until_expiry,
            'expiry_status': expiry_status,
            'domain_age_days': domain_age_days,
            'domain_age_years': domain_age_years,
            'name_servers': _format_value(w.name_servers) if w.name_servers else '',
            'dnssec': _format_value(getattr(w, 'dnssec', '') or ''),
            'status': _format_value(w.status) if w.status else '',
            'whois_server': _format_value(getattr(w, 'whois_server', '') or ''),
        }

        return result

    except Exception as e:
        error_msg = str(e)
        # 友好化常见错误
        if 'No match' in error_msg or 'NOT FOUND' in error_msg:
            return {'success': False, 'message': f'域名 {domain} 未找到WHOIS记录，可能尚未注册'}
        if 'timeout' in error_msg.lower() or 'timed out' in error_msg.lower():
            return {'success': False, 'message': f'查询超时，WHOIS服务器可能暂不可用，请稍后重试'}
        return {'success': False, 'message': f'WHOIS查询失败：{error_msg[:200]}'}


@app.route('/api/whois', methods=['POST'])
def api_whois_query():
    data = request.get_json()
    domain = data.get('domain', '').strip()
    if not domain:
        return jsonify({'success': False, 'message': '请输入域名或网址'})
    result = query_whois(domain)
    return jsonify(result)


# ==================== 备忘录 API ====================

@app.route('/api/memos')
def api_list_memos():
    """获取备忘录列表，支持搜索和分类过滤"""
    keyword = request.args.get('q', '').strip()
    category = request.args.get('category', '').strip()

    conn = get_db()
    sql = 'SELECT * FROM memos'
    params = []
    conditions = []

    if keyword:
        conditions.append('(title LIKE ? OR content LIKE ? OR tags LIKE ?)')
        kw = f'%{keyword}%'
        params.extend([kw, kw, kw])
    if category:
        conditions.append('category = ?')
        params.append(category)

    if conditions:
        sql += ' WHERE ' + ' AND '.join(conditions)

    sql += ' ORDER BY is_pinned DESC, updated_at DESC'
    rows = conn.execute(sql, params).fetchall()
    conn.close()

    memos = []
    for r in rows:
        memo = dict(r)
        memo['tags'] = json.loads(r['tags'] or '[]')
        memos.append(memo)

    return jsonify({'success': True, 'memos': memos})


@app.route('/api/memos', methods=['POST'])
def api_add_memo():
    data = request.get_json()
    title = data.get('title', '').strip()
    content = data.get('content', '').strip()
    if not title:
        return jsonify({'success': False, 'message': '请输入标题'})
    if not content:
        return jsonify({'success': False, 'message': '请输入内容'})

    tags = data.get('tags', [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(',') if t.strip()]

    conn = get_db()
    conn.execute('''
        INSERT INTO memos (title, content, category, tags, color)
        VALUES (?, ?, ?, ?, ?)
    ''', (
        title,
        content,
        data.get('category', '').strip(),
        json.dumps(tags, ensure_ascii=False),
        data.get('color', ''),
    ))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '备忘录已保存'})


@app.route('/api/memos/<int:mid>', methods=['PUT'])
def api_update_memo(mid):
    data = request.get_json()
    title = data.get('title', '').strip()
    content = data.get('content', '').strip()
    if not title:
        return jsonify({'success': False, 'message': '请输入标题'})
    if not content:
        return jsonify({'success': False, 'message': '请输入内容'})

    tags = data.get('tags', [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(',') if t.strip()]

    conn = get_db()
    conn.execute('''
        UPDATE memos SET
            title = ?, content = ?, category = ?, tags = ?, color = ?,
            updated_at = datetime('now','localtime')
        WHERE id = ?
    ''', (
        title,
        content,
        data.get('category', '').strip(),
        json.dumps(tags, ensure_ascii=False),
        data.get('color', ''),
        mid,
    ))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '备忘录已更新'})


@app.route('/api/memos/<int:mid>', methods=['DELETE'])
def api_delete_memo(mid):
    conn = get_db()
    conn.execute('DELETE FROM memos WHERE id = ?', (mid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '备忘录已删除'})


@app.route('/api/memos/<int:mid>/pin', methods=['POST'])
def api_toggle_pin_memo(mid):
    conn = get_db()
    row = conn.execute('SELECT is_pinned FROM memos WHERE id = ?', (mid,)).fetchone()
    if not row:
        conn.close()
        return jsonify({'success': False, 'message': '备忘录不存在'}), 404
    new_val = 0 if row['is_pinned'] else 1
    conn.execute('UPDATE memos SET is_pinned = ? WHERE id = ?', (new_val, mid))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'is_pinned': new_val})


# ==================== 网址导航 API ====================

@app.route('/api/bookmarks')
def api_list_bookmarks():
    """获取书签列表，支持搜索和分类过滤"""
    keyword = request.args.get('q', '').strip()
    category = request.args.get('category', '').strip()

    conn = get_db()
    sql = 'SELECT * FROM bookmarks'
    params = []
    conditions = []

    if keyword:
        conditions.append('(name LIKE ? OR url LIKE ? OR description LIKE ?)')
        kw = f'%{keyword}%'
        params.extend([kw, kw, kw])
    if category:
        conditions.append('category = ?')
        params.append(category)

    if conditions:
        sql += ' WHERE ' + ' AND '.join(conditions)

    sql += ' ORDER BY sort_order ASC, id DESC'
    rows = conn.execute(sql, params).fetchall()
    conn.close()

    bookmarks = [dict(r) for r in rows]
    return jsonify({'success': True, 'bookmarks': bookmarks})


@app.route('/api/bookmarks', methods=['POST'])
def api_add_bookmark():
    data = request.get_json()
    name = data.get('name', '').strip()
    url = data.get('url', '').strip()
    if not name:
        return jsonify({'success': False, 'message': '请输入网站名称'})
    if not url:
        return jsonify({'success': False, 'message': '请输入网址'})

    if not url.startswith('http'):
        url = 'https://' + url

    conn = get_db()
    conn.execute('''
        INSERT INTO bookmarks (name, url, description, category, icon, sort_order)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (
        name,
        url,
        data.get('description', '').strip(),
        data.get('category', '常用工具').strip(),
        data.get('icon', 'fa-link').strip(),
        data.get('sort_order', 0),
    ))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '网站添加成功'})


@app.route('/api/bookmarks/<int:bid>', methods=['PUT'])
def api_update_bookmark(bid):
    data = request.get_json()
    name = data.get('name', '').strip()
    url = data.get('url', '').strip()
    if not name:
        return jsonify({'success': False, 'message': '请输入网站名称'})
    if not url:
        return jsonify({'success': False, 'message': '请输入网址'})

    if not url.startswith('http'):
        url = 'https://' + url

    conn = get_db()
    conn.execute('''
        UPDATE bookmarks SET
            name = ?, url = ?, description = ?, category = ?, icon = ?,
            sort_order = ?
        WHERE id = ?
    ''', (
        name,
        url,
        data.get('description', '').strip(),
        data.get('category', '常用工具').strip(),
        data.get('icon', 'fa-link').strip(),
        data.get('sort_order', 0),
        bid,
    ))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '网站更新成功'})


@app.route('/api/bookmarks/<int:bid>', methods=['DELETE'])
def api_delete_bookmark(bid):
    conn = get_db()
    conn.execute('DELETE FROM bookmarks WHERE id = ?', (bid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '网站已删除'})


# ==================== 源码诊断 ====================

import re as _re
import requests as _requests
from bs4 import BeautifulSoup as _BS

# 三种 User-Agent
UA_PC = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36'
UA_MOBILE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1'
UA_BAIDU_SPIDER = 'Mozilla/5.0 (compatible; Baiduspider/2.0; +http://www.baidu.com/search/spider.html)'

# 安全检测规则
SUSPICIOUS_PATTERNS = [
    (r'eval\s*\(\s*(atob|base64|unescape|decode)', 'eval解码执行', 'high', '可能用于执行加密的恶意代码'),
    (r'eval\s*\(\s*[\'"]', 'eval直接执行字符串', 'high', '可能注入恶意JavaScript'),
    (r'document\.write\s*\(\s*unescape', 'document.write(unescape())', 'high', '常见的挂马手法'),
    (r'<iframe[^>]*(?:display\s*:\s*none|visibility\s*:\s*hidden)[^>]*src\s*=\s*["\'](?:https?:)?//(?!(?:[\w.-]*\.)*(?:baidu|google|facebook|twitter|youtube|weibo|qq|alibaba|taobao|jd|microsoft|apple|github|gtimg|tencent|qpic|amazon|cloudflare|jsdelivr|unpkg|cdnjs|jquery)\b)', '隐藏iframe挂马', 'high', '隐藏iframe引用了不常见的外部域名，可能被用于iframe挂马'),
    (r'<iframe[^>]*src\s*=\s*["\'](?:https?:)?//(?!(?:[\w.-]*\.)*(?:baidu|google|facebook|twitter|youtube|weibo|qq|alibaba|taobao|jd|microsoft|apple|github|gtimg|tencent|qpic|amazon|cloudflare|jsdelivr|unpkg|cdnjs|jquery|netease|sina|sohu|360|mi)\b)', '外部iframe嵌入', 'low', '嵌入了不常见的外部iframe，请确认是否可信'),
    (r'String\.fromCharCode\s*\([\s\S]{20,}[\s\S]*document\.write|document\.writeln', '字符编码写入', 'high', '混淆代码写入页面，常见挂马手法'),
    (r'<script[^>]*src\s*=\s*["\'](?:https?:)?//(?!(?:[\w.-]*\.)*(?:baidu|google|googleapis|jquery|bootcss|jsdelivr|unpkg|cdnjs|gtimg|tencent|qpic|staticfile|baomitu|bytedance|douban|360|aliyun|tencent-cloud|myqcloud)\b)[^"\']*\.(?:php|asp|jsp)', '外部可疑动态脚本', 'medium', '引用了不常见的外部动态脚本(php/asp/jsp)'),
    (r'window\.location\s*(?:\.href)?\s*=\s*["\'](?:https?:)?//(?!(?:[\w.-]*\.)*(?:baidu|google|qq|weibo|alibaba|taobao|jd|tencent|360|sina|sohu|netease|microsoft|apple|github|gtimg|qpic|xw)\b)', 'JS强制跳转外部', 'medium', 'JavaScript跳转到不常见的外部网站'),
    (r'<meta[^>]*http-equiv\s*=\s*["\']refresh["\'][^>]*url\s*=\s*(?:https?:)?//(?!(?:www\.)?(?:baidu|google|qq|weibo|tencent|360|sina|sohu|netease)\b)', 'Meta Refresh外部跳转', 'medium', '通过meta标签跳转到外部网址'),
    (r'(?:base64|b64decode|atob)\s*\(\s*["\'][A-Za-z0-9+/=]{100,}', 'Base64超长字符串', 'medium', '可能隐藏了恶意代码(长度超过100字符)'),
    (r'<script[^>]*>[\s\S]{0,2000}(?:赌场|博彩平台|彩票平台|开奖结果|娱乐城|澳门赌场|威尼斯人|mg电子|pt电子|百家乐|六合彩|pc蛋蛋|外围投注)', '赌博关键词注入', 'high', '源码中被注入赌博相关内容'),
    (r'<script[^>]*>[\s\S]{0,2000}(?:色情网站|成人视频|裸聊|一夜情|约炮|上门服务| AV电影| AV视频)', '色情关键词注入', 'high', '源码中被注入色情相关内容'),
    (r'<script[^>]*>[\s\S]{0,2000}(?:代开发票|代开.*发票|出售.*银行卡|办.*证件|刻章.*办)', '违法信息注入', 'high', '源码中被注入违法广告'),
    (r'display\s*:\s*none[^>]*>[\s\S]{0,500}(?:赌场|博彩|彩票|开奖|娱乐城|色情|裸聊|代开发票|办证)', '隐藏div黑链', 'high', 'display:none的div中藏有黑链/黑帽SEO内容'),
    (r'<div[^>]*(?:style\s*=\s*["\'][^"\']*position\s*:\s*absolute[^"\']*left\s*:\s*-\d{4,}|style\s*=\s*["\'][^"\']*top\s*:\s*-\d{4,})', '绝对定位隐藏内容', 'medium', '内容被移出可视区域(偏移超过1000px)，可能藏有黑链'),
    (r'createElement\s*\(\s*["\']script["\']\s*\)[\s\S]{0,100}\.src\s*=\s*["\'](?:https?:)?//(?!(?:[\w.-]*\.)*(?:baidu|google|googleapis|jquery|gtimg|tencent|qpic|staticfile|jsdelivr|unpkg|cdnjs)\b)', '动态创建外部脚本', 'medium', '动态创建script标签引用不常见的外部脚本'),
    (r'\.php\?\w+=|\.asp\?\w+=|\.jsp\?\w=', '动态脚本引用', 'low', '检测到动态脚本引用(带参数)，请确认是否为正常功能'),
    (r'src\s*=\s*["\']https?://[^\s"\']+\.ru/(?:[^\s"\']*\.js)?', '可疑.ru域名引用', 'medium', '引用了俄罗斯域名的脚本，常见于挂马'),
    (r'vbscript:|data:text/html;base64', '危险协议', 'high', '使用了vbscript或data:html协议，可能用于攻击'),
]


def _fetch_source(url, user_agent, referer=None, timeout=20):
    """用指定UA抓取网页源码"""
    headers = {
        'User-Agent': user_agent,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Connection': 'keep-alive',
    }
    if referer:
        headers['Referer'] = referer

    resp = _requests.get(url, headers=headers, timeout=timeout, allow_redirects=True, verify=False)
    # 编码处理
    if resp.encoding and resp.encoding.lower() == 'iso-8859-1':
        resp.encoding = resp.apparent_encoding or 'utf-8'
    return resp


def _run_security_diagnosis(html, url):
    """对HTML源码进行安全诊断"""
    findings = []
    for pattern, name, severity, desc in SUSPICIOUS_PATTERNS:
        matches = _re.findall(pattern, html, _re.IGNORECASE)
        if matches:
            # 截取第一个匹配的上下文
            m = _re.search(pattern, html, _re.IGNORECASE)
            if m:
                start = max(0, m.start() - 50)
                end = min(len(html), m.end() + 100)
                snippet = html[start:end].replace('\n', ' ').replace('\r', '')
                if len(snippet) > 200:
                    snippet = snippet[:200] + '...'
            else:
                snippet = ''
            findings.append({
                'name': name,
                'severity': severity,
                'description': desc,
                'count': len(matches),
                'snippet': snippet
            })

    # 补充检查：统计脚本/iframe数量
    soup = _BS(html, 'html.parser')
    script_count = len(soup.find_all('script'))
    iframe_count = len(soup.find_all('iframe'))
    external_scripts = [s.get('src', '') for s in soup.find_all('script') if s.get('src')]
    external_iframes = [i.get('src', '') for i in soup.find_all('iframe') if i.get('src')]

    # 统计严重程度
    high_count = sum(1 for f in findings if f['severity'] == 'high')
    medium_count = sum(1 for f in findings if f['severity'] == 'medium')
    low_count = sum(1 for f in findings if f['severity'] == 'low')

    if high_count > 0:
        risk_level = 'danger'
        risk_text = '高风险'
        risk_summary = f'发现 {high_count} 个高危问题，网站可能已被攻击或篡改，请立即处理！'
    elif medium_count > 0:
        risk_level = 'warning'
        risk_text = '中等风险'
        risk_summary = f'发现 {medium_count} 个中等问题、{low_count} 个低危问题，建议进一步排查'
    elif low_count > 0:
        risk_level = 'info'
        risk_text = '低风险'
        risk_summary = f'发现 {low_count} 个低危问题，一般为正常功能，建议确认'
    else:
        risk_level = 'safe'
        risk_text = '安全'
        risk_summary = '未发现明显的攻击或挂马痕迹'

    return {
        'risk_level': risk_level,
        'risk_text': risk_text,
        'risk_summary': risk_summary,
        'findings': findings,
        'stats': {
            'script_count': script_count,
            'iframe_count': iframe_count,
            'external_scripts': external_scripts[:10],
            'external_iframes': external_iframes[:10],
            'html_size': len(html),
            'high_count': high_count,
            'medium_count': medium_count,
            'low_count': low_count
        }
    }


def _query_baidu_index(domain, timeout=15):
    """查询百度site:收录情况 - 使用session获取cookie绕过验证"""
    try:
        session = _requests.Session()
        session.headers.update({
            'User-Agent': UA_PC,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive',
        })

        # 第1步: 访问百度首页获取BAIDUID cookie
        try:
            session.get('https://www.baidu.com/', timeout=8, verify=False)
        except Exception:
            pass

        # 第2步: 用session cookie搜索site:domain
        search_url = 'https://www.baidu.com/s'
        params = {'wd': f'site:{domain}', 'rn': 10, 'ie': 'utf-8'}
        session.headers['Referer'] = 'https://www.baidu.com/'
        resp = session.get(search_url, params=params, timeout=timeout, verify=False)

        if resp.encoding and resp.encoding.lower() == 'iso-8859-1':
            resp.encoding = resp.apparent_encoding or 'utf-8'

        html = resp.text

        # 如果被验证页面拦截，尝试Bing作为备选
        if len(html) < 3000 and 'wappass' in html:
            return _query_bing_index(domain, timeout)

        soup = _BS(html, 'html.parser')
        results = []

        # 提取收录数量
        count_patterns = [
            r'找到相关结果[约]?(?:([\d,]+))个',
            r'找到相关网页[约]?(?:([\d,]+))篇',
            r'百度为您找到相关结果[约]?(?:([\d,]+))个',
            r'该网站共有(?:([\d,]+))个网页被百度收录',
            r'百度找到相关结果[约]?(?:([\d,]+))个',
            r'约有(?:([\d,]+))条',
        ]
        total_count = None
        for p in count_patterns:
            m = _re.search(p, html)
            if m:
                total_count = m.group(1).replace(',', '')
                break

        # 提取搜索结果
        result_items = soup.select('.result.c-container, .result-op, .result')
        if not result_items:
            result_items = soup.find_all('div', class_=lambda c: c and 'result' in str(c))

        for item in result_items:
            title_tag = item.select_one('h3 a')
            title = title_tag.get_text(strip=True) if title_tag else ''
            href = title_tag.get('href', '') if title_tag else ''
            url_tag = item.select_one('.c-showurl, .c-color-green, [class*="url"]')
            show_url = url_tag.get_text(strip=True) if url_tag else ''
            abstract_tag = item.select_one('.c-abstract, [class*="abstract"], [content]')
            abstract = abstract_tag.get_text(strip=True) if abstract_tag else ''
            if title:
                results.append({
                    'title': title,
                    'url': show_url or href,
                    'abstract': abstract[:150] if abstract else ''
                })

        # 如果百度没返回结果，尝试Bing
        if not total_count and not results:
            bing_result = _query_bing_index(domain, timeout)
            if bing_result.get('success') and (bing_result.get('total_count') or bing_result.get('results')):
                bing_result['note'] = '百度搜索触发验证，以下为Bing收录数据（仅供参考）'
                return bing_result

        return {
            'success': True,
            'domain': domain,
            'total_count': total_count if total_count else (f'>{len(results)}' if results else None),
            'results': results[:10],
            'search_url': f'https://www.baidu.com/s?wd=site:{domain}',
            'engine': 'baidu'
        }
    except Exception as e:
        return {
            'success': False,
            'message': f'查询百度收录失败: {str(e)}',
            'domain': domain,
            'total_count': None,
            'results': []
        }


def _query_bing_index(domain, timeout=15):
    """使用Bing查询site:收录情况（百度验证时的备选方案）"""
    try:
        search_url = 'https://www.bing.com/search'
        params = {'q': f'site:{domain}', 'count': 10}
        headers = {
            'User-Agent': UA_PC,
            'Accept': 'text/html,application/xhtml+xml',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }
        resp = _requests.get(search_url, params=params, headers=headers, timeout=timeout, verify=False)
        if resp.encoding and resp.encoding.lower() == 'iso-8859-1':
            resp.encoding = resp.apparent_encoding or 'utf-8'

        html = resp.text
        soup = _BS(html, 'html.parser')
        results = []

        # Bing 收录数量
        count_patterns = [
            r'([\d,]+)\s*条结果',
            r'([\d,]+)\s*results',
            r'共有\s*([\d,]+)\s*条',
        ]
        total_count = None
        for p in count_patterns:
            m = _re.search(p, html)
            if m:
                total_count = m.group(1).replace(',', '')
                break

        # Bing搜索结果
        result_items = soup.select('.b_algo, .b_algoFresh')
        for item in result_items:
            title_tag = item.select_one('h2 a')
            title = title_tag.get_text(strip=True) if title_tag else ''
            href = title_tag.get('href', '') if title_tag else ''
            abstract_tag = item.select_one('.b_caption p, p')
            abstract = abstract_tag.get_text(strip=True) if abstract_tag else ''
            if title:
                results.append({
                    'title': title,
                    'url': href,
                    'abstract': abstract[:150] if abstract else ''
                })

        return {
            'success': True,
            'domain': domain,
            'total_count': total_count,
            'results': results[:10],
            'search_url': f'https://www.bing.com/search?q=site:{domain}',
            'engine': 'bing'
        }
    except Exception as e:
        return {
            'success': False,
            'message': f'Bing查询也失败: {str(e)}',
            'domain': domain,
            'total_count': None,
            'results': []
        }


@app.route('/api/fetch-source', methods=['POST'])
def api_fetch_source():
    """抓取网站源码 - PC/手机/百度来路三种模式"""
    data = request.get_json()
    url = (data.get('url') or '').strip()
    if not url:
        return jsonify({'success': False, 'message': '请输入网址'})

    if not url.startswith('http'):
        url = 'https://' + url

    mode = data.get('mode', 'pc')  # pc / mobile / baidu

    try:
        if mode == 'mobile':
            ua = UA_MOBILE
            referer = None
        elif mode == 'baidu':
            ua = UA_PC
            referer = 'https://www.baidu.com/'
        else:
            ua = UA_PC
            referer = None

        resp = _fetch_source(url, ua, referer)

        html = resp.text
        final_url = resp.url
        status = resp.status_code

        # 提取TDK
        soup = _BS(html, 'html.parser')
        title = soup.title.string.strip() if soup.title and soup.title.string else ''
        desc_tag = soup.find('meta', attrs={'name': _re.compile(r'description', _re.I)})
        desc = desc_tag.get('content', '') if desc_tag else ''
        kw_tag = soup.find('meta', attrs={'name': _re.compile(r'keywords', _re.I)})
        keywords = kw_tag.get('content', '') if kw_tag else ''

        # 同时做安全诊断
        diagnosis = _run_security_diagnosis(html, url)

        return jsonify({
            'success': True,
            'mode': mode,
            'url': url,
            'final_url': final_url,
            'status': status,
            'encoding': resp.encoding or 'utf-8',
            'html': html,
            'html_size': len(html),
            'tdk': {
                'title': title,
                'description': desc,
                'keywords': keywords
            },
            'diagnosis': diagnosis
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'抓取失败: {str(e)}'})


@app.route('/api/baidu-index', methods=['POST'])
def api_baidu_index():
    """查询百度site:收录情况"""
    data = request.get_json()
    url = (data.get('url') or '').strip()
    if not url:
        return jsonify({'success': False, 'message': '请输入网址'})

    # 提取域名
    parsed = urlparse(url if url.startswith('http') else 'https://' + url)
    domain = parsed.netloc.lower()
    if domain.startswith('www.'):
        domain = domain[4:]

    if not domain:
        return jsonify({'success': False, 'message': '无法解析域名'})

    result = _query_baidu_index(domain)
    return jsonify(result)


@app.route('/api/diagnose', methods=['POST'])
def api_diagnose():
    """单独对URL进行安全诊断"""
    data = request.get_json()
    url = (data.get('url') or '').strip()
    if not url:
        return jsonify({'success': False, 'message': '请输入网址'})

    if not url.startswith('http'):
        url = 'https://' + url

    try:
        # 分别用PC和手机UA抓取，对比差异
        resp_pc = _fetch_source(url, UA_PC)
        html_pc = resp_pc.text

        resp_mobile = _fetch_source(url, UA_MOBILE)
        html_mobile = resp_mobile.text

        diag_pc = _run_security_diagnosis(html_pc, url)
        diag_mobile = _run_security_diagnosis(html_mobile, url)

        # 对比PC和手机版差异
        size_diff = abs(len(html_pc) - len(html_mobile))
        pc_only_findings = [f['name'] for f in diag_pc['findings'] if f['name'] not in [x['name'] for x in diag_mobile['findings']]]
        mobile_only_findings = [f['name'] for f in diag_mobile['findings'] if f['name'] not in [x['name'] for x in diag_pc['findings']]]

        # 百度蜘蛛视角
        resp_spider = _fetch_source(url, UA_BAIDU_SPIDER)
        html_spider = resp_spider.text
        diag_spider = _run_security_diagnosis(html_spider, url)

        return jsonify({
            'success': True,
            'url': url,
            'pc': {
                'status': resp_pc.status_code,
                'final_url': resp_pc.url,
                'html_size': len(html_pc),
                'tdk': {
                    'title': (_BS(html_pc, 'html.parser').title.string.strip() if _BS(html_pc, 'html.parser').title and _BS(html_pc, 'html.parser').title.string else ''),
                },
                'diagnosis': diag_pc
            },
            'mobile': {
                'status': resp_mobile.status_code,
                'final_url': resp_mobile.url,
                'html_size': len(html_mobile),
                'diagnosis': diag_mobile
            },
            'spider': {
                'status': resp_spider.status_code,
                'html_size': len(html_spider),
                'diagnosis': diag_spider
            },
            'comparison': {
                'size_diff': size_diff,
                'pc_only_findings': pc_only_findings,
                'mobile_only_findings': mobile_only_findings,
                'size_diff_percent': round(size_diff / max(len(html_pc), 1) * 100, 1)
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'诊断失败: {str(e)}'})


# ==================== URL提取 & 百度推送 ====================

def _normalize_domain(url):
    """从URL中提取域名（含www前缀，用于百度推送站点匹配）"""
    url = url.strip()
    if not url:
        return ''
    if '://' not in url:
        url = 'https://' + url
    parsed = urlparse(url)
    return parsed.netloc.lower()


def _get_root_domain(url):
    """提取根域名（不含www），用于同域名判断"""
    domain = _normalize_domain(url)
    if domain.startswith('www.'):
        domain = domain[4:]
    return domain


def _extract_urls_from_website(url, max_depth=1, timeout=20):
    """
    从网站提取所有URL
    1. 先尝试抓取 sitemap.xml
    2. 再抓取首页解析所有 <a href> 链接
    返回去重后的URL列表
    """
    original_url = url.strip()
    if not original_url.startswith('http'):
        original_url = 'https://' + original_url

    root_domain = _get_root_domain(original_url)
    if not root_domain:
        return {'success': False, 'message': '无法解析域名'}

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                       '(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    }

    found_urls = set()

    # 策略1: 尝试 sitemap.xml
    sitemap_urls = [f'https://{root_domain}/sitemap.xml', f'https://www.{root_domain}/sitemap.xml']
    for sm_url in sitemap_urls:
        try:
            resp = _requests.get(sm_url, headers=headers, timeout=timeout, verify=False)
            if resp.status_code == 200 and ('<urlset' in resp.text[:500] or '<sitemap' in resp.text[:500]):
                soup = _BS(resp.text, 'html.parser')
                locs = soup.find_all('loc')
                for loc in locs:
                    u = loc.get_text(strip=True)
                    if u and u.startswith('http'):
                        found_urls.add(u)
                break
        except Exception:
            pass

    # 策略2: 抓取首页，解析 <a href> 链接
    try:
        resp = _requests.get(original_url, headers=headers, timeout=timeout, verify=False, allow_redirects=True)
        if resp.encoding and resp.encoding.lower() == 'iso-8859-1':
            resp.encoding = resp.apparent_encoding or 'utf-8'

        html = resp.text
        final_url = resp.url
        soup = _BS(html, 'html.parser')

        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href'].strip()
            if not href or href.startswith('#') or href.startswith('javascript:') or href.startswith('mailto:'):
                continue
            # 转为绝对URL
            full_url = urljoin(final_url, href)
            # 去掉fragment
            full_url = full_url.split('#')[0]
            # 只保留同域名URL
            link_root = _get_root_domain(full_url)
            if link_root == root_domain:
                found_urls.add(full_url)

        # 如果max_depth > 1，继续抓取子页面
        if max_depth > 1 and len(found_urls) < 200:
            to_crawl = list(found_urls)[:max_depth * 20]
            crawled = {original_url}
            for sub_url in to_crawl:
                if sub_url in crawled:
                    continue
                crawled.add(sub_url)
                try:
                    sub_resp = _requests.get(sub_url, headers=headers, timeout=10, verify=False, allow_redirects=True)
                    if sub_resp.encoding and sub_resp.encoding.lower() == 'iso-8859-1':
                        sub_resp.encoding = sub_resp.apparent_encoding or 'utf-8'
                    sub_soup = _BS(sub_resp.text, 'html.parser')
                    for a_tag in sub_soup.find_all('a', href=True):
                        href = a_tag['href'].strip()
                        if not href or href.startswith('#') or href.startswith('javascript:') or href.startswith('mailto:'):
                            continue
                        full_url = urljoin(sub_resp.url, href)
                        full_url = full_url.split('#')[0]
                        link_root = _get_root_domain(full_url)
                        if link_root == root_domain:
                            found_urls.add(full_url)
                except Exception:
                    continue

    except Exception as e:
        if not found_urls:
            return {'success': False, 'message': f'抓取首页失败: {str(e)[:150]}'}

    if not found_urls:
        return {'success': False, 'message': '未提取到任何URL'}

    # 清理和排序
    url_list = sorted(found_urls)
    return {
        'success': True,
        'domain': root_domain,
        'urls': url_list,
        'count': len(url_list),
        'source': 'sitemap + homepage' if len(url_list) > 5 else 'homepage'
    }


def _do_baidu_push(site_domain, token, urls, push_type='daily'):
    """
    向百度推送URL
    API文档: http://ziyuan.baidu.com/linksubmit/index
    普通收录: POST http://data.zz.baidu.com/urls?site=xxx&token=xxx
    快速收录: POST http://data.zz.baidu.com/urls?site=xxx&token=xxx&type=daily
    请求体: text/plain，每行一个URL
    """
    push_url = f'http://data.zz.baidu.com/urls?site={site_domain}&token={token}'
    if push_type == 'daily':
        push_url += '&type=daily'

    # 构建请求体：每行一个URL
    body = '\n'.join(urls)

    try:
        resp = _requests.post(
            push_url,
            data=body.encode('utf-8'),
            headers={'Content-Type': 'text/plain'},
            timeout=30
        )
        result = resp.json()

        # 百度返回格式:
        # 成功: {"remain":4999999,"success":1}
        # 失败: {"error":400,"message":"..."} 或 {"error":401,"message":"token is not valid"}
        if 'error' in result:
            return {
                'success': False,
                'message': result.get('message', '推送失败'),
                'error_code': result.get('error', 0),
                'raw': result
            }
        else:
            return {
                'success': True,
                'remain': result.get('remain', 0),
                'success_count': result.get('success', 0),
                'not_same_site': result.get('not_same_site', []),
                'not_valid': result.get('not_valid', []),
                'raw': result
            }
    except _requests.exceptions.Timeout:
        return {'success': False, 'message': '百度API请求超时'}
    except Exception as e:
        return {'success': False, 'message': f'推送请求异常: {str(e)[:150]}'}


@app.route('/url-push')
def url_push_page():
    conn = get_db()
    customers = conn.execute('SELECT id, name, website_url FROM customers ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('url_push.html', customers=customers)


# ---- URL提取 API ----

@app.route('/api/extract-urls', methods=['POST'])
def api_extract_urls():
    """从网站提取所有URL"""
    data = request.get_json()
    url = (data.get('url') or '').strip()
    customer_id = data.get('customer_id')
    customer_name = data.get('customer_name', '')
    max_depth = int(data.get('max_depth', 1))

    if not url:
        return jsonify({'success': False, 'message': '请输入网址'})

    # 提取URL
    result = _extract_urls_from_website(url, max_depth=max_depth)
    if not result['success']:
        return jsonify(result)

    # 存入数据库
    conn = get_db()
    site_domain = result['domain']
    new_count = 0
    dup_count = 0

    for u in result['urls']:
        try:
            parsed = urlparse(u)
            url_path = parsed.path or '/'
            conn.execute('''
                INSERT OR IGNORE INTO site_urls (customer_id, customer_name, site_domain, url, url_path)
                VALUES (?, ?, ?, ?, ?)
            ''', (customer_id, customer_name, site_domain, u, url_path))
            if conn.total_changes > 0:
                new_count += 1
            else:
                dup_count += 1
        except Exception:
            dup_count += 1

    # 更新该域名的URL关联到客户
    if customer_id:
        conn.execute('UPDATE site_urls SET customer_id = ?, customer_name = ? WHERE site_domain = ? AND customer_id IS NULL',
                     (customer_id, customer_name, site_domain))

    conn.commit()
    total = conn.execute('SELECT COUNT(*) as c FROM site_urls WHERE site_domain = ?', (site_domain,)).fetchone()['c']
    conn.close()

    return jsonify({
        'success': True,
        'domain': site_domain,
        'extracted_count': result['count'],
        'new_count': new_count,
        'dup_count': dup_count,
        'total_count': total,
        'urls': result['urls'][:50],  # 返回前50个预览
        'source': result.get('source', '')
    })


@app.route('/api/site-urls')
def api_list_site_urls():
    """获取已提取的URL列表"""
    customer_id = request.args.get('customer_id', '').strip()
    domain = request.args.get('domain', '').strip()
    status = request.args.get('status', '').strip()
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 100))

    conn = get_db()
    sql = 'SELECT * FROM site_urls WHERE 1=1'
    params = []

    if customer_id:
        sql += ' AND customer_id = ?'
        params.append(customer_id)
    if domain:
        sql += ' AND site_domain = ?'
        params.append(domain)
    if status:
        sql += ' AND push_status = ?'
        params.append(status)

    # 统计总数
    count_sql = sql.replace('SELECT *', 'SELECT COUNT(*) as c')
    total = conn.execute(count_sql, params).fetchone()['c']

    # 分页
    sql += ' ORDER BY id ASC LIMIT ? OFFSET ?'
    params.extend([per_page, (page - 1) * per_page])
    rows = conn.execute(sql, params).fetchall()

    # 获取域名汇总
    domains = conn.execute('''
        SELECT site_domain, COUNT(*) as cnt,
               SUM(CASE WHEN push_status='pushed' THEN 1 ELSE 0 END) as pushed,
               SUM(CASE WHEN push_status='pending' THEN 1 ELSE 0 END) as pending,
               SUM(CASE WHEN push_status='failed' THEN 1 ELSE 0 END) as failed
        FROM site_urls GROUP BY site_domain ORDER BY cnt DESC
    ''').fetchall()

    conn.close()

    return jsonify({
        'success': True,
        'urls': [dict(r) for r in rows],
        'total': total,
        'page': page,
        'per_page': per_page,
        'domains': [dict(r) for r in domains]
    })


@app.route('/api/site-urls/<int:url_id>', methods=['DELETE'])
def api_delete_site_url(url_id):
    conn = get_db()
    conn.execute('DELETE FROM site_urls WHERE id = ?', (url_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'URL已删除'})


@app.route('/api/site-urls/clear', methods=['POST'])
def api_clear_site_urls():
    """清空指定域名的URL"""
    data = request.get_json()
    domain = (data.get('domain') or '').strip()
    customer_id = data.get('customer_id')

    conn = get_db()
    if domain:
        conn.execute('DELETE FROM site_urls WHERE site_domain = ?', (domain,))
    elif customer_id:
        conn.execute('DELETE FROM site_urls WHERE customer_id = ?', (customer_id,))
    else:
        conn.execute('DELETE FROM site_urls')
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'URL记录已清空'})


# ---- 百度Token API ----

@app.route('/api/baidu-tokens')
def api_list_baidu_tokens():
    conn = get_db()
    rows = conn.execute('SELECT * FROM baidu_tokens ORDER BY id DESC').fetchall()
    conn.close()
    return jsonify({'success': True, 'tokens': [dict(r) for r in rows]})


@app.route('/api/baidu-tokens', methods=['POST'])
def api_add_baidu_token():
    data = request.get_json()
    site_domain = (data.get('site_domain') or '').strip().lower()
    token = (data.get('token') or '').strip()
    push_type = data.get('push_type', 'daily')

    if not site_domain:
        return jsonify({'success': False, 'message': '请输入站点域名'})
    if not token:
        return jsonify({'success': False, 'message': '请输入推送Token'})
    if push_type not in ('daily', 'normal'):
        push_type = 'daily'

    conn = get_db()
    try:
        conn.execute('''
            INSERT OR REPLACE INTO baidu_tokens (site_domain, token, push_type, updated_at)
            VALUES (?, ?, ?, datetime('now','localtime'))
        ''', (site_domain, token, push_type))
        conn.commit()
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': f'保存失败: {str(e)}'})
    conn.close()
    return jsonify({'success': True, 'message': 'Token已保存'})


@app.route('/api/baidu-tokens/<int:tid>', methods=['DELETE'])
def api_delete_baidu_token(tid):
    conn = get_db()
    conn.execute('DELETE FROM baidu_tokens WHERE id = ?', (tid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Token已删除'})


# ---- 百度推送 API ----

@app.route('/api/baidu-push', methods=['POST'])
def api_baidu_push():
    """推送URL到百度"""
    data = request.get_json()
    domain = (data.get('domain') or '').strip().lower()
    url_ids = data.get('url_ids', [])  # 指定URL ID列表，为空则推送该域名所有pending
    push_type = data.get('push_type', 'daily')

    if not domain:
        return jsonify({'success': False, 'message': '请选择站点域名'})

    # 查找Token
    conn = get_db()
    token_row = conn.execute('SELECT * FROM baidu_tokens WHERE site_domain = ?', (domain,)).fetchone()
    if not token_row:
        conn.close()
        return jsonify({'success': False, 'message': f'未找到域名 {domain} 的百度推送Token，请先添加'})

    token = token_row['token']
    stored_push_type = token_row['push_type'] or 'daily'
    if push_type not in ('daily', 'normal'):
        push_type = stored_push_type

    # 获取待推送URL
    if url_ids:
        placeholders = ','.join('?' * len(url_ids))
        url_rows = conn.execute(
            f'SELECT * FROM site_urls WHERE id IN ({placeholders}) AND site_domain = ?',
            url_ids + [domain]
        ).fetchall()
    else:
        url_rows = conn.execute(
            'SELECT * FROM site_urls WHERE site_domain = ? AND push_status != ?',
            (domain, 'pushed')
        ).fetchall()

    if not url_rows:
        conn.close()
        return jsonify({'success': False, 'message': '没有待推送的URL'})

    # 百度推送限制：每次最多1000条
    urls_to_push = [r['url'] for r in url_rows]
    total_urls = len(urls_to_push)
    all_results = []
    total_success = 0
    total_remain = 0
    batch_size = 1000

    for i in range(0, total_urls, batch_size):
        batch = urls_to_push[i:i + batch_size]
        push_result = _do_baidu_push(domain, token, batch, push_type)

        all_results.append({
            'batch': i // batch_size + 1,
            'count': len(batch),
            'result': push_result
        })

        if push_result['success']:
            total_success += push_result.get('success_count', 0)
            total_remain = push_result.get('remain', 0)

            # 标记为已推送
            batch_url_ids = [r['id'] for r in url_rows[i:i + batch_size]]
            push_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            result_str = json.dumps(push_result.get('raw', {}), ensure_ascii=False)
            for uid in batch_url_ids:
                conn.execute('''
                    UPDATE site_urls SET push_status = 'pushed', pushed_at = ?, push_result = ?
                    WHERE id = ?
                ''', (push_time, result_str, uid))
        else:
            # 标记为失败
            batch_url_ids = [r['id'] for r in url_rows[i:i + batch_size]]
            push_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            result_str = push_result.get('message', '')
            for uid in batch_url_ids:
                conn.execute('''
                    UPDATE site_urls SET push_status = 'failed', pushed_at = ?, push_result = ?
                    WHERE id = ?
                ''', (push_time, result_str, uid))

    # 更新Token状态
    conn.execute('''
        UPDATE baidu_tokens SET remain_count = ?, last_push_at = datetime('now','localtime'),
        last_push_result = ?, updated_at = datetime('now','localtime')
        WHERE site_domain = ?
    ''', (total_remain, json.dumps({'success': total_success, 'total': total_urls}, ensure_ascii=False), domain))

    conn.commit()

    # 统计
    pushed_count = conn.execute(
        'SELECT COUNT(*) as c FROM site_urls WHERE site_domain = ? AND push_status = ?',
        (domain, 'pushed')
    ).fetchone()['c']
    pending_count = conn.execute(
        'SELECT COUNT(*) as c FROM site_urls WHERE site_domain = ? AND push_status = ?',
        (domain, 'pending')
    ).fetchone()['c']
    conn.close()

    return jsonify({
        'success': True,
        'domain': domain,
        'push_type': push_type,
        'total_pushed': total_urls,
        'success_count': total_success,
        'remain': total_remain,
        'pushed_count': pushed_count,
        'pending_count': pending_count,
        'details': all_results
    })


# ==================== 网站风险检测 ====================

import ssl as _ssl
import socket as _socket

# 高风险TLD列表
HIGH_RISK_TLDS = {'.tk', '.ml', '.ga', '.cf', '.gq', '.xyz', '.top', '.click', '.loan',
                  '.work', '.men', '.click', '.country', '.kim', '.racing', '.download',
                  '.stream', '.review', '.trade', '.date', '.cricket', '.science',
                  '.party', '.faith', '.rip', '.win', '.accountant', '.bid', '.date'}

# 已知挖矿脚本特征
CRYPTO_MINING_PATTERNS = [
    r'coinhive\.com|coin-hive\.com|cryptonight|coinimp|cryptoloot|webminerpool',
    r'miner\.start|miner\.throttle|wallet_address|monero.*mining',
    r'cryptonight-wasm|wasm\.mining|hashrate|hash_rate',
]

# 钓鱼/欺诈关键词
PHISHING_PATTERNS = [
    (r'<form[^>]*(?:action\s*=\s*["\'][^"\']*login[^"\']*["\'])[^>]*>.*?<input[^>]*type\s*=\s*["\']password', '仿冒登录表单', 'high'),
    (r'<input[^>]*type\s*=\s*["\']password["\'][^>]*>', '密码输入框', 'medium'),
    (r'<input[^>]*type\s*=\s*["\']credit|card|cvv|ccnumber', '信用卡输入框', 'high'),
    (r'(?:银行|工商银行|建设银行|农业银行|中国银行|招商银行|交通银行|支付宝|微信支付|财付通).*(?:密码|验证码|账户|账号|余额)', '仿冒金融机构关键词', 'high'),
    (r'(?:account.*verify|security.*update|confirm.*password|suspended.*account|unlock.*account)', '钓鱼欺诈英文关键词', 'high'),
    (r'(?:恭喜|中奖|抽奖|免费领|限时领取|点击领取|零元购).*(?:链接|地址|账号|账户|密码)', '钓鱼诱骗关键词', 'high'),
]


def _check_ssl_certificate(hostname, port=443, timeout=10):
    """检查SSL证书信息"""
    try:
        context = _ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = _ssl.CERT_NONE

        with _socket.create_connection((hostname, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()

        if not cert:
            return {
                'has_ssl': True,
                'valid': False,
                'message': '无法获取证书信息',
                'issuer': '',
                'not_before': '',
                'not_after': '',
                'days_remaining': 0
            }

        not_after = cert.get('notAfter', '')
        not_before = cert.get('notBefore', '')
        issuer_info = ''
        if cert.get('issuer'):
            issuer_parts = [f"{k}={v}" for item in cert['issuer'] for k, v in item.items()]
            issuer_info = ', '.join(issuer_parts[:3])

        # 解析过期时间
        from datetime import datetime as _dt
        try:
            expiry_date = _dt.strptime(not_after, '%b %d %H:%M:%S %Y %Z')
            days_remaining = (expiry_date - _dt.now()).days
        except Exception:
            days_remaining = 0

        # 重新验证证书有效性
        context2 = _ssl.create_default_context()
        try:
            with _socket.create_connection((hostname, port), timeout=timeout) as sock2:
                with context2.wrap_socket(sock2, server_hostname=hostname) as ssock2:
                    pass
            valid = True
            verify_msg = '证书有效'
        except _ssl.SSLCertVerificationError as e:
            valid = False
            verify_msg = f'证书验证失败: {e.verify_message}'
        except Exception as e:
            valid = False
            verify_msg = f'证书验证异常: {str(e)[:100]}'

        return {
            'has_ssl': True,
            'valid': valid,
            'message': verify_msg,
            'issuer': issuer_info,
            'not_before': not_before,
            'not_after': not_after,
            'days_remaining': days_remaining
        }
    except _socket.timeout:
        return {'has_ssl': False, 'valid': False, 'message': 'SSL连接超时', 'issuer': '', 'not_after': '', 'days_remaining': 0}
    except ConnectionRefusedError:
        return {'has_ssl': False, 'valid': False, 'message': '端口443未开放(无HTTPS)', 'issuer': '', 'not_after': '', 'days_remaining': 0}
    except Exception as e:
        return {'has_ssl': False, 'valid': False, 'message': f'SSL检查失败: {str(e)[:100]}', 'issuer': '', 'not_after': '', 'days_remaining': 0}


def _check_security_headers(resp):
    """检查HTTP安全响应头"""
    headers = {k.lower(): v for k, v in resp.headers.items()}
    checks = []

    security_headers = {
        'strict-transport-security': {'name': 'HSTS (严格传输安全)', 'severity': 'medium', 'desc': '未启用HSTS，存在HTTPS降级攻击风险'},
        'content-security-policy': {'name': 'CSP (内容安全策略)', 'severity': 'medium', 'desc': '未配置CSP，存在XSS攻击风险'},
        'x-frame-options': {'name': 'X-Frame-Options', 'severity': 'low', 'desc': '未设置防点击劫持头，存在被iframe嵌入风险'},
        'x-content-type-options': {'name': 'X-Content-Type-Options', 'severity': 'low', 'desc': '未设置MIME类型嗅探防护'},
        'x-xss-protection': {'name': 'X-XSS-Protection', 'severity': 'low', 'desc': '未启用浏览器XSS过滤'},
        'referrer-policy': {'name': 'Referrer-Policy', 'severity': 'info', 'desc': '未设置Referer策略，可能泄露来源信息'},
        'permissions-policy': {'name': 'Permissions-Policy', 'severity': 'info', 'desc': '未设置浏览器权限策略'},
    }

    for header, info in security_headers.items():
        present = header in headers
        value = headers.get(header, '')
        checks.append({
            'name': info['name'],
            'header': header,
            'present': present,
            'value': value[:100] if value else '',
            'severity': info['severity'] if not present else 'safe',
            'desc': '' if present else info['desc']
        })

    return checks


def _check_content_safety(html, url):
    """检查页面内容安全性"""
    findings = []

    # 复用已有的可疑模式检测
    for pattern, name, severity, desc in SUSPICIOUS_PATTERNS:
        matches = _re.findall(pattern, html, _re.IGNORECASE)
        if matches:
            findings.append({
                'category': 'suspicious_code',
                'name': name,
                'severity': severity,
                'description': desc,
                'count': len(matches)
            })

    # 钓鱼检测
    for pattern, name, severity in PHISHING_PATTERNS:
        matches = _re.findall(pattern, html, _re.IGNORECASE | _re.DOTALL)
        if matches:
            findings.append({
                'category': 'phishing',
                'name': name,
                'severity': severity,
                'description': f'检测到{name}特征，可能存在钓鱼欺诈风险',
                'count': len(matches)
            })

    # 挖矿脚本检测
    for pattern in CRYPTO_MINING_PATTERNS:
        matches = _re.findall(pattern, html, _re.IGNORECASE)
        if matches:
            findings.append({
                'category': 'crypto_mining',
                'name': '加密货币挖矿脚本',
                'severity': 'high',
                'description': '检测到加密货币挖矿脚本，会消耗访问者CPU资源',
                'count': len(matches)
            })

    # 统计
    soup = _BS(html, 'html.parser')
    script_count = len(soup.find_all('script'))
    iframe_count = len(soup.find_all('iframe'))
    form_count = len(soup.find_all('form'))
    external_scripts = [s.get('src', '') for s in soup.find_all('script') if s.get('src', '').startswith('http')]
    external_iframes = [i.get('src', '') for i in soup.find_all('iframe') if i.get('src', '').startswith('http')]

    # 检查是否在HTTP页面上有密码输入框
    is_https = url.startswith('https://')
    password_inputs = soup.find_all('input', {'type': 'password'})
    if password_inputs and not is_https:
        findings.append({
            'category': 'insecure_form',
            'name': 'HTTP页面存在密码输入框',
            'severity': 'high',
            'description': '在非加密的HTTP页面上检测到密码输入框，密码可能被明文传输',
            'count': len(password_inputs)
        })

    # 检查混合内容
    mixed_content = []
    if is_https:
        for tag in soup.find_all(['img', 'script', 'link', 'iframe', 'video', 'audio', 'source']):
            src = tag.get('src', '') or tag.get('href', '')
            if src.startswith('http://'):
                mixed_content.append(src[:100])

    if mixed_content:
        findings.append({
            'category': 'mixed_content',
            'name': 'HTTPS页面加载HTTP资源(混合内容)',
            'severity': 'medium',
            'description': f'检测到{len(mixed_content)}个HTTP资源在HTTPS页面上加载，可能导致浏览器警告或被中间人篡改',
            'count': len(mixed_content)
        })

    return {
        'findings': findings,
        'stats': {
            'script_count': script_count,
            'iframe_count': iframe_count,
            'form_count': form_count,
            'external_scripts': len(external_scripts),
            'external_iframes': len(external_iframes),
            'password_inputs': len(password_inputs),
            'mixed_content_count': len(mixed_content),
            'html_size': len(html)
        }
    }


def _check_domain_reputation(url):
    """检查域名信誉"""
    domain = _extract_domain(url)
    if not domain:
        return {'success': False, 'message': '无法解析域名'}

    result = {
        'domain': domain,
        'issues': [],
        'score': 0,
        'whois_info': {}
    }

    # 检查TLD风险
    tld = '.' + domain.split('.')[-1] if '.' in domain else ''
    if tld in HIGH_RISK_TLDS:
        result['issues'].append({
            'name': f'高风险域名后缀({tld})',
            'severity': 'high',
            'description': f'该域名使用了常见的高风险免费/廉价域名后缀，常被用于恶意网站'
        })
        result['score'] += 20

    # 检查IDN/Punycode域名
    try:
        if domain.startswith('xn--') or any(ord(c) > 127 for c in domain):
            result['issues'].append({
                'name': '国际化域名(IDN)',
                'severity': 'medium',
                'description': '该域名包含非ASCII字符，可能用于域名仿冒/钓鱼攻击'
            })
            result['score'] += 15
    except Exception:
        pass

    # 检查超长子域名
    parts = domain.split('.')
    if len(parts) > 5:
        result['issues'].append({
            'name': '多级子域名',
            'severity': 'low',
            'description': f'该域名包含{len(parts)}级子域名，过多层级的子域名可能用于伪装'
        })
        result['score'] += 10

    # WHOIS查询获取域名年龄等信息
    try:
        w = whois_lib.whois(domain)
        creation_date = _to_naive_datetime(w.creation_date)
        expiration_date = _to_naive_datetime(w.expiration_date)
        registrar = _format_value(w.registrar) if w.registrar else ''

        result['whois_info'] = {
            'registrar': registrar,
            'creation_date': _format_date(w.creation_date),
            'expiration_date': _format_date(w.expiration_date),
            'domain_age_days': None,
            'domain_age_years': None,
            'days_until_expiry': None
        }

        # 域名年龄检查
        if creation_date:
            domain_age_days = (datetime.now() - creation_date).days
            domain_age_years = round(domain_age_days / 365.25, 1)
            result['whois_info']['domain_age_days'] = domain_age_days
            result['whois_info']['domain_age_years'] = domain_age_years

            if domain_age_days < 7:
                result['issues'].append({
                    'name': '域名注册不足7天',
                    'severity': 'high',
                    'description': f'该域名刚注册{domain_age_days}天，新建域名常被用于钓鱼或诈骗'
                })
                result['score'] += 30
            elif domain_age_days < 30:
                result['issues'].append({
                    'name': '域名注册不足30天',
                    'severity': 'medium',
                    'description': f'该域名注册仅{domain_age_days}天，新域名需谨慎对待'
                })
                result['score'] += 20
            elif domain_age_days < 90:
                result['issues'].append({
                    'name': '域名注册不足90天',
                    'severity': 'low',
                    'description': f'该域名注册{domain_age_days}天，属于较新域名'
                })
                result['score'] += 10
            elif domain_age_days < 365:
                result['score'] += 5

        # 域名到期检查
        if expiration_date:
            days_to_expiry = (expiration_date - datetime.now()).days
            result['whois_info']['days_until_expiry'] = days_to_expiry
            if days_to_expiry < 0:
                result['issues'].append({
                    'name': '域名已过期',
                    'severity': 'high',
                    'description': '该域名已过期，可能被他人抢注用于恶意目的'
                })
                result['score'] += 15
            elif days_to_expiry < 30:
                result['issues'].append({
                    'name': '域名即将过期',
                    'severity': 'medium',
                    'description': f'域名将在{days_to_expiry}天后过期'
                })
                result['score'] += 10

        # 检查隐私保护
        registrant = _format_value(getattr(w, 'registrant_name', '') or '')
        org = _format_value(getattr(w, 'org', '') or '')
        if not registrant and not org:
            result['issues'].append({
                'name': 'WHOIS信息被隐私保护',
                'severity': 'low',
                'description': '域名所有者信息被隐私保护隐藏，虽然合法但需留意'
            })
            result['score'] += 5

    except Exception as e:
        result['whois_info']['error'] = f'WHOIS查询失败: {str(e)[:100]}'

    return result


def _check_external_reputation(url, domain):
    """检查外部平台对网站的评价"""
    results = []
    headers = {
        'User-Agent': UA_PC,
        'Accept': 'application/json, text/html, */*',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    }

    # 1. 腾讯安全检测 (覆盖微信、QQ)
    try:
        qq_api = 'https://cgi.urlsec.qq.com/index.php'
        params = {'m': 'check', 'a': 'check', 'url': url, 'output': 'json'}
        resp = _requests.get(qq_api, params=params, headers=headers, timeout=10, verify=False)
        if resp.status_code == 200:
            try:
                data = resp.json()
                threat_types = []
                level = 'unknown'
                if isinstance(data, dict):
                    re_data = data.get('data', data)
                    if isinstance(re_data, dict):
                        types = re_data.get('threat_types', [])
                        if isinstance(types, list):
                            threat_types = types
                        elif isinstance(types, str):
                            threat_types = [types]
                        level = re_data.get('level', 'unknown')
                        if level == 0 or level == '0':
                            level = 'safe'
                        elif level in (1, '1'):
                            level = 'suspicious'
                        elif level in (2, '2', 3, '3'):
                            level = 'dangerous'

                is_safe = not threat_types
                results.append({
                    'platform': '腾讯安全(微信/QQ)',
                    'icon': 'fa-weixin',
                    'status': 'safe' if is_safe else 'dangerous',
                    'message': '安全' if is_safe else f'被标记为: {", ".join(threat_types)}',
                    'threat_types': threat_types,
                    'detail': f'检测等级: {level}'
                })
            except Exception:
                results.append({
                    'platform': '腾讯安全(微信/QQ)',
                    'icon': 'fa-weixin',
                    'status': 'unknown',
                    'message': '无法解析响应',
                    'detail': ''
                })
        else:
            results.append({
                'platform': '腾讯安全(微信/QQ)',
                'icon': 'fa-weixin',
                'status': 'unknown',
                'message': f'HTTP {resp.status_code}',
                'detail': ''
            })
    except Exception as e:
        results.append({
            'platform': '腾讯安全(微信/QQ)',
            'icon': 'fa-weixin',
            'status': 'error',
            'message': f'查询失败: {str(e)[:80]}',
            'detail': ''
        })

    # 2. 360安全检测
    try:
        api_360 = 'https://urlssc.360.cn/getinfo'
        params = {'url': url, 'cb': 'callback'}
        resp_360 = _requests.get(api_360, params=params, headers=headers, timeout=10, verify=False)
        if resp_360.status_code == 200:
            text = resp_360.text
            # 尝试解析JSONP
            try:
                if text.startswith('callback') or text.startswith('('):
                    json_str = text[text.index('(') + 1:text.rindex(')')]
                    data = json.loads(json_str)
                else:
                    data = json.loads(text)

                data_part = data.get('data', data) if isinstance(data, dict) else {}
                is_malicious = data_part.get('is_malicious', 0) if isinstance(data_part, dict) else 0
                threat_type = data_part.get('threat_type', '') if isinstance(data_part, dict) else ''

                if is_malicious == 0 or is_malicious == '0':
                    results.append({
                        'platform': '360安全检测',
                        'icon': 'fa-shield',
                        'status': 'safe',
                        'message': '安全',
                        'detail': '360未检测到风险'
                    })
                else:
                    results.append({
                        'platform': '360安全检测',
                        'icon': 'fa-shield',
                        'status': 'dangerous',
                        'message': f'被标记为: {threat_type or "恶意网站"}',
                        'detail': f'风险类型: {threat_type}'
                    })
            except Exception:
                # 尝试直接解析为JSON
                try:
                    data = resp_360.json()
                    is_malicious = 0
                    if isinstance(data, dict):
                        d = data.get('data', data)
                        if isinstance(d, dict):
                            is_malicious = d.get('is_malicious', 0)
                    if is_malicious:
                        results.append({
                            'platform': '360安全检测',
                            'icon': 'fa-shield',
                            'status': 'dangerous',
                            'message': '被标记为恶意网站',
                            'detail': ''
                        })
                    else:
                        results.append({
                            'platform': '360安全检测',
                            'icon': 'fa-shield',
                            'status': 'safe',
                            'message': '安全',
                            'detail': '360未检测到风险'
                        })
                except Exception:
                    results.append({
                        'platform': '360安全检测',
                        'icon': 'fa-shield',
                        'status': 'unknown',
                        'message': '无法解析响应',
                        'detail': ''
                    })
        else:
            results.append({
                'platform': '360安全检测',
                'icon': 'fa-shield',
                'status': 'unknown',
                'message': f'HTTP {resp_360.status_code}',
                'detail': ''
            })
    except Exception as e:
        results.append({
            'platform': '360安全检测',
            'icon': 'fa-shield',
            'status': 'error',
            'message': f'查询失败: {str(e)[:80]}',
            'detail': ''
        })

    # 3. Google Safe Browsing (通过公开接口尝试)
    try:
        google_url = f'https://safebrowsing.googleapis.com/v4/threatMatches:find'
        # 无API Key时尝试旧的lookup接口
        old_api = f'https://sb-ssl.google.com/safebrowsing/api/lookup?client=demo&appver=1.5.2&pver=3.0&url={url}'
        resp_google = _requests.get(old_api, headers=headers, timeout=10, verify=False)
        if resp_google.status_code == 200:
            text = resp_google.text.strip()
            if text == 'ok':
                results.append({
                    'platform': 'Google安全浏览',
                    'icon': 'fa-google',
                    'status': 'safe',
                    'message': '安全',
                    'detail': 'Google Safe Browsing未检测到风险'
                })
            else:
                threats = text.split(',')
                results.append({
                    'platform': 'Google安全浏览',
                    'icon': 'fa-google',
                    'status': 'dangerous',
                    'message': f'被标记为: {", ".join(threats)}',
                    'detail': f'威胁类型: {text}'
                })
        elif resp_google.status_code == 204:
            results.append({
                'platform': 'Google安全浏览',
                'icon': 'fa-google',
                'status': 'safe',
                'message': '安全',
                'detail': 'Google Safe Browsing未检测到风险'
            })
        else:
            results.append({
                'platform': 'Google安全浏览',
                'icon': 'fa-google',
                'status': 'unknown',
                'message': f'接口不可用(HTTP {resp_google.status_code})',
                'detail': 'Google Safe Browsing API可能已更新'
            })
    except Exception as e:
        results.append({
            'platform': 'Google安全浏览',
            'icon': 'fa-google',
            'status': 'error',
            'message': f'查询失败: {str(e)[:80]}',
            'detail': ''
        })

    # 4. VirusTotal (如果有API Key)
    vt_api_key = get_setting('virustotal_api_key', '')
    if vt_api_key:
        try:
            import base64
            url_id = base64.urlsafe_b64encode(url.encode()).decode().strip('=')
            vt_api = f'https://www.virustotal.com/api/v3/urls/{url_id}'
            vt_headers = {'x-apikey': vt_api_key}
            resp_vt = _requests.get(vt_api, headers=vt_headers, timeout=15, verify=False)
            if resp_vt.status_code == 200:
                vt_data = resp_vt.json()
                attrs = vt_data.get('data', {}).get('attributes', {})
                stats = attrs.get('last_analysis_stats', {})
                malicious = stats.get('malicious', 0)
                suspicious = stats.get('suspicious', 0)
                total = sum(stats.values())

                if malicious > 0:
                    results.append({
                        'platform': 'VirusTotal',
                        'icon': 'fa-virus',
                        'status': 'dangerous',
                        'message': f'{malicious}个安全引擎标记为恶意',
                        'detail': f'共{total}个引擎检测，{malicious}个标记恶意，{suspicious}个标记可疑'
                    })
                elif suspicious > 0:
                    results.append({
                        'platform': 'VirusTotal',
                        'icon': 'fa-virus',
                        'status': 'suspicious',
                        'message': f'{suspicious}个安全引擎标记为可疑',
                        'detail': f'共{total}个引擎检测，{suspicious}个标记可疑'
                    })
                else:
                    results.append({
                        'platform': 'VirusTotal',
                        'icon': 'fa-virus',
                        'status': 'safe',
                        'message': '安全',
                        'detail': f'共{total}个安全引擎检测，均未发现风险'
                    })
            else:
                results.append({
                    'platform': 'VirusTotal',
                    'icon': 'fa-virus',
                    'status': 'unknown',
                    'message': f'API返回HTTP {resp_vt.status_code}',
                    'detail': ''
                })
        except Exception as e:
            results.append({
                'platform': 'VirusTotal',
                'icon': 'fa-virus',
                'status': 'error',
                'message': f'查询失败: {str(e)[:80]}',
                'detail': ''
            })
    else:
        results.append({
            'platform': 'VirusTotal',
            'icon': 'fa-virus',
            'status': 'unconfigured',
            'message': '未配置API Key',
            'detail': '在系统设置中配置VirusTotal API Key以启用多引擎检测'
        })

    return results


# ==================== 网站内容分类 ====================

# 网站分类关键词库（按类别）
WEBSITE_CATEGORY_KEYWORDS = {
    '电商购物': {
        'keywords': ['购物车', '加入购物车', '立即购买', '去结算', '我的订单', '商品详情', '促销', '优惠券',
                     'cart', 'add to cart', 'buy now', 'checkout', 'shop', 'store', 'price', 'sale',
                     '商品编号', '库存', '包邮', '秒杀', '拼团', '满减', '店铺', '旗舰店'],
        'tlds': ['.shop', '.store', '.buy', '.mall'],
        'icon': 'fa-cart-shopping',
    },
    '企业官网': {
        'keywords': ['关于我们', '联系我们', '公司简介', '企业文化', '发展历程', '企业荣誉', '合作伙伴',
                     'about us', 'contact us', 'company profile', 'our team', 'about company',
                     '解决方案', '产品中心', '服务项目', '成功案例', '企业资质', '营业执照'],
        'icon': 'fa-building',
    },
    '新闻媒体': {
        'keywords': ['新闻中心', '最新资讯', '行业动态', '媒体报道', '头条', '快讯', '独家',
                     'news', 'breaking', 'latest', 'headlines', 'press release',
                     '编辑', '记者', '来源', '转载', '责任编辑'],
        'icon': 'fa-newspaper',
    },
    '博客个人': {
        'keywords': ['博客', '个人主页', '关于我', '归档', '标签', '分类', '留言板', '友情链接',
                     'blog', 'about me', 'archives', 'tags', 'categories', 'guestbook',
                     '技术博客', '学习笔记', '随笔', '个人网站', '独立博客'],
        'icon': 'fa-blog',
    },
    '教育学术': {
        'keywords': ['学校', '大学', '学院', '课程', '招生', '教务处', '图书馆', '学术',
                     'university', 'college', 'school', 'course', 'admission', 'academic',
                     '教育', '培训', '学习', '考试', '证书', '毕业论文', '科研'],
        'tlds': ['.edu', '.edu.cn', '.ac.cn'],
        'icon': 'fa-graduation-cap',
    },
    '政府机构': {
        'keywords': ['政务', '政府', '公告', '公示', '政策', '法规', '办事指南', '便民服务',
                     '政务服务', '信息公开', '市长信箱', '信访', '行政审批'],
        'tlds': ['.gov.cn', '.gov'],
        'icon': 'fa-landmark',
    },
    '论坛社区': {
        'keywords': ['论坛', '社区', '帖子', '发帖', '回帖', '版块', '版主', '注册会员',
                     'forum', 'community', 'post', 'reply', 'thread', 'board',
                     '话题', '圈子', '广场', '热议', '精华'],
        'icon': 'fa-comments',
    },
    '视频娱乐': {
        'keywords': ['视频', '直播', '影视', '综艺', '动漫', '电视剧', '电影', '娱乐',
                     'video', 'live', 'movie', 'tv show', 'entertainment', 'streaming',
                     '播放', '弹幕', '频道', '订阅', 'UP主'],
        'icon': 'fa-video',
    },
    '金融财经': {
        'keywords': ['股票', '基金', '理财', '投资', '银行', '保险', '证券', '期货',
                     'stock', 'fund', 'invest', 'finance', 'bank', 'insurance',
                     '行情', '交易', '汇率', '利率', '贷款', '信用卡', 'A股'],
        'icon': 'fa-chart-line',
    },
    '医疗健康': {
        'keywords': ['医院', '医疗', '健康', '门诊', '预约挂号', '医生', '科室', '体检',
                     'hospital', 'medical', 'health', 'doctor', 'clinic', 'appointment',
                     '药品', '保健', '养生', '中医', '问诊'],
        'icon': 'fa-hospital',
    },
    '旅游出行': {
        'keywords': ['旅游', '酒店', '机票', '景点', '攻略', '自由行', '跟团游', '签证',
                     'travel', 'hotel', 'flight', 'tour', 'trip', 'booking',
                     '民宿', '度假', '自驾', '门票'],
        'icon': 'fa-plane',
    },
    '技术开发': {
        'keywords': ['API', 'SDK', '开发文档', '开发者', '开源', 'GitHub', '代码', '编程',
                     'API documentation', 'developer', 'open source', 'repository',
                     '接口文档', '技术文档', '前端', '后端', '云服务', '部署'],
        'icon': 'fa-code',
    },
    '招聘求职': {
        'keywords': ['招聘', '求职', '简历', '职位', '面试', '人事', 'HR', '薪资',
                     'job', 'career', 'resume', 'recruit', 'hire', 'position',
                     '岗位', '社招', '校招', '实习生'],
        'icon': 'fa-briefcase',
    },
    '餐饮美食': {
        'keywords': ['餐厅', '美食', '外卖', '点餐', '菜单', '订餐', '饮品', '小吃',
                     'restaurant', 'food', 'order', 'menu', 'delivery', 'catering',
                     '火锅', '烧烤', '咖啡', '奶茶'],
        'icon': 'fa-utensils',
    },
}


def _classify_website_content(html, url):
    """
    分析网站内容，判定网站分类
    通过TDK标题、描述、关键词、页面文本特征综合判定
    """
    soup = _BS(html, 'html.parser')
    
    # 提取文本内容
    title = soup.title.string.strip() if soup.title and soup.title.string else ''
    
    meta_desc = ''
    meta_kw = ''
    for meta in soup.find_all('meta'):
        name = (meta.get('name') or '').lower()
        if name in ('description', 'description '):
            meta_desc = meta.get('content', '')
        elif name in ('keywords', 'keywords '):
            meta_kw = meta.get('content', '')
    
    # 提取导航文本
    nav_text = ''
    for nav in soup.find_all(['nav', 'header']):
        nav_text += ' ' + nav.get_text(' ', strip=True)
    
    # 提取主要可见文本（前5000字符）
    body = soup.body
    body_text = body.get_text(' ', strip=True)[:5000] if body else ''
    
    # 提取h1-h3标题
    headings = ''
    for h in soup.find_all(['h1', 'h2', 'h3']):
        headings += ' ' + h.get_text(' ', strip=True)
    
    # 综合文本
    combined_text = f"{title} {meta_desc} {meta_kw} {nav_text} {headings} {body_text[:3000]}"
    combined_lower = combined_text.lower()
    
    # 域名后缀判断
    domain = _extract_domain(url)
    domain_lower = domain.lower()
    
    # 页面结构特征
    has_login = bool(soup.find('input', {'type': 'password'}) or soup.find(string=_re.compile(r'登录|login|sign\s*in', _re.I)))
    has_cart = bool(soup.find(string=_re.compile(r'购物车|cart|加入购物车', _re.I)))
    has_products = len(soup.find_all(['li', 'div', 'a'], class_=_re.compile(r'product|goods|item|commodity', _re.I))) > 3
    has_articles = len(soup.find_all(['article', 'div'], class_=_re.compile(r'post|article|entry|blog', _re.I))) > 2
    has_videos = len(soup.find_all(['video', 'div'], class_=_re.compile(r'video|player', _re.I))) > 0
    has_form_search = bool(soup.find('form', class_=_re.compile(r'search', _re.I)))
    
    # 分词匹配各分类
    scores = {}
    evidence_map = {}
    
    for category, config in WEBSITE_CATEGORY_KEYWORDS.items():
        score = 0
        matched = []
        for kw in config['keywords']:
            if kw.lower() in combined_lower:
                score += 1
                matched.append(kw)
        
        # TLD加分
        for tld in config.get('tlds', []):
            if domain_lower.endswith(tld):
                score += 5
        
        if matched:
            scores[category] = score
            evidence_map[category] = matched[:8]
    
    # 结构特征加成
    structure_bonuses = {
        '电商购物': has_cart * 3 + has_products * 2,
        '企业官网': has_login * 1 + bool(has_form_search) * 1 - has_cart * 5,
        '博客个人': has_articles * 2,
        '论坛社区': has_login * 2,
        '视频娱乐': has_videos * 3,
        '技术开发': bool(soup.find('code') or soup.find('pre')) * 2,
    }
    
    for cat, bonus in structure_bonuses.items():
        if cat in scores:
            scores[cat] += bonus
        elif bonus > 0:
            scores[cat] = bonus
    
    # 排序取最高分
    sorted_cats = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    
    if not sorted_cats:
        return {
            'primary_category': '综合门户',
            'primary_icon': 'fa-globe',
            'confidence': 'low',
            'confidence_text': '无法确定（特征不足）',
            'all_categories': [],
            'evidence': [],
            'title': title[:100],
            'description': meta_desc[:200],
        }
    
    top = sorted_cats[0]
    primary = top[0]
    primary_score = top[1]
    
    # 置信度
    if primary_score >= 8:
        confidence = 'high'
        confidence_text = '高置信度'
    elif primary_score >= 4:
        confidence = 'medium'
        confidence_text = '中置信度'
    else:
        confidence = 'low'
        confidence_text = '低置信度'
    
    # 次级分类
    all_categories = []
    for cat, sc in sorted_cats[:5]:
        if sc > 0:
            all_categories.append({'name': cat, 'score': sc, 'icon': WEBSITE_CATEGORY_KEYWORDS.get(cat, {}).get('icon', 'fa-tag')})
    
    return {
        'primary_category': primary,
        'primary_icon': WEBSITE_CATEGORY_KEYWORDS.get(primary, {}).get('icon', 'fa-globe'),
        'confidence': confidence,
        'confidence_text': confidence_text,
        'all_categories': all_categories,
        'evidence': evidence_map.get(primary, [])[:6],
        'title': title[:100],
        'description': meta_desc[:200],
    }


# ==================== ICP备案号检测 ====================

# ICP备案号正则模式
ICP_PATTERNS = [
    # 标准ICP备案号: 粤ICP备XXXXXXXX号-X, 京ICP备XXXXXXXX号
    (r'([\u4e00-\u9fa5]{1,3})ICP[备案证]([\d]{6,10})号[-−]?(\d+)?', 'ICP备案'),
    # ICP许可证: 粤B2-20230001 (必须前面有省份简称)
    (r'([\u4e00-\u9fa5]{1,3})B[12][-−](\d{6,10})', 'ICP许可证/增值电信'),
    # 公安备案: 粤公网安备 XXXXXX号
    (r'([\u4e00-\u9fa5]{1,3})公网安备\s*(\d{10,18})号', '公安备案'),
    # 广播电视节目制作经营许可证
    (r'广播电视节目制作经营许可证[（(]?([\u4e00-\u9fa5]{1,3})[)）]?第(\d+)号', '广电许可证'),
]

# 省份缩写映射
PROVINCE_MAP = {
    '京': '北京', '津': '天津', '沪': '上海', '渝': '重庆',
    '冀': '河北', '晋': '山西', '辽': '辽宁', '吉': '吉林', '黑': '黑龙江',
    '苏': '江苏', '浙': '浙江', '皖': '安徽', '闽': '福建', '赣': '江西',
    '鲁': '山东', '豫': '河南', '鄂': '湖北', '湘': '湖南',
    '粤': '广东', '琼': '海南',
    '川': '四川', '蜀': '四川', '黔': '贵州', '贵': '贵州', '滇': '云南', '云': '云南',
    '陕': '陕西', '秦': '陕西', '甘': '甘肃', '陇': '甘肃', '青': '青海',
    '台': '台湾', '港': '香港', '澳': '澳门',
    '桂': '广西', '蒙': '内蒙古', '藏': '西藏', '宁': '宁夏', '新': '新疆',
}


def _detect_icp(html):
    """
    检测网站是否有ICP备案号
    返回备案信息：备案号、类型、省份等
    """
    # 清理HTML，提取纯文本（优先检查footer/底部区域）
    soup = _BS(html, 'html.parser')
    
    # 重点搜索footer中的备案信息
    footer_text = ''
    for footer in soup.find_all(['footer', 'div'], class_=_re.compile(r'footer|bottom|copyright|beian|备案', _re.I)):
        footer_text += footer.get_text(' ', strip=True) + ' '
    
    # 全页面文本
    full_text = soup.get_text(' ', strip=True) if soup.body else html
    
    # 优先在footer中搜索
    search_texts = [footer_text, full_text]
    
    icp_results = []
    
    for pattern, label in ICP_PATTERNS:
        for text in search_texts:
            matches = _re.findall(pattern, text)
            if matches:
                for match in matches:
                    if isinstance(match, tuple):
                        # 提取省份和编号
                        province_abbr = match[0] if len(match) > 0 and match[0] else ''
                        number = match[1] if len(match) > 1 else (match[0] if len(match) == 1 else '')
                        suffix = match[2] if len(match) > 2 else ''
                        
                        province_full = PROVINCE_MAP.get(province_abbr, province_abbr)
                        
                        # 根据不同的备案类型格式化号码
                        if '公安备案' in label:
                            full_number = f'{province_abbr}公网安备{number}号'
                            result_type = '公安备案'
                        elif 'ICP许可证' in label or '增值电信' in label:
                            full_number = f'{province_abbr}B2-{number}' if 'B2' in pattern or not suffix else f'{province_abbr}B{1 if "B1" in pattern else 2}-{number}'
                            result_type = 'ICP许可证'
                        elif '广电' in label:
                            full_number = f'广播电视节目制作经营许可证({province_abbr})第{number}号'
                            result_type = '广电许可证'
                        else:  # 标准ICP备案
                            full_number = f'{province_abbr}ICP备{number}号{("-" + suffix) if suffix else ""}'
                            result_type = 'ICP备案'
                        
                        icp_results.append({
                            'number': full_number.strip(),
                            'type': result_type,
                            'province': province_abbr,
                            'province_full': province_full,
                            'label': label,
                        })
                    else:
                        icp_results.append({
                            'number': str(match),
                            'type': label,
                            'province': '',
                            'province_full': '',
                            'label': label,
                        })
    
    # 去重
    seen_nums = set()
    unique_results = []
    for r in icp_results:
        num = r['number'].strip()
        if num not in seen_nums:
            seen_nums.add(num)
            unique_results.append(r)
    
    if not unique_results:
        # 尝试用更宽泛的正则匹配是否有关键词"备案"
        has_beian_keyword = bool(_re.search(r'备案|ICP备|ICP证|公网安备|增值电信|经营许可', full_text, _re.I))
        if has_beian_keyword:
            return {
                'has_icp': 'partial',
                'icp_numbers': [],
                'summary': '页面中包含备案相关关键词，但未能提取完整备案号',
                'detail': '检测到"备案"相关文字，可能备案号格式不标准或被加密/图片化',
            }
        return {
            'has_icp': 'no',
            'icp_numbers': [],
            'summary': '未检测到ICP备案号',
            'detail': '网站页面中未找到有效的ICP备案信息，建议核实是否已完成备案',
        }
    
    # 有备案号
    types = list(set(r['type'] for r in unique_results))
    provinces = list(set(r.get('province_full', '') for r in unique_results if r.get('province_full')))
    
    return {
        'has_icp': 'yes',
        'icp_numbers': unique_results,
        'types': types,
        'provinces': provinces,
        'summary': f'检测到 {len(unique_results)} 个备案信息',
        'detail': f'备案类型: {", ".join(types)}' + (f'，所在地: {", ".join(provinces)}' if provinces else ''),
    }


# ==================== 服务器IP位置 ====================


def _get_server_ip_location(url, domain):
    """
    获取服务器IP地址和地理位置
    1. DNS解析获取IP
    2. 通过ip-api.com查询IP地理位置（免费，无需API Key）
    """
    result = {
        'domain': domain,
        'ips': [],
        'primary_ip': '',
        'location': {},
    }
    
    # 1. DNS解析
    try:
        # 清理域名
        clean_domain = domain
        if clean_domain.startswith('www.'):
            clean_domain = clean_domain[4:]
        
        # 尝试解析所有IP
        ips = []
        try:
            # 先尝试IPv4
            addrs = _socket.getaddrinfo(clean_domain, 80, _socket.AF_INET, _socket.SOCK_STREAM)
            for addr in addrs:
                ip = addr[4][0]
                if ip not in ips:
                    ips.append(ip)
        except _socket.gaierror:
            pass
        
        # 如果IPv4没有结果，尝试www子域名
        if not ips and not domain.startswith('www.'):
            try:
                addrs = _socket.getaddrinfo('www.' + clean_domain, 80, _socket.AF_INET, _socket.SOCK_STREAM)
                for addr in addrs:
                    ip = addr[4][0]
                    if ip not in ips:
                        ips.append(ip)
            except _socket.gaierror:
                pass
        
        # 尝试IPv6
        try:
            addrs_v6 = _socket.getaddrinfo(clean_domain, 80, _socket.AF_INET6, _socket.SOCK_STREAM)
            for addr in addrs_v6:
                ip = addr[4][0]
                if ip not in ips:
                    ips.append(ip)
        except _socket.gaierror:
            pass
        
        result['ips'] = ips
        result['primary_ip'] = ips[0] if ips else ''
        
        if not ips:
            result['error'] = 'DNS解析失败，无法获取服务器IP'
            return result
            
    except Exception as e:
        result['error'] = f'DNS解析异常: {str(e)}'
        return result
    
    # 2. 查询IP地理位置（使用ip-api.com免费API）
    primary_ip = result['primary_ip']
    # 跳过内网/本地IP
    if primary_ip.startswith('127.') or primary_ip.startswith('10.') or \
       primary_ip.startswith('192.168.') or primary_ip.startswith('172.') and \
       any(16 <= int(primary_ip.split('.')[1]) <= 31 for _ in [1]):
        result['location'] = {
            'country': '本地网络',
            'country_code': 'LAN',
            'region': '内网地址',
            'city': '-',
            'isp': '本地/内网',
            'is_local': True,
        }
        return result
    
    try:
        # ip-api.com 免费接口 (每分钟45次限制)
        import time
        loc_resp = _requests.get(
            f'http://ip-api.com/json/{primary_ip}?lang=zh-CN&fields=status,message,country,countryCode,region,regionName,city,lat,lon,isp,org,as,query',
            headers={'User-Agent': UA_PC},
            timeout=10,
            verify=False
        )
        
        if loc_resp.status_code == 200:
            data = loc_resp.json()
            if data.get('status') == 'success':
                result['location'] = {
                    'country': data.get('country', ''),
                    'country_code': data.get('countryCode', ''),
                    'region': data.get('regionName', ''),
                    'city': data.get('city', ''),
                    'lat': data.get('lat', ''),
                    'lon': data.get('lon', ''),
                    'isp': data.get('isp', ''),
                    'org': data.get('org', ''),
                    'as_info': data.get('as', ''),
                    'is_local': False,
                }
            else:
                result['location'] = {
                    'error': data.get('message', '查询失败'),
                    'is_local': False,
                }
        else:
            result['location'] = {
                'error': f'IP查询API返回HTTP {loc_resp.status_code}',
                'is_local': False,
            }
    except Exception as e:
        result['location'] = {
            'error': f'IP地理位置查询失败: {str(e)[:100]}',
            'is_local': False,
        }
    
    # 简单判断是否为CDN（多IP）
    result['is_cdn'] = len(ips) > 1
    if result['is_cdn']:
        result['cdn_note'] = f'检测到 {len(ips)} 个IP，可能使用了CDN或负载均衡'
    
    return result


def _perform_risk_scan(url):
    """
    执行完整的网站风险检测
    返回综合风险评估结果
    """
    original_url = url.strip()
    if not original_url.startswith('http'):
        original_url = 'https://' + original_url

    domain = _extract_domain(original_url)
    if not domain:
        return {'success': False, 'message': '无法解析域名'}

    risk_score = 0
    ssl_info = {}
    security_headers_result = []
    content_analysis = {}
    domain_reputation = {}
    external_checks = []
    redirect_info = {}
    recommendations = []
    html = ''  # 网站源码，用于后续内容分类和ICP检测

    # ========== 1. SSL/HTTPS检查 ==========
    if original_url.startswith('https://'):
        ssl_info = _check_ssl_certificate(domain)
        if not ssl_info.get('has_ssl'):
            risk_score += 30
            recommendations.append('网站使用HTTPS但SSL证书无效，建议修复SSL配置')
        elif not ssl_info.get('valid'):
            risk_score += 20
            recommendations.append(f'SSL证书验证失败: {ssl_info.get("message", "")}')
        elif ssl_info.get('days_remaining', 999) < 0:
            risk_score += 15
            recommendations.append('SSL证书已过期，需及时续期')
        elif ssl_info.get('days_remaining', 999) < 7:
            risk_score += 5
            recommendations.append('SSL证书即将过期，建议提前续期')
    else:
        ssl_info = {'has_ssl': False, 'valid': False, 'message': '网站未使用HTTPS加密'}
        risk_score += 30
        recommendations.append('网站未启用HTTPS，建议配置SSL证书实现加密传输')

    # ========== 2. 抓取页面内容 ==========
    try:
        headers = {
            'User-Agent': UA_PC,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }
        resp = _requests.get(original_url, headers=headers, timeout=20, verify=False, allow_redirects=True)

        if resp.encoding and resp.encoding.lower() == 'iso-8859-1':
            resp.encoding = resp.apparent_encoding or 'utf-8'

        html = resp.text
        final_url = resp.url
        status_code = resp.status_code

        # 重定向分析
        redirect_history = resp.history
        redirect_info = {
            'original_url': original_url,
            'final_url': final_url,
            'redirect_count': len(redirect_history),
            'is_redirected': len(redirect_history) > 0,
            'redirect_chain': [{'url': r.url, 'status': r.status_code} for r in redirect_history],
            'cross_domain': _get_root_domain(final_url) != _get_root_domain(original_url) if redirect_history else False,
            'status_code': status_code
        }

        if len(redirect_history) > 3:
            risk_score += 10
            recommendations.append('网站存在多次重定向，需检查是否为正常行为')
        if redirect_info['cross_domain']:
            risk_score += 15
            recommendations.append(f'网站重定向到不同域名: {_get_root_domain(final_url)}，需谨慎')

        if status_code >= 400:
            risk_score += 10
            recommendations.append(f'网站返回HTTP {status_code}状态码，可能无法正常访问')

        # ========== 3. 安全响应头检查 ==========
        security_headers_result = _check_security_headers(resp)
        missing_headers = [h for h in security_headers_result if not h['present']]
        for h in missing_headers:
            if h['severity'] == 'medium':
                risk_score += 3
            elif h['severity'] == 'low':
                risk_score += 2

        if missing_headers:
            missing_names = ', '.join(h['name'] for h in missing_headers if h['severity'] in ('medium', 'low'))
            if missing_names:
                recommendations.append(f'建议添加安全响应头: {missing_names}')

        # ========== 4. 内容安全检查 ==========
        content_analysis = _check_content_safety(html, final_url)

        for finding in content_analysis.get('findings', []):
            if finding['severity'] == 'high':
                risk_score += 15
            elif finding['severity'] == 'medium':
                risk_score += 8
            elif finding['severity'] == 'low':
                risk_score += 3

        high_findings = [f for f in content_analysis.get('findings', []) if f['severity'] == 'high']
        if high_findings:
            for f in high_findings[:3]:
                recommendations.append(f'[高危] {f["name"]}: {f["description"]}')

    except _requests.exceptions.Timeout:
        risk_score += 15
        recommendations.append('网站访问超时，可能服务器不稳定或已下线')
        redirect_info = {'error': '访问超时'}
    except _requests.exceptions.ConnectionError as e:
        risk_score += 20
        recommendations.append(f'无法连接到网站: {str(e)[:100]}')
        redirect_info = {'error': f'连接失败: {str(e)[:100]}'}
    except Exception as e:
        risk_score += 10
        recommendations.append(f'网站抓取异常: {str(e)[:100]}')
        redirect_info = {'error': str(e)[:150]}

    # ========== 5. 域名信誉检查 ==========
    domain_reputation = _check_domain_reputation(original_url)
    risk_score += domain_reputation.get('score', 0)

    for issue in domain_reputation.get('issues', []):
        if issue['severity'] in ('high', 'medium'):
            recommendations.append(f'[{issue["severity"].upper()}] {issue["name"]}: {issue["description"]}')

    # ========== 6. 外部平台检测 ==========
    external_checks = _check_external_reputation(original_url, domain)

    for check in external_checks:
        if check['status'] == 'dangerous':
            risk_score += 25
            recommendations.append(f'[危险] {check["platform"]}标记该网站为: {check["message"]}')
        elif check['status'] == 'suspicious':
            risk_score += 15
            recommendations.append(f'[可疑] {check["platform"]}检测到可疑: {check["message"]}')

    # ========== 7. 内容分类 ==========
    content_category = {}
    if html:
        try:
            content_category = _classify_website_content(html, original_url)
        except Exception as e:
            content_category = {'error': str(e)[:100]}

    # ========== 8. ICP备案号检测 ==========
    icp_info = {}
    if html:
        try:
            icp_info = _detect_icp(html)
        except Exception as e:
            icp_info = {'has_icp': 'error', 'summary': f'检测异常: {str(e)[:100]}'}

    # ========== 9. 服务器IP位置 ==========
    server_ip_info = {}
    try:
        server_ip_info = _get_server_ip_location(original_url, domain)
    except Exception as e:
        server_ip_info = {'error': str(e)[:100]}

    # ========== 10. 确定风险等级 ==========
    risk_score = min(risk_score, 100)

    if risk_score <= 10:
        risk_level = 'safe'
        risk_text = '安全'
        risk_summary = '网站整体安全，未发现明显风险'
    elif risk_score <= 30:
        risk_level = 'low'
        risk_text = '低风险'
        risk_summary = '网站存在少量低风险问题，建议关注并改进'
    elif risk_score <= 55:
        risk_level = 'medium'
        risk_text = '中风险'
        risk_summary = '网站存在中等程度风险，建议尽快排查并修复'
    elif risk_score <= 80:
        risk_level = 'high'
        risk_text = '高风险'
        risk_summary = '网站存在较多高风险问题，需要立即处理'
    else:
        risk_level = 'danger'
        risk_text = '危险'
        risk_summary = '网站存在严重安全问题，极有可能被标记为恶意网站，建议立即停止访问并排查'

    # 去重推荐
    seen = set()
    unique_recs = []
    for rec in recommendations:
        if rec not in seen:
            seen.add(rec)
            unique_recs.append(rec)

    if not unique_recs:
        unique_recs.append('网站当前状态良好，建议定期复查以保持安全')

    result = {
        'success': True,
        'url': original_url,
        'domain': domain,
        'risk_score': risk_score,
        'risk_level': risk_level,
        'risk_text': risk_text,
        'risk_summary': risk_summary,
        'ssl_info': ssl_info,
        'security_headers': security_headers_result,
        'content_analysis': content_analysis,
        'domain_reputation': {
            'domain': domain_reputation.get('domain', domain),
            'issues': domain_reputation.get('issues', []),
            'score': domain_reputation.get('score', 0),
            'whois_info': domain_reputation.get('whois_info', {})
        },
        'external_checks': external_checks,
        'redirect_info': redirect_info,
        'recommendations': unique_recs,
        'content_category': content_category,
        'icp_info': icp_info,
        'server_ip_info': server_ip_info,
        'scan_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

    return result


@app.route('/risk-scan')
def risk_scan_page():
    """网站风险检测页面"""
    conn = get_db()
    customers = conn.execute('SELECT id, name, website_url FROM customers ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('risk_scan.html', customers=customers)


@app.route('/api/risk-scan', methods=['POST'])
def api_risk_scan():
    """执行网站风险检测"""
    data = request.get_json()
    url = (data.get('url') or '').strip()
    if not url:
        return jsonify({'success': False, 'message': '请输入网址'})

    result = _perform_risk_scan(url)
    if not result.get('success'):
        return jsonify(result)

    # 保存到数据库
    try:
        conn = get_db()
        conn.execute('''
            INSERT INTO risk_scans (url, domain, risk_score, risk_level, risk_text,
                                    ssl_info, security_headers, content_analysis,
                                    domain_reputation, external_checks, redirect_info, recommendations,
                                    content_category, icp_info, server_ip_info)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            result['url'],
            result['domain'],
            result['risk_score'],
            result['risk_level'],
            result['risk_text'],
            json.dumps(result.get('ssl_info', {}), ensure_ascii=False),
            json.dumps(result.get('security_headers', []), ensure_ascii=False),
            json.dumps(result.get('content_analysis', {}), ensure_ascii=False),
            json.dumps(result.get('domain_reputation', {}), ensure_ascii=False),
            json.dumps(result.get('external_checks', []), ensure_ascii=False),
            json.dumps(result.get('redirect_info', {}), ensure_ascii=False),
            json.dumps(result.get('recommendations', []), ensure_ascii=False),
            json.dumps(result.get('content_category', {}), ensure_ascii=False),
            json.dumps(result.get('icp_info', {}), ensure_ascii=False),
            json.dumps(result.get('server_ip_info', {}), ensure_ascii=False),
        ))
        conn.commit()
        scan_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        conn.close()
        result['scan_id'] = scan_id
    except Exception as e:
        result['scan_id'] = None
        print(f'保存风险检测记录失败: {e}')

    return jsonify(result)


@app.route('/api/risk-scans')
def api_list_risk_scans():
    """获取风险检测历史记录"""
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))

    conn = get_db()
    total = conn.execute('SELECT COUNT(*) as c FROM risk_scans').fetchone()['c']
    rows = conn.execute(
        'SELECT * FROM risk_scans ORDER BY id DESC LIMIT ? OFFSET ?',
        (per_page, (page - 1) * per_page)
    ).fetchall()
    conn.close()

    return jsonify({
        'success': True,
        'scans': [dict(r) for r in rows],
        'total': total,
        'page': page,
        'per_page': per_page
    })


@app.route('/api/risk-scans/<int:scan_id>', methods=['DELETE'])
def api_delete_risk_scan(scan_id):
    """删除风险检测记录"""
    conn = get_db()
    conn.execute('DELETE FROM risk_scans WHERE id = ?', (scan_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '记录已删除'})


@app.route('/api/risk-scans/clear', methods=['POST'])
def api_clear_risk_scans():
    """清空所有风险检测记录"""
    conn = get_db()
    conn.execute('DELETE FROM risk_scans')
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': '所有记录已清空'})


# ==================== 定时任务 ====================

def scheduled_check():
    """定时检测任务"""
    print(f"[{datetime.now()}] 开始定时网站检测...")
    run_all_checks()
    print(f"[{datetime.now()}] 定时网站检测完成")


def start_scheduler():
    """启动定时任务调度器"""
    scheduler = BackgroundScheduler()
    check_hour = int(get_setting('check_hour', '9'))
    scheduler.add_job(
        scheduled_check, 'cron',
        hour=check_hour, minute=0,
        id='daily_check',
        replace_existing=True,
    )
    scheduler.start()
    return scheduler


# ==================== 启动 ====================

# 确保数据库表已创建(适用于Gunicorn等WSGI服务器)
init_db()

if __name__ == '__main__':
    scheduler = start_scheduler()
    print("=" * 60)
    print("  星涟网络科技管理系统已启动")
    print("  访问地址: http://127.0.0.1:5000")
    print(f"  定时检测: 每天 {get_setting('check_hour', '9')}:00")
    print("=" * 60)
    try:
        app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
    finally:
        scheduler.shutdown()
