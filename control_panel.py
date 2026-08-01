# -*- coding: utf-8 -*-
"""
星涟网络科技管理系统 - 控制面板 (tkinter)
纯 Python 实现，不依赖 mshta/HTA
功能：启动/停止/重启系统、打开浏览器、实时状态
"""
import subprocess
import threading
import socket
import sys
import os
import webbrowser

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:
    # 如果 tkinter 不可用，回退到命令行模式
    print("tkinter 不可用，使用命令行模式")
    import start_system
    start_system.main()
    sys.exit(0)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON_EXE = sys.executable
PYTHONW = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
GUARD_SCRIPT = os.path.join(BASE_DIR, 'service_guard.py')
APP_SCRIPT = os.path.join(BASE_DIR, 'app.py')
PORT = 5000
URL = f'http://127.0.0.1:{PORT}'

# 确保用 pythonw 启动后台进程
BACKEND_PYTHON = PYTHONW if os.path.exists(PYTHONW) else PYTHON_EXE


def is_port_listening(port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex(('127.0.0.1', port)) == 0
    except Exception:
        return False


def kill_process_by_pattern(pattern):
    """通过命令行匹配杀死进程"""
    try:
        subprocess.run(
            ['wmic', 'process', 'where',
             f'commandline like "%{pattern}%"', 'call', 'terminate'],
            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
    except Exception:
        pass


class ControlPanel:
    def __init__(self, root):
        self.root = root
        root.title('网站管理系统控制面板')
        root.resizable(False, False)

        # 窗口居中
        w, h = 380, 340
        sx = root.winfo_screenwidth() // 2 - w // 2
        sy = root.winfo_screenheight() // 2 - h // 2
        root.geometry(f'{w}x{h}+{sx}+{sy}')

        # 尝试设置图标
        try:
            ico = os.path.join(BASE_DIR, 'start_icon.ico')
            if os.path.exists(ico):
                root.iconbitmap(ico)
        except Exception:
            pass

        self._build_ui()

        # 启动状态刷新线程
        self._running = True
        t = threading.Thread(target=self._status_loop, daemon=True)
        t.start()

    def _build_ui(self):
        # 标题
        title = ttk.Label(self.root, text='网站管理系统',
                          font=('Microsoft YaHei UI', 16, 'bold'))
        title.pack(pady=(18, 2))
        subtitle = ttk.Label(self.root, text='星涟网络科技管理系统',
                             font=('Microsoft YaHei UI', 9))
        subtitle.pack(pady=(0, 10))

        # 状态标签
        self.status_var = tk.StringVar(value='检查中...')
        self.status_label = tk.Label(
            self.root, textvariable=self.status_var,
            font=('Microsoft YaHei UI', 12, 'bold'),
            bg='#fed7d7', fg='#742a2a',
            relief='flat', padx=20, pady=8,
        )
        self.status_label.pack(fill='x', padx=30, pady=(4, 14))

        # 按钮区
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(padx=30, pady=(0, 8))

        self.btn_start = ttk.Button(btn_frame, text='启动系统', width=14,
                                    command=self.on_start)
        self.btn_start.grid(row=0, column=0, padx=6, pady=5)

        self.btn_stop = ttk.Button(btn_frame, text='停止系统', width=14,
                                   command=self.on_stop)
        self.btn_stop.grid(row=0, column=1, padx=6, pady=5)

        self.btn_restart = ttk.Button(btn_frame, text='重启系统', width=14,
                                      command=self.on_restart)
        self.btn_restart.grid(row=1, column=0, padx=6, pady=5)

        self.btn_open = ttk.Button(btn_frame, text='打开浏览器', width=14,
                                   command=self.on_open)
        self.btn_open.grid(row=1, column=1, padx=6, pady=5)

        # 底部信息
        info = ttk.Label(self.root,
                         text=f'端口: {PORT}  |  地址: 127.0.0.1:{PORT}  |  守护进程自动重启',
                         font=('Microsoft YaHei UI', 8), foreground='gray')
        info.pack(side='bottom', pady=8)

    # ==================== 状态刷新 ====================

    def _status_loop(self):
        while self._running:
            ok = is_port_listening(PORT)
            if ok:
                self.status_label.config(bg='#c6f6d5', fg='#22543d')
                self.status_var.set('系统运行中')
            else:
                self.status_label.config(bg='#fed7d7', fg='#742a2a')
                self.status_var.set('系统已停止')
            for _ in range(5):  # 5秒刷新一次，但能快速退出
                if not self._running:
                    return
                self.root.after(1000, lambda: None)

    def _set_status(self, text, bg, fg):
        self.status_label.config(bg=bg, fg=fg)
        self.status_var.set(text)

    def _set_loading(self, text):
        self._set_status(text, '#feebc8', '#744210')

    def _set_running(self, text='系统运行中'):
        self._set_status(text, '#c6f6d5', '#22543d')

    def _set_stopped(self, text='系统已停止'):
        self._set_status(text, '#fed7d7', '#742a2a')

    # ==================== 按钮事件 ====================

    def on_start(self):
        if is_port_listening(PORT):
            self._set_running('系统已在运行中')
            return
        self.btn_start.config(state='disabled')
        self._set_loading('正在启动...')

        def worker():
            subprocess.Popen(
                [BACKEND_PYTHON, GUARD_SCRIPT],
                cwd=BASE_DIR,
                creationflags=subprocess.CREATE_NO_WINDOW,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            for _ in range(20):
                import time; time.sleep(1)
                if is_port_listening(PORT):
                    self.root.after(0, lambda: self._set_running('系统已启动'))
                    self.root.after(0, lambda: self.btn_start.config(state='normal'))
                    webbrowser.open(URL)
                    return
            self.root.after(0, lambda: self._set_stopped('启动超时，请检查日志'))
            self.root.after(0, lambda: self.btn_start.config(state='normal'))

        threading.Thread(target=worker, daemon=True).start()

    def on_stop(self):
        self.btn_stop.config(state='disabled')
        self._set_loading('正在停止...')

        def worker():
            import time
            # 先杀守护进程
            kill_process_by_pattern('service_guard.py')
            time.sleep(2)
            # 再杀 app.py
            kill_process_by_pattern('app.py')
            time.sleep(3)
            # 确认端口释放
            if is_port_listening(PORT):
                # 强制杀占用端口的进程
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
            self.root.after(0, lambda: self._set_stopped('系统已停止'))
            self.root.after(0, lambda: self.btn_stop.config(state='normal'))

        threading.Thread(target=worker, daemon=True).start()

    def on_restart(self):
        self.btn_restart.config(state='disabled')
        self._set_loading('正在重启...')

        def worker():
            import time
            kill_process_by_pattern('service_guard.py')
            time.sleep(2)
            kill_process_by_pattern('app.py')
            time.sleep(4)
            # 启动
            subprocess.Popen(
                [BACKEND_PYTHON, GUARD_SCRIPT],
                cwd=BASE_DIR,
                creationflags=subprocess.CREATE_NO_WINDOW,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            for _ in range(20):
                time.sleep(1)
                if is_port_listening(PORT):
                    self.root.after(0, lambda: self._set_running('系统已重启'))
                    self.root.after(0, lambda: self.btn_restart.config(state='normal'))
                    return
            self.root.after(0, lambda: self._set_stopped('重启超时'))
            self.root.after(0, lambda: self.btn_restart.config(state='normal'))

        threading.Thread(target=worker, daemon=True).start()

    def on_open(self):
        webbrowser.open(URL)
        if is_port_listening(PORT):
            self._set_running('已打开浏览器')


def main():
    root = tk.Tk()
    app = ControlPanel(root)
    root.protocol('WM_DELETE_WINDOW', lambda: (setattr(app, '_running', False), root.destroy()))
    root.mainloop()


if __name__ == '__main__':
    main()
