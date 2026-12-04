' Mistery Downloader - silent launcher (NO console window)
' Double-click this file to start the GUI with zero black cmd window.
' Why .vbs: any .bat is executed by cmd.exe, which always flashes a console.
' WScript + pythonw.exe has no console at all.
Option Explicit
Dim sh, fso, base, py, script, cmdline, q, i
q = Chr(34)
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)

' Prefer the bundled pythonw.exe (no console). Fall back to PATH.
py = "pythonw.exe"

script = fso.BuildPath(base, "ytdl_gui.py")
If Not fso.FileExists(script) Then
    MsgBox "ytdl_gui.py not found:" & vbCrLf & script, 16, "Mistery Downloader"
    WScript.Quit 1
End If

cmdline = q & py & q & " " & q & script & q
For i = 0 To WScript.Arguments.Count - 1
    cmdline = cmdline & " " & q & WScript.Arguments(i) & q
Next

sh.CurrentDirectory = base
' 0 = hidden window, False = do not wait
sh.Run cmdline, 0, False
