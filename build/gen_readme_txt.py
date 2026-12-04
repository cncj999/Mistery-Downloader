#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从 docs/使用说明.md 生成便携包内的 使用说明.txt。

以 docs/使用说明.md 为唯一来源，转换��纯文本（去掉 Markdown 标记，
表格转成对齐的键值列表），避免两份说明各写一遍、很快出现分歧。

用法:
    python build/gen_readme_txt.py            # 生成 build/assets/使用说明.txt
    python build/gen_readme_txt.py --check     # 只比对，不写入（有差异时返回 1）
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "docs", "使用说明.md")
DST = os.path.join(ROOT, "build", "assets", "使用说明.txt")


def _inline(text):
    """去掉行内 Markdown 标记，保留可读文本。"""
    text = re.sub(r"`([^`]+)`", r"\1", text)          # 行内代码
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)   # 粗体
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", text)  # 斜体
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1（\2）", text)  # 链接
    return text.strip()


def _table_to_lines(rows):
    """把 Markdown 表格转成『键 : 值』的缩进列表。"""
    out = []
    header = None
    for cells in rows:
        if set("".join(cells).strip()) <= set(":- "):
            continue  # 分隔行
        if header is None:
            header = cells
            continue
        for i, cell in enumerate(cells):
            if not cell.strip():
                continue
            key = header[i].strip() if i < len(header) and header[i].strip() else "·"
            out.append("    %s: %s" % (key, _inline(cell)))
    return out


def md_to_txt(md):
    lines = md.splitlines()
    out = []
    i = 0
    in_code = False
    table_buf = []

    def flush_table():
        if table_buf:
            out.extend(_table_to_lines(table_buf))
            out.append("")
            table_buf.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # 代码块
        if stripped.startswith("```"):
            flush_table()
            in_code = not in_code
            out.append("")
            i += 1
            continue
        if in_code:
            out.append("    " + line)
            i += 1
            continue

        # 表格
        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            table_buf.append(cells)
            i += 1
            continue
        flush_table()

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            level, text = len(m.group(1)), _inline(m.group(2))
            if level == 1:
                out.append("=" * 60)
                out.append("  " + text)
                out.append("=" * 60)
            elif level == 2:
                out.append("")
                out.append("【" + text + "】")
            elif level == 3:
                out.append("")
                out.append("  " + text)
                out.append("  " + "-" * max(8, len(text) * 2))
            else:
                out.append("")
                out.append("  " + text)
            i += 1
            continue

        # 分隔线
        if re.match(r"^-{3,}$", stripped):
            out.append("")
            i += 1
            continue

        # 引用
        if stripped.startswith(">"):
            out.append("  | " + _inline(stripped.lstrip("> ").strip()))
            i += 1
            continue

        # 列表
        m = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if m:
            indent = "  " * (len(m.group(1)) // 2)
            out.append("%s· %s" % (indent, _inline(m.group(2))))
            i += 1
            continue

        # 有序列表
        m = re.match(r"^(\s*)(\d+)\.\s+(.*)$", line)
        if m:
            indent = "  " * (len(m.group(1)) // 2)
            out.append("%s%s. %s" % (indent, m.group(2), _inline(m.group(3))))
            i += 1
            continue

        # 普通段落
        if stripped:
            out.append(_inline(stripped))
        else:
            out.append("")
        i += 1

    flush_table()

    text = "\n".join(out)
    # 压缩连续空行，最多保留一个
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.rstrip() + "\n"


def main():
    if not os.path.isfile(SRC):
        print("找不到源文件: %s" % SRC)
        return 2

    with io.open(SRC, encoding="utf-8") as f:
        md = f.read()

    # 去掉 md 顶部的标题（txt 顶部有自己的横幅）
    md_body = re.sub(r"^#\s+.*\n", "", md, count=1)
    md_body = md_body.strip()

    header = (
        "========================================================\n"
        "  Mistery 下载器 · 便携版   v%s\n"
        "  本文件由 docs/使用说明.md 自动生成，请勿手工编辑\n"
        "========================================================\n"
    ) % _app_version()

    txt = header + "\n" + md_to_txt(md_body)

    check_only = "--check" in sys.argv
    if check_only:
        old = ""
        if os.path.isfile(DST):
            with io.open(DST, encoding="utf-8") as f:
                old = f.read()
        if old == txt:
            print("一致: %s" % DST)
            return 0
        print("不一致: %s" % DST)
        return 1

    os.makedirs(os.path.dirname(DST), exist_ok=True)
    with io.open(DST, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(txt)
    print("已生成: %s (%d 字符)" % (DST, len(txt)))
    return 0


def _app_version():
    """从 ytdl_gui.py 里读 APP_VERSION，读不到就回退。"""
    path = os.path.join(ROOT, "ytdl_gui.py")
    try:
        with io.open(path, encoding="utf-8") as f:
            m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', f.read(), re.M)
            if m:
                return m.group(1)
    except (IOError, OSError):
        pass
    return "3.0.1"


if __name__ == "__main__":
    sys.exit(main())
