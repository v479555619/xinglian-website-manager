# -*- coding: powershell -*-
# SiteGuard 控制面板 - 原生 Windows 窗口
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName Shell32

$AppDir    = $PSScriptRoot
$Python    = "C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
$Guard     = Join-Path $AppDir "service_guard.py"
$AppPy     = Join-Path $AppDir "app.py"
$StartIcon = Join-Path $AppDir "start_icon.ico"
$StopIcon  = Join-Path $AppDir "stop_icon.ico"
$Port      = 5000
$Url       = "http://127.0.0.1:$Port"

# ---------- 窗口 ----------
$form = New-Object System.Windows.Forms.Form
$form.Text = "SiteGuard 控制面板"
$form.Size = New-Object System.Drawing.Size(420, 340)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedSingle"
$form.MaximizeBox = $false
$form.BackColor = [System.Drawing.Color]::FromArgb(245, 247, 250)

if (Test-Path $StartIcon) {
    $form.Icon = New-Object System.Drawing.Icon($StartIcon)
}

# ---------- 标题 ----------
$titleLabel = New-Object System.Windows.Forms.Label
$titleLabel.Text = "网站管理系统"
$titleLabel.Font = New-Object System.Drawing.Font("Microsoft YaHei UI", 18, [System.Drawing.FontStyle]::Bold)
$titleLabel.Location = New-Object System.Drawing.Point(20, 15)
$titleLabel.Size = New-Object System.Drawing.Size(380, 35)
$titleLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleCenter
$titleLabel.ForeColor = [System.Drawing.Color]::FromArgb(40, 50, 70)
$form.Controls.Add($titleLabel)

$subtitleLabel = New-Object System.Windows.Forms.Label
$subtitleLabel.Text = "星涟网络科技管理系统 v1.0"
$subtitleLabel.Font = New-Object System.Drawing.Font("Microsoft YaHei UI", 9)
$subtitleLabel.Location = New-Object System.Drawing.Point(20, 48)
$subtitleLabel.Size = New-Object System.Drawing.Size(380, 20)
$subtitleLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleCenter
$subtitleLabel.ForeColor = [System.Drawing.Color]::FromArgb(120, 130, 145)
$form.Controls.Add($subtitleLabel)

# ---------- 状态指示 ----------
$statusLabel = New-Object System.Windows.Forms.Label
$statusLabel.Font = New-Object System.Drawing.Font("Microsoft YaHei UI", 11, [System.Drawing.FontStyle]::Bold)
$statusLabel.Location = New-Object System.Drawing.Point(20, 80)
$statusLabel.Size = New-Object System.Drawing.Size(380, 30)
$statusLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleCenter
$form.Controls.Add($statusLabel)

# ---------- 按钮通用样式 ----------
$btnFont = New-Object System.Drawing.Font("Microsoft YaHei UI", 11, [System.Drawing.FontStyle]::Bold)
$btnHeight = 50
$btnWidth = 175
$btnY1 = 125
$btnY2 = 185
$btnY3 = 245

function New-Button($text, $x, $y, $bgColor, $fgColor) {
    $btn = New-Object System.Windows.Forms.Button
    $btn.Text = $text
    $btn.Font = $btnFont
    $btn.Location = New-Object System.Drawing.Point($x, $y)
    $btn.Size = New-Object System.Drawing.Size($btnWidth, $btnHeight)
    $btn.BackColor = $bgColor
    $btn.ForeColor = $fgColor
    $btn.FlatStyle = "Flat"
    $btn.FlatAppearance.BorderSize = 0
    $btn.FlatAppearance.MouseOverBackColor = $bgColor
    $btn.Cursor = "Hand"
    return $btn
}

# ---------- 启动按钮 ----------
$btnStart = New-Button "启动系统" 20 $btnY1 ([System.Drawing.Color]::FromArgb(34, 197, 94)) ([System.Drawing.Color]::White)
$btnStart.Add_Click({
    $btnStart.Enabled = $false
    $statusLabel.Text = "正在启动..."
    $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(234, 179, 8)
    $form.Refresh()

    # 检查是否已在运行
    $running = $false
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ($conn) { $running = $true }
    } catch {}

    if ($running) {
        $statusLabel.Text = "系统已在运行中"
        $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(34, 197, 94)
        Start-Process $Url
    } else {
        # 启动守护进程（隐藏窗口）
        Start-Process -FilePath $Python -ArgumentList "`"$Guard`"" -WindowStyle Hidden

        # 等待端口就绪（最多15秒）
        $ready = $false
        for ($i = 0; $i -lt 15; $i++) {
            Start-Sleep -Seconds 1
            try {
                $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
                if ($conn) { $ready = $true; break }
            } catch {}
        }

        if ($ready) {
            $statusLabel.Text = "系统已启动"
            $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(34, 197, 94)
            Start-Sleep -Milliseconds 500
            Start-Process $Url
        } else {
            $statusLabel.Text = "启动超时，请检查日志"
            $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(239, 68, 68)
        }
    }
    $btnStart.Enabled = $true
})
$form.Controls.Add($btnStart)

# ---------- 停止按钮 ----------
$btnStop = New-Button "停止系统" 215 $btnY1 ([System.Drawing.Color]::FromArgb(239, 68, 68)) ([System.Drawing.Color]::White)
$btnStop.Add_Click({
    $btnStop.Enabled = $false
    $statusLabel.Text = "正在停止..."
    $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(234, 179, 8)
    $form.Refresh()

    # 先杀 service_guard（防止自动重启）
    $procs = Get-WmiObject Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
        if ($p.CommandLine -like "*service_guard*") {
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 500

    # 再杀 app.py
    $procs = Get-WmiObject Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
        if ($p.CommandLine -like "*app.py*") {
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Seconds 1

    # 确认端口释放
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ($conn) {
            # 强制杀
            Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    } catch {}

    $statusLabel.Text = "系统已停止"
    $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(120, 130, 145)
    $btnStop.Enabled = $true
})
$form.Controls.Add($btnStop)

# ---------- 重启按钮 ----------
$btnRestart = New-Button "重启系统" 20 $btnY2 ([System.Drawing.Color]::FromArgb(59, 130, 246)) ([System.Drawing.Color]::White)
$btnRestart.Add_Click({
    $btnRestart.Enabled = $false
    $statusLabel.Text = "正在重启..."
    $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(234, 179, 8)
    $form.Refresh()

    # 停止
    $procs = Get-WmiObject Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
        if ($p.CommandLine -like "*service_guard*") {
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 500
    $procs = Get-WmiObject Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
        if ($p.CommandLine -like "*app.py*") {
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Seconds 2

    # 启动
    Start-Process -FilePath $Python -ArgumentList "`"$Guard`"" -WindowStyle Hidden

    $ready = $false
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        try {
            $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
            if ($conn) { $ready = $true; break }
        } catch {}
    }

    if ($ready) {
        $statusLabel.Text = "系统已重启"
        $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(34, 197, 94)
    } else {
        $statusLabel.Text = "重启超时"
        $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(239, 68, 68)
    }
    $btnRestart.Enabled = $true
})
$form.Controls.Add($btnRestart)

# ---------- 打开浏览器按钮 ----------
$btnOpen = New-Button "打开浏览器" 215 $btnY2 ([System.Drawing.Color]::FromArgb(168, 85, 247)) ([System.Drawing.Color]::White)
$btnOpen.Add_Click({
    Start-Process $Url
    $statusLabel.Text = "已打开浏览器"
    $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(168, 85, 247)
})
$form.Controls.Add($btnOpen)

# ---------- 底部信息 ----------
$infoLabel = New-Object System.Windows.Forms.Label
$infoLabel.Text = "端口: $Port  |  地址: 127.0.0.1:$Port  |  守护进程自动重启"
$infoLabel.Font = New-Object System.Drawing.Font("Microsoft YaHei UI", 8)
$infoLabel.Location = New-Object System.Drawing.Point(20, 300)
$infoLabel.Size = New-Object System.Drawing.Size(380, 20)
$infoLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleCenter
$infoLabel.ForeColor = [System.Drawing.Color]::FromArgb(150, 160, 175)
$form.Controls.Add($infoLabel)

# ---------- 初始化状态检查 ----------
function Update-Status {
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ($conn) {
            $statusLabel.Text = "运行中"
            $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(34, 197, 94)
        } else {
            $statusLabel.Text = "已停止"
            $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(120, 130, 145)
        }
    } catch {
        $statusLabel.Text = "已停止"
        $statusLabel.ForeColor = [System.Drawing.Color]::FromArgb(120, 130, 145)
    }
}
Update-Status

# ---------- 窗口置顶显示 ----------
$form.TopMost = $true
$form.Add_Shown({ $form.TopMost = $false })
$form.ShowDialog() | Out-Null
