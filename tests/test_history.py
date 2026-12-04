# -*- coding: utf-8 -*-
"""下载历史功能的离线自测:不启 GUI、不真下载,替身对话框自动点选"""
import os, sys, json, tempfile, threading
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ytdl_gui as g

TMP = tempfile.mkdtemp(prefix="mistery_hist_")
HIST = os.path.join(TMP, "history.json")
g.HISTORY_FILE = HIST
g.save_json(HIST, {})

ok = 0

def check(name, cond):
    global ok
    assert cond, f"FAIL: {name}"
    ok += 1
    print(f"  [OK] {name}")

# ---- 1. 链接归一化 ----
print("1. 链接归一化")
b = "https://www.bilibili.com/video/BV1sCWx6GEsH/"
check("去跟踪参数+锚点+尾斜杠",
      g.hist_key(b + "?spm_id_from=333.999&vd_source=abc#reply")
      == g.hist_key(b))
check("http/https 视为同一资源",
      g.hist_key(b.replace("https://", "http://")) == g.hist_key(b))
check("分P的 p= 保留(不同分集不算重复)",
      g.hist_key(b + "?p=2") != g.hist_key(b))
check("magnet 按 infohash 归一",
      g.hist_key("magnet:?xt=urn:btih:ABCDEF0123456789ABCDEF0123456789ABCDEF01&dn=x")
      == "btih:abcdef0123456789abcdef0123456789abcdef01")
check("空链接返回空 key", g.hist_key("") == "")

# ---- 2. 命中判定 ----
print("2. 命中判定")
g.save_json(HIST, {g.hist_key(b): {"url": b, "title": "测试视频", "time": 1000}})
entries = [{"url": b + "?spm_id_from=333"}, {"url": "https://example.com/new.mp4"}]
check("带上跟踪参数仍能命中历史",
      [e["url"] for e in g.history_hits(entries, json.load(open(HIST, encoding="utf-8")))]
      == [entries[0]["url"]])

# ---- 3. 完成写历史 / 失败不写 ----
print("3. 记录时机")
app = g.App.__new__(g.App)
app._hist_lock = threading.Lock()

class FakeTask:
    def __init__(self, url, status="完成"):
        self.url, self.title, self.file, self.engine = url, "某歌手 - 某歌", "a.mp4", "aria2"
        self.status = status

app._record_history(FakeTask("https://example.com/song.mp4"), TMP)
h = json.load(open(HIST, encoding="utf-8"))
check("成功后写入历史", g.hist_key("https://example.com/song.mp4") in h)
check("历史含标题/完成时间/目录", h[g.hist_key("https://example.com/song.mp4")]["title"] == "某歌手 - 某歌"
      and h[g.hist_key("https://example.com/song.mp4")]["dir"] == TMP)

# ---- 4. _launch 的询问分支 ----
print("4. 询问分支")
class FakeTree:
    def __init__(self): self.items = []
    def insert(self, *a, **kw): self.items.append(a)
    def get_children(self): return []

def make_app(answer):
    a = g.App.__new__(g.App)
    a.root = None
    a._hist_lock = threading.Lock()
    a._recent = {}
    a.tasks = {}
    a.tree = FakeTree()
    a._seq = 0
    a.batches = 0
    a.running = False
    a.stop_flag = threading.Event()
    a.logs = []
    a._log = lambda s: a.logs.append(s)
    a._dedupe = lambda es: [e for e in es if e.get("url")]
    a._outdir = lambda: TMP
    a._pick_engine = lambda url: "aria2"
    a._set_busy = lambda busy: None
    a._worker = lambda tasks, outdir: None
    a.answers = []
    g.messagebox.askyesnocancel = lambda *args, **kwargs: (
        a.answers.pop(0) if a.answers else answer)
    return a

dups = [{"url": b}, {"url": "https://example.com/new.mp4"}]
a = make_app(True)
a.answers = [None]
n = a._launch([dict(e) for e in dups], TMP)
check("用户点取消 -> 0 个任务", n == 0 and a.tree.items == [])

a = make_app(True)
a.answers = [False]
n = a._launch([dict(e) for e in dups], TMP)
check("用户点否 -> 只下新链接", n == 1 and len(a.tree.items) == 1)

a = make_app(True)
a.answers = [True]
n = a._launch([dict(e) for e in dups], TMP)
check("用户点是 -> 全部重下", n == 2)

a = make_app(True)
a.answers = []
n = a._launch([dict(e) for e in dups], TMP, dup="skip")
check("定时任务自动跳过 -> 只下新链接", n == 1 and len(a.tree.items) == 1)

a = make_app(True)
a.answers = []
n = a._launch([dict(e) for e in dups], TMP, force=True)
check("明确重新下载 -> 不询问全下", n == 2 and a.answers == [])

print(f"\n全部通过: {ok} 项")
