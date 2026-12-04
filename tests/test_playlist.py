# -*- coding: utf-8 -*-
"""验证 --no-playlist / --yes-playlist 只受独立开关控制,与按作者归档无关"""
import os, sys, tkinter as tk
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ytdl_gui as g

root = tk.Tk()
root.withdraw()
# 用一个不触发任何外部调用的假配置,只借 App 的控件默认值
g.SETTINGS_FILE = os.path.join(os.path.dirname(__file__), "_no_such_cfg.json")
app = g.App.__new__(g.App)
app.var_subdir = tk.BooleanVar(value=True)
app.var_playlist = tk.BooleanVar(value=False)
app.var_frag = tk.IntVar(value=8)
app.var_limit = tk.StringVar(value="不限")
app.var_meta = tk.BooleanVar(value=False)
app.var_cookie = tk.StringVar(value="不读取")
app.var_preset = tk.StringVar(value=list(g.PRESETS)[0])

t = g.Task("t1", "https://www.bilibili.com/video/BV1xx411c7mD")
t.title = "x"

def flags():
    cmd = app._cmd_ytdlp(t, os.getcwd())
    return [x for x in cmd if x in ("--no-playlist", "--yes-playlist")]

ok = 0
def check(name, cond):
    global ok
    assert cond, "FAIL: " + name
    ok += 1
    print("  [OK] " + name)

# 4 种组合:归档开/关 × 歌单开/关
app.var_subdir.set(True);  app.var_playlist.set(False)
check("归档开+歌单关 → 只下当前曲", flags() == ["--no-playlist"])
app.var_subdir.set(False); app.var_playlist.set(False)
check("归档关+歌单关 → 只下当前曲", flags() == ["--no-playlist"])
app.var_subdir.set(True);  app.var_playlist.set(True)
check("归档开+歌单开 → 下整张歌单", flags() == ["--yes-playlist"])
app.var_subdir.set(False); app.var_playlist.set(True)
check("归档关+歌单开 → 下整张歌单", flags() == ["--yes-playlist"])

root.destroy()
print("\n全部通过: %d 项" % ok)
