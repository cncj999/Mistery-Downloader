' Mistery Downloader - silent "launch with Edge takeover" (NO console window)
' edge_takeover.py prints useful hints (e.g. "Edge is running, close it first").
' So: run python.exe with the console hidden, capture output to a log, and only
' pop up a message box when the script reports a problem. Success = fully silent.
Option Explicit
Dim sh, fso, base, py, script, logf, inner, cmdline, q, i, rc, txt, ts
q = Chr(34)
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)

py = "python.exe"

script = fso.BuildPath(base, "edge_takeover.py")
logf = fso.BuildPath(base, "edge_start.log")
If Not fso.FileExists(script) Then
    MsgBox "edge_takeover.py not found:" & vbCrLf & script, 16, "Mistery Downloader"
    WScript.Quit 1
End If

inner = q & py & q & " " & q & script & q
For i = 0 To WScript.Arguments.Count - 1
    inner = inner & " " & q & WScript.Arguments(i) & q
Next
inner = inner & " > " & q & logf & q & " 2>&1"
' cmd /c 后若以引号开头,cmd 会吞掉首尾引号;标准做法是外层再包一对引号
cmdline = "cmd /c " & q & inner & q

sh.CurrentDirectory = base
' 0 = hidden window, True = wait so we can read the exit code
rc = sh.Run(cmdline, 0, True)

' rc 0 = fully done, keep silent. rc 2 = Edge already running (needs a choice),
' rc 1 / others = real error. Show the captured hints in those cases.
If rc <> 0 And fso.FileExists(logf) Then
    Set ts = fso.OpenTextFile(logf, 1)
    txt = ""
    Do While Not ts.AtEndOfStream
        txt = txt & ts.ReadLine & vbCrLf
    Loop
    ts.Close
    If Len(Trim(txt)) = 0 Then txt = "启动脚本返回码 " & rc & "，但没有输出。"
    MsgBox txt, 48, "Mistery 下载器 · 接管启动提示"
End If
