# -*- coding: utf-8 -*-
"""
用 Edge 带接管启动
==================
双击后做两件事:
  1. 下载器没在跑就先把它起来(后台,不弹黑框)
  2. 用 --load-extension 启动 Edge,扩展直接生效,不用手动装

注意:--load-extension 只在 Edge 进程完全没启动时才生效。
     如果 Edge 已经开着,这个参数会被忽略(实测 Chrome 157 已经完全禁用该参数,只有 Edge 还支持)。
"""
import os
import sys
import json
import time
import socket
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.join(BASE, "extension")
GUI = os.path.join(BASE, "ytdl_gui.py")
SETTINGS = os.path.join(BASE, "settings.json")
PORT = 45871


def enable_takeover_in_config():
    """把 settings.json 里的 takeover 置为 true,保证下载器一启动就监听端口"""
    cfg = {}
    try:
        with open(SETTINGS, "r", encoding="utf-8") as f:
            cfg = json.load(f) or {}
    except Exception:
        pass
    if not cfg.get("takeover"):
        cfg["takeover"] = True
        try:
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("写配置失败(不影响手动勾选):", e)

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge():
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    return ""


def find_python():
    """优先用 pythonw(不弹黑框),找不到就退回当前解释器"""
    here = sys.executable
    pw = os.path.join(os.path.dirname(here), "pythonw.exe")
    return pw if os.path.exists(pw) else here


def port_open(port=PORT):
    s = socket.socket()
    s.settimeout(0.6)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def edge_running():
    try:
        r = subprocess.run(["tasklist", "/fi", "imagename eq msedge.exe"],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           creationflags=0x08000000)
        return "msedge.exe" in (r.stdout or "").lower()
    except Exception:
        return False


def main():
    force = "--force" in sys.argv
    edge = find_edge()
    if not edge:
        print("没找到 Edge,请手动在 edge://extensions 里「加载解压缩的扩展」。")
        return 1

    if not os.path.isdir(EXT):
        print("扩展目录不存在:", EXT)
        return 1

    # 1) 下载器
    if port_open():
        print("下载器已在运行(端口 %d 已占用),跳过启动。" % PORT)
    else:
        enable_takeover_in_config()          # 先改配置,否则起来也不听端口
        py = find_python()
        print("启动下载器…")
        subprocess.Popen([py, GUI], cwd=BASE, close_fds=True,
                         creationflags=0x00000008)   # DETACHED_PROCESS
        for _ in range(40):
            if port_open():
                break
            time.sleep(0.25)
        print("  端口 %d %s" % (PORT, "已就绪" if port_open() else "未就绪"))

    # 2) Edge
    if edge_running() and not force:
        print()
        print("Edge 正在运行,现在启动不会加载扩展(这个参数只在 Edge 完全退出时有效)。")
        print("两个选择:")
        print("  A. 关掉所有 Edge 窗口,再双击本文件       —— 扩展直接生效")
        print("  B. 手动装一次,以后正常开 Edge 就行       —— 永久,推荐")
        print("     地址栏输入 edge://extensions → 打开「开发人员模式」")
        print("     → 点「加载解压缩的扩展」→ 选这个文件夹:")
        print("     " + EXT)
        print()
        print("要强行启动(扩展可能不生效)加参数: --force")
        return 2

    print("启动 Edge(带扩展)…")
    subprocess.Popen([edge, "--load-extension=" + EXT,
                      "--no-first-run", "--no-default-browser-check"],
                     close_fds=True, creationflags=0x00000008)
    print("完成。Edge 右上角应出现扩展图标;下载器界面右上角应显示「扩展在线」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
