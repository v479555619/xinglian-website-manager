# -*- coding: utf-8 -*-
"""
通过 ctypes 调用 Windows Shell API 创建桌面快捷方式
不使用 wscript/cscript (LOLBin)，直接用 IShellLinkW + IPersistFile
"""
import os
import ctypes
from ctypes import wintypes
import sys

sys.stdout.reconfigure(encoding='utf-8')

# GUID 定义
class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

# IShellLinkW CLSID
CLSID_ShellLink = GUID(0x00021401, 0x0000, 0x0000,
    (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46))

# IID_IShellLinkW
IID_IShellLinkW = GUID(0x000214F9, 0x0000, 0x0000,
    (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46))

# IID_IPersistFile
IID_IPersistFile = GUID(0x0000010b, 0x0000, 0x0000,
    (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46))

# CoInitialize
ole32 = ctypes.windll.ole32
ole32.CoInitialize(None)

# CoCreateInstance
ole32.CoCreateInstance.argtypes = [
    ctypes.POINTER(GUID),  # rclsid
    ctypes.c_void_p,       # pUnkOuter
    ctypes.c_ulong,        # dwClsContext
    ctypes.POINTER(GUID),  # riid
    ctypes.POINTER(ctypes.c_void_p)  # ppv
]
ole32.CoCreateInstance.restype = ctypes.c_long  # HRESULT

# CLSCTX_INPROC_SERVER = 1
CLSCTX_INPROC_SERVER = 1

# 创建 IShellLinkW 实例
shell_link = ctypes.c_void_p()
hr = ole32.CoCreateInstance(
    ctypes.byref(CLSID_ShellLink),
    None,
    CLSCTX_INPROC_SERVER,
    ctypes.byref(IID_IShellLinkW),
    ctypes.byref(shell_link)
)
if hr != 0:
    print(f"CoCreateInstance 失败: 0x{hr & 0xFFFFFFFF:08X}")
    sys.exit(1)

# IShellLinkW vtable 方法索引
# IUnknown: QueryInterface(0), AddRef(1), Release(2)
# IPersist: GetClassID(3)
# IPersistFile: IsDirty(4), Load(5), Save(6), SaveCompleted(7), GetCurFile(8)
# IShellLinkA: GetPath(3), ...
# IShellLinkW: GetPath(3), GetIDList(4), SetIDList(5), GetDescription(6), SetDescription(7),
#              GetWorkingDirectory(8), SetWorkingDirectory(9), GetArguments(10), SetArguments(11),
#              GetHotkey(12), SetHotkey(13), GetShowCmd(14), SetShowCmd(15),
#              GetIconLocation(16), SetIconLocation(17), SetRelativePath(18), Resolve(19), SetPath(20)

# 获取 vtable
vtable_ptr = ctypes.c_void_p.from_address(shell_link.value)
vtable = ctypes.cast(vtable_ptr, ctypes.POINTER(ctypes.c_void_p))

# 定义方法类型
# SetPath (index 20) - HRESULT SetPath(LPCWSTR pszFile)
SetPath = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vtable[20])

# SetDescription (index 7) - HRESULT SetDescription(LPCWSTR pszName)
SetDescription = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vtable[7])

# SetWorkingDirectory (index 9) - HRESULT SetWorkingDirectory(LPCWSTR pszDir)
SetWorkingDirectory = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR)(vtable[9])

# SetIconLocation (index 17) - HRESULT SetIconLocation(LPCWSTR pszIconPath, int iIcon)
SetIconLocation = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)(vtable[17])

# SetShowCmd (index 15) - HRESULT SetShowCmd(int iShowCmd)
SetShowCmd = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_int)(vtable[15])

APP_DIR = r'C:\Users\xingyun\WorkBuddy\2026-07-09-22-51-24\website_manager'
DESKTOP = os.path.join(os.environ['USERPROFILE'], 'Desktop')

# SW_SHOWNORMAL = 1

def create_shortcut(lnk_path, target_path, icon_path, description, work_dir):
    """创建一个快捷方式"""
    # SetPath
    hr = SetPath(shell_link, target_path)
    if hr != 0:
        print(f"  SetPath 失败: 0x{hr & 0xFFFFFFFF:08X}")
        return False

    # SetDescription
    SetDescription(shell_link, description)

    # SetWorkingDirectory
    SetWorkingDirectory(shell_link, work_dir)

    # SetIconLocation
    SetIconLocation(shell_link, icon_path, 0)

    # SetShowCmd
    SetShowCmd(shell_link, 1)  # SW_SHOWNORMAL

    # QI for IPersistFile
    # QueryInterface (index 0)
    QueryInterface = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p,
        ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(vtable[0])

    persist_file = ctypes.c_void_p()
    hr = QueryInterface(shell_link, ctypes.byref(IID_IPersistFile), ctypes.byref(persist_file))
    if hr != 0:
        print(f"  QueryInterface(IPersistFile) 失败: 0x{hr & 0xFFFFFFFF:08X}")
        return False

    # IPersistFile vtable: QI(0), AddRef(1), Release(2), GetClassID(3), IsDirty(4), Load(5), Save(6), ...
    pf_vtable_ptr = ctypes.c_void_p.from_address(persist_file.value)
    pf_vtable = ctypes.cast(pf_vtable_ptr, ctypes.POINTER(ctypes.c_void_p))

    # Save (index 6) - HRESULT Save(LPCOLESTR pszFileName, BOOL fRemember)
    Save = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p,
        ctypes.c_wchar_p, wintypes.BOOL)(pf_vtable[6])

    hr = Save(persist_file, lnk_path, True)
    if hr != 0:
        print(f"  Save 失败: 0x{hr & 0xFFFFFFFF:08X}")
        return False

    # Release IPersistFile
    Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(pf_vtable[2])
    Release(persist_file)

    return os.path.exists(lnk_path)


# === 创建启动快捷方式 ===
start_lnk = os.path.join(DESKTOP, '启动网站管理系统.lnk')
ok1 = create_shortcut(
    start_lnk,
    os.path.join(APP_DIR, 'start_system.vbs'),
    os.path.join(APP_DIR, 'start_icon.ico'),
    '启动客户网站管理系统 - 自动启动服务并打开浏览器',
    APP_DIR
)
print(f'启动按钮: {start_lnk} -> {"OK" if ok1 else "FAIL"}')

# === 创建停止快捷方式 ===
stop_lnk = os.path.join(DESKTOP, '停止网站管理系统.lnk')
ok2 = create_shortcut(
    stop_lnk,
    os.path.join(APP_DIR, 'stop_system.vbs'),
    os.path.join(APP_DIR, 'stop_icon.ico'),
    '停止客户网站管理系统服务',
    APP_DIR
)
print(f'停止按钮: {stop_lnk} -> {"OK" if ok2 else "FAIL"}')

# Release IShellLinkW
Release2 = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
Release2(shell_link)

# CoUninitialize
ole32.CoUninitialize()

print()
print('=== 桌面快捷方式创建完成 ===')
print(f'  桌面路径: {DESKTOP}')
