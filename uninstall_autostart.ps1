# SiteGuard 开机自启卸载脚本

$serviceName = "SiteGuardAutoStart"

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  SiteGuard 开机自启卸载" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan

# 停止计划任务
Write-Host ""
Write-Host "[1/3] 停止计划任务..." -ForegroundColor Yellow
Stop-ScheduledTask -TaskName $serviceName -ErrorAction SilentlyContinue

# 删除计划任务
Write-Host "[2/3] 删除计划任务..." -ForegroundColor Yellow
Unregister-ScheduledTask -TaskName $serviceName -Confirm:$false -ErrorAction SilentlyContinue

# 删除启动文件夹快捷方式
Write-Host "[3/3] 删除启动文件夹快捷方式..." -ForegroundColor Yellow
$startupFolder = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startupFolder "SiteGuard.lnk"
if (Test-Path $shortcutPath) {
    Remove-Item $shortcutPath -Force
    Write-Host "  快捷方式已删除" -ForegroundColor Green
}

# 停止相关进程
Write-Host ""
Write-Host "停止相关进程..." -ForegroundColor Yellow
$pythonProcs = Get-WmiObject Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue
foreach ($proc in $pythonProcs) {
    if ($proc.CommandLine -match "app\.py" -or $proc.CommandLine -match "service_guard\.py") {
        Write-Host "  终止进程 PID: $($proc.ProcessId)" -ForegroundColor Gray
        Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "  卸载完成!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host "  - 计划任务已删除" -ForegroundColor White
Write-Host "  - 启动文件夹快捷方式已删除" -ForegroundColor White
Write-Host "  - 相关进程已停止" -ForegroundColor White
Write-Host "============================================" -ForegroundColor Green
