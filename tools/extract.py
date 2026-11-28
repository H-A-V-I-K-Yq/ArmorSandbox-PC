#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 APK 中提取网页版游戏到 site/ 目录（可重复执行，用于升级/修复）。

游戏本体是一个 Capacitor/Cordova 打包的网页应用，全部内容都在 APK 的
assets/public/ 里；APK 里另外那套东西（assets/bsk 等）是第三方“模组版”
外壳（登录页、悬浮窗、推广位），与游戏无关，不需要。

用法：
    python tools/extract.py                 # 自动在工作区里找 *.apk
    python tools/extract.py D:\\path\\game.apk
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
SITE_DIR = os.path.join(APP_DIR, 'site')
PREFIX = 'assets/public/'


def find_apk(start: str) -> str | None:
    cur = start
    for _ in range(4):
        hits = sorted(glob.glob(os.path.join(cur, '*.apk')))
        if hits:
            return hits[0]
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('apk', nargs='?', help='APK 文件路径（默认自动查找）')
    ap.add_argument('--out', default=SITE_DIR, help='输出目录（默认 ./site）')
    args = ap.parse_args()

    apk = args.apk or find_apk(APP_DIR)
    if not apk or not os.path.isfile(apk):
        print('找不到 APK，请把 APK 放到工作区根目录，或作为参数传入。', file=sys.stderr)
        return 1

    print('APK : %s' % os.path.abspath(apk))
    print('输出: %s' % os.path.abspath(args.out))

    if os.path.isdir(args.out):
        shutil.rmtree(args.out)
    os.makedirs(args.out)

    count = 0
    with zipfile.ZipFile(apk) as z:
        for info in z.infolist():
            if info.is_dir() or not info.filename.startswith(PREFIX):
                continue
            rel = info.filename[len(PREFIX):]
            dest = os.path.join(args.out, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(info) as src, open(dest, 'wb') as dst:
                shutil.copyfileobj(src, dst)
            count += 1

    print('完成：%d 个文件。' % count)
    return 0 if count else 2


if __name__ == '__main__':
    sys.exit(main())
