# -*- coding: utf-8 -*-
"""链接规范化测试:浏览器翻译给 B 站加的语言前缀必须剥掉"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ytdl_gui as Y  # noqa: E402

RAW = ("https://www.bilibili.com/zh-Hans/video/BV1RrnB6tEJV/"
       "?spm_id_from=333.337.search-card.all.click")
CLEAN = "https://www.bilibili.com/video/BV1RrnB6tEJV/"

assert Y.normalize_url(RAW).startswith(CLEAN), Y.normalize_url(RAW)
assert Y.normalize_url("https://www.bilibili.com/zh-CN/video/BV1RrnB6tEJV/") == CLEAN
assert Y.normalize_url("https://www.bilibili.com/video/BV1RrnB6tEJV/?p=2") == (
    "https://www.bilibili.com/video/BV1RrnB6tEJV/?p=2")
assert Y.normalize_url("https://www.bilibili.com/zh-Hans/") == "https://www.bilibili.com/"
assert Y.normalize_url("https://x.com/i/status/123") == "https://x.com/i/status/123"
assert Y.hist_key(RAW) == Y.hist_key(CLEAN)
assert Y.Task("t1", RAW).url == Y.normalize_url(RAW)
print("链接规范化测试通过: 6 项")
