# -*- coding: utf-8 -*-
"""任务表列宽拖动调节与持久化离线测试。"""
import os
import sys
import json
import shutil
import tempfile
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ytdl_gui as g

tmp = tempfile.mkdtemp(prefix="mistery_col_")
for name in ("settings.json", "schedule.json", "history.json"):
    with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
        f.write("{}" if name != "schedule.json" else "[]")
g.SETTINGS_FILE = os.path.join(tmp, "settings.json")
g.SCHEDULE_FILE = os.path.join(tmp, "schedule.json")
g.HISTORY_FILE = os.path.join(tmp, "history.json")
g.App._auto_check_update = lambda self: None


def ev(x, y):
    e = tk.Event()
    e.x, e.y = x, y
    return e


def sep_x(tree, col):
    """某列右边界分隔线的 x 坐标。"""
    total = 0
    for c in g.App.TREE_COLS:
        total += int(tree.column(c, "width"))
        if c == col:
            return total
    raise AssertionError(col)


root = tk.Tk()
root.geometry("1200x800")
app = g.App(root)
root.update()
tree = app.tree
assert tree.winfo_width() > 300, "窗口未映射,无法测试分隔线"

# 分隔线位置应被识别,表头中部不是分隔线
x1 = sep_x(tree, "title")
assert tree.identify_region(x1, 10) == "separator", "找不到 title 列分隔线"
assert tree.identify_column(x1) == "#1"
assert tree.identify_region(20, 10) == "heading"

# 拖动 title 列右边界 +80px
w0 = int(tree.column("title", "width"))
app._col_press(ev(x1, 10))
assert app._col_drag and app._col_drag[0] == "#1"
app._col_motion(ev(x1 + 80, 10))
assert int(tree.column("title", "width")) == w0 + 80
app._col_release(ev(x1 + 80, 10))
assert app._col_drag is None

# 拖动 size 列右边界 +40px
x2 = sep_x(tree, "size")
w2 = int(tree.column("size", "width"))
app._col_press(ev(x2, 10))
assert app._col_drag[0] == "#2"
app._col_motion(ev(x2 + 40, 10))
assert int(tree.column("size", "width")) == w2 + 40
app._col_release(ev(x2 + 40, 10))

saved = json.load(open(g.SETTINGS_FILE, encoding="utf-8"))
assert saved["col_widths"]["title"] == w0 + 80, saved.get("col_widths")
assert saved["col_widths"]["size"] == w2 + 40, saved.get("col_widths")
root.destroy()

# 重启后列宽恢复
root2 = tk.Tk()
root2.geometry("1200x800")
app2 = g.App(root2)
root2.update()
assert int(app2.tree.column("title", "width")) == w0 + 80
assert int(app2.tree.column("size", "width")) == w2 + 40
root2.destroy()
shutil.rmtree(tmp, ignore_errors=True)
print("列宽拖动与持久化测试通过")
