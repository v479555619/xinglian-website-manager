# -*- coding: utf-8 -*-
"""
创建 SiteGuard 控制面板桌面快捷方式
"""
import os, sys, ctypes
from ctypes import wintypes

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

shell_link = ctypes.c_void_p()
hr = ole32.CoCreateInstance(
    ctypes.byref(CLSID_ShellLink), None, 1,
    ctypes.byref(IID_IShellLinkW), ctypes.byref(shell_link)
)
if hr != 0:
    print(f"CoCreateInstance failed: 0x{hr & 0xFFFFFFFF:08X}")
    sys.exit(1)

vt = ctypes.cast(ctypes.c_void_p.from_address(shell_link.value), ctypes.POINTER(ctypes.c_void_p))
SetPath = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[20])
SetArguments = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[11])
SetWorkingDirectory = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[9])
SetIconLocation = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)(vt[17])
SetDescription = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt[7])

APP_DIR = r'C:\Users\xingyun\WorkBuddy\2026-07-09-22-51-24\website_manager'
DESKTOP = os.path.join(os.environ['USERPROFILE'], 'Desktop')
lnk_path = os.path.join(DESKTOP, 'SiteGuard控制面板.lnk')
hta_path = os.path.join(APP_DIR, 'control_panel.hta')

# HTA 用 mshta.exe 打开
SetPath(shell_link, 'mshta.exe')
SetArguments(shell_link, '"' + hta_path + '"')
SetWorkingDirectory(shell_link, APP_DIR)
SetIconLocation(shell_link, os.path.join(APP_DIR, 'start_icon.ico'), 0)
SetDescription(shell_link, 'SiteGuard控制面板 - 启动/停止/重启系统')

QueryInterface = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p,
    ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(vt[0])
persist_file = ctypes.c_void_p()
QueryInterface(shell_link, ctypes.byref(IID_IPersistFile), ctypes.byref(persist_file))

pf_vt = ctypes.cast(ctypes.c_void_p.from_address(persist_file.value), ctypes.POINTER(ctypes.c_void_p))
Save = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p, wintypes.BOOL)(pf_vt[6])
hr = Save(persist_file, lnk_path, True)

Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(pf_vt[2])
Release(persist_file)
Release2 = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vt[2])
Release2(shell_link)
ole32.CoUninitialize()

if os.path.exists(lnk_path):
    print(f"OK: {lnk_path}")
else:
    print("FAIL: shortcut not created")
    sys.exit(1)

# === 同时创建「启动网站管理系统」快捷方式（一键启动+打开浏览器）===
# 需要重新创建 IShellLinkW 实例
shell_link2 = ctypes.c_void_p()
hr2 = ole32.CoCreateInstance(
    ctypes.byref(CLSID_ShellLink), None, 1,
    ctypes.byref(IID_IShellLinkW), ctypes.byref(shell_link2)
)
if hr2 == 0:
    vt2 = ctypes.cast(ctypes.c_void_p.from_address(shell_link2.value), ctypes.POINTER(ctypes.c_void_p))
    SetPath2 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt2[20])
    SetArguments2 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt2[11])
    SetWorkingDirectory2 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt2[9])
    SetIconLocation2 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)(vt2[17])
    SetDescription2 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vt2[7])

    start_lnk = os.path.join(DESKTOP, '启动网站管理系统.lnk')
    SetPath2(shell_link2, 'wscript.exe')
    SetArguments2(shell_link2, '"' + os.path.join(APP_DIR, 'start_system.vbs') + '"')
    SetWorkingDirectory2(shell_link2, APP_DIR)
    SetIconLocation2(shell_link2, os.path.join(APP_DIR, 'start_icon.ico'), 0)
    SetDescription2(shell_link2, '一键启动网站管理系统 - 自动启动服务并打开浏览器')

    QI2 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p,
        ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(vt2[0])
    pf2 = ctypes.c_void_p()
    QI2(shell_link2, ctypes.byref(IID_IPersistFile), ctypes.byref(pf2))
    pf_vt2 = ctypes.cast(ctypes.c_void_p.from_address(pf2.value), ctypes.POINTER(ctypes.c_void_p))
    Save2 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p, wintypes.BOOL)(pf_vt2[6])
    Save2(pf2, start_lnk, True)

    Release3 = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(pf_vt2[2])
    Release3(pf2)
    Release4 = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vt2[2])
    Release4(shell_link2)

    if os.path.exists(start_lnk):
        print(f"OK: {start_lnk}")
    else:
        print(f"FAIL: {start_lnk}")
else:
    print(f"FAIL: cannot create second shortcut instance")
