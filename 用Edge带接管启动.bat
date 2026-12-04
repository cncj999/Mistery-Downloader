@echo off
rem 用 wscript(无控制台)启动"带浏览器接管"的启动脚本
cd /d "%~dp0"
start "" wscript.exe "%~dp0用Edge带接管启动.vbs" %*
