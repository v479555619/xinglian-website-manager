@echo off
chcp 65001 >nul 2>&1
title SiteGuard 开机自启卸载

:: 检查管理员权限
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo 需要管理员权限，正在提权...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

echo ============================================
echo   SiteGuard 开机自启卸载
echo ============================================
echo.

powershell -ExecutionPolicy Bypass -File "%~dp0uninstall_autostart.ps1"

echo.
pause
