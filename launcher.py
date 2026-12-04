# -*- coding: utf-8 -*-
"""Mistery Downloader 源码版启动器

设计要点(都是为了"固定到任务栏能显示自己的图标"):

  1. **进程内执行 ytdl_gui.py**,不再 subprocess 拉起 pythonw.exe。
     旧做法的问题:窗口属于 pythonw.exe,任务栏固定时抓到的是 Python,
     图标永远是 Python 的。现在窗口由本 exe 自己创建,固定后就是本 exe。
  2. 仍然是"源码版"——每次启动都重新读取同目录的 ytdl_gui.py,
     改了源码立刻生效,不需要重新打包。
  3. 清掉 PyInstaller 的冻结标记(sys.frozen / sys._MEIPASS),
     否则 ytdl_gui 会以为自己是打包版,去找 engine/yt-dlp.exe,
     找不到又会用 sys.executable --ytdlp 调自己(死循环)。
  4. sys.executable 指回真实 python.exe,保证 "下载引擎" 仍走
     `python -m yt_dlp`(源码版原本的行为)。
"""
import ctypes
import os
import sys
import time
import traceback

# 下面这些 import 看起来"没用",其实是在告诉 PyInstaller:
# 把 ytdl_gui.py 运行时要用的标准库模块一起打进 exe。
# 少了它们,runpy 运行源码时会 ModuleNotFoundError(tkinter 尤其明显)。
import json          # noqa: F401
import queue         # noqa: F401
import shutil        # noqa: F401
import datetime      # noqa: F401
import threading     # noqa: F401
import subprocess    # noqa: F401
import tkinter            # noqa: F401
import tkinter.ttk        # noqa: F401
import tkinter.filedialog  # noqa: F401
import tkinter.messagebox  # noqa: F401
import http.server        # noqa: F401
import concurrent.futures  # noqa: F401

def find_base():
    """exe 所在目录;未打包时是脚本目录

    必须在删除 sys.frozen 之前就算好并缓存,否则冻结进程里
    __file__ 会指向解包临时目录,导致日志/脚本定位到别处。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


BASE = find_base()


def find_python(base):
    """真实解释器(用于 python -m yt_dlp),不找到也不影响 GUI 启动"""
    cands = [
        os.path.join(base, "python", "python.exe"),
        shutil.which("python") or "",
        shutil.which("python3") or "",
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return ""


def dbg(msg):
    """设置 MISTERY_DBG=1 时把启动步骤写进 trace 文件(排查静默退出用)"""
    if not os.environ.get("MISTERY_DBG"):
        return
    try:
        with open(os.path.join(BASE, "launcher_trace.log"), "a",
                  encoding="utf-8") as f:
            f.write("%.2f %s\n" % (time.time(), msg))
    except Exception:
        pass


def alert(msg):
    """无控制台环境下的错误提示(同时落一份日志,便于远程排查)"""
    try:
        log = os.path.join(BASE, "启动器错误.log")
        with open(log, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass
    try:
        ctypes.windll.user32.MessageBoxW(0, msg, "Mistery Downloader", 0x10)
    except Exception:
        pass


def main():
    dbg("start frozen=%s exe=%s" % (getattr(sys, "frozen", False), sys.executable))
    base = BASE
    # 源码目录 = exe 所在目录 或 其上一级(onedir 版 exe 在本目录的子文件夹里)
    script = ""
    for d in (base, os.path.dirname(base)):
        cand = os.path.join(d, "ytdl_gui.py")
        if os.path.isfile(cand):
            script = cand
            base = d
            break
    if not script:
        alert("找不到 ytdl_gui.py\n\n请把本程序放在下载器源码目录里\n"
              "(与 ytdl_gui.py 同级或其子文件夹):\n\n" + BASE)
        return 1

    py = find_python(base)
    dbg("base=%s script=%s py=%s" % (base, os.path.isfile(script), py))

    # 1) 去掉"冻结"标记 —— 本进程只是宿主,引擎仍在真实 Python 环境里
    #    只删 sys.frozen,保留 sys._MEIPASS(PyInstaller 的 tcl/tk 数据路径靠它)
    if hasattr(sys, "frozen"):
        try:
            delattr(sys, "frozen")
        except Exception:
            pass

    # 2) 下载引擎要调真实解释器,不能是启动器自己
    if py:
        sys.executable = py

    os.chdir(base)
    sys.argv = [script]
    try:
        import runpy
        dbg("runpy start")
        runpy.run_path(script, run_name="__main__")
        dbg("runpy returned")
    except SystemExit as e:
        dbg("SystemExit %r" % (e.code,))
        raise
    except BaseException:
        dbg("EXC\n" + traceback.format_exc(limit=8))
        alert("启动失败:\n\n" + traceback.format_exc(limit=8))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
