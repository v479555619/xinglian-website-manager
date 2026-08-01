# 项目长期记忆

## 项目概况
- **项目名称**：星涟网络科技管理系统（Flask + SQLite）
- **主要功能**：客户管理、网站TDK检测、跳转检测、邮件告警、维护到期提醒、WHOIS查询、备忘录、网址导航、源码诊断、百度推送
- **运行环境**：Python 3.x（venv路径 `C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\python.exe`）
- **端口**：5000
- **启动方式**：`start_system.py`（纯Python，用pythonw.exe无窗口运行）→ `service_guard.py`（守护进程，崩溃自动重启）→ `app.py`
- **控制面板**：`control_panel.py`（tkinter GUI，替代原HTA方案）
- **系统密码**：默认 `lxy0327vae!`（SHA-256存储在settings表）
- **注意事项**：lxml未安装，解析XML需用`html.parser`替代；pip安装受SSL/代理限制；**不可使用wscript.exe/mshta.exe**（Windows安全策略LOLBin拦截），所有脚本须用pythonw.exe

## 技术栈
- Flask 1.x + SQLite + APScheduler（定时检测）
- BeautifulSoup4（HTML解析）+ requests（HTTP请求）
- 前端：原生JS + Font Awesome图标 + Canvas动态背景（暗色玻璃拟态风格）
- 认证：Session-based，全局拦截未登录请求，30分钟无操作自动锁屏

## 页面路由
- `/` 仪表盘、`/customers` 客户管理、`/monitor` 监控中心
- `/whois` WHOIS查询、`/memos` 备忘录、`/source-viewer` 源码诊断
- `/url-push` 百度推送、`/nav` 网址导航、`/settings` 系统设置
