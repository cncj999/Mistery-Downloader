#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成 README 用的状态栏截图。

刻意**只**画引擎名和勾，不画端口号、不画路径、不画任何机器相关信息 ——
这张图要进公开仓库，任何本机信息都不能出现在里面。

用法:
    python build/gen_status_shot.py
"""
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("需要 Pillow: pip install pillow")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PNG = os.path.join(ROOT, "docs", "screenshot-status.png")
OUT_BMP = os.path.join(ROOT, "状态检查_引擎全绿.bmp")

W, H = 660, 84
BG = (245, 247, 250)
ACCENT = (56, 189, 248)
GREEN = (22, 163, 74)
DARK = (31, 41, 55)

FONT_EN = "C:/Windows/Fonts/segoeui.ttf"
FONT_EN_B = "C:/Windows/Fonts/segoeuib.ttf"
FONT_CN = "C:/Windows/Fonts/msyh.ttc"

# 刻意不含端口号 —— 端口每次运行都变，画出来就成了本机信息泄露
ITEMS = (("yt-dlp", "en"), ("aria2c", "en"), ("ffmpeg", "en"), ("\u63a5\u7ba1", "cn"))


def draw_check(d, x, y, color, s=13, w=3):
    """手绘勾号折线：微软雅黑没有 U+2713 字形，直接渲染会变成方框。"""
    d.line([(x, y + s * 0.55), (x + s * 0.35, y + s * 0.9), (x + s, y)],
           fill=color, width=w, joint="curve")


def main():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W - 1, 5], fill=ACCENT)

    f_title = ImageFont.truetype(FONT_EN_B, 20)
    f_en = ImageFont.truetype(FONT_EN, 19)
    f_cn = ImageFont.truetype(FONT_CN, 19)

    d.text((20, 30), "Mistery Downloader", font=f_title, fill=DARK)

    x = 250
    for label, kind in ITEMS:
        fn = f_cn if kind == "cn" else f_en
        d.text((x, 32), label, font=fn, fill=GREEN)
        x += d.textlength(label, font=fn)
        draw_check(d, x + 7, 32, GREEN)
        x += 7 + 13 + 20

    os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
    img.save(OUT_PNG)
    img.save(OUT_BMP)
    print("已生成:\n  %s\n  %s\n  %dx%d" % (OUT_PNG, OUT_BMP, W, H))


if __name__ == "__main__":
    main()
