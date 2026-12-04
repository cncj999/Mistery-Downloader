@echo off
python "%~dp0build\build_portable.py" %*
python "%~dp0build\zip_portable.py"
pause
