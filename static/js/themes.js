/**
 * 星涟网络科技管理系统 - 动态背景主题引擎
 * 4个主题：数字雨(matrix)、星空(starry)、冰雪漂浮(snow)、春季春雨(spring)
 */
(function () {
    'use strict';

    const canvas = document.getElementById('bgCanvas');
    const ctx = canvas.getContext('2d');
    let W = 0, H = 0;
    let animationId = null;
    let currentTheme = 'starry';

    // ==================== Canvas 尺寸适配 ====================
    function resize() {
        W = canvas.width = window.innerWidth;
        H = canvas.height = window.innerHeight;
    }
    window.addEventListener('resize', resize);
    resize();

    // ==================== 主题1：数字雨 (Matrix Rain) ====================
    const matrixChars = '01ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝABCDEFGHIJKLMNOPQRSTUVWXYZ#@$%&';
    let matrixDrops = [];
    let matrixFontSize = 14;

    function initMatrix() {
        const columns = Math.ceil(W / matrixFontSize);
        matrixDrops = [];
        for (let i = 0; i < columns; i++) {
            matrixDrops.push({
                y: Math.random() * H,
                speed: 1 + Math.random() * 3,
                chars: []
            });
        }
    }

    function drawMatrix() {
        // 半透明黑色覆盖产生拖尾效果
        ctx.fillStyle = 'rgba(5, 8, 12, 0.06)';
        ctx.fillRect(0, 0, W, H);

        ctx.font = matrixFontSize + 'px "Courier New", monospace';

        for (let i = 0; i < matrixDrops.length; i++) {
            const drop = matrixDrops[i];
            const x = i * matrixFontSize;
            const char = matrixChars[Math.floor(Math.random() * matrixChars.length)];

            // 头部字符 - 亮白
            ctx.fillStyle = '#ccffcc';
            ctx.fillText(char, x, drop.y);

            // 尾部字符 - 绿色渐变
            for (let j = 1; j < 8; j++) {
                const tailChar = matrixChars[Math.floor(Math.random() * matrixChars.length)];
                const alpha = 1 - j / 8;
                ctx.fillStyle = 'rgba(0, 255, 100, ' + (alpha * 0.7) + ')';
                ctx.fillText(tailChar, x, drop.y - j * matrixFontSize);
            }

            drop.y += drop.speed * matrixFontSize * 0.5;

            if (drop.y > H + 100) {
                drop.y = -50;
                drop.speed = 1 + Math.random() * 3;
            }
        }
    }

    // ==================== 主题2：星空 (Starry Sky) ====================
    let stars = [];
    let shootingStars = [];
    let starryBgTime = 0;

    function initStarry() {
        stars = [];
        const count = Math.floor((W * H) / 4000);
        for (let i = 0; i < count; i++) {
            stars.push({
                x: Math.random() * W,
                y: Math.random() * H,
                r: Math.random() * 1.5 + 0.3,
                twinkleSpeed: 0.01 + Math.random() * 0.03,
                twinkleOffset: Math.random() * Math.PI * 2,
                brightness: 0.3 + Math.random() * 0.7,
                color: Math.random() > 0.8 ? '#aaccff' : (Math.random() > 0.5 ? '#ffeecc' : '#ffffff')
            });
        }
        shootingStars = [];
    }

    function drawStarry() {
        starryBgTime += 0.016;

        // 深空渐变背景
        const grad = ctx.createRadialGradient(W * 0.5, H * 0.3, 0, W * 0.5, H * 0.3, W * 0.8);
        grad.addColorStop(0, '#0d1b3a');
        grad.addColorStop(0.4, '#0a0e1a');
        grad.addColorStop(1, '#050810');
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, W, H);

        // 星云效果
        ctx.save();
        ctx.globalAlpha = 0.08;
        const nebula1 = ctx.createRadialGradient(W * 0.2, H * 0.6, 0, W * 0.2, H * 0.6, 300);
        nebula1.addColorStop(0, '#6633aa');
        nebula1.addColorStop(1, 'transparent');
        ctx.fillStyle = nebula1;
        ctx.fillRect(0, 0, W, H);

        const nebula2 = ctx.createRadialGradient(W * 0.8, H * 0.3, 0, W * 0.8, H * 0.3, 250);
        nebula2.addColorStop(0, '#0044aa');
        nebula2.addColorStop(1, 'transparent');
        ctx.fillStyle = nebula2;
        ctx.fillRect(0, 0, W, H);
        ctx.restore();

        // 绘制星星
        for (let i = 0; i < stars.length; i++) {
            const s = stars[i];
            const twinkle = Math.sin(starryBgTime * s.twinkleSpeed * 10 + s.twinkleOffset);
            const alpha = s.brightness * (0.5 + twinkle * 0.5);

            ctx.save();
            ctx.globalAlpha = alpha;
            ctx.fillStyle = s.color;
            ctx.beginPath();
            ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
            ctx.fill();

            // 亮星十字光芒
            if (s.r > 1.2 && twinkle > 0.5) {
                ctx.globalAlpha = alpha * 0.4;
                ctx.strokeStyle = s.color;
                ctx.lineWidth = 0.5;
                ctx.beginPath();
                ctx.moveTo(s.x - s.r * 4, s.y);
                ctx.lineTo(s.x + s.r * 4, s.y);
                ctx.moveTo(s.x, s.y - s.r * 4);
                ctx.lineTo(s.x, s.y + s.r * 4);
                ctx.stroke();
            }
            ctx.restore();
        }

        // 流星
        if (Math.random() < 0.003 && shootingStars.length < 2) {
            shootingStars.push({
                x: Math.random() * W * 0.5,
                y: Math.random() * H * 0.3,
                vx: 6 + Math.random() * 4,
                vy: 3 + Math.random() * 2,
                life: 1,
                length: 80 + Math.random() * 60
            });
        }

        for (let i = shootingStars.length - 1; i >= 0; i--) {
            const ss = shootingStars[i];
            ss.x += ss.vx;
            ss.y += ss.vy;
            ss.life -= 0.012;

            if (ss.life <= 0 || ss.x > W || ss.y > H) {
                shootingStars.splice(i, 1);
                continue;
            }

            const tailX = ss.x - ss.vx * ss.length / 5;
            const tailY = ss.y - ss.vy * ss.length / 5;
            const grad2 = ctx.createLinearGradient(tailX, tailY, ss.x, ss.y);
            grad2.addColorStop(0, 'rgba(200, 220, 255, 0)');
            grad2.addColorStop(1, 'rgba(200, 220, 255, ' + ss.life + ')');
            ctx.strokeStyle = grad2;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(tailX, tailY);
            ctx.lineTo(ss.x, ss.y);
            ctx.stroke();

            // 流星头部光点
            ctx.fillStyle = 'rgba(255, 255, 255, ' + ss.life + ')';
            ctx.beginPath();
            ctx.arc(ss.x, ss.y, 1.5, 0, Math.PI * 2);
            ctx.fill();
        }
    }

    // ==================== 主题3：冰雪漂浮 (Ice & Snow) ====================
    let snowflakes = [];
    let iceParticles = [];
    let snowTime = 0;

    function initSnow() {
        snowflakes = [];
        const count = Math.floor((W * H) / 8000);
        for (let i = 0; i < count; i++) {
            snowflakes.push({
                x: Math.random() * W,
                y: Math.random() * H,
                r: 1 + Math.random() * 3,
                speedY: 0.3 + Math.random() * 1.2,
                speedX: (Math.random() - 0.5) * 0.5,
                sway: Math.random() * Math.PI * 2,
                swaySpeed: 0.01 + Math.random() * 0.02,
                opacity: 0.4 + Math.random() * 0.6
            });
        }
        iceParticles = [];
        for (let i = 0; i < 30; i++) {
            iceParticles.push({
                x: Math.random() * W,
                y: Math.random() * H,
                size: 20 + Math.random() * 40,
                angle: Math.random() * Math.PI * 2,
                rotSpeed: (Math.random() - 0.5) * 0.01,
                vx: (Math.random() - 0.5) * 0.3,
                vy: (Math.random() - 0.5) * 0.2,
                opacity: 0.02 + Math.random() * 0.04
            });
        }
    }

    function drawSnow() {
        snowTime += 0.016;

        // 冰蓝渐变背景
        const grad = ctx.createLinearGradient(0, 0, 0, H);
        grad.addColorStop(0, '#0a1628');
        grad.addColorStop(0.5, '#0d1f35');
        grad.addColorStop(1, '#0a1525');
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, W, H);

        // 极光效果
        ctx.save();
        ctx.globalAlpha = 0.06;
        for (let i = 0; i < 3; i++) {
            const auroraX = W * (0.2 + i * 0.3);
            const auroraY = H * 0.3 + Math.sin(snowTime * 0.3 + i) * 50;
            const ag = ctx.createRadialGradient(auroraX, auroraY, 0, auroraX, auroraY, 200);
            const colors = ['#4dcfff', '#88ddff', '#aaffee'];
            ag.addColorStop(0, colors[i]);
            ag.addColorStop(1, 'transparent');
            ctx.fillStyle = ag;
            ctx.fillRect(0, 0, W, H);
        }
        ctx.restore();

        // 冰晶粒子（大半透明）
        for (let p of iceParticles) {
            p.x += p.vx;
            p.y += p.vy;
            p.angle += p.rotSpeed;
            if (p.x < -50) p.x = W + 50;
            if (p.x > W + 50) p.x = -50;
            if (p.y < -50) p.y = H + 50;
            if (p.y > H + 50) p.y = -50;

            ctx.save();
            ctx.translate(p.x, p.y);
            ctx.rotate(p.angle);
            ctx.globalAlpha = p.opacity;
            ctx.strokeStyle = '#aaeeff';
            ctx.lineWidth = 1;
            // 六角冰晶
            for (let j = 0; j < 6; j++) {
                ctx.beginPath();
                ctx.moveTo(0, 0);
                const a = (j / 6) * Math.PI * 2;
                ctx.lineTo(Math.cos(a) * p.size, Math.sin(a) * p.size);
                ctx.stroke();
            }
            ctx.restore();
        }

        // 雪花
        for (let s of snowflakes) {
            s.sway += s.swaySpeed;
            s.x += s.speedX + Math.sin(s.sway) * 0.5;
            s.y += s.speedY;

            if (s.y > H + 10) {
                s.y = -10;
                s.x = Math.random() * W;
            }
            if (s.x < -10) s.x = W + 10;
            if (s.x > W + 10) s.x = -10;

            ctx.save();
            ctx.globalAlpha = s.opacity;
            ctx.fillStyle = '#ffffff';
            ctx.shadowBlur = 4;
            ctx.shadowColor = '#bbeeff';
            ctx.beginPath();
            ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
            ctx.fill();
            ctx.restore();
        }
    }

    // ==================== 主题4：春季春雨 (Spring Rain) ====================
    let raindrops = [];
    let petals = [];
    let springTime = 0;

    function initSpring() {
        raindrops = [];
        const count = Math.floor((W * H) / 6000);
        for (let i = 0; i < count; i++) {
            raindrops.push({
                x: Math.random() * W,
                y: Math.random() * H,
                length: 10 + Math.random() * 15,
                speed: 4 + Math.random() * 6,
                opacity: 0.15 + Math.random() * 0.3
            });
        }
        petals = [];
        for (let i = 0; i < 25; i++) {
            petals.push({
                x: Math.random() * W,
                y: Math.random() * H,
                size: 4 + Math.random() * 6,
                vx: -0.5 + Math.random() * 0.3,
                vy: 0.3 + Math.random() * 0.8,
                rot: Math.random() * Math.PI * 2,
                rotSpeed: (Math.random() - 0.5) * 0.04,
                sway: Math.random() * Math.PI * 2,
                swaySpeed: 0.02 + Math.random() * 0.02,
                color: ['#ffb3d1', '#ffccdd', '#ff99c0', '#ffd6e8'][Math.floor(Math.random() * 4)]
            });
        }
    }

    function drawSpring() {
        springTime += 0.016;

        // 春季渐变背景 - 暖绿+粉
        const grad = ctx.createLinearGradient(0, 0, W, H);
        grad.addColorStop(0, '#0d1a14');
        grad.addColorStop(0.4, '#0a1f18');
        grad.addColorStop(0.7, '#1a1420');
        grad.addColorStop(1, '#0d0a12');
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, W, H);

        // 温暖光晕
        ctx.save();
        ctx.globalAlpha = 0.05;
        const glow1 = ctx.createRadialGradient(W * 0.7, H * 0.2, 0, W * 0.7, H * 0.2, 300);
        glow1.addColorStop(0, '#88dd88');
        glow1.addColorStop(1, 'transparent');
        ctx.fillStyle = glow1;
        ctx.fillRect(0, 0, W, H);

        const glow2 = ctx.createRadialGradient(W * 0.2, H * 0.7, 0, W * 0.2, H * 0.7, 250);
        glow2.addColorStop(0, '#ff99bb');
        glow2.addColorStop(1, 'transparent');
        ctx.fillStyle = glow2;
        ctx.fillRect(0, 0, W, H);
        ctx.restore();

        // 雨滴
        ctx.strokeStyle = 'rgba(150, 200, 180, 0.35)';
        ctx.lineWidth = 1;
        for (let r of raindrops) {
            r.y += r.speed;
            r.x += 0.5; // 斜雨

            if (r.y > H) {
                r.y = -r.length;
                r.x = Math.random() * W - 50;
            }

            ctx.globalAlpha = r.opacity;
            ctx.beginPath();
            ctx.moveTo(r.x, r.y);
            ctx.lineTo(r.x - 2, r.y + r.length);
            ctx.stroke();
        }
        ctx.globalAlpha = 1;

        // 樱花花瓣
        for (let p of petals) {
            p.sway += p.swaySpeed;
            p.x += p.vx + Math.sin(p.sway) * 0.8;
            p.y += p.vy;
            p.rot += p.rotSpeed;

            if (p.y > H + 20) {
                p.y = -20;
                p.x = Math.random() * W;
            }
            if (p.x < -20) p.x = W + 20;
            if (p.x > W + 20) p.x = -20;

            ctx.save();
            ctx.translate(p.x, p.y);
            ctx.rotate(p.rot);
            ctx.globalAlpha = 0.6;
            ctx.fillStyle = p.color;
            // 花瓣形状
            ctx.beginPath();
            ctx.ellipse(0, 0, p.size, p.size * 0.55, 0, 0, Math.PI * 2);
            ctx.fill();
            // 花瓣纹路
            ctx.globalAlpha = 0.3;
            ctx.strokeStyle = '#ff77aa';
            ctx.lineWidth = 0.5;
            ctx.beginPath();
            ctx.moveTo(-p.size, 0);
            ctx.lineTo(p.size, 0);
            ctx.stroke();
            ctx.restore();
        }
    }

    // ==================== 主题5：清新版 (Fresh Breeze) ====================
    let freshLeaves = [];
    let freshClouds = [];
    let freshBirds = [];
    let freshTime = 0;

    function initFresh() {
        freshLeaves = [];
        const leafCount = 15 + Math.floor(W * H / 100000);
        for (let i = 0; i < leafCount; i++) {
            freshLeaves.push({
                x: Math.random() * W,
                y: Math.random() * H,
                size: 3 + Math.random() * 5,
                vx: 0.3 + Math.random() * 0.8,
                vy: 0.1 + Math.random() * 0.4,
                rot: Math.random() * Math.PI * 2,
                rotSpeed: (Math.random() - 0.5) * 0.03,
                sway: Math.random() * Math.PI * 2,
                swaySpeed: 0.015 + Math.random() * 0.02,
                color: ['#5bb8a9', '#78c9b8', '#a0d8c8', '#c8e6d8', '#d4e8c0'][Math.floor(Math.random() * 5)]
            });
        }
        freshClouds = [];
        for (let i = 0; i < 5; i++) {
            freshClouds.push({
                x: Math.random() * W,
                y: 20 + Math.random() * (H * 0.3),
                w: 120 + Math.random() * 200,
                h: 30 + Math.random() * 40,
                speed: 0.15 + Math.random() * 0.3,
                opacity: 0.08 + Math.random() * 0.12
            });
        }
        freshBirds = [];
        for (let i = 0; i < 3; i++) {
            freshBirds.push({
                x: Math.random() * W,
                y: 40 + Math.random() * (H * 0.2),
                vx: 1.5 + Math.random() * 2,
                wingPhase: Math.random() * Math.PI * 2,
                wingSpeed: 0.08 + Math.random() * 0.05,
                size: 4 + Math.random() * 3
            });
        }
    }

    function drawFresh() {
        freshTime += 0.016;

        // 清新亮色渐变背景
        const grad = ctx.createLinearGradient(0, 0, W * 0.5, H);
        grad.addColorStop(0, '#eaf5f4');
        grad.addColorStop(0.3, '#f0f8f5');
        grad.addColorStop(0.6, '#f5f8fa');
        grad.addColorStop(1, '#f8faf5');
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, W, H);

        // 温暖阳光光晕
        ctx.save();
        ctx.globalAlpha = 0.12;
        const sunGlow = ctx.createRadialGradient(W * 0.85, H * 0.08, 0, W * 0.85, H * 0.08, 350);
        sunGlow.addColorStop(0, '#ffd866');
        sunGlow.addColorStop(0.3, '#ffe8a0');
        sunGlow.addColorStop(1, 'transparent');
        ctx.fillStyle = sunGlow;
        ctx.fillRect(0, 0, W, H);
        ctx.restore();

        // 柔和绿色光晕（底部）
        ctx.save();
        ctx.globalAlpha = 0.06;
        const greenGlow = ctx.createRadialGradient(W * 0.2, H * 0.85, 0, W * 0.2, H * 0.85, 300);
        greenGlow.addColorStop(0, '#88ddb0');
        greenGlow.addColorStop(1, 'transparent');
        ctx.fillStyle = greenGlow;
        ctx.fillRect(0, 0, W, H);
        ctx.restore();

        // 漂浮云朵
        for (let c of freshClouds) {
            c.x += c.speed;
            if (c.x > W + c.w) c.x = -c.w;

            ctx.save();
            ctx.globalAlpha = c.opacity;
            ctx.fillStyle = '#ffffff';
            // 云朵：多个重叠椭圆
            ctx.beginPath();
            ctx.ellipse(c.x, c.y, c.w * 0.5, c.h * 0.5, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.beginPath();
            ctx.ellipse(c.x - c.w * 0.25, c.y + c.h * 0.1, c.w * 0.35, c.h * 0.4, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.beginPath();
            ctx.ellipse(c.x + c.w * 0.2, c.y + c.h * 0.05, c.w * 0.3, c.h * 0.35, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.restore();
        }

        // 小鸟
        for (let b of freshBirds) {
            b.x += b.vx;
            b.wingPhase += b.wingSpeed;
            if (b.x > W + 20) {
                b.x = -20;
                b.y = 40 + Math.random() * (H * 0.2);
            }

            ctx.save();
            ctx.globalAlpha = 0.35;
            ctx.strokeStyle = '#5a7a6a';
            ctx.lineWidth = 1.2;
            const wingY = Math.sin(b.wingPhase) * b.size * 0.6;
            // 左翅
            ctx.beginPath();
            ctx.moveTo(b.x, b.y);
            ctx.quadraticCurveTo(b.x - b.size, b.y - wingY, b.x - b.size * 1.5, b.y - wingY * 0.5);
            ctx.stroke();
            // 右翅
            ctx.beginPath();
            ctx.moveTo(b.x, b.y);
            ctx.quadraticCurveTo(b.x + b.size, b.y - wingY, b.x + b.size * 1.5, b.y - wingY * 0.5);
            ctx.stroke();
            ctx.restore();
        }

        // 飘落的叶子
        for (let l of freshLeaves) {
            l.sway += l.swaySpeed;
            l.x += l.vx + Math.sin(l.sway) * 0.6;
            l.y += l.vy;
            l.rot += l.rotSpeed;

            if (l.y > H + 20) {
                l.y = -20;
                l.x = Math.random() * W;
            }
            if (l.x > W + 20) l.x = -20;

            ctx.save();
            ctx.translate(l.x, l.y);
            ctx.rotate(l.rot);
            ctx.globalAlpha = 0.50;
            ctx.fillStyle = l.color;
            // 叶子形状：椭圆形 + 小柄
            ctx.beginPath();
            ctx.ellipse(0, 0, l.size, l.size * 0.45, 0, 0, Math.PI * 2);
            ctx.fill();
            // 叶脉
            ctx.globalAlpha = 0.25;
            ctx.strokeStyle = '#3a8a6a';
            ctx.lineWidth = 0.5;
            ctx.beginPath();
            ctx.moveTo(-l.size, 0);
            ctx.lineTo(l.size, 0);
            ctx.stroke();
            ctx.restore();
        }

        // 微小光点（模拟阳光微粒）
        ctx.save();
        ctx.globalAlpha = 0.15;
        for (let i = 0; i < 20; i++) {
            const px = W * 0.7 + Math.sin(freshTime * 0.5 + i * 0.7) * 150;
            const py = H * 0.15 + Math.cos(freshTime * 0.3 + i * 0.5) * 100;
            const r = 1 + Math.sin(freshTime + i) * 0.5;
            ctx.fillStyle = '#ffee88';
            ctx.beginPath();
            ctx.arc(px, py, Math.max(0.5, r), 0, Math.PI * 2);
            ctx.fill();
        }
        ctx.restore();
    }

    // ==================== 主题配置 ====================
    const themes = {
        matrix: { init: initMatrix, draw: drawMatrix, name: '数字雨' },
        starry: { init: initStarry, draw: drawStarry, name: '星空' },
        snow:   { init: initSnow,   draw: drawSnow,   name: '冰雪漂浮' },
        spring: { init: initSpring, draw: drawSpring, name: '春季春雨' },
        fresh:  { init: initFresh,  draw: drawFresh,  name: '清新版' }
    };

    // ==================== 主题切换 ====================
    function setTheme(theme) {
        if (!themes[theme]) return;
        currentTheme = theme;

        // 清新版主题：切换body class
        if (theme === 'fresh') {
            document.body.classList.add('theme-fresh');
        } else {
            document.body.classList.remove('theme-fresh');
        }

        // 停止当前动画
        if (animationId) {
            cancelAnimationFrame(animationId);
            animationId = null;
        }

        // 清空画布
        ctx.clearRect(0, 0, W, H);

        // 初始化新主题
        themes[theme].init();

        // 启动动画循环
        function loop() {
            themes[currentTheme].draw();
            animationId = requestAnimationFrame(loop);
        }
        loop();

        // 保存到 localStorage
        try {
            localStorage.setItem('xl_theme', theme);
        } catch (e) {}

        // 更新按钮选中状态
        document.querySelectorAll('.theme-btn').forEach(function (btn) {
            btn.classList.toggle('active', btn.dataset.theme === theme);
        });
    }

    // ==================== 窗口大小变化时重新初始化 ====================
    let resizeTimer = null;
    window.addEventListener('resize', function () {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function () {
            if (themes[currentTheme]) {
                themes[currentTheme].init();
            }
        }, 300);
    });

    // ==================== 绑定主题按钮 ====================
    document.querySelectorAll('.theme-btn').forEach(function (btn) {
        btn.addEventListener('click', function () {
            setTheme(this.dataset.theme);
        });
    });

    // ==================== 启动 - 读取保存的主题 ====================
    let savedTheme = 'starry';
    try {
        savedTheme = localStorage.getItem('xl_theme') || 'starry';
    } catch (e) {}
    setTheme(savedTheme);

    // 暴露到全局方便调试
    window.XLThemes = { setTheme: setTheme, getTheme: function () { return currentTheme; } };
})();
