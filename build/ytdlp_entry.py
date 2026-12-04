"""打包成独立 yt-dlp.exe 的入口

便携版里作为 engine/yt-dlp.exe 供主程序调用。
"""
import sys

if __name__ == "__main__":
    from yt_dlp import main
    sys.exit(main())
