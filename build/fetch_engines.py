# -*- coding: utf-8 -*-
"""自动准备三个下载引擎到 build/engine/

用法:
    python build/fetch_engines.py              # 缺什么补什么
    python build/fetch_engines.py --only ffmpeg
    python build/fetch_engines.py --check      # 只体检,不下载

三个引擎:
    ffmpeg.exe   音视频合并 / 转 MP3 / FLAC   (LGPL-2.1+ / GPL-2+)
    aria2c.exe   直链多线程 / BT / 磁力        (MIT)
    yt-dlp.exe   流媒体解析 / 最高画质         (Unlicense)

它们都不随本仓库分发,原因有两个:
    1. 各自遵循独立许可证,分发需要附带许可文本
    2. ffmpeg.exe 超过 100MB,超过 GitHub 单文件上限

网络:urllib 会自动读取 http_proxy / https_proxy 环境变量。
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(BASE, "build", "engine")

# 官方发布地址(均为各项目的 GitHub Releases / 官网)
FFMPEG_URLS = [
    # gyan.dev 的 essentials 构建(体积小,够用)
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    # 备选:BtbN 的 Windows 构建
    "https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/ffmpeg-master-latest-win64-gpl.zip",
]
ARIA2_WINGET = "aria2.aria2"
YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"


def log(msg):
    print(msg, flush=True)


def human(n):
    return "%.1f MB" % (n / 1048576)


def download(url, dest, timeout=120):
    log("  ↓ 下载 %s" % url)
    req = urllib.request.Request(url, headers={"User-Agent": "MisteryDownloader/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
        total = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            total += len(chunk)
    log("  ✓ 完成 %s" % human(total))


def have(name):
    p = os.path.join(ENGINE, name)
    return os.path.isfile(p) and os.path.getsize(p) > 0


# ---------------------------------------------------------------- ffmpeg
def fetch_ffmpeg(force=False):
    if have("ffmpeg.exe") and not force:
        log("ffmpeg.exe 已存在,跳过")
        return True
    os.makedirs(ENGINE, exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix="mistery_ff_")
    try:
        for url in FFMPEG_URLS:
            try:
                zip_path = os.path.join(tmpdir, "pkg.zip")
                download(url, zip_path)
                with zipfile.ZipFile(zip_path) as z:
                    names = [n for n in z.namelist()
                             if n.lower().endswith(("ffmpeg.exe", "ffprobe.exe"))]
                    for n in names:
                        with z.open(n) as src, open(os.path.join(ENGINE, os.path.basename(n)), "wb") as dst:
                            shutil.copyfileobj(src, dst)
                        log("  → %s" % os.path.basename(n))
                if have("ffmpeg.exe"):
                    return True
            except Exception as e:
                log("  ! 这个源失败: %s" % e)
        # 最后的兜底:winget(需要系统里有 winget)
        log("  改用 winget 安装 Gyan.FFmpeg ...")
        subprocess.run(["winget", "install", "-e", "--id", "Gyan.FFmpeg",
                        "--accept-package-agreements", "--accept-source-agreements"],
                       check=False)
        src = shutil.which("ffmpeg")
        if src:
            shutil.copy2(src, os.path.join(ENGINE, "ffmpeg.exe"))
            return True
        return False
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------------------------------------------------------- aria2
def fetch_aria2(force=False):
    if have("aria2c.exe") and not force:
        log("aria2c.exe 已存在,跳过")
        return True
    os.makedirs(ENGINE, exist_ok=True)
    log("  用 winget 安装 %s ..." % ARIA2_WINGET)
    subprocess.run(["winget", "install", "-e", "--id", ARIA2_WINGET,
                    "--accept-package-agreements", "--accept-source-agreements"],
                   check=False)
    src = shutil.which("aria2c")
    if src:
        shutil.copy2(src, os.path.join(ENGINE, "aria2c.exe"))
        return True
    log("  ! 没找到 aria2c,可手动装好后把 aria2c.exe 复制到 %s" % ENGINE)
    return False


# ---------------------------------------------------------------- yt-dlp
def fetch_ytdlp(force=False):
    if have("yt-dlp.exe") and not force:
        log("yt-dlp.exe 已存在,跳过")
        return True
    os.makedirs(ENGINE, exist_ok=True)
    dest = os.path.join(ENGINE, "yt-dlp.exe")
    try:
        download(YTDLP_URL, dest)
        return True
    except Exception as e:
        log("  ! 下载失败: %s" % e)
        log("  改用 pip ...")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            log("  ✓ pip 安装成功(源码模式下 python -m yt_dlp 即可用)")
            return True
        return False


# ---------------------------------------------------------------- check
def check():
    ok = True
    print("\n引擎体检(build/engine/):")
    for name in ("ffmpeg.exe", "aria2c.exe", "yt-dlp.exe"):
        p = os.path.join(ENGINE, name)
        if os.path.isfile(p):
            print("  [OK]   %-14s %s" % (name, human(os.path.getsize(p))))
        else:
            print("  [缺失] %-14s" % name)
            ok = False
    print("\n结论: %s" % ("三个引擎齐了,可以打包便携版" if ok else "还有缺的,跑一次 fetch_engines.py 补齐"))
    return ok


def main():
    ap = argparse.ArgumentParser(description="准备 ffmpeg / aria2c / yt-dlp 引擎")
    ap.add_argument("--only", choices=["ffmpeg", "aria2", "ytdlp"], help="只处理某一个引擎")
    ap.add_argument("--force", action="store_true", help="已存在也重新下载")
    ap.add_argument("--check", action="store_true", help="只体检,不下载")
    args = ap.parse_args()

    if args.check:
        sys.exit(0 if check() else 1)

    log("引擎目录: %s\n" % ENGINE)
    jobs = {"ffmpeg": fetch_ffmpeg, "aria2": fetch_aria2, "ytdlp": fetch_ytdlp}
    targets = [args.only] if args.only else ["ffmpeg", "aria2", "ytdlp"]
    for t in targets:
        log("== %s" % t)
        jobs[t](force=args.force)
        log("")

    check()


if __name__ == "__main__":
    main()
