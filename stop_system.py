# -*- coding: utf-8 -*-
"""
星涟网络科技管理系统 - 停止器
功能：停止守护进程和 Flask 应用
纯 Python 实现，不依赖 wscript
"""
import subprocess
import time
import os
import socket

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GUARD_SCRIPT = os.path.join(BASE_DIR, 'service_guard.py')
APP_SCRIPT = os.path.join(BASE_DIR, 'app.py')
PORT = 5000


def is_port_listening(port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex(('127.0.0.1', port)) == 0
    except Exception:
        return False


def kill_process_by_pattern(pattern):
    try:
        subprocess.run(
            ['wmic', 'process', 'where',
             f'commandline like "%{pattern}%"', 'call', 'terminate'],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
    except Exception:
        pass


def main():
    # 1. 先杀守护进程（防止自动重启 app.py）
    kill_process_by_pattern('service_guard.py')
    time.sleep(2)

    # 2. 再杀 app.py
    kill_process_by_pattern('app.py')
    time.sleep(1)

    # 3. 确认端口释放，如仍被占用则强制杀
    if is_port_listening(PORT):
        try:
            subprocess.run(
                ['cmd', '/c',
                 f'for /f "tokens=5" %a in '
                 f'(\'netstat -ano ^| findstr :{PORT} ^| findstr LISTENING\') '
                 f'do taskkill /F /PID %a'],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
        except Exception:
            pass


if __name__ == '__main__':
    main()
