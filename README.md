<div align="center">

# Mistery Downloader · 米斯特里下载器

**IDM 风格的 yt-dlp 图形界面 —— 双引擎（yt-dlp + aria2c）、浏览器接管、下载历史、定时任务**

[![License: 非商业](https://img.shields.io/badge/license-%E9%9D%9E%E5%95%86%E4%B8%9A-orange.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)](https://learn.microsoft.com/zh-cn/windows/)
[![Version](https://img.shields.io/badge/version-v3.0.6-blue.svg)](CHANGELOG.md)
[![Release](https://img.shields.io/badge/portable-v3.0.6-green.svg)](https://github.com/cncj999/Mistery-Downloader/releases/latest)

一个用 tkinter 写的、带完整任务队列和浏览器接管的图形化下载器。
界面语言中文，双击即用；引擎全部是成熟的开源项目（见下方[致谢](#致谢--引用的开源项目)）。

> **本项目仅供个人学习与非商业使用**，具体条款见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)。

</div>

---

## 目录

- [功能](#功能)
- [效果截图](#效果截图)
- [快速开始](#快速开始)
- [浏览器接管扩展](#浏览器接管扩展可选)
- [打包便携版](#打包便携版)
- [引用的开源项目](#致谢--引用的开源项目)
- [非商业化声明](#非商业化声明)
- [更新日志](#更新日志)
- [目录结构](#目录结构)
- [常见问题](#常见问题)
- [免责声明](#免责声明)

---

## 功能

| 分类 | 能力 |
|:---|:---|
| 任务管理 | 多任务队列、实时进度 / 速度 / 剩余时间、暂停 / 继续 / 停止 |
| 画质选择 | 最高画质、指定分辨率、仅音频（MP3 / FLAC） |
| 双引擎 | 视频站链接走 **yt-dlp**（最高画质 + 自动合并 + 字幕封面）；直链走 **aria2c**（16 线程分段） |
| BT / 磁力 | `.torrent` / `magnet:` 交给 aria2c 的 BT 模式 |
| 归档 | 按 UP 主 / 作者自动建子目录，与"是否下整张歌单"完全解耦 |
| 浏览器接管 | 扩展把当前页面的 Cookie、Referer、UA 一并交给下载器，登录后才能看的资源也能拿 |
| 下载历史 | 只记录成功完成的下载；重复链接先询问（重下 / 跳过 / 全部取消） |
| 定时任务 | 每天 / 工作日 / 周末固定时间自动执行 |
| 在线更新 | 标题栏显示版本号，启动静默检查新版本，一键下载并切换到新版（设置与历史自动迁移） |
| 其它 | 批量粘贴多链接、剪贴板自动监听、下载限速、无黑框静默启动 |

---

## 效果截图

主界面（**保存路径已做马赛克处理**，截图里不含任何本机信息）：

![主界面](docs/screenshot-main.png)

状态栏实时显示三个引擎的自检结果（全部为绿即表示环境就绪）：

![状态栏自检](docs/screenshot-status.png)

> 截图由 `build/gen_full_shot.py` 自动生成：程序在本进程内构造界面、关闭接管 / 剪贴板监听 /
> 定时任务 / 自动检查更新，把路径替换成假值后再按 DWM 可见边界精确截取，
> 最后对路径输入框做块状马赛克，落盘后还会自检 PNG 元数据与打码区域是否残留字形。

---

## 快速开始

### 方式一：直接跑源码（推荐开发者）

```bash
# 1. Python 3.9+（Windows 自带的 tkinter 已够用，无需额外 GUI 库）
pip install -r requirements.txt

# 2. 准备三个引擎（脚本会自动下载到 build/engine/）
python build/fetch_engines.py

# 3. 启动（想不弹黑框就用 pythonw 或双击 启动下载器.vbs）
python ytdl_gui.py
```

### 方式二：便携版（普通用户）

1. 下载解压 `Mistery下载器-便携版-v3.0.6.zip`
2. 双击 `Mistery下载器.exe`
3. 免安装、免管理员、不写注册表、不改系统设置
4. 以后有新版本时，标题栏【检查更新】会提示，点一下即可一键升级（设置与历史自动迁移）

> Windows 第一次运行可能弹「已保护你的电脑」，点【更多信息】→【仍要运行】即可。

---

## 浏览器接管扩展（可选）

1. 打开 Edge，地址栏输入 `edge://extensions`
2. 打开右下角【开发人员模式】
3. 点【加载解压缩的扩展】→ 选择仓库里的 `extension/` 目录
4. 回到下载器勾选【浏览器接管】，右上角出现「接管 ✓ 端口 · 扩展在线」即成功

> Chrome 157+ 已禁用命令行加载扩展，请用上述手动方式；Edge 120+ 可直接命令行加载。

---

## 打包便携版

```bash
# 需要先 pip install pyinstaller
python build/build_portable.py          # 打包主程序 + yt-dlp 引擎并组装便携目录
python build/zip_portable.py            # 压成 zip
```

产物在 `便携版/` 下。`build/build_portable.py` 支持两个环境变量：

| 变量 | 作用 |
|:---|:---|
| `MISTERY_PORT_DIR` | 便携目录输出位置（默认 `便携版/Mistery下载器-便携版`） |
| `MISTERY_DIST_GUI` | PyInstaller 输出目录（默认 `build/dist_gui`）。**指定新目录可避免删除旧构建目录时被系统安全策略拦截** |

---

## 致谢 · 引用的开源项目

本项目**没有**重新实现任何下载或解析能力，全部核心能力来自以下成熟开源项目，在此致谢并保留其原始版权与许可：

| 项目 | 用途 | 许可证 | 地址 |
|:---|:---|:---|:---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | 流媒体解析、最高画质、音视频合并、字幕与元数据 | Unlicense（公有领域） | github.com/yt-dlp/yt-dlp |
| [FFmpeg](https://ffmpeg.org/) | 音视频合并、转码 MP3 / FLAC | LGPL-2.1+ / GPL-2+（取决于构建） | ffmpeg.org |
| [aria2](https://github.com/aria2/aria2) | 直链多线程分段下载、BT / 磁力 | MIT | github.com/aria2/aria2 |
| [PyInstaller](https://pyinstaller.org/) | 把 Python 程序打包成免安装的 Windows 可执行文件 | GPL-2.0-or-later + bootloader 例外 | pyinstaller.org |
| [Python](https://www.python.org/) / [Tkinter](https://docs.python.org/3/library/tkinter.html) | 运行时与图形界面 | PSF / BSD-like | python.org |
| [Tcl/Tk](https://www.tcl.tk/) | 界面控件库 | BSD-like | tcl.tk |

第三方组件的**原始许可证始终有效**，本仓库的非商业限制只约束本项目自身编写的那部分代码
（`ytdl_gui.py`、`launcher.py`、`edge_takeover.py`、`idm_lite.py`、`extension/` 等）。
第三方组件的完整许可文本见 [NOTICE](NOTICE)。

---

## 非商业化声明

- 本项目及其源码、文档、构建脚本采用 **仅限非商业用途** 的许可（见 [LICENSE](LICENSE)）。
- **允许**：个人学习、个人非商业使用、公益/教学/科研、二次开发与修改后继续非商业分发。
- **不允许**：以盈利为目的的销售、收费服务、商业集成、捆绑商业产品、任何直接或间接的商业用途。
- **不提供**任何形式的资源下载、版权内容获取或绕过付费墙的服务；请遵守当地法律与各站点条款，
  著作权与内容权利归原作者及权利人所有。
- 第三方组件（yt-dlp / FFmpeg / aria2 等）各自遵循其原始许可证，其中部分允许商业使用，
  本仓库无权也不试图改变它们的许可条款。

---

## 更新日志

完整记录见 [CHANGELOG.md](CHANGELOG.md)。

| 版本 | 日期 | 要点 |
|:---|:---|:---|
| **v3.0.6** | 2027-01-02 | 任务表列宽可拖动调节并持久化；yt-dlp 升级至 2026.12.12、自动启用本地 JS 运行时；代理端口健康探测与失效回退；YouTube 风控引导 |
| **v3.0.5** | 2026-12-29 | 按站点智能选择代理路由：B 站等国内站点默认直连，避开海外出口 412 风控；首条路线失败自动切换另一条重试；代理日志不再打印本机端口 |
| **v3.0.4** | 2026-12-29 | 自动剥离浏览器翻译给 B 站链接加的 `/zh-Hans/` 等语言前缀，修复「html 扩展名被跳过」报错；B 站风控时给出 Cookie 提示 |
| **v3.0.3** | 2026-12-29 | 标题栏醒目版本号 + 在线检查更新与一键升级（解压到同级新目录、自动迁移配置与历史）；版本检查走免限流的 Release 跳转，启动静默检查可在界面关闭 |
| **v3.0.2** | 2026-12-29 | 自动读取 Windows 系统代理覆盖失效的注入代理（修复 X / 流媒体 502）；aria2c 仅在确认 Schannel 证书吊销离线（80092013）时降级重试；签名直链按 `filename=` 提取真实文件名；新增主界面脱敏截图与生成脚本 |
| **v3.0.1** | 2026-12-05 | 新增 `APP_VERSION` 版本常量与界面版本显示；`build/fetch_engines.py` 一键准备引擎；`使用说明.txt` 改由 `docs/使用说明.md` 自动生成；新增 `build/gen_readme_txt.py`；修复便携包缺失 yt-dlp 引擎导致状态栏 `yt-dlp ✗` |
| **v3.0.0** | 2026-12-05 | 首个公开版本：多任务队列、双引擎、浏览器接管、下载历史与防重复、定时任务、PyInstaller onedir 打包、进程内启动器（任务栏图标归属本 exe） |

---

## 目录结构

```
.
├── ytdl_gui.py              # 主程序（全部 GUI 与下载逻辑，约 1800 行）
├── launcher.py              # 源码版启动器：进程内执行主程序，任务栏固定后显示自己的图标
├── edge_takeover.py         # 用 Edge 带接管启动（关掉 Edge 再带参数重启）
├── idm_lite.py              # 与 IDM 的联动辅助
├── extension/               # 浏览器接管扩展（Chrome / Edge / Chromium 通用）
├── build/
│   ├── build_portable.py    # 便携版打包脚本
│   ├── zip_portable.py      # 便携目录 → zip
│   ├── fetch_engines.py     # 自动准备 ffmpeg / aria2c / yt-dlp
│   ├── gen_readme_txt.py    # 由 docs/使用说明.md 生成随包的 使用说明.txt
│   ├── gen_full_shot.py     # 生成主界面截图（自动脱敏 + 马赛克）
│   ├── ytdlp_entry.py       # yt-dlp 引擎入口（供 PyInstaller 打包）
│   └── assets/              # 图标、随包说明
├── tests/                   # 离线自测（历史记录 / 歌单开关 / GUI 冒烟 / 在线更新 / 链接规范化 / 代理路由）
├── docs/                    # 详细使用说明与截图
├── CHANGELOG.md             # 更新日志
├── 启动下载器.bat / .vbs    # 双击启动（.vbs 无黑框）
└── 用Edge带接管启动.bat / .vbs
```

---

## 常见问题

| 现象 | 处理 |
|:---|:---|
| 进度一直是 0 | 分片流会显示「n/m 片」而不是百分比，属正常 |
| 只能下到 360P | 格式选「最高画质」，Cookie 设为 `edge` |
| 提示 403 | 站点防盗链，Cookie 设为 `edge` 后重试 |
| 磁力链接不动 | 运营商封了 UDP 的话只有热门种子有速度 |
| 状态栏某个引擎显示 ✗ | 说明对应引擎没找到，跑 `python build/fetch_engines.py` 补齐后重开 |
| B 站只能下到旧清晰度 | yt-dlp 需要更新，替换 `engine/yt-dlp.exe` 为最新 release |

---

## 免责声明

本工具是一个通用的下载管理界面封装，**不提供、不索引、不分发任何第三方内容**。
使用者需自行确保下载行为符合当地法律法规、版权规定以及目标站点的服务条款。
因使用本工具产生的任何后果由使用者自行承担，项目的作者与贡献者不承担法律责任。

---

## License

本项目源码采用[自定义非商业许可](LICENSE)（基于 MIT 条款并附加非商业限制）。
第三方组件遵循各自许可证，见 [NOTICE](NOTICE)。

---

<div align="center">

**如果你觉得这个工具对你有用，欢迎点个 ⭐ Star 或提 Issue 反馈问题。**

</div>
