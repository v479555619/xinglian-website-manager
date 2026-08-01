# -*- coding: utf-8 -*-
"""
星涟网络科技管理系统 - 启动器
功能：启动服务守护进程 + 自动打开浏览器
纯 Python 实现，不依赖 wscript/mshta
"""
import subprocess
import time
import sys
import os
import socket
import webbrowser

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHONW = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
PYTHON_EXE = sys.executable
GUARD_SCRIPT = os.path.join(BASE_DIR, 'service_guard.py')
PORT = 5000
URL = f'http://127.0.0.1:{PORT}'


def is_port_listening(port):
    """检查端口是否在监听"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex(('127.0.0.1', port)) == 0
    except Exception:
        return False


def open_browser(url):
    """用默认浏览器打开 URL"""
    try:
        webbrowser.open(url)
    except Exception:
        try:
            subprocess.Popen(['cmd', '/c', 'start', url],
                             creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception:
            pass


def main():
    # 1. 检查端口是否已有服务在运行
    if is_port_listening(PORT):
        open_browser(URL)
        return

    # 2. 启动服务守护进程（无窗口模式）
    pythonw = PYTHONW if os.path.exists(PYTHONW) else PYTHON_EXE
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0

    subprocess.Popen(
        [pythonw, GUARD_SCRIPT],
        cwd=BASE_DIR,
        creationflags=creationflags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 3. 等待服务启动（最多等待 20 秒）
    for i in range(20):
        time.sleep(1)
        if is_port_listening(PORT):
            break
    else:
        time.sleep(2)

    # 4. 打开浏览器
    open_browser(URL)


if __name__ == '__main__':
    main()
