# 更新日志

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

> **许可提醒**：本项目仅限非商业用途，详见 [LICENSE](LICENSE)。
> 随附的第三方组件（yt-dlp / aria2 / FFmpeg / PyInstaller）各自遵循原始许可证，见 [NOTICE](NOTICE)。

---

## v3.0.6 — 2027-01-02

任务表列宽可调，并升级 yt-dlp 引擎与代理健康探测。

### 新增

- **任务表列宽可拖动调节**：鼠标移到「文件名 / 标题、大小、进度、速度、剩余、状态」表头分隔线时变为双向箭头，拖动即可调整列宽；拖动后自动保存到 `settings.json` 的 `col_widths`，重启保留。列总宽超出窗口时按需出现横向滚动条。
- **本地 JS 运行时自动启用**：检测到 `node` / `deno` / `bun` / `quickjs` 时给 yt-dlp 传 `--js-runtimes`，满足 YouTube 等站点 JS challenge 要求。
- **代理端口健康探测**：`proxy_alive()` 快速检测系统代理端口是否在监听，不通时回退到环境代理，两者都不可用则清空代理变量，避免子进程卡死在失效端口（不打印端口，不泄露本机信息）。

### 变更

- **yt-dlp 引擎升级 2026.10.26 → 2026.12.12**：修复多处 YouTube 提取器问题（webpage client / tv_simply client / player_js_variant）与 B 站下载错误；便携版改为单文件 exe，不再附带旧 onedir 运行库。
- **YouTube 错误引导细化**：`Sign in to confirm you're not a bot` 时提示用浏览器扩展投递链接（自动带 Cookie）或关闭浏览器后读取 Cookie；`This video is unavailable` 时提示视频可能已删除/私密/地区限制。

### 测试

- 新增 `tests/test_col_width.py`，覆盖表头分隔线识别、拖动改宽、保存与重启恢复；`tests/test_proxy_route.py` 补充代理存活探测；全部离线测试通过。

---

## v3.0.5 — 2026-12-29

修复 B 站走代理返回 `412` 风控导致下载失败的问题。

### 修复

- **按站点智能选择代理路由**：v3.0.2 为修复 X / GitHub 而强制子进程使用系统代理，但 B 站对代理的海外出口 IP 有风控（`HTTP Error 412: Precondition Failed`），直连反而能正常解析出全部 1080P 格式。现在 `use_direct()` 识别 B 站等国内站点并默认直连（yt-dlp 加 `--proxy ""`，子进程清空代理环境变量），X / YouTube / GitHub 等仍走系统代理。
- **双路线自动重试**：首条路线失败时自动切换「直连 ↔ 系统代理」重试一次，代理开关或网络环境变化可自愈；原有的 aria2c 证书吊销离线降级重试保留。
- **代理日志脱敏**：切换代理时不再把本机代理地址写进界面日志。

### 测试

- 新增 `tests/test_proxy_route.py`，覆盖站点路由判定、直连环境无代理残留、命令参数与日志脱敏；全部离线测试通过。
- 用 `BV16d13zYE83` 实测源码版 `_run_one()`：4.1 秒完成 6.5 MB MP4 下载。

---

## v3.0.4 — 2026-12-29

修复 B 站翻译页链接下载失败。

### 修复

- **链接规范化 `normalize_url()`**：Edge / 浏览器翻译会给 B 站地址插入 `/zh-Hans/`、`/zh-CN/` 等语言段（如 `bilibili.com/zh-Hans/video/BV...`），yt-dlp 的 BiliBili 提取器匹配不上，退化成通用提取器把整个网页当成 `html` 媒体格式，最终报 `The extracted extension ('html') is unusual and will be skipped for safety reasons`。现在在任务创建、批次去重、历史 key 三处统一剥离语言前缀，链接仍能走正确的 B 站提取器。
- **B 站风控提示**：遇到 `412 / 403 / geo-restricted` 等错误时，日志追加 Cookie 引导（「Cookie」下拉选 `edge` / `chrome`，先关闭浏览器；或勾选「浏览器接管」）。
- **源码版一键更新**：源码版此前只调用 `webbrowser.open` 打开 Release 页面，在无控制台的 pythonw 环境下没有可见反馈；现改为与便携版相同的下载/校验/切换流程，新版本装到项目内的 `便携版/` 目录，不改动代码仓库。更新失败时会打印手动下载地址。

### 测试

- 新增 `tests/test_url.py`，覆盖语言前缀剥离、分 P 参数保留、非 B 站链接不变、历史 key 归一。

---

## v3.0.3 — 2026-12-29

界面标注版本号，并加入一键在线更新。

### 新增

- **标题栏版本号徽章 + 【检查更新】按钮**：版本一眼可见，启动后后台静默检查一次 GitHub 最新 Release，可在「自动化」行取消勾选【启动检查更新】关闭；网络异常完全静默。
- **一键升级**：发现新版本时按钮变为【⬆ 更新到 vX.Y.Z】，点击后流式下载便携包、做 `testzip` 与 zip slip 校验、解压到同级新目录、自动迁移 `settings.json / history.json / schedule.json`（以及 aria2 DHT 文件），再启动新版本并退出旧进程。不覆盖运行中的 exe、无需管理员权限、失败可回退。源码版只提示并打开 Release 页面，不自动替换代码目录。
- **免限流版本检查**：优先读取 `releases/latest` 的 302 跳转与 `releases.atom`，规避 GitHub 未认证 API 在共享出口 IP 下的 403 rate limit；请求显式走系统代理且不携带任何本机信息。
- **`tests/test_updater.py`**：离线覆盖版本比较、附件直链、安全解压、下载解压迁移全流程与免限流版本检查。

### 变更

- 更新主界面脱敏截图与生成脚本（新增短路自动检查更新，避免联网检查改变截图状态）。
- 使用说明示例中的接管端口改为占位文字，不再出现历史真实端口。

---

## v3.0.2 — 2026-12-29

修复「浏览器能打开、下载器却一直连不上」的问题，覆盖 X 视频与 GitHub Release 等带签名直链。

### 修复

- **自动使用 Windows 系统代理**。某些启动器会往进程注入临时 `HTTPS_PROXY`，端口经常失效（对 `api.x.com` 返回 `502 Bad Gateway`），而 yt-dlp / aria2c 只认环境变量、不认系统代理设置。新增 `system_proxy()` 读取 `Internet Settings`，由 `_child_env()` 在子进程里覆盖失效的环境代理，并在日志里提示一次。
- **aria2c 证书吊销离线自动降级重试**。Windows Schannel 的 `CRYPT_E_REVOCATION_OFFLINE`（`80092013`）会让直链在 TLS 握手阶段直接失败，表现为「点了开始下载一点反应也没有」。现在仅在确认这个错误时才追加 `--check-certificate=false` 重试一次，同会话内沿用；正常站点仍保持严格证书校验。
- **带签名直链的文件名**。GitHub Release / Azure Blob 的 URL 路径末尾常是 UUID，现在从 `response-content-disposition` / `rscd` 的 `filename=` 提取真实文件名，不再存成一串 UUID。

### 新增

- **`build/gen_full_shot.py`** —— 自动生成主界面截图并做脱敏：在本进程内构造界面、短路浏览器接管 / 剪贴板监听 / 定时任务三个会自动写入本机信息的回调、把保存路径替换成假值，再按 DWM 可见边界精确截取（`GetWindowRect` 会多出 7px 隐形边框，把后面的窗口拍进来），最后对路径输入框做块状马赛克。落盘后自检 PNG 元数据与打码区域是否残留字形。
- **`docs/screenshot-main.png`** —— 主界面整图（保存路径已打码），README「效果截图」改用它作为首图。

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
