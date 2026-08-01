' SiteGuard 系统停止器
' 功能：停止所有相关Python进程
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

strDir = fso.GetParentFolderName(WScript.ScriptFullName)
strPython = "C:\Users\xingyun\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
strApp = strDir & "\app.py"
strGuard = strDir & "\service_guard.py"

' 1. 先找到并终止 service_guard.py 进程（否则它会自动重启app.py）
Set objShell = CreateObject("WScript.Shell")
Set objExec = objShell.Exec("cmd /c wmic process where ""name='python.exe'"" get ProcessId,CommandLine /format:list")
strOutput = ""
Do While Not objExec.StdOut.AtEndOfStream
    strOutput = strOutput & objExec.StdOut.ReadAll()
Loop

' 解析输出，找到包含 service_guard 或 app.py 的进程
Dim arrLines
arrLines = Split(strOutput, vbLf)

Dim guardPIDs
guardPIDs = ""
Dim appPIDs
appPIDs = ""

Dim j
For j = 0 To UBound(arrLines)
    Dim line
    line = Trim(arrLines(j))
    If InStr(line, "=") > 0 Then
        ' 提取 CommandLine 和 ProcessId
    End If
Next

' 更简单的方式：用 taskkill 按命令行匹配
' 先杀 service_guard（防止自动重启）
objShell.Run "cmd /c wmic process where ""commandline like '%" & Replace(strGuard, "\", "\\") & "%'"" call terminate", 0, True
WScript.Sleep 1000

' 再杀 app.py
objShell.Run "cmd /c wmic process where ""commandline like '%" & Replace(strApp, "\", "\\") & "%'"" call terminate", 0, True
WScript.Sleep 500

' 确认端口已释放
Set objExec2 = objShell.Exec("cmd /c netstat -ano | findstr :5000 | findstr LISTENING")
strCheck = ""
Do While Not objExec2.StdOut.AtEndOfStream
    strCheck = objExec2.StdOut.ReadLine()
    Exit Do
Loop

If Len(Trim(strCheck)) = 0 Then
    ' 已停止
Else
    ' 端口仍被占用，强制杀进程
    objShell.Run "cmd /c for /f ""tokens=5"" %a in ('netstat -ano ^| findstr :5000 ^| findstr LISTENING') do taskkill /F /PID %a", 0, True
End If
