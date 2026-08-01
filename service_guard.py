# -*- coding: utf-8 -*-
"""
SiteGuard 服务守护脚本
功能：启动 app.py 并在崩溃后自动重启，记录运行日志
"""
import subprocess
import time
import os
import sys
from datetime import datetime

# 配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON_EXE = r'C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\python.exe'
APP_SCRIPT = os.path.join(BASE_DIR, 'app.py')
LOG_FILE = os.path.join(BASE_DIR, 'service_guard.log')
MAX_RESTART = 999  # 最大重启次数
RESTART_DELAY = 5  # 崩溃后等待秒数


def write_log(message):
    """写入日志"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    line = f"[{timestamp}] {message}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def main():
    write_log("=" * 50)
    write_log("SiteGuard 服务守护进程启动")
    write_log(f"Python: {PYTHON_EXE}")
    write_log(f"应用: {APP_SCRIPT}")
    write_log(f"最大重启次数: {MAX_RESTART}")
    write_log(f"重启延迟: {RESTART_DELAY}秒")
    write_log("=" * 50)

    restart_count = 0

    while restart_count < MAX_RESTART:
        try:
            write_log(f"启动应用 (第 {restart_count + 1} 次)...")

            # 启动 Flask 应用
            process = subprocess.Popen(
                [PYTHON_EXE, APP_SCRIPT],
                cwd=BASE_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
            )

            write_log(f"应用已启动，PID: {process.pid}")

            # 实时读取输出并记录日志
            for line in process.stdout:
                try:
                    text = line.decode('utf-8', errors='replace').rstrip()
                    if text:
                        write_log(f"[APP] {text}")
                except Exception:
                    pass

            # 进程结束
            ret_code = process.wait()
            write_log(f"应用已退出，返回码: {ret_code}")

            if ret_code == 0:
                write_log("应用正常退出，不再重启")
                break

        except KeyboardInterrupt:
            write_log("收到中断信号，停止守护进程")
            break
        except Exception as e:
            write_log(f"守护进程异常: {e}")

        restart_count += 1
        if restart_count < MAX_RESTART:
            write_log(f"等待 {RESTART_DELAY} 秒后重启...")
            time.sleep(RESTART_DELAY)

    write_log("守护进程结束")


if __name__ == '__main__':
    main()
