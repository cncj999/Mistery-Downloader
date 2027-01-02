# -*- coding: utf-8 -*-
"""
Mistery Downloader —— IDM 风格的 yt-dlp 图形界面
=================================================
引擎: yt-dlp(流媒体解析) + ffmpeg(合并/转码)
界面: tkinter(标准库,零额外依赖)

功能对照 IDM:
  [x] 多任务队列 + 任务列表
  [x] 实时进度 / 速度 / 剩余时间
  [x] 最高画质 / 指定分辨率 / 仅音频 MP3
  [x] 批量粘贴多条链接
  [x] 自动按 UP 主建子目录归档
  [x] 下载限速
  [x] 停止 / 继续
  [x] 双引擎(yt-dlp 流媒体 / aria2c 直链多线程)
  [x] BT / 磁力链接
  [x] 剪贴板自动监听
  [x] 浏览器扩展接管下载(带 Cookie,付费/登录资源也能拿)
  [x] 定时任务(每天/工作日/周末固定时间自动跑)
  [x] 下载历史 + 重复链接询问(是=重下 / 否=跳过 / 取消=全停)
  [x] 只下当前曲;要整张歌单时单独勾选(与按作者归档彻底解耦)
  [x] 在线检查更新 + 一键升级(解压到同级新目录,自动迁移设置)
"""

import os
import sys
import re
import json
import time
import queue
import shutil
import zipfile
import datetime
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_VERSION = "3.0.6"
APP_TITLE = "Mistery Downloader  ·  yt-dlp + aria2c 双引擎"
PY = sys.executable
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# PyInstaller 打包后 sys.frozen 为真;此时不能再靠 "python -m yt_dlp" 调引擎,
# 改成让 exe 自己带 --ytdlp 参数重新调起自己(见 main)
FROZEN = bool(getattr(sys, "frozen", False))
BUNDLE_DIR = getattr(sys, "_MEIPASS", "")

# 无控制台环境(--windowed 打包的 exe / pythonw.exe 跑源码)下
# sys.stdout、sys.stderr 都是 None,任何 print 都会抛 AttributeError。
# 统一接到空设备,不能只在 FROZEN 时处理:源码版用 pythonw 启动同样会中招。
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _app_dir():
    """程序所在目录:打包后是 exe 所在目录,源码运行时是脚本目录"""
    if FROZEN:
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = _app_dir()


def _set_app_id():
    """显式 AppUserModelID:让 Windows 任务栏把本程序当作独立应用。

    不设置的话,pythonw.exe 跑源码时窗口归属 Python 解释器,
    固定到任务栏显示的是 Python 图标、右键菜单也是解释器的。
    必须在任何窗口创建之前调用。"""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            ctypes.c_wchar_p("Mistery.Downloader.GUI"))
    except Exception:
        pass


def _find_icon():
    """定位 app.ico:打包版在 exe 旁 assets/,源码版在 build/assets/"""
    cands = []
    if FROZEN:
        exe_dir = os.path.dirname(sys.executable)
        cands += [os.path.join(exe_dir, "assets", "app.ico"),
                  os.path.join(exe_dir, "app.ico"),
                  os.path.join(BUNDLE_DIR, "app.ico")]
    cands += [os.path.join(APP_DIR, "build", "assets", "app.ico"),
              os.path.join(APP_DIR, "app.ico")]
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def _writable(d):
    """目录能否写(只读 U 盘、受限目录、Program Files 都不行)"""
    try:
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, ".wtest")
        with open(p, "w", encoding="utf-8") as f:
            f.write("1")
        os.remove(p)
        return True
    except Exception:
        return False


# 便携版:配置写在 exe 旁边,拷走整个文件夹就等于带走全部设置。
# 若所在目录不可写(只读介质/无权限),自动退回当前用户的 LocalAppData,无需管理员。
if _writable(APP_DIR):
    BASE_DIR = APP_DIR
else:
    BASE_DIR = os.path.join(
        os.path.expandvars(r"%LOCALAPPDATA%"), "MisteryDownloader")
    os.makedirs(BASE_DIR, exist_ok=True)


def _engine_dirs():
    """引擎搜索顺序:exe 同级 engine → 打包临时目录 engine → 源码树 build/engine

    最后一项是给"源码版"用的:打包过程把 ffmpeg/aria2c 缓存在 build/engine,
    源码运行时直接复用,免得依赖系统 PATH 里是否装了 ffmpeg。"""
    dirs = [os.path.join(APP_DIR, "engine"),
            os.path.join(APP_DIR, "build", "engine")]
    if BUNDLE_DIR:
        dirs.append(os.path.join(BUNDLE_DIR, "engine"))
    return dirs

# aria2c 必须伪装浏览器 UA,否则大量站点直接 403
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# ---- 配色(浅色主题) ----
BG      = "#eef1f5"
PANEL   = "#ffffff"
BORDER  = "#d5dbe3"
ACCENT  = "#2563eb"
ACCENT2 = "#1d4ed8"
TEXT    = "#1f2937"
MUTED   = "#6b7280"
OK      = "#15803d"
ERR     = "#b91c1c"

FONT    = ("Microsoft YaHei UI", 9)
FONT_B  = ("Microsoft YaHei UI", 9, "bold")
FONT_T  = ("Microsoft YaHei UI", 14, "bold")


def find_ffmpeg():
    """定位 ffmpeg 目录(yt-dlp 合并音视频/转码需要)"""
    for d in _engine_dirs():
        if os.path.exists(os.path.join(d, "ffmpeg.exe")):
            return d
    p = shutil.which("ffmpeg")
    if p:
        return os.path.dirname(p)
    return ""


FFMPEG_DIR = find_ffmpeg()


def find_aria2():
    """定位 aria2c.exe(直链多线程下载引擎)"""
    for d in _engine_dirs():
        if os.path.exists(os.path.join(d, "aria2c.exe")):
            return os.path.join(d, "aria2c.exe")
    p = shutil.which("aria2c")
    if p:
        return p
    base = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages")
    if os.path.isdir(base):
        for d in sorted(os.listdir(base)):
            if "aria2" in d.lower():
                for root, _dirs, files in os.walk(os.path.join(base, d)):
                    if "aria2c.exe" in files:
                        return os.path.join(root, "aria2c.exe")
    return ""


ARIA2 = find_aria2()


def find_ytdlp():
    """定位 yt-dlp 可执行文件

    便携版把引擎放在 engine/ 下。查找顺序:
      1. engine/yt-dlp.exe        单文件版(用户手动下载新版放这里,优先级最高)
      2. engine/ytdlp/yt-dlp.exe  随包附带的目录版(启动快)
      3. 系统 PATH
    这样站点改版时,用户只要替换一个文件就能升级,不必重新打包整个程序。
    """
    for d in _engine_dirs():
        p = os.path.join(d, "yt-dlp.exe")
        if os.path.exists(p):
            return p
        for name in ("yt-dlp.exe", "yt-dlp"):
            p = os.path.join(d, "ytdlp", name)
            if os.path.exists(p):
                return p
    return shutil.which("yt-dlp") or ""


YTDLP_BIN = find_ytdlp()


def _ytdlp_ok():
    if YTDLP_BIN:
        return True
    try:
        import importlib.util
        return importlib.util.find_spec("yt_dlp") is not None
    except Exception:
        return False


YTDLP_OK = _ytdlp_ok()

SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
SCHEDULE_FILE = os.path.join(BASE_DIR, "schedule.json")
HISTORY_FILE  = os.path.join(BASE_DIR, "history.json")

# 扩展跟着程序走(exe 旁边),配置才跟着可写目录走
EXT_DIR = os.path.join(APP_DIR, "extension")

# 浏览器接管用本地端口。扩展端按同样顺序探测,所以改这里也要改 background.js
PORTS = (45871, 45872, 45873)

WEEK_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 这些站点的地址必须走 yt-dlp 解析,直链引擎拿不到真实流
VIDEO_HOSTS = (
    "youtube.com", "youtu.be", "bilibili.com", "b23.tv", "douyin.com",
    "iesdouyin.com", "ixigua.com", "youku.com", "iqiyi.com", "v.qq.com",
    "weibo.com", "xiaohongshu.com", "music.163.com", "twitter.com", "x.com",
    "instagram.com", "tiktok.com", "facebook.com", "twitch.tv", "vimeo.com",
    "dailymotion.com", "nicovideo.jp", "acfun.cn", "huya.com", "douyu.com",
)

_SIZE_UNIT = {"B": 1, "KIB": 1024, "MIB": 1024 ** 2, "GIB": 1024 ** 3,
              "TIB": 1024 ** 4, "KB": 1000, "MB": 1000 ** 2, "GB": 1000 ** 3}


def parse_size(s):
    """'3.4MiB' -> 字节数"""
    m = re.match(r"^\s*([\d.]+)\s*([KMGT]?i?B)\s*$", str(s), re.I)
    if not m:
        return 0
    try:
        return float(m.group(1)) * _SIZE_UNIT.get(m.group(2).upper(), 1)
    except ValueError:
        return 0


def guess_filename(url):
    """从 URL 猜一个安全文件名。

    带签名的直链(GitHub release / Azure Blob)路径末尾常是一串 UUID,
    真实文件名藏在 query 的 response-content-disposition / rscd 里:
        attachment; filename=magnitude-desktop-windows-x64-0.3.19.exe
    优先取它,免得存成 fce5633e-... 这种看不出是什么的文件。
    """
    from urllib.parse import urlparse, unquote, parse_qs
    name = ""
    try:
        p = urlparse(url)
        qs = parse_qs(p.query, keep_blank_values=True)
        for key in ("response-content-disposition", "rscd", "content-disposition"):
            for val in qs.get(key, ()):
                m = re.search(r"filename\*?=(?:UTF-8'')?([^;]+)",
                              unquote(val), re.I)
                if m:
                    cand = unquote(m.group(1)).strip().strip('"')
                    if cand:
                        name = cand
                        break
            if name:
                break
        if not name:
            name = os.path.basename(unquote(p.path)) or "download.bin"
    except Exception:
        name = "download.bin"
    name = re.sub(r'[\\/:*?"<>|]', "_", name).strip(" .")
    return name or "download.bin"


def system_proxy():
    """读 Windows 系统代理,返回 'http://host:port' 或 None。

    某些启动器会往进程环境注入临时 HTTPS_PROXY,端口经常失效(对 X / GitHub
    返回 502 Bad Gateway),而浏览器实际走的是系统代理。子进程优先用系统代理,
    避免"浏览器能打开、下载器死活连不上"。
    """
    if os.name != "nt":
        return None
    try:
        import winreg
        k = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        enable = winreg.QueryValueEx(k, "ProxyEnable")[0]
        server = winreg.QueryValueEx(k, "ProxyServer")[0]
        if not enable or not server:
            return None
        # 可能是 "127.0.0.1:10808" 或 "http=...;https=..."
        if "=" in server:
            parts = dict(p.split("=", 1) for p in server.split(";") if "=" in p)
            server = parts.get("https") or parts.get("http") or ""
        if not server:
            return None
        if "://" not in server:
            server = "http://" + server
        return server
    except Exception:
        return None


# 国内站点直连更快,且能避开代理海外出口的风控(B 站对海外 IP 返回 412)
DIRECT_HOSTS = (
    "bilibili.com", "b23.tv", "douyin.com", "iesdouyin.com",
    "iqiyi.com", "v.qq.com", "youku.com", "mgtv.com", "acfun.cn",
    "music.163.com", "kugou.com", "weibo.com", "xiaohongshu.com",
    "zhihu.com", "cctv.com", "ximalaya.com",
)


def detect_js_runtime():
    """yt-dlp 解析 YouTube 等站点的 JS challenge 需要本地 JS 运行时。"""
    for name in ("node", "deno", "bun", "quickjs"):
        if shutil.which(name):
            return ["--js-runtimes", name]
    return []


JS_RUNTIME_ARG = detect_js_runtime()


def proxy_alive(px, timeout=1.5):
    """快速探测本地代理端口是否在监听(只连本地 socket,不联网、不写日志)。"""
    import socket
    from urllib.parse import urlparse
    try:
        u = urlparse(px or "")
        if not u.hostname or not u.port:
            return False
        with socket.create_connection((u.hostname, u.port), timeout=timeout):
            return True
    except Exception:
        return False


def use_direct(url):
    """该链接是否优先直连(不走系统代理)。"""
    from urllib.parse import urlparse
    try:
        host = (urlparse(url or "").hostname or "").lower()
    except Exception:
        return False
    return any(host == h or host.endswith("." + h) for h in DIRECT_HOSTS)


# --------------------------------------------------------------- 在线更新
UPDATE_API = ("https://api.github.com/repos/cncj999/Mistery-Downloader/"
              "releases/latest")
UPDATE_RELEASES = "https://github.com/cncj999/Mistery-Downloader/releases/latest"
# 升级到新目录时带过去的用户数据,不要覆盖新包自带的默认文件
USER_DATA_FILES = ("settings.json", "history.json", "schedule.json",
                   "dht4.dat", "dht6.dat")


def parse_ver(s):
    """'v3.0.3' / '3.0.3' -> (3, 0, 3);无法解析返回 None"""
    if not s:
        return None
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)(?!\d)", str(s))
    if not m:
        return None
    try:
        return tuple(int(x) for x in m.group(1).split("."))
    except ValueError:
        return None


def is_newer(remote, local=APP_VERSION):
    """remote 是否比本地版本新(支持位数不同,如 3.1 vs 3.0.3)"""
    a, b = parse_ver(remote), parse_ver(local)
    if not a or not b:
        return False
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def _update_opener(extra=None):
    """更新请求专用的 urllib opener:显式使用系统代理,不写日志、不改全局环境。"""
    import urllib.request
    px = system_proxy()
    # 系统代理为空时传 None,让 urllib 自行读取环境变量(非 Windows 场景)
    hs = [urllib.request.ProxyHandler({"http": px, "https": px} if px else None)]
    if extra:
        hs.extend(extra)
    return urllib.request.build_opener(*hs)


def _release_info(tag):
    """由 tag 拼出便携包直链(发版命名固定),避免依赖 API 的 assets 列表。"""
    ver = ".".join(str(x) for x in parse_ver(tag))
    base = "https://github.com/cncj999/Mistery-Downloader/releases"
    return {
        "version": ver,
        "tag": tag,
        "url": (base + "/download/" + tag + "/Mistery-Downloader-v"
                + ver + "-portable.zip"),
        "size": 0,
        "page": base + "/tag/" + tag,
    }


def check_update(timeout=10):
    """查询 GitHub 最新 Release,返回版本/附件信息 dict。

    GitHub 未认证 API 在共享出口 IP 下经常 403(rate limit exceeded),
    所以优先读 releases/latest 的 302 Location(几百字节、无 API 限额),
    再回退 releases.atom,最后才尝试 API。
    """
    import urllib.request
    import urllib.error
    from urllib.parse import unquote

    # 1) releases/latest 的 302 跳转,只读 Location 不下载整页 HTML
    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    try:
        req = urllib.request.Request(UPDATE_RELEASES, headers={"User-Agent": UA})
        try:
            with _update_opener([_NoRedirect()]).open(req, timeout=timeout) as r:
                final = r.geturl()
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307, 308):
                raise
            final = e.headers.get("Location") or ""
        m = re.search(r"/releases/tag/([^/?#]+)", final)
        tag = unquote(m.group(1)) if m else ""
        if parse_ver(tag):
            return _release_info(tag)
    except Exception:
        pass

    # 2) Atom feed(同样不走 API 限额)
    try:
        req = urllib.request.Request(
            "https://github.com/cncj999/Mistery-Downloader/releases.atom",
            headers={"User-Agent": UA})
        with _update_opener().open(req, timeout=timeout) as r:
            atom = r.read(65536).decode("utf-8", "replace")
        m = re.search(r"<id>tag:github\.com,2008:Repository/\d+/([^<]+)</id>", atom)
        if m and parse_ver(m.group(1)):
            return _release_info(unquote(m.group(1)))
    except Exception:
        pass

    # 3) API 兜底(有 token 或限额未触发时可用)
    req = urllib.request.Request(UPDATE_API, headers={
        "User-Agent": UA,
        "Accept": "application/vnd.github+json",
    })
    with _update_opener().open(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    tag = data.get("tag_name") or ""
    if not parse_ver(tag):
        raise RuntimeError("无法解析版本号: " + tag)
    assets = [a for a in (data.get("assets") or [])
              if str(a.get("name", "")).lower().endswith(".zip")]
    pick = next((a for a in assets if "portable" in a["name"].lower()), None)
    if pick is None and assets:
        pick = assets[0]
    info = _release_info(tag)
    if pick:
        info["url"] = pick.get("browser_download_url", info["url"])
        info["size"] = int(pick.get("size") or 0)
    return info


def _http_download(url, dest, timeout=180, chunk_cb=None):
    """流式下载到 dest(先写 .part,完成后原子更名),支持进度回调。"""
    import urllib.request
    opener = _update_opener()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    part = dest + ".part"
    with opener.open(req, timeout=timeout) as resp, open(part, "wb") as f:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        last = -1
        while True:
            b = resp.read(128 * 1024)
            if not b:
                break
            f.write(b)
            done += len(b)
            if chunk_cb:
                pct = int(done * 100 / total) if total else -1
                if pct != last:
                    last = pct
                    chunk_cb(done, total)
    os.replace(part, dest)
    return dest


def _safe_extract(zip_path, dest):
    """安全解压:拒绝 zip slip 与坏包,返回解压出的顶层目录。"""
    with zipfile.ZipFile(zip_path) as z:
        if z.testzip() is not None:
            raise RuntimeError("压缩包校验失败")
        dest_abs = os.path.abspath(dest)
        tops = set()
        for m in z.infolist():
            p = os.path.normpath(m.filename.replace("\\", "/")).lstrip("/")
            if p.startswith("..") or os.path.isabs(p):
                raise RuntimeError("压缩包包含非法路径")
            full = os.path.abspath(os.path.join(dest_abs, p))
            if os.path.commonpath([dest_abs, full]) != dest_abs:
                raise RuntimeError("压缩包包含越界路径")
            if p and p != ".":
                tops.add(p.split(os.sep)[0])
        z.extractall(dest)
    return os.path.join(dest, next(iter(tops))) if len(tops) == 1 else dest


def _find_new_exe(d):
    """在新版本目录里找主程序 exe。"""
    preferred = os.path.join(d, "Mistery下载器.exe")
    if os.path.isfile(preferred):
        return preferred
    cands = [os.path.join(d, f) for f in os.listdir(d)
             if f.lower().endswith(".exe") and "mistery" in f.lower()]
    return cands[0] if cands else None


def install_update(info, progress_cb=None):
    """下载并解压到同级新目录,迁移用户数据,返回新主程序 exe 路径。

    不覆盖正在运行的 exe:Windows 不允许且需要管理员权限。新目录 + 切换
    零权限、可回滚,失败时旧版本原封不动。
    """
    ver = info.get("version") or ""
    if not info.get("url") or not parse_ver(ver):
        raise RuntimeError("新版本没有提供可用的便携包")
    # 便携版装到同级目录;源码版装进项目内的 便携版/ 目录,不碰代码仓库
    parent = (os.path.dirname(APP_DIR) if FROZEN
              else os.path.join(APP_DIR, "便携版"))
    if not _writable(parent):
        parent = os.path.dirname(APP_DIR)
    if not _writable(parent):
        raise RuntimeError("程序上级目录不可写,无法安装更新")
    target = os.path.join(parent, "Mistery下载器-便携版-v" + ver)
    if os.path.abspath(target) == os.path.abspath(APP_DIR):
        raise RuntimeError("当前已在 " + ver + " 目录中运行")
    tmp = os.path.join(parent, ".mistery_update_" + ver)
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    zip_path = os.path.join(tmp, "update.zip")
    try:
        _http_download(info["url"], zip_path, chunk_cb=progress_cb)
        extracted = _safe_extract(zip_path, os.path.join(tmp, "x"))
        if os.path.abspath(extracted) != os.path.abspath(target):
            if os.path.exists(target):
                shutil.rmtree(target, ignore_errors=True)
            shutil.move(extracted, target)
        for name in USER_DATA_FILES:
            src = os.path.join(BASE_DIR, name)
            dst = os.path.join(target, name)
            if os.path.isfile(src) and not os.path.exists(dst):
                try:
                    shutil.copy2(src, dst)
                except Exception:
                    pass
        exe = _find_new_exe(target)
        if not exe:
            raise RuntimeError("新版本目录中未找到主程序")
        return exe
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def launch_new_exe(exe):
    """启动新版本进程(与新版本同工作目录,脱离旧进程组)。"""
    kw = {"cwd": os.path.dirname(exe), "close_fds": True}
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([exe], **kw)


def is_revocation_error(line):
    """Windows Schannel 吊销服务器离线:CRYPT_E_REVOCATION_OFFLINE / 80092013。

    症状是点开始下载后进度一直 0B,几秒后任务直接失败 —— 看着像"没反应"。
    curl 用 --ssl-no-revoke、git 用 http.schannelCheckRevoke=false 绕的就是它。
    """
    return ("80092013" in line or "REVOCATION_OFFLINE" in line.upper()
            or "吊销" in line)


def nice_title(url):
    """任务列表里显示的名字:磁力取 dn,直链取文件名,视频站先显示域名"""
    low = url.lower()
    if low.startswith("magnet:"):
        m = re.search(r"[?&]dn=([^&]+)", url)
        if m:
            from urllib.parse import unquote_plus
            return unquote_plus(m.group(1))[:70]
        return "磁力任务 " + url[20:32]
    if is_bt(url):
        return guess_filename(url).replace(".torrent", "") or "BT 任务"
    return guess_filename(url)


def iter_output(proc):
    """按 \\r 或 \\n 切流式读取子进程输出

    aria2c 的进度条用 \\r 原地刷新,不用这个会一直卡住读不到进度。
    """
    ansi = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
    buf = b""
    while True:
        chunk = proc.stdout.read(256)
        if not chunk:
            break
        buf += chunk
        while True:
            cand = [i for i in (buf.find(b"\r"), buf.find(b"\n")) if i >= 0]
            if not cand:
                break
            i = min(cand)
            line = ansi.sub("", buf[:i].decode("utf-8", "replace")).strip()
            buf = buf[i + 1:]
            if line:
                yield line
    tail = ansi.sub("", buf.decode("utf-8", "replace")).strip()
    if tail:
        yield tail


def human_bytes(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "-"
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.1f}{u}"
        n /= 1024
    return "-"


def human_eta(sec):
    try:
        sec = int(float(sec))
    except (TypeError, ValueError):
        return "--:--"
    if sec < 0:
        return "--:--"
    return f"{sec // 60:02d}:{sec % 60:02d}"


def progress_view(t):
    """算出 (百分比 或 None, 大小列文字, 进度列文字)

    流媒体分片(B站/YouTube 的 DASH)、磁力这类任务是拿不到总字节数的。
    以前这种情况一律显示 0%,用户会以为卡死;现在改为显示"已下载多少",
    进度列不会永远停在 0。
    """
    done = t.base + t.done
    total = t.tot_base + t.total
    # 分片流(m3u8)必须用分片号: yt-dlp 在这种流上会把多条轨道的字节重复累加,
    # 1.6MB 的视频能报成 90MB,按字节算出来的百分比和大小全不可信
    if t.fc > 0:
        pct = min(t.fi / t.fc * 100.0, 100.0)
        return pct, f"{t.fi}/{t.fc}片", f"{pct:.1f}%"
    if total > 0:
        pct = min(done / total * 100.0, 100.0)
        return pct, human_bytes(total), f"{pct:.1f}%"
    if done:                                       # 总长未知:显示已下载量
        return None, "?", human_bytes(done)
    if t.status in ("解析中", "连接中", "找种子"):
        return None, "-", "…"                      # 还在解析,写 0% 会让人以为卡死
    return None, "-", "0.0%"


def is_link(s):
    """判断一段文本是不是可下载的链接(剪贴板监听与批量粘贴共用)"""
    if not s:
        return False
    s = s.strip()
    if not s or len(s) > 4000 or "\n" in s or " " in s:
        return False
    low = s.lower()
    if low.startswith(("http://", "https://", "magnet:", "ftp://")):
        return True
    return low.split("?")[0].endswith(".torrent")


def is_bt(s):
    low = s.strip().lower()
    return low.startswith("magnet:") or low.split("?")[0].endswith(".torrent")


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        pass


# ---- 下载历史:链接归一化 ----
# 这些参数只是来源/跟踪标记,去掉后指向同一个资源;分 P 的 p= 不能去
_TRACK_PARAMS = {
    "spm_id_from", "spm", "scm", "share_source", "share_mid", "vd_source",
    "from_source", "utm_source", "utm_medium", "utm_campaign", "utm_term",
    "utm_content", "trace_id", "traceid", "ref", "referer", "t",
}


def normalize_url(url):
    """规范化链接:浏览器翻译会给 B 站链接插 /zh-Hans/ 等语言前缀。

    例如 https://www.bilibili.com/zh-Hans/video/BVxxx/ 会让 yt-dlp 的
    BiliBili 提取器匹配不上,退化成 generic 把整个网页当成 html 格式,
    最终报 "extracted extension ('html') is unusual" 而失败。
    这里统一去掉语言段,保证走正确的站点提取器。
    """
    s = (url or "").strip()
    try:
        from urllib.parse import urlsplit, urlunsplit
        p = urlsplit(s)
        if (p.hostname or "").lower() in (
                "bilibili.com", "www.bilibili.com", "m.bilibili.com"):
            segs = p.path.split("/")
            lang = re.compile(r"^[a-z]{2}(?:-[A-Za-z]{2,4})?$")
            while len(segs) > 2 and segs[1] and lang.match(segs[1]):
                segs.pop(1)
            path = "/".join(segs)
            if not path.startswith("/"):
                path = "/" + path
            return urlunsplit((p.scheme, p.netloc, path, p.query, p.fragment))
    except Exception:
        pass
    return s


def hist_key(url):
    """把一条链接归一成历史 key(去掉跟踪参数/锚点/结尾斜杠)"""
    s = normalize_url(url)
    if not s:
        return ""
    low = s.lower()
    if low.startswith("magnet:"):
        m = re.search(r"xt=urn:btih:([a-z0-9]{32,40})", s, re.I)
        return "btih:" + m.group(1).lower() if m else s
    if low.endswith(".torrent") and "?" in s:
        s = s.split("?", 1)[0]
    s = s.split("#", 1)[0]
    if "?" in s:
        base, qs = s.split("?", 1)
        keep = []
        for kv in qs.split("&"):
            if kv.split("=", 1)[0].lower() not in _TRACK_PARAMS:
                keep.append(kv)
        s = base + ("?" + "&".join(keep) if keep else "")
    return re.sub(r"^https?://", "", s.rstrip("/"), flags=re.I)


def history_hits(entries, history):
    """从本批任务中挑出历史上已成功下载过的(返回原条目对象)"""
    return [e for e in entries
            if (k := hist_key(e.get("url") or "")) and k in history]


PRESETS = {
    "最高画质视频 (MP4)": ["-f", "bv*+ba/b", "--merge-output-format", "mp4"],
    "1080p 以内 (MP4)":   ["-f", "bv*[height<=1080]+ba/b[height<=1080]",
                           "--merge-output-format", "mp4"],
    "720p 以内 (MP4)":    ["-f", "bv*[height<=720]+ba/b[height<=720]",
                           "--merge-output-format", "mp4"],
    "仅音频 (MP3 320k)":  ["-f", "ba/b", "-x", "--audio-format", "mp3",
                           "--audio-quality", "0", "--add-metadata"],
    "仅音频 (FLAC 无损)": ["-f", "ba/b", "-x", "--audio-format", "flac",
                           "--add-metadata"],
}


class Task:
    __slots__ = ("iid", "url", "title", "total", "done", "speed",
                 "eta", "status", "proc", "stopped", "path", "engine", "file",
                 "cookie", "referrer", "ua", "save_as",
                 "base", "tot_base", "fi", "fc")

    def __init__(self, iid, url):
        self.iid = iid
        self.url = normalize_url(url)
        self.title = self.url[:60]
        self.total = 0
        self.done = 0
        self.speed = 0
        self.eta = ""
        self.status = "等待中"
        # 音视频分离的流(yt-dlp 先下视频轨再下音频轨)会让 done 归零,
        # 用 base / tot_base 累加已完成的轨道,进度才不会倒着走
        self.base = 0            # 已完成轨道的累计字节
        self.tot_base = 0        # 已完成轨道的累计总长
        self.fi = 0              # 分片序号(m3u8/dash)
        self.fc = 0              # 分片总数
        self.proc = None
        self.stopped = False
        self.path = ""
        self.engine = ""
        self.file = ""
        # 以下由浏览器扩展填入:Cookie / 防盗链 Referer / UA
        self.cookie = ""
        self.referrer = ""
        self.ua = ""
        self.save_as = ""


class App:
    def __init__(self, root, scale=1.0):
        self.root = root
        self.scale = scale
        self.tasks = {}          # iid -> Task
        self.msgq = queue.Queue()
        self.running = False
        self.batches = 0         # 并行批次计数(外部投递的任务不能把按钮状态搞乱)
        self.stop_flag = threading.Event()
        self._seq = 0
        self._clip_last = ""
        self._clip_self = ""
        self._recent = {}        # url -> 时间戳,防扩展+剪贴板重复投递
        self._aria_no_cert = False  # Schannel 吊销离线时降级:后续任务不再每条都失败一遍
        self._proxy_logged = False
        self._update_info = None     # 最近一次检查到的新版本信息
        self._update_busy = False
        self._hist_lock = threading.Lock()  # 多线程完成后写 history.json
        self._server = None
        self._port = 0
        self.ext_seen = 0.0      # 扩展最后一次来 ping 的时间
        self.cfg = load_json(SETTINGS_FILE, {})
        self.jobs = load_json(SCHEDULE_FILE, [])
        self._build_style()
        self._build_ui()
        self._restore_cfg()
        self.root.after(80, self._pump)
        self.root.after(900, self._watch_clip)
        self.root.after(1500, self._sched_tick)
        self.root.after(1800, self._auto_check_update)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if self.cfg.get("takeover"):
            self.root.after(300, lambda: self._toggle_takeover(True))

    # ------------------------------------------------------------ 样式
    def _build_style(self):
        st = ttk.Style()
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=TEXT, font=FONT)
        st.configure("Card.TFrame", background=PANEL, relief="flat")
        st.configure("TLabel", background=PANEL, foreground=TEXT, font=FONT)
        st.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=FONT)
        st.configure("Title.TLabel", background=BG, foreground=TEXT, font=FONT_T)
        st.configure("TButton", font=FONT, padding=(12, 6))
        st.configure("Accent.TButton", font=FONT_B, padding=(16, 7),
                     background=ACCENT, foreground="#ffffff", borderwidth=0)
        st.map("Accent.TButton",
               background=[("active", ACCENT2), ("disabled", "#94a3b8")])
        st.configure("TEntry", fieldbackground="#ffffff", bordercolor=BORDER,
                     padding=5)
        st.configure("TCombobox", fieldbackground="#ffffff", padding=4)
        st.configure("Treeview", background="#ffffff", fieldbackground="#ffffff",
                     rowheight=26, font=FONT, borderwidth=0)
        st.configure("Treeview.Heading", font=FONT_B, background="#f7f9fc",
                     foreground=TEXT, relief="flat", padding=6)
        st.map("Treeview", background=[("selected", "#dbeafe")],
               foreground=[("selected", TEXT)])
        st.configure("Horizontal.TProgressbar", background=ACCENT,
                     troughcolor="#e5e9f0", borderwidth=0, thickness=8)

    # ------------------------------------------------------------ 界面
    def _build_ui(self):
        self.root.title(APP_TITLE)
        s = self.scale
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        # 宁可偏小也不能超出屏幕(超出后底部按钮点不到)
        w = min(int(1120 * s), int(sw * 0.94))
        h = min(int(780 * s), int(sh * 0.86))
        x = max((sw - w) // 2, 0)
        y = 16
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(780, 520)
        self.root.configure(bg=BG)

        # ===== 顶部标题栏 =====
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(head, text="Mistery Downloader", bg=BG, fg=TEXT,
                 font=FONT_T).pack(side="left")
        tk.Label(head, text="  yt-dlp 引擎 · 音视频批量归档",
                 bg=BG, fg=MUTED, font=FONT).pack(side="left", pady=(6, 0))
        tk.Label(head, text=" v" + APP_VERSION + " ", bg="#dbeafe",
                 fg=ACCENT, font=FONT_B).pack(side="left", padx=(10, 0), pady=(5, 0))
        self.btn_update = ttk.Button(head, text="检查更新", width=12,
                                     command=self._on_update_click)
        self.btn_update.pack(side="left", padx=(8, 0), pady=(2, 0))
        self.lbl_take = tk.Label(head, text="接管 关", bg=BG, fg=MUTED, font=FONT)
        self.lbl_take.pack(side="right", padx=(0, 14))
        eng = "yt-dlp {}   aria2c {}   ffmpeg {}".format(
            "✓" if YTDLP_OK else "✗",
            "✓" if ARIA2 else "✗", "✓" if FFMPEG_DIR else "✗")
        tk.Label(head, text=eng, bg=BG,
                 fg=(OK if (YTDLP_OK and ARIA2 and FFMPEG_DIR) else ERR),
                 font=FONT).pack(side="right", padx=(0, 10))

        # ===== 地址输入区 =====
        card1 = ttk.Frame(self.root, style="Card.TFrame")
        card1.pack(fill="x", padx=14, pady=4)
        inner = ttk.Frame(card1, style="Card.TFrame")
        inner.pack(fill="x", padx=12, pady=10)

        ttk.Label(inner, text="下载链接(每行一条,支持批量)").pack(anchor="w")
        self.txt_url = tk.Text(inner, height=3, font=("Consolas", 9),
                               bg="#fbfcfe", fg=TEXT, relief="solid",
                               bd=1, highlightthickness=0, wrap="none")
        self.txt_url.pack(fill="x", pady=(4, 8))

        row = ttk.Frame(inner, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Button(row, text="粘贴", command=self._paste).pack(side="left")
        ttk.Button(row, text="清空", command=lambda: self.txt_url.delete("1.0", "end")
                   ).pack(side="left", padx=6)
        ttk.Label(row, text="连接数").pack(side="left", padx=(16, 4))
        self.var_frag = tk.IntVar(value=8)
        ttk.Spinbox(row, from_=1, to=32, width=4, textvariable=self.var_frag
                    ).pack(side="left")
        ttk.Label(row, text="限速").pack(side="left", padx=(16, 4))
        self.var_limit = tk.StringVar(value="不限")
        ttk.Combobox(row, textvariable=self.var_limit, width=9, state="readonly",
                     values=["不限", "10M", "5M", "2M", "1M"]
                     ).pack(side="left")

        # ===== 参数区 =====
        card2 = ttk.Frame(self.root, style="Card.TFrame")
        card2.pack(fill="x", padx=14, pady=4)
        inner2 = ttk.Frame(card2, style="Card.TFrame")
        inner2.pack(fill="x", padx=12, pady=10)

        r1 = ttk.Frame(inner2, style="Card.TFrame")
        r1.pack(fill="x")
        ttk.Label(r1, text="保存到").pack(side="left")
        self.var_dir = tk.StringVar(value=os.path.join(
            os.path.expanduser("~"), "Downloads", "MisteryDL"))
        ttk.Entry(r1, textvariable=self.var_dir).pack(side="left", fill="x",
                                                      expand=True, padx=6)
        ttk.Button(r1, text="浏览", command=self._pick_dir).pack(side="left")

        r2 = ttk.Frame(inner2, style="Card.TFrame")
        r2.pack(fill="x", pady=(8, 0))
        ttk.Label(r2, text="格式").pack(side="left")
        self.var_preset = tk.StringVar(value=list(PRESETS)[0])
        ttk.Combobox(r2, textvariable=self.var_preset, state="readonly", width=22,
                     values=list(PRESETS)).pack(side="left", padx=6)
        self.var_subdir = tk.BooleanVar(value=True)
        ttk.Checkbutton(r2, text="按作者建子目录", variable=self.var_subdir
                        ).pack(side="left", padx=(14, 0))
        # 只下当前曲是默认;整张歌单要用户显式勾,不能跟"按作者归档"绑在一起
        self.var_playlist = tk.BooleanVar(value=False)
        ttk.Checkbutton(r2, text="下载整个歌单", variable=self.var_playlist
                        ).pack(side="left", padx=(10, 0))
        self.var_meta = tk.BooleanVar(value=True)
        ttk.Checkbutton(r2, text="保留封面/元数据", variable=self.var_meta
                        ).pack(side="left", padx=(10, 0))
        ttk.Label(r2, text="Cookie").pack(side="left", padx=(14, 4))
        self.var_cookie = tk.StringVar(value="不读取")
        ttk.Combobox(r2, textvariable=self.var_cookie, width=8, state="readonly",
                     values=["不读取", "edge", "chrome", "firefox"]
                     ).pack(side="left")

        r3 = ttk.Frame(inner2, style="Card.TFrame")
        r3.pack(fill="x", pady=(8, 0))
        ttk.Label(r3, text="引擎").pack(side="left")
        self.var_engine = tk.StringVar(value="自动判断")
        ttk.Combobox(r3, textvariable=self.var_engine, state="readonly", width=16,
                     values=["自动判断", "yt-dlp (流媒体)", "aria2c (直链加速)"]
                     ).pack(side="left", padx=6)
        ttk.Label(r3, text="同时下载").pack(side="left", padx=(16, 4))
        self.var_jobs = tk.IntVar(value=2)
        ttk.Spinbox(r3, from_=1, to=6, width=3, textvariable=self.var_jobs
                    ).pack(side="left")
        ttk.Label(r3, text="个").pack(side="left", padx=(2, 0))
        self.var_open = tk.BooleanVar(value=False)
        ttk.Checkbutton(r3, text="完成后打开目录", variable=self.var_open
                        ).pack(side="left", padx=(14, 0))

        # ===== 自动化行 =====
        r4 = ttk.Frame(inner2, style="Card.TFrame")
        r4.pack(fill="x", pady=(8, 0))
        ttk.Label(r4, text="自动化").pack(side="left")
        ttk.Label(r4, text="剪贴板").pack(side="left", padx=(10, 4))
        self.var_clip = tk.StringVar(value="关闭")
        ttk.Combobox(r4, textvariable=self.var_clip, width=9, state="readonly",
                     values=["关闭", "仅填入", "自动开始"]
                     ).pack(side="left")
        self.var_take = tk.BooleanVar(value=False)
        ttk.Checkbutton(r4, text="浏览器接管", variable=self.var_take,
                        command=lambda: self._toggle_takeover(self.var_take.get())
                        ).pack(side="left", padx=(16, 0))
        self.var_port = tk.StringVar(value="端口 -")
        tk.Label(r4, textvariable=self.var_port, bg=PANEL, fg=MUTED,
                 font=FONT).pack(side="left", padx=(6, 0))
        ttk.Button(r4, text="定时任务...", command=self._open_sched
                   ).pack(side="left", padx=(16, 0))
        ttk.Button(r4, text="安装扩展说明", command=self._show_ext_help
                   ).pack(side="left", padx=6)
        self.var_autoupdate = tk.BooleanVar(value=True)
        ttk.Checkbutton(r4, text="启动检查更新", variable=self.var_autoupdate
                        ).pack(side="left", padx=(10, 0))

        # ===== 任务列表 =====
        card3 = ttk.Frame(self.root, style="Card.TFrame")
        inner3 = ttk.Frame(card3, style="Card.TFrame")
        inner3.pack(fill="both", expand=True, padx=12, pady=10)

        cols = ("title", "size", "prog", "speed", "eta", "status")
        self.tree = ttk.Treeview(inner3, columns=cols, show="headings",
                                 selectmode="browse")
        heads = {"title": ("文件名 / 标题", 300), "size": ("大小", 90),
                 "prog": ("进度", 80), "speed": ("速度", 90),
                 "eta": ("剩余", 70), "status": ("状态", 100)}
        for c in cols:
            txt, w = heads[c]
            self.tree.heading(c, text=txt)
            anchor = "w" if c in ("title", "status") else "center"
            self.tree.column(c, width=w, anchor=anchor,
                             stretch=(c == "title"))
        vs = ttk.Scrollbar(inner3, orient="vertical", command=self.tree.yview)
        self.hs = ttk.Scrollbar(inner3, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vs.set,
                            xscrollcommand=self._update_hscroll)
        # 列分隔线可拖动调节(ttk.Treeview 默认不响应拖拽)
        self._col_drag = None
        for seq, fn in (("<ButtonPress-1>", self._col_press),
                        ("<B1-Motion>", self._col_motion),
                        ("<ButtonRelease-1>", self._col_release),
                        ("<Motion>", self._col_hover)):
            self.tree.bind(seq, fn, add="+")
        self._apply_col_widths()
        vs.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)

        # ===== 底部操作区(先固定在底部,保证窗口再小也不会被裁) =====
        card4 = ttk.Frame(self.root, style="Card.TFrame")
        card4.pack(side="bottom", fill="x", padx=14, pady=4)
        inner4 = ttk.Frame(card4, style="Card.TFrame")
        inner4.pack(fill="x", padx=12, pady=10)

        btns = ttk.Frame(inner4, style="Card.TFrame")
        btns.pack(fill="x")
        self.btn_start = ttk.Button(btns, text="▶  开始下载", style="Accent.TButton",
                                    command=self._start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(btns, text="■  停止", command=self._stop,
                                   state="disabled")
        self.btn_stop.pack(side="left", padx=8)
        ttk.Button(btns, text="打开目录", command=self._open_dir).pack(side="left")
        ttk.Button(btns, text="历史记录", command=self._show_history).pack(side="left", padx=8)
        ttk.Button(btns, text="清空列表", command=self._clear).pack(side="left")

        self.var_total = tk.StringVar(value="就绪")
        tk.Label(btns, textvariable=self.var_total, bg=PANEL, fg=MUTED,
                 font=FONT).pack(side="right")

        self.pb = ttk.Progressbar(inner4, mode="determinate", maximum=100)
        self.pb.pack(fill="x", pady=(10, 4))

        self.log = tk.Text(inner4, height=3, font=("Consolas", 8),
                           bg="#fbfcfe", fg=MUTED, relief="solid", bd=1,
                           highlightthickness=0, wrap="word", state="disabled")
        self.log.pack(fill="x")

        # 列表最后 pack,自动吃掉剩余空间
        card3.pack(side="top", fill="both", expand=True, padx=14, pady=4)

        # 右键菜单 / 双击打开
        self.menu = tk.Menu(self.root, tearoff=0, font=FONT)
        self.menu.add_command(label="打开文件", command=self._open_file)
        self.menu.add_command(label="打开所在目录", command=self._open_task_dir)
        self.menu.add_command(label="复制链接", command=self._copy_url)
        self.menu.add_command(label="重新下载", command=self._retry)
        self.menu.add_separator()
        self.menu.add_command(label="从列表移除", command=self._remove)
        self.tree.bind("<Button-3>", self._popup)
        self.tree.bind("<Double-1>", lambda e: self._open_file())
        self._fit_window()

    def _fit_window(self):
        """按控件实际需求高度定窗口,避免底部日志/按钮被窗口下沿切掉"""
        try:
            self.root.update_idletasks()
            need = self.root.winfo_reqheight()
            w = self.root.winfo_width()
            if w < 200:
                w = min(int(1120 * self.scale), int(self.root.winfo_screenwidth() * 0.94))
            sh = self.root.winfo_screenheight()
            h = min(need + 4, int(sh * 0.92))
            x = max((self.root.winfo_screenwidth() - w) // 2, 0)
            self.root.geometry(f"{w}x{h}+{x}+16")
            self.root.minsize(min(820, w), min(540, h))
        except Exception:
            pass

    # ------------------------------------------------------------ 工具方法
    def _log(self, s):
        self.log.configure(state="normal")
        self.log.insert("end", s.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _paste(self):
        try:
            data = self.root.clipboard_get()
        except tk.TclError:
            return
        cur = self.txt_url.get("1.0", "end").strip()
        self.txt_url.delete("1.0", "end")
        self.txt_url.insert("1.0", (cur + "\n" + data) if cur else data)

    def _pick_dir(self):
        d = filedialog.askdirectory(initialdir=self.var_dir.get() or ".")
        if d:
            self.var_dir.set(d)

    def _open_dir(self):
        d = self.var_dir.get()
        os.makedirs(d, exist_ok=True)
        if os.name == "nt":
            os.startfile(d)

    def _clear(self):
        if self.running:
            messagebox.showinfo("提示", "请先停止当前任务")
            return
        self.tasks.clear()
        for i in self.tree.get_children():
            self.tree.delete(i)
        self.pb["value"] = 0
        self.var_total.set("就绪")

    # ------------------------------------------------------------ 下载
    def _pick_engine(self, url):
        """决定用哪个引擎:磁力/BT 与普通直链走 aria2c,流媒体站走 yt-dlp"""
        if is_bt(url):
            return "aria2"
        sel = self.var_engine.get()
        if sel.startswith("yt-dlp"):
            return "ytdlp"
        if sel.startswith("aria2c"):
            return "aria2" if ARIA2 else "ytdlp"
        low = url.lower()
        if any(h in low for h in VIDEO_HOSTS) or low.split("?")[0].endswith((".m3u8", ".mpd")):
            return "ytdlp"
        return "aria2" if ARIA2 else "ytdlp"

    def _cmd_ytdlp(self, t, outdir, direct=False):
        # 三种调用方式:便携版 engine/yt-dlp.exe → 源码运行的 python -m yt_dlp
        # → 打包后自身带 --ytdlp 兜底
        if YTDLP_BIN:
            head = [YTDLP_BIN]
        elif FROZEN:
            head = [sys.executable, "--ytdlp"]
        else:
            head = [PY, "-m", "yt_dlp"]
        cmd = (head + (["--proxy", ""] if direct else [])
               + JS_RUNTIME_ARG + [
               "--newline", "--no-colors", "--no-warnings", "--ignore-errors",
               # --print 会隐含 --quiet 把进度一起压掉,必须显式 --progress 找回来
               "--no-simulate", "--progress",
               "-P", outdir,
               "--concurrent-fragments", str(self.var_frag.get()),
               # 标题: before_dl 是 --print 的阶段名(不是 progress-template 类型)
               "--print", "before_dl:T|%(title)s",
               # 合并后的最终文件路径,比解析 Destination 可靠
               "--print", "after_move:F|%(filepath)s",
               # 总长按 total_bytes -> total_bytes_estimate -> filesize_approx
               # 依次兜底(B站/YouTube 的 DASH 流前两项经常是 NA,全靠第三项)
               "--progress-template",
               "download:D|%(progress.downloaded_bytes)s|"
               "%(progress.total_bytes,progress.total_bytes_estimate,"
               "info.filesize_approx,info.filesize|NA)s|"
               "%(progress.speed)s|%(progress.eta)s|"
               "%(progress.fragment_index|0)s|%(progress.fragment_count|0)s",
               "--progress-template", "postprocess:P|%(progress.status)s",
               # 默认只下当前这一曲;只有显式勾了"下载整个歌单"才展开整页
               "--yes-playlist" if self.var_playlist.get() else "--no-playlist",
               ])
        if FFMPEG_DIR:
            cmd += ["--ffmpeg-location", FFMPEG_DIR]
        if self.var_limit.get() != "不限":
            cmd += ["-r", self.var_limit.get()]
        if self.var_meta.get():
            cmd += ["--embed-metadata"]
        # 扩展传来的凭据:登录/付费内容、防盗链资源全靠这两行
        if t.cookie:
            cmd += ["--add-header", "Cookie:" + t.cookie]
        if t.referrer:
            cmd += ["--referer", t.referrer]
        if t.ua:
            cmd += ["--user-agent", t.ua]
        if self.var_cookie.get() != "不读取" and not t.cookie:
            cmd += ["--cookies-from-browser", self.var_cookie.get()]
        cmd += PRESETS.get(self.var_preset.get(), PRESETS[list(PRESETS)[0]])

        # 有 UP 主才建子目录;直链/流媒体没有 uploader 时别硬塞"未知作者"文件夹
        tmpl = ("%(uploader,channel,creator&{}/|)s%(title).120s.%(ext)s"
                if self.var_subdir.get() else "%(title).120s.%(ext)s")
        if t.save_as:
            tmpl = t.save_as
        cmd += ["-o", tmpl, "--", t.url]
        return cmd

    def _cmd_aria2(self, t, outdir, skip_cert=False):
        """aria2c:多连接分段下载 + BT/磁力,IDM 那套加速的真正来源"""
        url = t.url
        bt = is_bt(url)
        n = max(1, min(self.var_frag.get(), 16))
        cmd = [ARIA2,
               # 不带浏览器 UA 会被很多站点直接 403(IDM 靠的就是伪装 UA)
               "--user-agent", (t.ua or UA),
               # Windows Schannel 吊销服务器离线时全局降级一次(只在确认过该错误后)
               *((["--check-certificate=false"]) if (self._aria_no_cert or skip_cert) else []),
               "--enable-color=false",
               "--max-tries=5", "--retry-wait=2",
               "--console-log-level=warn",
               "--summary-interval=0",
               "--show-console-readout=true",
               "--auto-file-renaming=true",
               "--file-allocation=none"]

        if bt:
            # BT: 边下边做种没必要长期挂着,下完就停
            # DHT 表必须固定在程序目录,默认的 ~/.cache 不存在会导致磁力找不到节点
            cmd += ["--seed-time=0", "--bt-max-peers=80",
                    "--bt-save-metadata=true", "--follow-torrent=mem",
                    "--dht-file-path=" + os.path.join(BASE_DIR, "dht4.dat"),
                    "--dht-file-path6=" + os.path.join(BASE_DIR, "dht6.dat")]
        else:
            cmd += ["-x", str(n), "-s", str(n), "-k", "1M",
                    "--content-disposition=true"]

        if t.cookie:
            cmd += ["--header", "Cookie: " + t.cookie]
        if t.referrer:
            cmd += ["--referer", t.referrer]
        if self.var_limit.get() != "不限":
            cmd.append("--max-overall-download-limit=" + self.var_limit.get())

        cmd += ["-d", outdir]
        if not bt and not t.save_as:
            cmd.append("-o")
            cmd.append(guess_filename(url))
        elif t.save_as:
            cmd += ["-o", t.save_as]
        cmd.append(url)
        return cmd

    def _build_cmd(self, t, outdir, engine=None, direct=False, skip_cert=False):
        engine = engine or self._pick_engine(t.url)
        return (self._cmd_aria2(t, outdir, skip_cert=skip_cert)
                if engine == "aria2" else self._cmd_ytdlp(t, outdir, direct=direct))

    def _outdir(self):
        d = self.var_dir.get().strip() or os.path.join(
            os.path.expanduser("~"), "Downloads", "MisteryDL")
        os.makedirs(d, exist_ok=True)
        return d

    def _start(self, links=None, force=False):
        if links is None:
            links = [u.strip() for u in self.txt_url.get("1.0", "end").splitlines()
                     if is_link(u)]
        if not links:
            messagebox.showwarning("没有链接", "请先粘贴至少一条 http(s) / magnet 链接")
            return
        outdir = self._outdir()
        self.tasks.clear()
        for i in self.tree.get_children():
            self.tree.delete(i)
        self._launch([{"url": u} for u in links], outdir, force=force)

    def _launch(self, entries, outdir=None, dup="ask", force=False):
        """把任务投进列表并起线程。外部投递(扩展/剪贴板/定时)也走这里,不打断已有批次
        dup: ask=询问 / skip=自动跳过;force=True 表示用户明确要重新下载,不再查历史
        """
        entries = self._dedupe(entries)
        if not entries:
            return 0
        outdir = outdir or self._outdir()
        os.makedirs(outdir, exist_ok=True)

        if not force and dup in ("ask", "skip"):
            hist = load_json(HISTORY_FILE, {})
            hits = history_hits(entries, hist)
            if hits:
                hit_ids = {id(e) for e in hits}
                lines = []
                for e in hits[:6]:
                    rec = hist.get(hist_key(e["url"]), {}) or {}
                    title = rec.get("title") or e["url"]
                    when = rec.get("time")
                    if when:
                        try:
                            title += "（" + datetime.datetime.fromtimestamp(
                                when).strftime("%m-%d %H:%M") + "）"
                        except Exception:
                            pass
                    lines.append("· " + title[:78])
                if len(hits) > 6:
                    lines.append(f"· …… 另有 {len(hits) - 6} 个")
                detail = "\n".join(lines)
                if dup == "skip":
                    # 定时任务没人守着,自动跳过,不弹窗卡住
                    ans = False
                    self._log(f"定时任务: {len(hits)} 个链接已下载过,自动跳过")
                else:
                    ans = messagebox.askyesnocancel(
                        "检测到已下载过",
                        f"以下 {len(hits)} 条链接此前下载成功过:\n\n{detail}\n\n"
                        "是(Y) = 仍然重新下载\n"
                        "否(N) = 跳过它们,只下载新链接\n"
                        "取消   = 本次全部不下载",
                        parent=self.root)
                if ans is None:
                    self._log("已取消: 本次没有加入任何任务")
                    return 0
                if ans is False:
                    entries = [e for e in entries if id(e) not in hit_ids]
                    self._log(f"已跳过 {len(hits)} 条重复链接")
                    if not entries:
                        return 0

        batch = []
        for e in entries:
            self._seq += 1
            iid = f"t{self._seq}"
            t = Task(iid, e["url"])
            # 直链/BT 先用文件名占位;yt-dlp 解析出真标题后会覆盖
            if self._pick_engine(t.url) == "aria2":
                t.title = nice_title(t.url)
            t.cookie = e.get("cookie") or ""
            t.referrer = e.get("referrer") or ""
            t.ua = e.get("ua") or ""
            t.save_as = e.get("filename") or ""
            self.tasks[iid] = t
            self.tree.insert("", "end", iid=iid,
                             values=(t.title, "-", "0%", "-", "--:--", "等待中"))
            batch.append(t)

        self.running = True
        self.batches += 1
        self.stop_flag.clear()          # 新批次不能继承上一批的停止标记
        self._set_busy(True)
        self._log(f"开始: {len(batch)} 个任务 → {outdir}")
        threading.Thread(target=self._worker, args=(batch, outdir),
                         daemon=True).start()
        return len(batch)

    def _dedupe(self, entries):
        """扩展接管与剪贴板监听可能同时投递同一条链接,8 秒内去重"""
        now = time.time()
        out = []
        for e in entries:
            u = normalize_url(e.get("url"))
            if not u:
                continue
            if now - self._recent.get(u, 0) < 8:
                continue
            self._recent[u] = now
            e["url"] = u
            out.append(e)
        # 清掉过期记录,避免长跑后字典无限涨
        if len(self._recent) > 200:
            self._recent = {k: v for k, v in self._recent.items() if now - v < 60}
        return out

    def _set_busy(self, busy):
        self.btn_start.configure(state="disabled" if busy else "normal")
        self.btn_stop.configure(state="normal" if busy else "disabled")


    def _worker(self, tasks, outdir):
        total = len(tasks)
        jobs = max(1, min(self.var_jobs.get(), 6))
        finished = 0
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = {pool.submit(self._run_one, t, outdir): t for t in tasks}
            for fu in as_completed(futs):
                finished += 1
                self.msgq.put(("done", futs[fu].iid, finished, total))
        self.msgq.put(("finish",))

    def _record_history(self, t, outdir):
        """只在真正下载成功后写历史;失败/停止的不记,免得误判成已下载"""
        key = hist_key(t.url)
        if not key:
            return
        try:
            with self._hist_lock:
                h = load_json(HISTORY_FILE, {})
                if not isinstance(h, dict):
                    h = {}
                h[key] = {
                    "url": t.url,
                    "title": (t.title or "")[:120],
                    "file": t.file or "",
                    "dir": outdir,
                    "time": time.time(),
                    "engine": t.engine,
                }
                if len(h) > 2000:          # 长跑多年也不会无限膨胀
                    old = sorted(h, key=lambda k: h[k].get("time", 0))
                    for k in old[:len(h) - 2000]:
                        h.pop(k, None)
                save_json(HISTORY_FILE, h)
        except Exception:
            pass

    def _child_env(self, direct=False):
        """给 yt-dlp / aria2c 子进程用的环境。

        direct=True:清空所有代理变量,让国内站点直连,避开海外出口风控;
        否则:系统代理可用时覆盖失效的注入代理(不打印端口,避免泄露本机信息)。
        """
        env = os.environ.copy()
        proxy_keys = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
                      "ALL_PROXY", "all_proxy")
        if direct:
            for k in proxy_keys:
                env.pop(k, None)
            return env
        px = system_proxy()
        # 系统代理端口可能已关闭(代理软件重启/换端口),快速探测后再决定;
        # 不通则回退到环境代理,两者都不通则清空代理,避免子进程卡死在失效端口。
        if not proxy_alive(px):
            env_px = (env.get("HTTPS_PROXY") or env.get("https_proxy") or "")
            px = env_px if proxy_alive(env_px) else None
        if px:
            for k in proxy_keys:
                env[k] = px
            if not self._proxy_logged:
                self._proxy_logged = True
                self.msgq.put(("log", "使用可用代理（已忽略失效代理设置）"))
        else:
            for k in proxy_keys:
                env.pop(k, None)
        return env

    def _run_one(self, t, outdir):
        """单个任务:选引擎 -> 起进程 -> 解析输出 -> 判定结果"""
        if self.stop_flag.is_set():
            t.status = "已停止"
            self.msgq.put(("row", t.iid))
            return

        engine = self._pick_engine(t.url)
        t.engine = engine
        if engine == "aria2" and not ARIA2:
            t.status = "失败"
            self.msgq.put(("row", t.iid))
            self.msgq.put(("log", "未找到 aria2c,无法处理该链接(磁力/直链加速需要它)"))
            return
        self.msgq.put(("status", t.iid,
                       "解析中" if engine == "ytdlp" else
                       ("连接中" if not is_bt(t.url) else "找种子")))
        # 代理路线:国内站点优先直连(避开 B 站海外出口 412),其余走系统代理;
        # 首条路线失败时自动换另一条重试,网络环境变化也能自愈。
        routes = [True, False] if use_direct(t.url) else [False, True]
        for ri, direct in enumerate(routes):
            if ri:
                t.done = t.total = t.base = t.tot_base = 0
                self.msgq.put(("row", t.iid))
                self.msgq.put(("log", "换用" + ("直连" if direct else "系统代理") + "重试"))
            # 只有真的看到 Windows 证书吊销离线(80092013)才降级跳过校验,
            # 且仅对 aria2 直链生效,正常站点仍严格校验。
            for attempt in (0, 1):
                cmd = self._build_cmd(t, outdir, engine, direct=direct,
                                      skip_cert=self._aria_no_cert)
                if ri or attempt:
                    self.msgq.put(("status", t.iid,
                                   "连接中" if engine == "aria2" else "解析中"))
                try:
                    t.proc = subprocess.Popen(
                        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        bufsize=0, creationflags=CREATE_NO_WINDOW,
                        env=self._child_env(direct))
                except Exception as e:
                    self.msgq.put(("status", t.iid, "启动失败"))
                    self.msgq.put(("log", f"启动失败: {e}"))
                    return

                revocation = False
                for line in iter_output(t.proc):
                    if is_revocation_error(line):
                        revocation = True
                    if engine == "aria2":
                        self._parse_aria(t, line)
                    else:
                        self._parse_ytdlp(t, line)

                rc = t.proc.wait()
                if (attempt == 0 and revocation and engine == "aria2"
                        and not self._aria_no_cert
                        and not (t.stopped or self.stop_flag.is_set())):
                    self._aria_no_cert = True
                    self.msgq.put(("log", "Windows 证书吊销服务器离线,已跳过证书校验重试"))
                    continue
                break
            if rc == 0 or t.stopped or self.stop_flag.is_set():
                break

        if t.stopped or self.stop_flag.is_set():
            t.status = "已停止"
        elif rc == 0:
            t.status = "完成"
            if t.total:
                t.done = max(t.tot_base + t.total - t.base, t.done)
            self._record_history(t, outdir)
        else:
            t.status = "失败"
        self.msgq.put(("row", t.iid))

    # ---------- 输出解析 ----------
    def _parse_ytdlp(self, t, line):
        if line.startswith("T|"):
            t.title = line[2:].strip() or t.title
            self.msgq.put(("row", t.iid))
        elif line.startswith("D|"):
            parts = line[2:].split("|")

            def num(i):
                try:
                    v = parts[i]
                    return int(float(v)) if v not in ("NA", "None", "", "N/A") else 0
                except (IndexError, ValueError):
                    return 0

            new_done = num(0)
            # 视频轨下完切音频轨时 done 会掉回接近 0,累计起来否则进度条倒退
            if new_done + 1 < t.done and t.done > 0:
                t.base += t.done
                t.tot_base += t.total
            t.done = new_done
            tot = num(1)
            if tot > 0:
                t.total = tot
            try:
                t.speed = float(parts[2]) if parts[2] not in ("NA", "None", "") else 0
            except (IndexError, ValueError):
                t.speed = 0
            if len(parts) > 3 and parts[3] not in ("NA", "None", ""):
                t.eta = parts[3]
            if len(parts) > 5:
                fi, fc = num(4), num(5)
                # 收尾时分片号会归零,别让它把最后的分片进度冲掉
                if fc > 0:
                    t.fi, t.fc = fi, fc
            t.status = "下载中"
            self.msgq.put(("row", t.iid))
        elif line.startswith("P|"):
            t.status = "转换中"
            self.msgq.put(("row", t.iid))
        elif line.startswith("F|"):
            t.path = t.file = line[2:].strip()
            if t.path:
                t.title = os.path.splitext(os.path.basename(t.path))[0] or t.title
                # 合并完成的文件大小才是真的,用它覆盖流媒体的估算值
                try:
                    t.total = os.path.getsize(t.path)
                    t.base, t.done, t.tot_base, t.fc, t.fi = 0, t.total, 0, 0, 0
                except OSError:
                    pass
                self.msgq.put(("log", os.path.basename(t.path)))
            self.msgq.put(("row", t.iid))
        elif "[download] Destination:" in line:
            t.path = line.split("Destination:", 1)[1].strip()
            t.file = t.path
            self.msgq.put(("log", os.path.basename(t.path)))
        elif line.startswith("ERROR"):
            self.msgq.put(("log", line[:160]))
            if "bilibili" in t.url.lower() and any(
                    k in line for k in ("412", "403", "unusual", "geo-restricted", "deleted")):
                self.msgq.put(("log", "提示: B 站触发风控或需登录，请在「Cookie」下拉选 edge / chrome"
                                      "（先关闭浏览器），或勾选「浏览器接管」后重试"))
            if "youtube" in t.url.lower() or "youtu.be" in t.url.lower():
                if "sign in to confirm" in line.lower() or "bot" in line.lower():
                    self.msgq.put(("log", "提示: YouTube 要求登录验证，请用浏览器扩展投递链接（自动带 Cookie）"
                                          "，或完全关闭浏览器后在「Cookie」下拉选 edge / chrome 重试"))
                elif "unavailable" in line.lower():
                    self.msgq.put(("log", "提示: 视频可能已删除/设为私密/地区限制，可先在浏览器打开确认"))

    def _parse_aria(self, t, line):
        # 完成结果表: gid |OK  |avg speed|path
        if "|OK" in line or "|ERR" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 4:
                if parts[1] == "OK":
                    t.file = parts[-1]
                    t.path = parts[-1]
                    base = os.path.basename(parts[-1].rstrip("/\\"))
                    if base:
                        t.title = base
                    self.msgq.put(("row", t.iid))
                else:
                    self.msgq.put(("log", "aria2c: " + line[:120]))
            return
        # 实时读数: [#gid 3.4MiB/10MiB(34%) CN:16 DL:5.2MiB ETA:8s]
        # 注意: 服务器不给 Content-Length 时没有百分比段,必须容错
        if "[#" not in line:
            return
        mm = re.search(
            r"\[#\w+\s+([\d.]+\s*[KMGT]?i?B)/([\d.]+\s*[KMGT]?i?B)"
            r"(?:\((\d+)%\))?(.*?)\]", line)
        if not mm:
            return
        t.done = int(parse_size(mm.group(1)))
        t.total = int(parse_size(mm.group(2)))
        rest = mm.group(4)
        dm = re.search(r"DL:([\d.]+\s*[KMGT]?i?B)", rest)
        t.speed = parse_size(dm.group(1)) if dm else 0
        em = re.search(r"ETA:(\S+)", rest)
        t.eta = em.group(1) if em else ""
        t.status = "下载中"
        self.msgq.put(("row", t.iid))

    def _stop(self):
        self.stop_flag.set()
        for t in self.tasks.values():
            t.stopped = True
            if t.proc and t.proc.poll() is None:
                try:
                    t.proc.terminate()
                except Exception:
                    pass
        self._log("正在停止...")

    # ------------------------------------------------------------ 右键菜单
    def _selected(self):
        sel = self.tree.selection()
        return self.tasks.get(sel[0]) if sel else None

    def _popup(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            self.tree.selection_set(iid)
            try:
                self.menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.menu.grab_release()

    def _open_file(self):
        t = self._selected()
        if not t:
            return
        p = t.path or t.file
        if p and os.path.exists(p):
            os.startfile(p)
        else:
            messagebox.showinfo("提示", "文件还没下载完,或路径未知")

    def _open_task_dir(self):
        t = self._selected()
        p = (t.path or t.file) if t else ""
        d = os.path.dirname(p) if p else self.var_dir.get()
        if os.path.isdir(d):
            os.startfile(d)

    def _copy_url(self):
        t = self._selected()
        if t:
            self.root.clipboard_clear()
            self.root.clipboard_append(t.url)
            self._clip_self = t.url        # 自己写进去的别被监听器再抓一次
            self._log("已复制链接")

    def _retry(self):
        t = self._selected()
        if not t:
            return
        if self.running:
            messagebox.showinfo("提示", "请先停止当前任务")
            return
        self.txt_url.delete("1.0", "end")
        self.txt_url.insert("1.0", t.url)
        self._start(force=True)   # 用户点「重新下载」就是明确要重下,不再询问

    def _remove(self):
        t = self._selected()
        if not t:
            return
        if t.status in ("下载中", "解析中", "连接中", "转换中"):
            messagebox.showinfo("提示", "任务正在进行,请先停止")
            return
        self.tasks.pop(t.iid, None)
        self.tree.delete(t.iid)

    # ------------------------------------------------------------ 剪贴板监听
    def _watch_clip(self):
        mode = self.var_clip.get()
        if mode != "关闭":
            data = ""
            try:
                data = (self.root.clipboard_get() or "").strip()
            except tk.TclError:
                pass
            if data and data != self._clip_last:
                self._clip_last = data
                if data != self._clip_self and is_link(data):
                    if mode == "自动开始":
                        n = self._launch([{"url": data}])
                        if n:
                            self._log("剪贴板: 自动加入并开始")
                    else:
                        self._append_input(data)
        self.root.after(800, self._watch_clip)

    def _append_input(self, link):
        cur = self.txt_url.get("1.0", "end").strip()
        if link in cur:
            return
        self.txt_url.insert("end", ("\n" if cur else "") + link)
        self._log("剪贴板捕获: " + link[:90])

    # ------------------------------------------------------------ 浏览器接管
    def _toggle_takeover(self, on):
        if on:
            if self._server:
                self.var_take.set(True)
                return
            ok = self._start_server()
            self.var_take.set(bool(ok))
            if not ok:
                messagebox.showwarning(
                    "接管未启动",
                    "本地端口被占用或启动失败。请关掉占用 %d 的程序后重试。"
                    % PORTS[0])
        else:
            self._stop_server()
            self.var_take.set(False)
        self._save_cfg()

    def _start_server(self):
        handler = _make_handler(self)
        for port in PORTS:
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
            except OSError:
                continue
            srv.daemon_threads = True
            self._server = srv
            self._port = port
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.var_port.set(f"端口 {port}")
            self.lbl_take.configure(text=f"接管 ✓ {port}", fg=OK)
            self._log(f"浏览器接管已开启: http://127.0.0.1:{port}")
            return True
        self.var_port.set("端口 -")
        self.lbl_take.configure(text="接管 ✗", fg=ERR)
        return False

    def _stop_server(self):
        if self._server:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
            self._log("浏览器接管已关闭")
        self._port = 0
        self.var_port.set("端口 -")
        self.lbl_take.configure(text="接管 关", fg=MUTED)

    def note_ext(self):
        """扩展 ping 过来:证明它已经装进浏览器并且活着(本函数在 HTTP 线程里被调)"""
        first = time.time() - self.ext_seen > 300
        self.ext_seen = time.time()
        if first:
            self.msgq.put(("log", "浏览器扩展已连接,接管生效"))

    def submit_external(self, payload):
        """扩展通过 HTTP 投递的任务(主线程会在消息泵里处理)"""
        url = (payload.get("url") or "").strip()
        if not is_link(url):
            return False
        self.msgq.put(("add", {
            "url": url,
            "cookie": payload.get("cookie") or "",
            "referrer": payload.get("referrer") or "",
            "ua": payload.get("ua") or "",
            "filename": payload.get("filename") or "",
        }))
        return True

    def _show_history(self):
        """查看已完成下载;可从中重新下载或清空历史(不删文件)"""
        hist = load_json(HISTORY_FILE, {})
        if not isinstance(hist, dict):
            hist = {}
        win = tk.Toplevel(self.root)
        win.title("下载历史")
        win.configure(bg=BG)
        win.geometry("+%d+%d" % (self.root.winfo_rootx() + 60,
                                 self.root.winfo_rooty() + 60))
        win.transient(self.root)
        box = ttk.Frame(win, style="Card.TFrame")
        box.pack(fill="both", expand=True, padx=12, pady=12)

        tree = ttk.Treeview(box, columns=("when", "title", "url"),
                            show="headings", height=16)
        for col, text, width in (("when", "完成时间", 120),
                                 ("title", "标题", 330),
                                 ("url", "链接", 430)):
            tree.heading(col, text=text)
            tree.column(col, width=width, anchor="w")
        vs = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vs.set)
        tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")

        rows = sorted(hist.items(), key=lambda kv: kv[1].get("time", 0),
                      reverse=True)
        idmap = {}
        for i, (k, rec) in enumerate(rows):
            rec = rec if isinstance(rec, dict) else {}
            try:
                when = datetime.datetime.fromtimestamp(
                    rec.get("time", 0)).strftime("%Y-%m-%d %H:%M")
            except Exception:
                when = "-"
            iid = f"h{i}"
            idmap[iid] = rec.get("url") or k
            tree.insert("", "end", iid=iid,
                        values=(when, rec.get("title", "")[:80],
                                rec.get("url", "")[:120]))

        bar = ttk.Frame(box, style="Card.TFrame")
        bar.pack(fill="x", pady=(10, 0))

        def redownload():
            sel = tree.selection()
            if not sel:
                return
            url = idmap.get(sel[0], "")
            if url and is_link(url):
                win.destroy()
                self._launch([{"url": url}], force=True)

        def clear():
            if not messagebox.askyesno(
                    "清空历史",
                    "确定清空全部下载历史吗?\n(只清记录,不会删除已下载的文件)",
                    parent=win):
                return
            with self._hist_lock:
                save_json(HISTORY_FILE, {})
            tree.delete(*tree.get_children())
            self._log("下载历史已清空")

        ttk.Button(bar, text="重新下载选中", command=redownload).pack(side="left")
        ttk.Button(bar, text="清空历史", command=clear).pack(side="left", padx=8)
        ttk.Button(bar, text="关闭", command=win.destroy).pack(side="right")
        tk.Label(bar, text=f"共 {len(rows)} 条 · 只记录成功完成的下载",
                 bg=PANEL, fg=MUTED, font=FONT).pack(side="right", padx=10)

    def _show_ext_help(self):
        d = EXT_DIR
        msg = (
            "扩展目录:\n%s\n\n"
            "安装步骤:\n"
            "1. 打开 Edge 或 Chrome,地址栏输入 edge://extensions 或 chrome://extensions\n"
            "2. 打开右上角「开发人员模式」\n"
            "3. 点「加载解压缩的扩展」,选中上面这个 extension 文件夹\n"
            "4. 回到本程序,勾上「浏览器接管」(端口显示数字即成功)\n\n"
            "装好后:浏览器里点下载会自动转给本程序,\n"
            "右键菜单也有「用 Mistery 下载此链接」,\n"
            "扩展会把当前登录 Cookie 一起传过来,\n"
            "所以需要登录/付费的资源也能下。" % d)
        if os.path.isdir(d):
            os.startfile(d)
        messagebox.showinfo("安装浏览器扩展", msg)

    # ------------------------------------------------------------ 定时任务
    def _sched_tick(self):
        now = datetime.datetime.now()
        hhmm = now.strftime("%H:%M")
        key = now.strftime("%Y-%m-%d ") + hhmm
        for j in self.jobs:
            if not j.get("enabled", True) or j.get("time") != hhmm:
                continue
            days = j.get("days") or [0, 1, 2, 3, 4, 5, 6]
            if now.weekday() not in days:
                continue
            if j.get("last") == key:
                continue
            j["last"] = key
            save_json(SCHEDULE_FILE, self.jobs)
            self.msgq.put(("job", dict(j)))
        self.root.after(20000, self._sched_tick)

    def _run_job(self, j):
        urls = [u for u in j.get("urls", []) if is_link(u)]
        if not urls:
            return
        d = j.get("dir") or self._outdir()
        old = self.var_dir.get()
        self.var_dir.set(d)          # 让本轮临时使用任务自带目录
        try:
            n = self._launch([{"url": u} for u in urls], d, dup="skip")
        finally:
            self.var_dir.set(old)
        self._log(f"定时任务触发: {j.get('time')} · {n} 个链接")

    def _open_sched(self):
        win = tk.Toplevel(self.root)
        win.title("定时任务")
        win.configure(bg=BG)
        win.geometry("+%d+%d" % (self.root.winfo_rootx() + 80,
                                 self.root.winfo_rooty() + 80))
        win.transient(self.root)

        box = ttk.Frame(win, style="Card.TFrame")
        box.pack(fill="both", expand=True, padx=12, pady=12)

        form = ttk.Frame(box, style="Card.TFrame")
        form.pack(fill="x")
        ttk.Label(form, text="时间").grid(row=0, column=0, sticky="w", pady=4)
        var_time = tk.StringVar(value="08:30")
        ttk.Entry(form, textvariable=var_time, width=8).grid(row=0, column=1, padx=6)
        ttk.Label(form, text="重复").grid(row=0, column=2, sticky="w", padx=(10, 0))
        var_rep = tk.StringVar(value="每天")
        ttk.Combobox(form, textvariable=var_rep, width=8, state="readonly",
                     values=["每天", "工作日", "周末"]).grid(row=0, column=3, padx=6)

        ttk.Label(form, text="保存到").grid(row=1, column=0, sticky="w", pady=4)
        var_dir = tk.StringVar(value=self._outdir())
        ttk.Entry(form, textvariable=var_dir, width=52).grid(
            row=1, column=1, columnspan=3, sticky="we", padx=6)

        ttk.Label(box, text="链接(每行一条)").pack(anchor="w", pady=(10, 2))
        txt = tk.Text(box, height=5, font=("Consolas", 9), bg="#fbfcfe", fg=TEXT,
                      relief="solid", bd=1, highlightthickness=0, wrap="none")
        txt.pack(fill="x")

        tree = ttk.Treeview(box, columns=("time", "rep", "n", "dir"),
                            show="headings", height=6)
        for c, (t_, w) in {"time": ("时间", 70), "rep": ("重复", 70),
                           "n": ("链接数", 70), "dir": ("保存目录", 380)}.items():
            tree.heading(c, text=t_)
            tree.column(c, width=w, anchor="w" if c == "dir" else "center")
        tree.pack(fill="both", expand=True, pady=(10, 4))

        def rep_of(j):
            d = j.get("days") or [0, 1, 2, 3, 4, 5, 6]
            if len(d) == 7:
                return "每天"
            if d == [0, 1, 2, 3, 4]:
                return "工作日"
            if d == [5, 6]:
                return "周末"
            return ",".join(WEEK_CN[x] for x in d if 0 <= x < 7)

        def reload():
            tree.delete(*tree.get_children())
            for i, j in enumerate(self.jobs):
                tree.insert("", "end", iid=str(i),
                            values=(j.get("time", ""), rep_of(j),
                                    len(j.get("urls", [])), j.get("dir", "")))

        def add():
            t_ = var_time.get().strip()
            if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", t_):
                messagebox.showwarning("时间格式", "请填 HH:MM,例如 08:30", parent=win)
                return
            urls = [u.strip() for u in txt.get("1.0", "end").splitlines()
                    if is_link(u.strip())]
            if not urls:
                messagebox.showwarning("没有链接", "请至少填一条链接", parent=win)
                return
            days = {"每天": [0, 1, 2, 3, 4, 5, 6], "工作日": [0, 1, 2, 3, 4],
                    "周末": [5, 6]}[var_rep.get()]
            self.jobs.append({"time": t_, "days": days, "urls": urls,
                              "dir": var_dir.get().strip(),
                              "enabled": True, "last": ""})
            save_json(SCHEDULE_FILE, self.jobs)
            txt.delete("1.0", "end")
            reload()

        def drop():
            sel = tree.selection()
            if not sel:
                return
            for i in sorted((int(x) for x in sel), reverse=True):
                if 0 <= i < len(self.jobs):
                    self.jobs.pop(i)
            save_json(SCHEDULE_FILE, self.jobs)
            reload()

        def run_now():
            sel = tree.selection()
            if not sel:
                return
            self._run_job(self.jobs[int(sel[0])])

        bar = ttk.Frame(box, style="Card.TFrame")
        bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text="添加", command=add).pack(side="left")
        ttk.Button(bar, text="删除选中", command=drop).pack(side="left", padx=6)
        ttk.Button(bar, text="立即执行", command=run_now).pack(side="left")
        ttk.Button(bar, text="关闭", command=win.destroy).pack(side="right")
        tk.Label(bar, text="到点后自动加入队列并开始下载",
                 bg=PANEL, fg=MUTED, font=FONT).pack(side="right", padx=10)
        reload()

    # ------------------------------------------------------------ 配置持久化
    TREE_COLS = ("title", "size", "prog", "speed", "eta", "status")

    def _update_hscroll(self, lo, hi):
        """列总宽超出窗口时才显示横向滚动条,默认不占界面空间。"""
        if float(hi) < 1.0:
            if not self.hs.winfo_ismapped():
                self.hs.pack(side="bottom", fill="x")
        elif self.hs.winfo_ismapped():
            self.hs.pack_forget()

    def _apply_col_widths(self):
        widths = self.cfg.get("col_widths") or {}
        if not isinstance(widths, dict):
            return
        for c in self.TREE_COLS:
            w = widths.get(c)
            if isinstance(w, int) and 40 <= w <= 2000:
                self.tree.column(c, width=w, stretch=False)

    def _col_press(self, e):
        if self.tree.identify_region(e.x, e.y) != "separator":
            return
        col = self.tree.identify_column(e.x)
        if col in ("", "#0"):
            return
        self._col_drag = (col, e.x, self.tree.column(col, "width"))

    def _col_motion(self, e):
        if self._col_drag:
            col, x0, w0 = self._col_drag
            self.tree.column(col, width=max(40, w0 + e.x - x0), stretch=False)
        else:
            self._col_hover(e)

    def _col_release(self, e):
        if not self._col_drag:
            return
        self._col_drag = None
        self._save_cfg()

    def _col_hover(self, e):
        if self._col_drag:
            return
        self.tree.configure(cursor=(
            "sb_h_double_arrow" if self.tree.identify_region(e.x, e.y) == "separator"
            else ""))

    def _save_cfg(self):
        self.cfg = {
            "clip": self.var_clip.get(),
            "takeover": bool(self.var_take.get()),
            "dir": self.var_dir.get(),
            "preset": self.var_preset.get(),
            "subdir": bool(self.var_subdir.get()),
            "playlist": bool(self.var_playlist.get()),
            "engine": self.var_engine.get(),
            "frag": self.var_frag.get(),
            "jobs_n": len(self.jobs),
            "auto_update": bool(self.var_autoupdate.get()),
        }
        if hasattr(self, "tree"):
            self.cfg["col_widths"] = {
                c: int(self.tree.column(c, "width")) for c in self.TREE_COLS}
        save_json(SETTINGS_FILE, self.cfg)

    def _restore_cfg(self):
        c = self.cfg
        if not c:
            return
        try:
            if c.get("dir"):
                self.var_dir.set(c["dir"])
            if c.get("preset") in PRESETS:
                self.var_preset.set(c["preset"])
            if isinstance(c.get("subdir"), bool):
                self.var_subdir.set(c["subdir"])
            if isinstance(c.get("playlist"), bool):
                self.var_playlist.set(c["playlist"])
            if c.get("engine"):
                self.var_engine.set(c["engine"])
            if isinstance(c.get("frag"), int):
                self.var_frag.set(c["frag"])
            if isinstance(c.get("auto_update"), bool):
                self.var_autoupdate.set(c["auto_update"])
            self.var_clip.set(c.get("clip", "关闭"))
        except Exception:
            pass

    def _on_close(self):
        self._save_cfg()
        self.stop_flag.set()
        for t in self.tasks.values():
            if t.proc and t.proc.poll() is None:
                try:
                    t.proc.terminate()
                except Exception:
                    pass
        self._stop_server()
        self.root.destroy()

    # ------------------------------------------------------------ 在线更新
    def _set_update_btn(self, text, accent=False):
        self.btn_update.configure(
            text=text, style="Accent.TButton" if accent else "TButton")

    def _update_btn_found(self, info):
        self._set_update_btn("⬆ 更新到 v" + info["version"], True)

    def _reset_update_btn(self):
        if self._update_busy:
            return
        if self._update_info and is_newer(self._update_info["version"]):
            self._update_btn_found(self._update_info)
        else:
            self._set_update_btn("检查更新")

    def _auto_check_update(self):
        """启动时静默检查一次;网络异常完全静默,不打扰用户。"""
        if not self.var_autoupdate.get():
            return

        def _job():
            try:
                info = check_update(timeout=8)
                if is_newer(info["version"]):
                    self._update_info = info
                    self.msgq.put(("update_found", info))
            except Exception:
                pass

        threading.Thread(target=_job, daemon=True).start()

    def _on_update_click(self):
        """点更新按钮:已有新版本直接升级,否则先检查一次。"""
        if self._update_busy:
            return
        info = self._update_info
        if info and is_newer(info["version"]):
            self._do_update(info)
            return
        self._update_busy = True
        self._set_update_btn("检查中...")

        def _job():
            try:
                self.msgq.put(("update_checked", check_update(timeout=12)))
            except Exception as e:
                self.msgq.put(("update_error", str(e)))

        threading.Thread(target=_job, daemon=True).start()

    def _do_update(self, info):
        """下载新版便携包并切换到新目录(源码版同样支持,装到项目内 便携版/)。"""
        self._update_busy = True
        self._set_update_btn("下载 0%")
        self._log("正在获取新版本 v" + info["version"] + " ...")

        def _job():
            try:
                exe = install_update(
                    info,
                    progress_cb=lambda done, total: self.msgq.put(
                        ("update_progress", done, total)))
                self.msgq.put(("update_ready", exe))
            except Exception as e:
                self.msgq.put(("update_error", str(e)))

        threading.Thread(target=_job, daemon=True).start()

    def _handle_update_msg(self, msg):
        kind = msg[0]
        if kind == "update_found":
            info = msg[1]
            self._update_info = info
            self._update_btn_found(info)
            self._log("发现新版本 v" + info["version"] + "，点右上角按钮一键更新")
        elif kind == "update_checked":
            self._update_busy = False
            info = msg[1]
            self._update_info = info
            if is_newer(info["version"]):
                self._update_btn_found(info)
                self._log("发现新版本 v" + info["version"] + "，点右上角按钮一键更新")
            else:
                self._set_update_btn("已是最新")
                self._log("当前已是最新版本 v" + APP_VERSION)
                self.root.after(2500, self._reset_update_btn)
        elif kind == "update_progress":
            done, total = msg[1], msg[2]
            pct = int(done * 100 / total) if total else -1
            self._set_update_btn("下载 %d%%" % pct if pct >= 0 else "下载中...")
        elif kind == "update_ready":
            exe = msg[1]
            self._set_update_btn("重启中...")
            self._log("更新已就绪，正在启动新版本...")

            def _switch():
                launch_new_exe(exe)
                self._on_close()

            self.root.after(400, _switch)
        elif kind == "update_error":
            self._update_busy = False
            self._set_update_btn("更新失败")
            self._log("检查/安装更新失败: " + str(msg[1])[:120])
            self._log("也可手动下载便携包: " + UPDATE_RELEASES)
            self.root.after(3000, self._reset_update_btn)

    # ------------------------------------------------------------ 消息泵
    def _pump(self):
        try:
            while True:
                msg = self.msgq.get_nowait()
                kind = msg[0]
                if kind.startswith("update_"):
                    self._handle_update_msg(msg)
                    continue
                if kind == "row":
                    self._refresh_row(msg[1])
                elif kind == "status":
                    t = self.tasks.get(msg[1])
                    if t:
                        t.status = msg[2]
                        self._refresh_row(msg[1])
                elif kind == "log":
                    self._log(msg[1])
                elif kind == "done":
                    self._refresh_row(msg[1])
                    self.var_total.set(f"已完成 {msg[2]}/{msg[3]}")
                elif kind == "add":
                    n = self._launch([msg[1]])
                    if n:
                        self._log("浏览器接管: " + msg[1]["url"][:90])
                elif kind == "job":
                    self._run_job(msg[1])
                elif kind == "finish":
                    self._finish()
        except queue.Empty:
            pass
        if self.running:
            self._refresh_summary()
        self._sync_take_label()
        self.root.after(80, self._pump)

    def _sync_take_label(self):
        """右上角状态:端口 + 扩展是否在线,让用户一眼知道接管到底有没有生效"""
        if not self._server:
            return
        alive = (time.time() - self.ext_seen) < 120
        txt = f"接管 ✓ {self._port}" + ("  ·  扩展在线" if alive else "")
        if self.lbl_take.cget("text") != txt:
            self.lbl_take.configure(text=txt, fg=OK)
            self.var_port.set(f"端口 {self._port}" + (" · 扩展在线" if alive else ""))

    def _refresh_summary(self):
        """全局视角:运行中的任务数、总速度、总进度"""
        act = [t for t in self.tasks.values()
               if t.status in ("下载中", "转换中", "解析中", "连接中")]
        speed = sum(t.speed for t in act)
        done = sum(t.base + t.done for t in self.tasks.values())
        total = sum(t.tot_base + t.total for t in self.tasks.values())
        if total:
            self.pb["value"] = min(done / total * 100, 100)
        self.var_total.set(f"运行 {len(act)} · 总速 {human_bytes(speed)}/s")

    def _refresh_row(self, iid):
        t = self.tasks.get(iid)
        if not t:
            return
        pct, size_txt, pct_txt = progress_view(t)
        if t.status == "完成":
            pct_txt = "100.0%"
            if size_txt in ("-", "?") and (t.base + t.done):
                size_txt = human_bytes(t.base + t.done)
        vals = (t.title[:70], size_txt, pct_txt,
                f"{human_bytes(t.speed)}/s" if t.speed else "-",
                human_eta(t.eta), t.status)
        try:
            self.tree.item(iid, values=vals)
        except tk.TclError:
            return

    def _finish(self):
        self.batches = max(0, self.batches - 1)
        if self.batches:
            return                       # 还有别的批次在跑,不还原按钮
        self.running = False
        self.stop_flag.clear()
        self._set_busy(False)
        ok = sum(1 for t in self.tasks.values() if t.status == "完成")
        bad = sum(1 for t in self.tasks.values() if t.status == "失败")
        self.pb["value"] = 100 if ok else self.pb["value"]
        self.var_total.set(f"结束: 成功 {ok},失败 {bad}")
        self._log(f"全部结束: 成功 {ok},失败 {bad}")
        if self.var_open.get() and ok:
            self._open_dir()


def _make_handler(app):
    """给浏览器扩展用的极简本地接口:GET /ping 探活,POST /add 投递任务"""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self._send(200, {"ok": True})

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/ping", "/"):
                if "from=ext" in self.path:
                    app.note_ext()
                self._send(200, {"ok": True, "app": "Mistery Downloader",
                                 "aria2": bool(ARIA2), "ffmpeg": bool(FFMPEG_DIR)})
            else:
                self._send(404, {"ok": False})

        def do_POST(self):
            if not self.path.split("?")[0].startswith("/add"):
                self._send(404, {"ok": False})
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n).decode("utf-8", "replace") if n else "{}"
                payload = json.loads(raw or "{}")
            except Exception as e:
                self._send(400, {"ok": False, "err": str(e)})
                return
            ok = app.submit_external(payload or {})
            self._send(200 if ok else 400, {"ok": ok})

    return Handler


def main():
    # 打包后的 exe 被当作 yt-dlp 调用(engine/yt-dlp.exe 缺失时的兜底)
    if len(sys.argv) > 1 and sys.argv[1] == "--ytdlp":
        try:
            import yt_dlp
        except ImportError:
            sys.stderr.write("未内置 yt-dlp,请把 yt-dlp.exe 放到 engine 目录\n")
            return 2
        yt_dlp.main(sys.argv[2:])
        return

    # 高分屏必须声明 DPI 感知,否则 Windows 会把窗口当低分辨率位图拉伸 → 又小又糊
    if os.name == "nt":
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                windll.user32.SetProcessDPIAware()
            except Exception:
                pass

    _set_app_id()
    if not FFMPEG_DIR:
        print("警告: 未找到 ffmpeg,音视频合并会失败。")
    root = tk.Tk()

    # DPI 感知之后必须同步缩放字体和窗口,否则窗口会比同屏其它程序小一圈
    scale = 1.0
    try:
        dpi = root.winfo_fpixels("1i")
        scale = max(1.0, round(dpi / 96.0, 2))
        root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass

    try:
        ico = _find_icon()
        if ico:
            # 窗口标题栏/Alt-Tab/任务栏都显示自己的图标,不再是 Tk 羽毛或 Python 蟒蛇
            root.iconbitmap(default=ico)
        else:
            root.iconbitmap(default="")
    except Exception:
        pass
    App(root, scale)
    root.mainloop()


if __name__ == "__main__":
    main()
