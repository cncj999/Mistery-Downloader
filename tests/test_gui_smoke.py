# -*- coding: utf-8 -*-
"""GUI 冒烟:真实建一次主窗口 + 历史窗口,然后立即销毁,不启动下载"""
import os, sys, tempfile, json, tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ytdl_gui as g

tmp = tempfile.mkdtemp(prefix="mistery_gui_")
for name in ("settings.json", "schedule.json", "history.json"):
    with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
        f.write("{}" if name != "schedule.json" else "[]")
g.SETTINGS_FILE = os.path.join(tmp, "settings.json")
g.SCHEDULE_FILE = os.path.join(tmp, "schedule.json")
g.HISTORY_FILE = os.path.join(tmp, "history.json")

root = tk.Tk()
root.withdraw()
app = g.App(root)
root.update()
def texts(w):
    out = []
    try:
        out.append(str(w.cget("text")))
    except Exception:
        pass
    for c in w.winfo_children():
        out.extend(texts(c))
    return out

assert any("历史记录" in t for t in texts(root)), "找不到历史记录按钮"
app._show_history()
root.update()
tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
assert len(tops) == 1 and tops[0].title() == "下载历史", "历史窗口未正确创建"
tops[0].destroy()
root.update()
root.destroy()
print("GUI 冒烟通过: 主窗口 + 历史记录按钮 + 历史窗口均正常")
