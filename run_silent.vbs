' SiteGuard 静默启动器 - 运行守护脚本但不显示控制台窗口
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

' 获取脚本所在目录
strDir = fso.GetParentFolderName(WScript.ScriptFullName)

' Python 绝对路径（不依赖环境变量，兼容 SYSTEM 账户）
strPython = "C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\python.exe"

' 守护脚本路径
strScript = strDir & "\service_guard.py"

' 静默运行（0 = 隐藏窗口）
WshShell.Run """" & strPython & """ """ & strScript & """", 0, False
