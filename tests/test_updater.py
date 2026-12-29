# -*- coding: utf-8 -*-
"""在线更新器单元测试(全程离线,不访问 GitHub)"""
import io
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ytdl_gui as Y  # noqa: E402


def test_version():
    assert Y.parse_ver("v3.0.3") == (3, 0, 3)
    assert Y.parse_ver("3.0.3") == (3, 0, 3)
    assert Y.parse_ver("v3.0.10") == (3, 0, 10)
    assert Y.parse_ver("v3.1") == (3, 1)
    assert Y.parse_ver("nonsense") is None
    assert Y.parse_ver("") is None
    assert Y.is_newer("3.0.4", "3.0.3")
    assert Y.is_newer("3.1", "3.0.3")
    assert Y.is_newer("v3.0.10", "v3.0.9")
    assert not Y.is_newer("3.0.2", "3.0.3")
    assert not Y.is_newer("3.0.3", "3.0.3")
    assert not Y.is_newer("bad", "3.0.3")
    print("  [OK] 版本解析与比较")


def test_release_info():
    info = Y._release_info("v3.0.3")
    assert info["version"] == "3.0.3"
    assert info["url"].endswith("/download/v3.0.3/Mistery-Downloader-v3.0.3-portable.zip")
    assert info["page"].endswith("/releases/tag/v3.0.3")
    print("  [OK] 附件直链拼接")


def _make_zip(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)


def test_safe_extract(tmp):
    good = os.path.join(tmp, "good.zip")
    _make_zip(good, {"pkg-v3.0.4/Mistery下载器.exe": b"EXE",
                     "pkg-v3.0.4/engine/aria2c.exe": b"ARIA"})
    out = os.path.join(tmp, "x")
    top = Y._safe_extract(good, out)
    assert os.path.isfile(os.path.join(top, "Mistery下载器.exe"))
    assert os.path.isfile(os.path.join(top, "engine", "aria2c.exe"))
    assert Y._find_new_exe(top).endswith("Mistery下载器.exe")

    bad = os.path.join(tmp, "bad.zip")
    _make_zip(bad, {"../escape.exe": b"EVIL"})
    try:
        Y._safe_extract(bad, os.path.join(tmp, "y"))
        raise AssertionError("zip slip 未被拒绝")
    except RuntimeError:
        pass
    print("  [OK] 安全解压(含 zip slip 拒绝)")


class _FakeResp:
    def __init__(self, body=b"", url="", code=200, headers=None):
        self.body = body
        self.geturl = lambda: url
        self.status = code
        self.headers = headers or {}
        self.code = code

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return self.body if n < 0 else self.body[:n]


def test_check_update_offline():
    """模拟 302 与 Atom 两种响应,验证 URL 解析与限流兜底"""
    import urllib.error
    import urllib.request
    orig = Y._update_opener

    # 302 分支
    class _Opener302:
        def open(self, req, timeout=None):
            raise urllib.error.HTTPError(
                req.full_url, 302, "Found",
                {"Location": "https://github.com/cncj999/Mistery-Downloader/releases/tag/v3.0.9"},
                None)

    Y._update_opener = lambda extra=None: _Opener302()
    try:
        info = Y.check_update(timeout=3)
        assert info["version"] == "3.0.9", info
    finally:
        Y._update_opener = orig

    # Atom 分支(302 失败时回退)
    atom = (b'<?xml version="1.0"?><feed><entry>'
            b'<id>tag:github.com,2008:Repository/1267145484/v3.0.8</id>'
            b'</entry></feed>')

    class _OpenerAtom:
        def open(self, req, timeout=None):
            if "releases/latest" in req.full_url:
                raise RuntimeError("simulated failure")
            return _FakeResp(atom)

    Y._update_opener = lambda extra=None: _OpenerAtom()
    try:
        info = Y.check_update(timeout=3)
        assert info["version"] == "3.0.8", info
    finally:
        Y._update_opener = orig
    print("  [OK] 免限流版本检查(302 / Atom)")


def test_install_update_offline(tmp):
    """用假 zip 与假下载函数走完下载->解压->迁移->返回 exe"""
    old_dir = os.path.join(tmp, "便携版", "Mistery下载器-便携版-v3.0.1")
    os.makedirs(old_dir)
    with open(os.path.join(old_dir, "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"dir": "D:/Videos", "auto_update": False}, f)
    with open(os.path.join(old_dir, "history.json"), "w", encoding="utf-8") as f:
        json.dump({"a": 1}, f)

    zip_path = os.path.join(tmp, "fake.zip")
    _make_zip(zip_path, {
        "Mistery下载器-便携版-v3.0.4/Mistery下载器.exe": b"NEW_EXE",
        "Mistery下载器-便携版-v3.0.4/engine/aria2c.exe": b"ARIA",
    })
    orig_dir, orig_base, orig_dl = Y.APP_DIR, Y.BASE_DIR, Y._http_download
    Y.APP_DIR = Y.BASE_DIR = old_dir
    Y._http_download = lambda url, dest, timeout=180, chunk_cb=None: (
        __import__("shutil").copyfile(zip_path, dest))
    try:
        exe = Y.install_update({"version": "3.0.4", "url": "http://fake"},
                               progress_cb=lambda d, t: None)
        assert os.path.isfile(exe)
        assert exe.endswith("Mistery下载器-便携版-v3.0.4\\Mistery下载器.exe")
        new_dir = os.path.dirname(exe)
        assert json.load(open(os.path.join(new_dir, "settings.json"), encoding="utf-8"))["dir"] == "D:/Videos"
        assert json.load(open(os.path.join(new_dir, "history.json"), encoding="utf-8")) == {"a": 1}
    finally:
        Y.APP_DIR, Y.BASE_DIR, Y._http_download = orig_dir, orig_base, orig_dl
    print("  [OK] 下载/解压/迁移/清理全流程")


def main():
    import tempfile
    import shutil
    print("在线更新器测试:")
    test_version()
    test_release_info()
    tmp = tempfile.mkdtemp(prefix="mistery_upd_unit_")
    try:
        test_safe_extract(tmp)
        test_install_update_offline(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    test_check_update_offline()
    print("\n全部通过: 5 组")


if __name__ == "__main__":
    main()
