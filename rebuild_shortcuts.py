# -*- coding: utf-8 -*-
"""
重建桌面快捷方式 - 纯 Python 版本
将所有快捷方式从 wscript/mshta 改为 pythonw.exe
运行后会在桌面生成 3 个快捷方式：
  1. 启动网站管理系统.lnk  -> pythonw.exe start_system.py
  2. 停止网站管理系统.lnk  -> pythonw.exe stop_system.py
  3. SiteGuard控制面板.lnk -> pythonw.exe control_panel.py
"""
import os
import sys
import ctypes
from ctypes import wintypes

sys.stdout.reconfigure(encoding='utf-8')


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

CLSID_ShellLink = GUID(0x00021401, 0x0000, 0x0000,
    (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46))
IID_IShellLinkW = GUID(0x000214F9, 0x0000, 0x0000,
    (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46))
IID_IPersistFile = GUID(0x0000010b, 0x0000, 0x0000,
    (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46))

ole32 = ctypes.windll.ole32
ole32.CoInitialize(None)
ole32.CoCreateInstance.argtypes = [
    ctypes.POINTER(GUID), ctypes.c_void_p, ctypes.c_ulong,
    ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)
]
ole32.CoCreateInstance.restype = ctypes.c_long

APP_DIR = r'C:\Users\xingyun\WorkBuddy\2026-07-09-22-51-24\website_manager'
PYTHONW = r'C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\pythonw.exe'
DESKTOP = os.path.join(os.environ['USERPROFILE'], 'Desktop')


def create_shortcut(lnk_path, target, args, icon, desc, work_dir):
    shell_link = ctypes.c_void_p()
    hr = ole32.CoCreateInstance(
        ctypes.byref(CLSID_ShellLink), None, 1,
        ctypes.byref(IID_IShellLinkW), ctypes.byref(shell_link)
    )
    if hr != 0:
        print(f"  CoCreateInstance 失败: 0x{hr & 0xFFFFFFFF:08X}")
        return False

    vt = ctypes.cast(ctypes.c_void_p.from_address(shell_link.value),
                     ctypes.POINTER(ctypes.c_void_p))
    SetPath = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[20])
    SetArguments = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[11])
    SetWorkingDirectory = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[9])
    SetIconLocation = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)(vt[17])
    SetDescription = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[7])

    SetPath(shell_link, target)
    SetArguments(shell_link, args)
    SetWorkingDirectory(shell_link, work_dir)
    SetIconLocation(shell_link, icon, 0)
    SetDescription(shell_link, desc)

    QI = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p,
        ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(vt[0])
    pf = ctypes.c_void_p()
    QI(shell_link, ctypes.byref(IID_IPersistFile), ctypes.byref(pf))
    pf_vt = ctypes.cast(ctypes.c_void_p.from_address(pf.value),
                        ctypes.POINTER(ctypes.c_void_p))
    Save = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p,
        ctypes.c_wchar_p, wintypes.BOOL)(pf_vt[6])
    hr = Save(pf, lnk_path, True)

    Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(pf_vt[2])
    Release(pf)
    Release2 = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vt[2])
    Release2(shell_link)

    ok = os.path.exists(lnk_path)
    return ok


start_icon = os.path.join(APP_DIR, 'start_icon.ico')
stop_icon = os.path.join(APP_DIR, 'stop_icon.ico')

# 1. 启动快捷方式
lnk1 = os.path.join(DESKTOP, '启动网站管理系统.lnk')
ok1 = create_shortcut(
    lnk1,
    PYTHONW,
    f'"{os.path.join(APP_DIR, "start_system.py")}"',
    start_icon,
    '一键启动网站管理系统 - 自动启动服务并打开浏览器',
    APP_DIR
)
print(f'启动快捷方式: {"OK" if ok1 else "FAIL"} -> {lnk1}')

# 2. 停止快捷方式
lnk2 = os.path.join(DESKTOP, '停止网站管理系统.lnk')
ok2 = create_shortcut(
    lnk2,
    PYTHONW,
    f'"{os.path.join(APP_DIR, "stop_system.py")}"',
    stop_icon,
    '停止网站管理系统服务',
    APP_DIR
)
print(f'停止快捷方式: {"OK" if ok2 else "FAIL"} -> {lnk2}')

# 3. 控制面板快捷方式
lnk3 = os.path.join(DESKTOP, 'SiteGuard控制面板.lnk')
ok3 = create_shortcut(
    lnk3,
    PYTHONW,
    f'"{os.path.join(APP_DIR, "control_panel.py")}"',
    start_icon,
    'SiteGuard控制面板 - 启动/停止/重启系统',
    APP_DIR
)
print(f'控制面板快捷方式: {"OK" if ok3 else "FAIL"} -> {lnk3}')

ole32.CoUninitialize()

print()
print('=== 桌面快捷方式重建完成 ===')
print(f'  所有快捷方式已改用 pythonw.exe，不再依赖 wscript/mshta')
if not (ok1 and ok2 and ok3):
    print('  ⚠ 部分快捷方式创建失败，请检查权限')
