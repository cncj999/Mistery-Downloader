"""重新打包便携版

用法: python build\\build_portable.py
前提: build\\engine 下已有 ffmpeg.exe / aria2c.exe,且本机 3.11 版 Python 装好
      pyinstaller 与 yt-dlp。
只重建主程序与 yt-dlp 引擎,不会重新下载那 100MB 的 ffmpeg。
"""
import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(BASE, "build")
PORT = os.path.join(BASE, "便携版", "Mistery下载器-便携版")
ICON = os.path.join(BUILD, "assets", "app.ico")

PY = sys.executable


def run(args, desc):
    print("\n=== %s ===" % desc)
    r = subprocess.run([PY, "-m", "PyInstaller"] + args, cwd=BASE)
    if r.returncode != 0:
        sys.exit("打包失败: %s" % desc)


def sync_dir(src, dst, ignore=None):
    """覆盖式同步目录:不删旧目录,避免文件被占用/沙箱拦截删除时整个打包失败"""
    if os.path.isdir(src):
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore)


def assemble():
    # 3) 组装。设置 MISTERY_PORT_DIR 可输出到新目录,避免覆盖正在运行的旧版
    port = os.environ.get("MISTERY_PORT_DIR") or PORT
    dist_gui = os.environ.get("MISTERY_DIST_GUI") or os.path.join(BUILD, "dist_gui")
    print("\n=== 组装便携版 → %s ===" % port)
    os.makedirs(os.path.join(port, "engine"), exist_ok=True)
    for name in ("_internal", "Mistery下载器.exe"):
        src = os.path.join(dist_gui, "Mistery下载器", name)
        dst = os.path.join(port, name)
        if os.path.isdir(src):
            sync_dir(src, dst)
        elif os.path.exists(src):
            shutil.copy2(src, dst)

    for name in ("ffmpeg.exe", "aria2c.exe"):
        shutil.copy2(os.path.join(BUILD, "engine", name),
                     os.path.join(port, "engine", name))

    # yt-dlp 引擎目录:优先用本次构建产物 dist2,没有就退回 build/engine/ytdlp。
    # (dist2 常在清理时被删掉,主程序里的 _engine_dirs() 也认这个兜底路径)
    ytdlp_src = os.path.join(BUILD, "dist2", "yt-dlp")
    if not os.path.isdir(ytdlp_src):
        ytdlp_src = os.path.join(BUILD, "engine", "ytdlp")
        print("  (dist2/yt-dlp 不存在,改用 %s)" % ytdlp_src)
    # 旧版 onedir 运行库(_internal)不再需要,单文件 yt-dlp.exe 自带全部依赖
    sync_dir(ytdlp_src, os.path.join(port, "engine", "ytdlp"),
             ignore=shutil.ignore_patterns("_internal", "yt-dlp-old.exe"))
    if not os.path.isfile(os.path.join(port, "engine", "ytdlp", "yt-dlp.exe")):
        sys.exit("缺少 yt-dlp 引擎,请先跑 build/fetch_engines.py")

    src_ext = os.path.join(BASE, "extension")
    if os.path.isdir(src_ext):
        sync_dir(src_ext, os.path.join(port, "extension"))

    for name in ("使用说明.txt",):
        shutil.copy2(os.path.join(BUILD, "assets", name), os.path.join(port, name))

    # 窗口运行时图标(任务栏固定/Alt-Tab 用),exe 内嵌图标是给资源管理器的
    os.makedirs(os.path.join(port, "assets"), exist_ok=True)
    shutil.copy2(ICON, os.path.join(port, "assets", "app.ico"))

    total = sum(os.path.getsize(os.path.join(r, f))
                for r, _d, fs in os.walk(port) for f in fs)
    print("完成: %s  共 %.0f MB" % (port, total / 1048576))


def main():
    if "--assemble-only" in sys.argv:
        assemble()
        return
    if not os.path.exists(os.path.join(BUILD, "engine", "ffmpeg.exe")):
        sys.exit("缺少 build\\engine\\ffmpeg.exe")

    # --skip-ytdlp: 引擎没改时跳过,省时且绕开沙箱对批量删除 dist2 的拦截
    if "--skip-ytdlp" not in sys.argv:
        # 1) yt-dlp 引擎(目录版,启动快)
        run(["--noconfirm", "--onedir", "--console", "--name", "yt-dlp",
             "--collect-all", "yt_dlp", "--icon", ICON,
             "--distpath", os.path.join(BUILD, "dist2"),
             "--workpath", os.path.join(BUILD, "work2"),
             "--specpath", BUILD,
             os.path.join(BUILD, "ytdlp_entry.py")], "打包 yt-dlp")

    # 2) 主程序(无黑框)。distpath 可用 MISTERY_DIST_GUI 改到新目录,
    #    避开沙箱对批量删除旧 dist 目录的拦截
    dist_gui = os.environ.get("MISTERY_DIST_GUI") or os.path.join(BUILD, "dist_gui")
    run(["--noconfirm", "--onedir", "--windowed", "--name", "Mistery下载器",
         "--icon", ICON,
         "--exclude-module", "yt_dlp", "--exclude-module", "PIL",
         "--exclude-module", "numpy",
         "--distpath", dist_gui,
         "--workpath", os.path.join(BUILD, "work_gui"),
         "--specpath", BUILD, "ytdl_gui.py"], "打包主程序")

    assemble()


if __name__ == "__main__":
    main()
