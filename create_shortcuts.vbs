' 创建桌面快捷方式
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

desktopPath = WshShell.SpecialFolders("Desktop")
appDir = "C:\Users\xingyun\WorkBuddy\2026-07-09-22-51-24\website_manager"

' === 启动快捷方式 ===
startLnk = desktopPath & "\启动网站管理系统.lnk"
Set sc1 = WshShell.CreateShortcut(startLnk)
sc1.TargetPath = appDir & "\start_system.vbs"
sc1.WorkingDirectory = appDir
sc1.IconLocation = appDir & "\start_icon.ico"
sc1.Description = "启动客户网站管理系统 - 自动启动服务并打开浏览器"
sc1.Save

' === 停止快捷方式 ===
stopLnk = desktopPath & "\停止网站管理系统.lnk"
Set sc2 = WshShell.CreateShortcut(stopLnk)
sc2.TargetPath = appDir & "\stop_system.vbs"
sc2.WorkingDirectory = appDir
sc2.IconLocation = appDir & "\stop_icon.ico"
sc2.Description = "停止客户网站管理系统服务"
sc2.Save

' 验证
If fso.FileExists(startLnk) Then
    WScript.Echo "启动按钮已创建: " & startLnk
End If
If fso.FileExists(stopLnk) Then
    WScript.Echo "停止按钮已创建: " & stopLnk
End If
