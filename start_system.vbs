' SiteGuard 系统启动器
' 功能：启动服务守护进程 + 自动打开浏览器
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

' 获取脚本所在目录
strDir = fso.GetParentFolderName(WScript.ScriptFullName)
strPython = "C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\python.exe"

' 1. 检查端口5000是否已有服务在运行
Set objShell = CreateObject("WScript.Shell")
Set objExec = objShell.Exec("cmd /c netstat -ano | findstr :5000 | findstr LISTENING")
strNetstat = ""
Do While Not objExec.StdOut.AtEndOfStream
    strNetstat = objExec.StdOut.ReadLine()
    Exit Do
Loop

If Len(Trim(strNetstat)) > 0 Then
    ' 服务已在运行，直接打开浏览器
    WshShell.Run "cmd /c start http://127.0.0.1:5000", 0, False
    WScript.Quit(0)
End If

' 2. 启动服务守护进程（静默模式，无控制台窗口）
strGuard = strDir & "\service_guard.py"
WshShell.Run """" & strPython & """ """ & strGuard & """", 0, False

' 3. 等待服务启动（最多等待15秒）
Dim bReady
bReady = False
Dim i
For i = 1 To 15
    WScript.Sleep 1000
    Set objExec2 = objShell.Exec("cmd /c netstat -ano | findstr :5000 | findstr LISTENING")
    strCheck = ""
    Do While Not objExec2.StdOut.AtEndOfStream
        strCheck = objExec2.StdOut.ReadLine()
        Exit Do
    Loop
    If Len(Trim(strCheck)) > 0 Then
        bReady = True
        Exit For
    End If
Next

' 4. 打开浏览器
If bReady Then
    WshShell.Run "cmd /c start http://127.0.0.1:5000", 0, False
Else
    ' 超时也尝试打开
    WScript.Sleep 2000
    WshShell.Run "cmd /c start http://127.0.0.1:5000", 0, False
End If
