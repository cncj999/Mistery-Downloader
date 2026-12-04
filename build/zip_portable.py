"""把便携版目录压成 zip(保留目录结构,根目录为 Mistery下载器-便携版)"""
import os
import sys
import zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "便携版", "Mistery下载器-便携版-v3")
OUT = os.path.join(BASE, "便携版", "Mistery下载器-便携版-v3.zip")
ROOT = "Mistery下载器-便携版"

if not os.path.isdir(SRC):
    sys.exit("缺少目录: %s" % SRC)

files = []
for r, _d, fs in os.walk(SRC):
    for f in fs:
        p = os.path.join(r, f)
        files.append((p, os.path.join(ROOT, os.path.relpath(p, SRC)).replace("\\", "/")))
print("共 %d 个文件, 开始压缩..." % len(files))

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for i, (p, arc) in enumerate(files, 1):
        z.write(p, arc)
        if i % 300 == 0:
            print("  %d/%d" % (i, len(files)))

print("完成: %s  %.1f MB" % (OUT, os.path.getsize(OUT) / 1048576))
