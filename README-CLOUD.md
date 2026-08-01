# 星涟网络科技管理系统 - 云端部署版

## 🚀 快速开始

### 方式一: Docker Compose (推荐)

```bash
# 1. 克隆或复制代码到服务器
cd website_manager

# 2. 配置环境变量(可选)
cp .env.example .env
# 编辑 .env 文件,填入你的 SMTP 等信息

# 3. 一键启动
docker-compose up -d

# 4. 访问系统
# http://your-server-ip:5000
```

### 方式二: 直接运行(适合测试)

```bash
# 安装依赖
pip install -r requirements-cloud.txt

# 启动服务
gunicorn --bind 0.0.0.0:5000 --workers 4 app:app
```

## ☁️ 云平台部署指南

### 阿里云 ECS

```bash
# 1. 上传代码
scp -r website_manager root@your-ecs-ip:/opt/

# 2. SSH 登录服务器
ssh root@your-ecs-ip

# 3. 安装 Docker
curl -fsSL https://get.docker.com | bash
systemctl start docker
systemctl enable docker

# 4. 进入目录并启动
cd /opt/website_manager
docker-compose up -d

# 5. 开放防火墙端口
firewall-cmd --permanent --add-port=5000/tcp
firewall-cmd --reload
```

### 腾讯云轻量应用服务器

步骤同上,只需在腾讯云控制台开放 5000 端口。

### Railway / Render (PaaS 平台)

1. 将代码推送到 GitHub
2. 在 Railway/Render 创建新项目,连接 GitHub 仓库
3. 自动检测 Dockerfile 并部署
4. 在平台设置中添加环境变量(SMTP、数据库等)

### 阿里云函数计算(Serverless)

需要改造为无状态架构,见 `serverless-config.yml`。

## 🔧 配置说明

### 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `DATABASE_URL` | 数据库连接字符串 | `sqlite:///data/data.db` |
| `SMTP_SERVER` | SMTP 服务器地址 | - |
| `SMTP_PORT` | SMTP 端口 | `465` |
| `EMAIL_USER` | 发件人邮箱 | - |
| `EMAIL_PASSWORD` | 邮箱密码/授权码 | - |
| `EMAIL_RECIPIENT` | 收件人邮箱 | - |
| `FLASK_SECRET_KEY` | Flask 密钥 | 内置默认值 |
| `CHECK_INTERVAL_MINUTES` | 网站检测间隔(分钟) | `60` |

### 使用外部数据库(PostgreSQL)

修改 `docker-compose.yml`,取消注释 PostgreSQL 部分:

```yaml
services:
  web:
    environment:
      - DATABASE_URL=postgresql://admin:changeme123@db:5432/xinglian
  db:
    image: postgres:15-alpine
    # ... (见 docker-compose.yml)
```

## 📊 功能特性

- ✅ 客户网站管理
- ✅ TDK 违规关键词检测
- ✅ 网站跳转行为监控
- ✅ 邮件告警通知
- ✅ WHOIS 域名查询
- ✅ 百度 URL 推送
- ✅ 网站风险检测
- ✅ 备忘录与网址导航
- ✅ 定时自动化任务

## 🔐 安全建议

1. **修改默认密码**: 首次登录后立即修改系统密码
2. **启用 HTTPS**: 生产环境务必配置 SSL 证书
3. **限制访问 IP**: 在云服务器安全组中只允许信任的 IP 访问
4. **定期备份数据**: 使用 `docker exec` 导出 SQLite 数据库或配置 PostgreSQL 自动备份

## 🛠️ 常见问题

### Q: 邮件发送失败?
A: 检查 SMTP 配置是否正确,部分邮箱需要使用"授权码"而非登录密码。

### Q: 定时任务不执行?
A: 确保容器持续运行,检查日志: `docker-compose logs -f web`

### Q: 如何备份数据?
A: 
```bash
# SQLite 备份
docker cp website_manager_web_1:/app/data/data.db ./backup_$(date +%Y%m%d).db

# PostgreSQL 备份
docker exec website_manager_db_1 pg_dump -U admin xinglian > backup.sql
```

## 📞 技术支持

如有问题,请联系系统管理员。
