"""把便携版目录压成 zip。

用法:
    python build/zip_portable.py                       # 用默认目录
    python build/zip_portable.py <源目录> <输出zip>      # 指定目录与输出

压缩包内的根目录统一叫 Mistery下载器-便携版,解压后不会多一层乱目录。
"""
import os
import sys
import zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "便携版", "Mistery下载器-便携版-v3")
OUT = os.path.join(BASE, "便携版", "Mistery下载器-便携版-v3.zip")
ROOT = "Mistery下载器-便携版"


def main():
    global SRC, OUT
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if len(args) >= 1:
        SRC = args[0]
    if len(args) >= 2:
        OUT = args[1]

    if not os.path.isdir(SRC):
        sys.exit("缺少目录: %s" % SRC)

    files = []
    for r, _d, fs in os.walk(SRC):
        for f in fs:
            p = os.path.join(r, f)
            files.append((p, os.path.join(ROOT, os.path.relpath(p, SRC)).replace("\\", "/")))
    print("源目录: %s" % SRC)
    print("共 %d 个文件, 开始压缩..." % len(files))

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for i, (p, arc) in enumerate(files, 1):
            z.write(p, arc)
            if i % 300 == 0:
                print("  %d/%d" % (i, len(files)))

    print("完成: %s  %.1f MB" % (OUT, os.path.getsize(OUT) / 1048576))


if __name__ == "__main__":
    main()
