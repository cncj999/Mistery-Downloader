# 更新日志

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

> **许可提醒**：本项目仅限非商业用途，详见 [LICENSE](LICENSE)。
> 随附的第三方组件（yt-dlp / aria2 / FFmpeg / PyInstaller）各自遵循原始许可证，见 [NOTICE](NOTICE)。

---

## v3.0.1 — 2026-12-05

首个公开版本之后的修订：补齐版本标识、统一两份使用说明、打通一条命令的引擎准备流程。

### 新增

- **`APP_VERSION` 版本常量**，并在窗口标题栏右侧显示 `v3.0.1`，便于核对运行的是哪个版本。
- **`build/fetch_engines.py`** —— 一条命令把 ffmpeg / aria2c / yt-dlp 三个引擎准备好：
  - `python build/fetch_engines.py` 自动下载全部缺失引擎到 `build/engine/`
  - `--only ffmpeg` 只补单个引擎
  - `--check` 只做体检，不下载
- **`CHANGELOG.md`** —— 本文件。
- **`docs/screenshot-status.png`** —— 引擎状态栏截图（`yt-dlp ✓ aria2c ✓ ffmpeg ✓ 接管 ✓`）。

### 变更

- **`使用说明.txt` 与 `docs/使用说明.md` 内容对齐**。此前两者各写一遍，很快出现分歧；现在以 `docs/使用说明.md` 为唯一来源，便携包内的 txt 由它生成。
- **`build/build_portable.py` 新增 `MISTERY_DIST_GUI` 环境变量**。PyInstaller 组装阶段需要删除旧的 dist 目录，文件数多时会被系统安全策略拦截；把输出指向新目录即可绕开，不必删除旧构建产物。
- 启动脚本改为相对定位（`%~dp0`）+ `shutil.which` 查找解释器，不再写死本机绝对路径，仓库可直接被他人 clone 使用。

### 修复

- **便携包缺失 yt-dlp 引擎**。打包脚本依赖 `dist2/yt-dlp`，该目录被清理后新包里的 `engine/ytdlp` 会整个消失，表现为启动后状态栏 `yt-dlp ✗`。现在引擎目录有独立兜底路径（`build/engine/ytdlp`），并新增 `fetch_engines.py` 随时补齐。
- **冻结环境下找不到 site-packages**。PyInstaller 打包的解释器里 `find_spec` 无法定位 `yt_dlp`，导致 `python -m yt_dlp` 路径失效。改为让 exe 带 `--ytdlp` 参数重新调起自己。
- **引擎自检误报**。状态栏的引擎探测在打包环境下路径解析错误，把正常的引擎标成 ✗。

---

## v3.0.0 — 2026-12-05

首个公开版本。

### 功能

- **多任务队列** —— 实时进度、速度、剩余时间，支持暂停 / 继续 / 停止。
- **画质与格式** —— 最高画质、指定分辨率、仅音频（MP3 / FLAC）。
- **双引擎** —— yt-dlp 解析流媒体（B 站 / YouTube / 抖音 / m3u8），aria2c 多线程加速直链并支持 BT / 磁力。
- **按 UP 主归档子目录**，与「是否下载整张歌单」解耦 —— 默认只下当前这一首，不会把页面上列出的其他歌曲一起拽下来。
- **浏览器接管扩展** —— 带 Cookie / Referer / UA 从 Edge 接管下载，数据只在本机传输。
- **下载历史** —— 记录成功完成的下载；重复链接先弹窗询问（是 / 否 / 取消），可查看、重新下载或清空。
- **定时任务**、批量链接、剪贴板监听、下载限速。

### 工程

- **PyInstaller onedir 打包** —— 比 onefile 稳定：onefile 会解包到临时目录，任务栏固定项和「打开文件位置」会指向 `%TEMP%`。
- **进程内启动器**（`launcher.py`）—— 用 `runpy.run_path` 在自己进程里执行 GUI，窗口归属本 exe，固定到任务栏时显示的是自身图标而不是 Python 图标。
- **无黑框启动** —— `启动下载器.vbs` / `用Edge带接管启动.vbs`，并把 stdout / stderr 为 None 的保护改为无条件生效（源码模式用 pythonw 启动同样会中招）。
- **离线自测** —— `tests/` 下三个脚本，不联网、不真下载。

---

## 更早的内部版本

v3.0.0 之前是内部迭代期，尚未公开发布。主要演进路径：重命名归档 → 下载历史 → 修复「下载当前页却连带其他歌」→ 消除 cmd 黑框 → 解决任务栏图标归属 → 修复打包后引擎自检。
