@echo off
rem 用同目录下的 ytdl_gui.py 启动 GUI。pythonw 没有控制台,不会闪黑框。
rem 想换解释器:把下面 pythonw.exe 改成完整路径即可。
cd /d "%~dp0"
start "" pythonw.exe "%~dp0ytdl_gui.py" %*
