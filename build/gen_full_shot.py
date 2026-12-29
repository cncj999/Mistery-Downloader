#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成 README 用的整界面截图(本机信息已打码)。

为什么要这个脚本:
公开仓库里的截图要能看出"这工具长什么样",但绝不能带出本机信息 ——
用户名、真实下载路径、浏览器接管端口、甚至剪贴板里刚复制的链接。

做法(全部在本进程内完成,不碰用户的真实会话):
  1. 直接构造 App 实例,并把接管/剪贴板监听/定时任务三个回调全部短路 ——
     这三个是唯一会在启动后自动写入本机信息(端口、剪贴板链接)的地方;
  2. 把保存路径替换成假的(D:\\Media\\MisteryDL),清空日志;
  3. 窗口挪到主屏,按 DWM 可见边界精确抓图(GetWindowRect 会多出 7px
     不可见边框,会把后面的窗口拍进来);
  4. 对"保存到"输入框等敏感区域做马赛克(块状像素化);
  5. 落盘后自检:PNG 不带元数据、敏感区域已无高频细节。

用法:
    python build/gen_full_shot.py
输出:
    docs/screenshot-main.png
"""
import os
import sys
import time
import ctypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

OUT_PNG = os.path.join(ROOT, "docs", "screenshot-main.png")

# 假路径:截图里出现的必须是它,不是用户真实目录
FAKE_DIR = r"C:\Users\Demo\Downloads\MisteryDL"

# 马赛克块边长(像素)。太小会露出字形轮廓,太大看不出是输入框
MOSAIC_BLOCK = 7
MOSAIC_PAD = 2


def _dpi_aware():
    """和主程序一致:DPI 感知,否则截出来的图和窗口坐标对不上。"""
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_dpi_aware()

import tkinter as tk  # noqa: E402
from PIL import Image, ImageGrab, ImageFilter  # noqa: E402

import ytdl_gui as Y  # noqa: E402


# --------------------------------------------------------------- 窗口几何
class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def _hwnd(root):
    return int(root.frame(), 16)


def _visible_rect(root):
    """窗口在屏幕上的可见矩形(含标题栏,不含阴影和不可见边框)。

    GetWindowRect 会把 Win10/11 那圈 7px 的隐形缩放边框也算进去,
    按它抓图会把窗口后面的东西拍进来,所以用 DWM 的扩展边框属性。"""
    hwnd = _hwnd(root)
    r = _RECT()
    try:
        hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            ctypes.c_void_p(hwnd), ctypes.c_uint(9),  # DWMWA_EXTENDED_FRAME_BOUNDS
            ctypes.byref(r), ctypes.sizeof(r))
        if hr == 0:
            return (r.left, r.top, r.right, r.bottom)
    except Exception:
        pass
    r = _RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def _walk(w):
    yield w
    for c in w.winfo_children():
        for x in _walk(c):
            yield x


def _find_by_var(root, var):
    """按 textvariable 找到对应控件。"""
    name = str(var)
    for w in _walk(root):
        try:
            tv = w.cget("textvariable")
        except Exception:
            continue
        if tv and str(tv) == name:
            return w
    return None


def _widget_screen_rect(w, win):
    """控件的屏幕坐标 -> 相对窗口左上角的坐标。"""
    l, t, _, _ = win
    x0 = w.winfo_rootx() - l
    y0 = w.winfo_rooty() - t
    return (x0, y0, x0 + w.winfo_width(), y0 + w.winfo_height())


# --------------------------------------------------------------- 马赛克
def mosaic(img, box, block=MOSAIC_BLOCK):
    """块状马赛克:先高斯糊掉字形,再按 block 取像素块放大回去。"""
    x0, y0, x1, y1 = box
    x0 = max(0, int(x0))
    y0 = max(0, int(y0))
    x1 = min(img.width, int(x1))
    y1 = min(img.height, int(y1))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    crop = img.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(1.0))
    w, h = crop.size
    bw = max(1, w // block)
    bh = max(1, h // block)
    small = crop.resize((bw, bh), Image.BILINEAR).resize((w, h), Image.NEAREST)
    img.paste(small, (x0, y0))


# --------------------------------------------------------------- 主流程
def _short_circuits():
    """掐掉所有会在启动后自动写本机信息或改变界面状态的回调。

    接管:会在标题栏和日志里写端口号;
    剪贴板:会把剪贴板里的链接写进日志;
    定时任务:到点可能直接把队列跑起来;
    自动检查更新:会联网并可能改变右上角按钮文字/写日志。
    截图要的是"干净的初始界面",这些必须停掉。"""
    Y.App._toggle_takeover = lambda self, on: None
    Y.App._watch_clip = lambda self: None
    Y.App._sched_tick = lambda self: None
    Y.App._auto_check_update = lambda self: None


def main():
    _short_circuits()
    Y._set_app_id()
    root = tk.Tk()

    scale = 1.0
    try:
        dpi = root.winfo_fpixels("1i")
        root.tk.call("tk", "scaling", dpi / 72.0)
        scale = max(1.0, round(dpi / 96.0, 2))
    except Exception:
        pass

    app = Y.App(root, scale)

    # ---------- 脱敏:所有可能带本机信息的地方先换掉 ----------
    app.var_dir.set(FAKE_DIR)
    app.var_take.set(False)
    app.var_port.set("端口 -")
    app.var_clip.set("关闭")
    try:
        app.txt_url.delete("1.0", "end")
    except Exception:
        pass

    root.deiconify()
    root.lift()
    try:
        root.attributes("-topmost", True)
    except Exception:
        pass

    # 先挪到主屏,避免窗口横跨两台显示器时出现缩放不一致
    try:
        sw = ctypes.windll.user32.GetSystemMetrics(0)  # 主屏宽
        w = root.winfo_width()
        h = root.winfo_height()
        root.geometry(f"{w}x{h}+60+20")
    except Exception:
        pass

    for _ in range(40):
        root.update_idletasks()
        root.update()
        time.sleep(0.05)

    # 跑完一轮事件循环后再清一次日志(剪贴板/接管若写过,这里抹掉)
    app.log.configure(state="normal")
    app.log.delete("1.0", "end")
    app.log.insert("1.0", "就绪 · 等待任务")
    app.log.configure(state="disabled")
    app.var_port.set("端口 -")
    app.lbl_take.configure(text="接管 关")
    root.update()

    # ---------- 抓图 ----------
    win = _visible_rect(root)
    img = ImageGrab.grab(bbox=win, all_screens=True)

    # ---------- 打码 ----------
    masks = []
    entry = _find_by_var(root, app.var_dir)
    if entry is not None:
        masks.append(_widget_screen_rect(entry, win))
    # 兜底:接管端口 / 标题栏端口 万一还有数字,连同标签一起打掉
    for var in (app.var_port,):
        if any(ch.isdigit() for ch in var.get()):
            lbl = _find_by_var(root, var)
            if lbl is not None:
                masks.append(_widget_screen_rect(lbl, win))
    if any(ch.isdigit() for ch in app.lbl_take.cget("text")):
        masks.append(_widget_screen_rect(app.lbl_take, win))

    for box in masks:
        x0, y0, x1, y1 = box
        mosaic(img, (x0 - MOSAIC_PAD, y0 - MOSAIC_PAD,
                     x1 + MOSAIC_PAD, y1 + MOSAIC_PAD))

    os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
    img.save(OUT_PNG, "PNG", optimize=True)

    # ---------- 自检 ----------
    print("窗口矩形:", win)
    print("图片尺寸: %dx%d" % (img.width, img.height))
    print("打码区域:", masks)
    print("日志内容:", repr(app.log.get("1.0", "end").strip()))
    print("接管标签:", repr(app.lbl_take.cget("text")),
          "端口标签:", repr(app.var_port.get()))
    _self_check(img, masks, OUT_PNG)
    print("已生成:", OUT_PNG)

    root.destroy()


def _self_check(img, masks, path):
    """落盘后自检:PNG 不许带元数据,打码区域不许残留深色字形。"""
    with open(path, "rb") as f:
        blob = f.read()
    chunks = [k.decode() for k in (b"tEXt", b"iTXt", b"zTXt", b"eXIf")
              if k in blob]
    print("PNG 元数据块:", chunks or "无")

    for box in masks:
        reg = img.crop(tuple(int(v) for v in box))
        colors = reg.getcolors(maxcolors=200000) or []
        lum = [0.299 * r + 0.587 * g + 0.114 * b for _c, (r, g, b) in colors]
        print("打码区 颜色数=%d 最暗亮度=%.0f" % (len(colors), min(lum)))


if __name__ == "__main__":
    main()
