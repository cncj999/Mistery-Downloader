# -*- coding: utf-8 -*-
"""代理路由与子进程环境离线测试。"""
import os
import sys
import queue
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ytdl_gui as Y


class Dummy(Y.App):
    def __init__(self):
        self.msgq = queue.Queue()
        self.stop_flag = threading.Event()
        self._proxy_logged = False
        self._aria_no_cert = False
        self.var_frag = type("V", (), {"get": lambda s: 8})()
        self.var_limit = type("V", (), {"get": lambda s: "不限"})()
        self.var_playlist = type("V", (), {"get": lambda s: False})()
        self.var_meta = type("V", (), {"get": lambda s: True})()
        self.var_cookie = type("V", (), {"get": lambda s: "不读取"})()
        self.var_preset = type("V", (), {"get": lambda s: list(Y.PRESETS)[0]})()
        self.var_subdir = type("V", (), {"get": lambda s: False})()
        self.var_engine = type("V", (), {"get": lambda s: "自动判断"})()


app = Dummy()
PROXY_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
              "ALL_PROXY", "all_proxy")

# 国内站点优先直连
for u in ("https://www.bilibili.com/video/BV16d13zYE83/",
          "https://www.bilibili.com/zh-Hans/video/BV16d13zYE83/",
          "https://b23.tv/abc", "https://v.qq.com/x/cover/1.html",
          "https://music.163.com/#/song?id=1"):
    assert Y.use_direct(u), u

# 境外站点保留系统代理
for u in ("https://x.com/i/status/1", "https://www.youtube.com/watch?v=a",
          "https://github.com/cncj999/Mistery-Downloader", "https://example.com/"):
    assert not Y.use_direct(u), u

# 直连环境必须清空所有代理变量
old = {k: os.environ.get(k) for k in PROXY_KEYS}
for k in PROXY_KEYS:
    os.environ[k] = "http://127.0.0.1:9"
try:
    direct_env = app._child_env(direct=True)
    assert all(k not in direct_env for k in PROXY_KEYS), "直连环境残留代理变量"
    proxy_env = app._child_env(direct=False)
    px = Y.system_proxy()
    if px:
        assert proxy_env.get("HTTPS_PROXY") == px
        # 日志里不能出现本机代理端口
        logs = [m[1] for m in app.msgq.queue if m[0] == "log"]
        assert all(px.split("://")[-1] not in s for s in logs), logs
finally:
    for k, v in old.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

# 代理存活探测:无效地址/关闭端口均为 False,本地监听端口为 True
import socket
assert not Y.proxy_alive(None)
assert not Y.proxy_alive("http://127.0.0.1:1", timeout=0.3)
srv = socket.socket()
srv.bind(("127.0.0.1", 0))
srv.listen(1)
try:
    assert Y.proxy_alive("http://127.0.0.1:%d" % srv.getsockname()[1], timeout=0.5)
finally:
    srv.close()

# 命令构造:直连带 --proxy "";证书降级带 --check-certificate=false
t = Y.Task("t1", "https://www.bilibili.com/video/BV16d13zYE83/")
cmd_direct = app._build_cmd(t, "/tmp", "ytdlp", direct=True)
assert "--proxy" in cmd_direct and "" in cmd_direct
cmd_proxy = app._build_cmd(t, "/tmp", "ytdlp", direct=False)
assert "--proxy" not in cmd_proxy
cmd_cert = app._build_cmd(t, "/tmp", "aria2", skip_cert=True)
assert "--check-certificate=false" in cmd_cert

print("代理路由测试通过")
