#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
idm_lite.py —— 200 行级多线程分段下载器(纯标准库,零第三方依赖)

覆盖 IDM 的核心能力:
  - 多线程分段并发下载(HTTP Range)
  - 断点续传(分片级 .part 文件 + 状态文件,关掉再开接着下)
  - 实时进度 / 速度 / 剩余时间
  - 服务器不支持 Range 时自动回退单线程
  - 分片失败自动重试

用法:
  python idm_lite.py <URL> [-o 文件名] [-t 线程数]
  python idm_lite.py "https://example.com/big.iso" -t 16
  不带参数运行 = 交互模式,粘贴 URL 回车即可
"""

import os
import re
import sys
import json
import time
import shutil
import threading
import argparse
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CHUNK = 256 * 1024          # 单次读 256KB
DEFAULT_THREADS = 8


# ---------------------------------------------------------------- 工具函数
def human(n):
    """字节数转人类可读"""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f}{unit}" if unit != "B" else f"{int(n)}B"
        n /= 1024


def safe_name(name):
    """清掉 Windows 非法文件名字符"""
    name = re.sub(r'[\\/:*?"<>|]', "_", name).strip(" .")
    return name or "download.bin"


def filename_from(url, headers):
    """优先 Content-Disposition,其次 URL 末段"""
    cd = headers.get("Content-Disposition") or ""
    m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', cd, re.I)
    if m:
        from urllib.parse import unquote
        return safe_name(unquote(m.group(1).strip()))
    tail = url.split("?")[0].rstrip("/").split("/")[-1]
    return safe_name(tail) if tail else "download.bin"


# ---------------------------------------------------------------- 探测
def probe(url):
    """返回 (总大小, 是否支持 Range, 建议文件名)

    坑点: 很多服务器 HEAD 不返回 Accept-Ranges,但实际支持 Range。
    所以必须真发一个 "Range: bytes=0-0" 验真 —— 回 206 才是真支持。
    """
    size = 0
    name = ""

    # 1. HEAD:拿文件名(Content-Disposition)和大小
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            size = int(r.headers.get("Content-Length") or 0)
            name = filename_from(url, r.headers)
    except Exception:
        pass

    # 2. Range 验真:206 + Content-Range 才算支持分段
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            code = r.status
            cr = r.headers.get("Content-Range") or ""   # 形如 bytes 0-0/12345678
            if code == 206 and "/" in cr:
                total = cr.split("/")[-1].strip()
                if total.isdigit():
                    size = int(total)
                return size, True, name or filename_from(url, r.headers)
    except Exception:
        pass

    return size, False, name or "download.bin"


# ---------------------------------------------------------------- 进度
class Progress:
    def __init__(self, total):
        self.total = total
        self.done = 0
        self.lock = threading.Lock()
        self.t0 = time.time()

    def add(self, n):
        with self.lock:
            self.done += n

    def snapshot(self):
        with self.lock:
            return self.done

    def render(self, finished=False):
        done = self.snapshot()
        elapsed = max(time.time() - self.t0, 1e-6)
        speed = done / elapsed
        pct = (done / self.total * 100) if self.total else 0
        bar_len = 28
        filled = int(bar_len * pct / 100)
        bar = "█" * filled + "░" * (bar_len - filled)
        if self.total and speed > 0:
            eta = (self.total - done) / speed
            eta_s = f"{int(eta // 60):02d}:{int(eta % 60):02d}"
        else:
            eta_s = "--:--"
        line = (f"\r  [{bar}] {pct:6.2f}%  "
                f"{human(done)}/{human(self.total)}  "
                f"{human(speed)}/s  ETA {eta_s}   ")
        sys.stdout.write(line)
        sys.stdout.flush()
        if finished:
            sys.stdout.write("\n")
            sys.stdout.flush()


# ---------------------------------------------------------------- 分片下载
def fetch_segment(url, idx, start, end, part_path, prog, retries=4, use_range=True):
    """下载 [start, end] 区间;use_range=True 时支持断点续"""
    need = end - start + 1
    have = os.path.getsize(part_path) if (use_range and os.path.exists(part_path)) else 0
    if have > need:                     # 脏数据,重来
        os.remove(part_path)
        have = 0
    if use_range and have >= need:
        prog.add(need)
        return

    for attempt in range(1, retries + 1):
        try:
            hdr = {"User-Agent": UA}
            if use_range:
                hdr["Range"] = f"bytes={start + have}-{end}"
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=60) as r:
                mode = "ab" if (use_range and have) else "wb"
                with open(part_path, mode) as f:
                    while True:
                        data = r.read(CHUNK)
                        if not data:
                            break
                        f.write(data)
                        prog.add(len(data))
            got = os.path.getsize(part_path)
            if not use_range or got >= need:
                return
            have = got
        except Exception as e:
            if attempt == retries:
                raise RuntimeError(f"分片 {idx} 失败: {e}")
            have = os.path.getsize(part_path) if (use_range and os.path.exists(part_path)) else 0
            time.sleep(min(2 ** attempt, 8))


# ---------------------------------------------------------------- 主流程
def download(url, threads, out_name=None):
    print(f"\n  探测: {url[:90]}{'...' if len(url) > 90 else ''}")
    total, supports_range, guess = probe(url)
    out_name = out_name or guess
    out_path = os.path.abspath(out_name)

    if total:
        print(f"  大小: {human(total)}   分段支持: {'是' if supports_range else '否'}   "
              f"线程: {threads if supports_range else 1}")
    else:
        print(f"  大小: 未知   分段支持: {'是' if supports_range else '否'}")
    print(f"  保存到: {out_path}\n")

    # 大小未知 → 只能流式一次性下载
    if not total:
        prog = Progress(0)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r, open(out_path, "wb") as f:
            while True:
                data = r.read(CHUNK)
                if not data:
                    break
                f.write(data)
                prog.add(len(data))
                prog.total = prog.snapshot()
                prog.render()
        prog.render(finished=True)
        print(f"  完成: {out_path}")
        return out_path

    # 不支持 Range → 单连接下载(无法加速,也无法续传)
    if not supports_range:
        prog = Progress(total)
        tmp = out_path + ".part0"
        try:
            fetch_segment(url, 0, 0, total - 1, tmp, prog, use_range=False)
        except Exception:
            print("\n  下载中断,该站点不支持分段续传,下次需从头开始")
            raise
        prog.render(finished=True)
        os.replace(tmp, out_path)
        print(f"  完成: {out_path}  [{human(os.path.getsize(out_path))}]")
        return out_path

    # 分段计划
    n = max(1, min(threads, total // (64 * 1024) or 1))
    seg_size = total // n
    segs = []
    for i in range(n):
        s = i * seg_size
        e = total - 1 if i == n - 1 else (i + 1) * seg_size - 1
        segs.append((s, e))

    state_path = out_path + ".idlite.json"
    part_paths = [f"{out_path}.part{i}" for i in range(n)]

    # 续传校验:URL 和大小必须一致,否则清空重来
    if os.path.exists(state_path):
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                st = json.load(f)
            if st.get("url") != url or st.get("size") != total:
                raise ValueError
            print("  检测到未完成的下载,继续断点续传...")
        except Exception:
            for p in part_paths:
                if os.path.exists(p):
                    os.remove(p)
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump({"url": url, "size": total, "segs": segs}, f)

    prog = Progress(total)

    # 后台渲染
    stop = threading.Event()

    def ticker():
        step = 0.3 if sys.stdout.isatty() else 2.0
        while not stop.is_set():
            prog.render()
            time.sleep(step)

    t = threading.Thread(target=ticker, daemon=True)
    t.start()

    try:
        with ThreadPoolExecutor(max_workers=n) as pool:
            futures = [pool.submit(fetch_segment, url, i, s, e, part_paths[i], prog)
                       for i, (s, e) in enumerate(segs)]
            for fu in as_completed(futures):
                fu.result()
    finally:
        stop.set()
        t.join(timeout=1)

    prog.render(finished=True)

    # 合并
    print("  合并分片...")
    with open(out_path, "wb") as w:
        for p in part_paths:
            with open(p, "rb") as f:
                shutil.copyfileobj(f, w, 1024 * 1024)
    for p in part_paths:
        os.remove(p)
    if os.path.exists(state_path):
        os.remove(state_path)

    final = os.path.getsize(out_path)
    ok = "✓ 大小校验通过" if final == total else f"✗ 大小不符({final} vs {total})"
    print(f"  完成: {out_path}  [{human(final)}]  {ok}\n")
    return out_path


def main():
    p = argparse.ArgumentParser(description="轻量多线程下载器")
    p.add_argument("url", nargs="?", help="下载地址")
    p.add_argument("-o", "--output", help="保存文件名")
    p.add_argument("-t", "--threads", type=int, default=DEFAULT_THREADS, help="线程数,默认 8")
    a = p.parse_args()

    url = a.url
    if not url:
        print("=" * 60)
        print("  轻量多线程下载器 (纯 Python 标准库)")
        print("=" * 60)
        url = input("\n  粘贴下载地址: ").strip().strip('"').strip("'")
        if not url:
            return
        ts = input(f"  线程数 (回车默认 {DEFAULT_THREADS}): ").strip()
        a.threads = int(ts) if ts.isdigit() else DEFAULT_THREADS

    try:
        download(url, a.threads, a.output)
    except KeyboardInterrupt:
        print("\n\n  已中断。分片已保留,再次运行相同命令可继续下载。")
    except Exception as e:
        print(f"\n  出错: {e}")


if __name__ == "__main__":
    main()
