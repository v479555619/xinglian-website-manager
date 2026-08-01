' SiteGuard 控制面板启动器
' 静默运行 PowerShell GUI 脚本，无控制台窗口
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
strDir = fso.GetParentFolderName(WScript.ScriptFullName)
strPs1 = strDir & "\control_panel.ps1"

' 用 PowerShell 执行脚本，隐藏窗口
WshShell.Run "powershell.exe -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & strPs1 & """", 0, False
