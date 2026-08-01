#!/bin/bash
# 星涟网络科技管理系统 - 云端部署脚本
# 适用于 Ubuntu/CentOS 服务器

set -e

echo "========================================="
echo "  星涟网络科技管理系统 - 云端部署"
echo "========================================="
echo ""

# 检查是否以 root 运行
if [ "$EUID" -ne 0 ]; then 
    echo "请使用 sudo 运行此脚本"
    exit 1
fi

# 1. 安装 Docker
echo "[1/5] 检查 Docker 是否已安装..."
if ! command -v docker &> /dev/null; then
    echo "正在安装 Docker..."
    curl -fsSL https://get.docker.com | bash
    systemctl start docker
    systemctl enable docker
    echo "✅ Docker 安装完成"
else
    echo "✅ Docker 已安装 (版本: $(docker --version))"
fi

# 2. 安装 Docker Compose
echo ""
echo "[2/5] 检查 Docker Compose 是否已安装..."
if ! command -v docker-compose &> /dev/null; then
    echo "正在安装 Docker Compose..."
    curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
    echo "✅ Docker Compose 安装完成"
else
    echo "✅ Docker Compose 已安装 (版本: $(docker-compose --version))"
fi

# 3. 配置环境变量
echo ""
echo "[3/5] 配置环境变量..."
if [ ! -f .env ]; then
    echo "创建 .env 配置文件..."
    cat > .env << 'EOF'
# SMTP 邮件配置(可选,留空则不发送邮件告警)
SMTP_SERVER=
SMTP_PORT=465
EMAIL_USER=
EMAIL_PASSWORD=
EMAIL_RECIPIENT=

# Flask 密钥(建议修改为随机字符串)
FLASK_SECRET_KEY=xinglian_tech_2024_secure_key_lxy_0327

# 会话过期时间(小时)
SESSION_LIFETIME_HOURS=24

# 网站检测间隔(分钟)
CHECK_INTERVAL_MINUTES=60
EOF
    echo "⚠️  请编辑 .env 文件,填入你的 SMTP 配置(如需邮件告警)"
    echo "   使用命令: nano .env"
else
    echo "✅ .env 文件已存在"
fi

# 4. 构建并启动容器
echo ""
echo "[4/5] 构建 Docker 镜像..."
docker-compose build

echo ""
echo "[5/5] 启动服务..."
docker-compose up -d

# 等待服务启动
echo ""
echo "等待服务启动..."
sleep 5

# 检查服务状态
if docker-compose ps | grep -q "Up"; then
    echo ""
    echo "========================================="
    echo "  ✅ 部署成功!"
    echo "========================================="
    echo ""
    echo "访问地址: http://$(hostname -I | awk '{print $1}'):5000"
    echo ""
    echo "默认登录密码: lxy0327vae!"
    echo ""
    echo "查看日志: docker-compose logs -f web"
    echo "停止服务: docker-compose down"
    echo "重启服务: docker-compose restart"
    echo ""
else
    echo ""
    echo "❌ 服务启动失败,请检查日志:"
    echo "   docker-compose logs web"
    exit 1
fi
