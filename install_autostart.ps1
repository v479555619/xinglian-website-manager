# SiteGuard 开机自启安装脚本（无需管理员权限）
# 使用当前用户计划任务 + 启动文件夹双保险
# 纯 Python 方案，不依赖 wscript/mshta

$serviceName = "SiteGuardAutoStart"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonwPath = "C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\pythonw.exe"
$guardScript = Join-Path $scriptDir "service_guard.py"

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  SiteGuard 开机自启安装" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan

# ---- 方案1: 当前用户计划任务（登录时启动）----
Write-Host ""
Write-Host "[1/3] 创建计划任务..." -ForegroundColor Yellow

$existingTask = Get-ScheduledTask -TaskName $serviceName -ErrorAction SilentlyContinue
if ($existingTask) {
    Unregister-ScheduledTask -TaskName $serviceName -Confirm:$false -ErrorAction SilentlyContinue
}

$action = New-ScheduledTaskAction -Execute $pythonwPath -Argument """$guardScript"""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -DontStopOnIdleEnd `
    -ExecutionTimeLimit (New-TimeSpan -Days 3650) `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1)

try {
    Register-ScheduledTask `
        -TaskName $serviceName `
        -Description "SiteGuard 网站监控系统 - 登录自动启动，崩溃自动重启" `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -Force `
        -ErrorAction Stop
    Write-Host "  计划任务创建成功" -ForegroundColor Green
} catch {
    Write-Host "  计划任务创建失败: $_" -ForegroundColor Red
    Write-Host "  将使用启动文件夹方案..." -ForegroundColor Yellow
}

# ---- 方案2: 启动文件夹快捷方式（双保险）----
Write-Host ""
Write-Host "[2/3] 创建启动文件夹快捷方式..." -ForegroundColor Yellow

$startupFolder = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startupFolder "SiteGuard.lnk"

try {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $pythonwPath
    $shortcut.Arguments = """$guardScript"""
    $shortcut.WorkingDirectory = $scriptDir
    $shortcut.WindowStyle = 7  # Minimized
    $shortcut.Description = "SiteGuard 网站监控系统"
    $shortcut.Save()
    Write-Host "  启动文件夹快捷方式创建成功: $shortcutPath" -ForegroundColor Green
} catch {
    Write-Host "  快捷方式创建失败: $_" -ForegroundColor Red
}

# ---- 方案3: 立即启动 ----
Write-Host ""
Write-Host "[3/3] 立即启动服务..." -ForegroundColor Yellow

# 先杀掉可能残留的旧进程
$pythonProcs = Get-WmiObject Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue
foreach ($proc in $pythonProcs) {
    if ($proc.CommandLine -match "app\.py" -or $proc.CommandLine -match "service_guard\.py") {
        Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
    }
}
Start-Sleep -Seconds 2

# 通过 pythonw 静默启动（无窗口）
Start-Process $pythonwPath -ArgumentList """$guardScript""" -WorkingDirectory $scriptDir
Start-Sleep -Seconds 4

# 检查是否启动成功
$portConn = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue
if ($portConn) {
    Write-Host "  服务启动成功! PID: $($portConn.OwningProcess -join ', ')" -ForegroundColor Green
} else {
    Write-Host "  服务可能还在启动中，请稍候访问 http://127.0.0.1:5000" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "  安装完成!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host "  任务名称: $serviceName" -ForegroundColor White
Write-Host "  启动方式: 登录自动启动（计划任务+启动文件夹双保险）" -ForegroundColor White
Write-Host "  崩溃恢复: service_guard.py 自动重启（5秒延迟）" -ForegroundColor White
Write-Host "  运行方式: 后台静默运行（pythonw 无窗口）" -ForegroundColor White
Write-Host "  访问地址: http://127.0.0.1:5000" -ForegroundColor Cyan
Write-Host "  日志文件: $scriptDir\service_guard.log" -ForegroundColor White
Write-Host ""
Write-Host "  卸载: 双击 卸载开机自启.bat" -ForegroundColor Gray
Write-Host "============================================" -ForegroundColor Green
