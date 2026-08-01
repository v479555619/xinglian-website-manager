# 星涟网络科技管理系统 - Render.com 部署指南

## 🚀 快速部署步骤

### 方式一:通过 GitHub 自动部署(推荐)

#### 第1步:将代码推送到 GitHub

```bash
cd "C:\Users\xingyun\WorkBuddy\2026-07-09-22-51-24\website_manager"

# 初始化 Git 仓库
git init
git add .
git commit -m "Initial commit: Website Manager for Render deployment"

# 创建 GitHub 仓库并推送
# (替换 YOUR_USERNAME 和 YOUR_REPO_NAME)
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
git branch -M main
git push -u origin main
```

#### 第2步:在 Render.com 部署

1. 登录 [Render Dashboard](https://dashboard.render.com/)
2. 点击 **"New +"** → 选择 **"Blueprint"**
3. 连接你的 GitHub 仓库
4. Render 会自动读取 `render.yaml` 配置文件
5. 点击 **"Apply"** 开始部署

#### 第3步:配置环境变量

部署完成后,在 Render Dashboard 中:
1. 进入你的服务页面
2. 点击 **"Environment"** 标签
3. 添加以下变量(如需邮件告警):
   - `SMTP_SERVER`: 你的 SMTP 服务器地址
   - `EMAIL_USER`: 发件人邮箱
   - `EMAIL_PASSWORD`: 邮箱密码/授权码
   - `EMAIL_RECIPIENT`: 收件人邮箱

#### 第4步:访问应用

部署成功后,你会获得一个类似这样的地址:
```
https://xinglian-website-manager.onrender.com
```

默认登录密码: `lxy0327vae!`

---

### 方式二:手动创建 Web Service

如果不想使用 Blueprint,可以手动配置:

1. 登录 Render Dashboard
2. 点击 **"New +"** → **"Web Service"**
3. 连接 GitHub 仓库或选择 **"Deploy from Git Repository"**
4. 填写配置:
   - **Name**: `xinglian-website-manager`
   - **Environment**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn --bind 0.0.0.0:$PORT --workers 2 app:app`
5. 点击 **"Create Web Service"**

---

## ⚙️ 重要配置说明

### 数据持久化

Render 的免费套餐使用临时文件系统,**重启后数据会丢失**。建议:

1. **升级到付费计划**(最低 $7/月)以获得持久存储
2. **或使用外部数据库**:
   - 在 Render 创建 PostgreSQL 数据库
   - 修改 `app.py` 中的数据库连接逻辑
   - 在环境变量中设置 `DATABASE_URL`

### 定时任务

APScheduler 在 Render 上可以正常运行,但注意:
- 免费实例会在 15 分钟无流量后休眠
- 建议使用 Render 的 **Cron Jobs** 功能替代 APScheduler

### 性能优化

生产环境建议:
- 增加 Gunicorn workers 数量(根据内存调整)
- 启用 Redis 缓存(可选)
- 配置 CDN 加速静态资源

---

## 🔧 常见问题

### Q: 部署失败,提示 "ModuleNotFoundError"?
A: 确保 `requirements.txt` 包含所有依赖,检查 Build Logs。

### Q: 应用启动后无法访问?
A: 检查 Start Command 是否正确,确保使用 `$PORT` 环境变量。

### Q: 如何查看日志?
A: 在 Render Dashboard 中点击你的服务 → **"Logs"** 标签。

### Q: 如何自定义域名?
A: 在 Render Dashboard → **"Settings"** → **"Custom Domains"** 中添加。

---

## 📞 技术支持

部署遇到问题?查看:
- [Render 官方文档](https://render.com/docs)
- [Flask on Render 指南](https://render.com/docs/deploy-flask)
