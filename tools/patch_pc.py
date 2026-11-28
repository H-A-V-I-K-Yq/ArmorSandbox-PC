#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""让 APK 里的网页版能够在电脑浏览器里运行（一次性小补丁，可重复执行）。

背景：这个 APK 是 Play 商店版本（assets/public/build-flavor.txt 里写着 `store`）。
它的网页代码里有一道判断——只有在“安卓原生外壳 + https://localhost”里才显示游戏，
否则只显示一张“请在应用中游玩，PC 版即将登陆 Steam”的提示卡。也就是说这份副本
本来就不打算脱离手机 App 单独运行。

我们只是把这道环境判断（压缩后叫 Dz()）改成“永远认为环境合格”。其余代码、素材、
物理引擎、存档格式全部保持原样，游戏内的完整版购买入口仍然是走 Google Play 的原逻辑，
没有任何破解/解锁行为。

补丁内容（唯一的改动）：
    function Dz(){try{return!(C.isNativePlatform()&&Oz(...))}catch{return!0}}
 -> function Dz(){return!1}
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
SITE_DIR = os.path.join(APP_DIR, 'site')

GATE_RE = re.compile(
    r'function Dz\(\)\{try\{return!\(C\.isNativePlatform\(\)&&Oz\(C\.getPlatform\(\),'
    r'location\.protocol,location\.host\)\)\}catch\{return!0\}\}'
)
PATCHED_RE = re.compile(r'function Dz\(\)\{return!1\}')
REPLACEMENT = 'function Dz(){return!1}'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default=SITE_DIR)
    ap.add_argument('--check', action='store_true', help='只检查，不写入')
    args = ap.parse_args()

    targets = glob.glob(os.path.join(args.site, 'assets', 'index-*.js'))
    if not targets:
        print('没找到 site/assets/index-*.js，先用 tools/extract.py 从 APK 提取。', file=sys.stderr)
        return 1

    rc = 0
    for path in targets:
        with open(path, encoding='utf-8') as fh:
            src = fh.read()
        if PATCHED_RE.search(src):
            print('已打过补丁：%s' % os.path.relpath(path, APP_DIR))
            continue
        new, n = GATE_RE.subn(REPLACEMENT, src, count=1)
        if n != 1:
            print('找不到预期的那段环境判断，可能 APK 版本不同：%s' % path, file=sys.stderr)
            rc = 2
            continue
        if args.check:
            print('需要打补丁：%s' % os.path.relpath(path, APP_DIR))
            continue
        with open(path, 'w', encoding='utf-8', newline='') as fh:
            fh.write(new)
        print('已打补丁：%s' % os.path.relpath(path, APP_DIR))
        rc = 0
    return rc


if __name__ == '__main__':
    sys.exit(main())
