#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""加入新材质 Longinus（以斯大林合金 Stalinium 为基础，外观不变，属性改为绝对刚性）。

改什么：
  1. site/assets/index-*.js          —— 主界面的材质表
  2. site/assets/sim.worker-*.js     —— 物理引擎（Worker）里那份同样的材质表
  3. site/assets/bondWorker.web-*.js —— 断裂/键合 Worker 里的第三份
  4. site/sw.js                      —— 把缓存版本号 +1，否则 Service Worker 会继续用旧缓存

新材质字段（相对 Stalinium 只改这些）：
  youngModulus / yieldStrength / tensileStrength / compressiveStrength  → 1e12
  ductility        → 0        （不产生塑性流动，也就是不弯、不塌）
  weibullModulus   → 1e6      （没有瑕疵分布，不会从某个薄弱点裂开）
  meltingPoint     → 1e5 K    （撞不化、烧不化）
  boilingPoint     → 2e5 K
  vaporizationHeat → 2e9
  indestructible   → true     （引擎自带的“不破坏、不推动”标记，Bedrock 用的就是它）
颜色 [182,22,30] 与 variation .05 和 Stalinium 完全一致，所以外观一模一样。

用法（在 ArmorSandbox-PC 目录里）：
    python tools\\add_longinus.py          # 打补丁
    python tools\\add_longinus.py --check  # 只检查是否已经打过
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
SITE = os.path.join(APP_DIR, 'site')

ID = 'longinus'
NEW_ENTRY = (
    '(%s'  # 占位：helper 名字
)

ENTRY_BODY = (
    "({id:`longinus`,name:`Longinus`,color:[182,22,30],variation:.05,density:2e4,"
    "youngModulus:1e12,yieldStrength:1e12,tensileStrength:1e12,compressiveStrength:1e12,"
    "ductility:0,weibullModulus:1e6,crackSpeed:1500,friction:.2,damping:.25,"
    "specificHeat:2500,thermalConductivity:45,meltingPoint:1e5,boilingPoint:2e5,"
    "vaporizationHeat:2e9,indestructible:!0,"
    "description:`以斯大林合金为底料调制的绝对刚性材料："
    "无论撞击多猛烈，都不弯曲、不形变、不断裂、不熔化。`})"
)


def patch_js(path: str, check: bool) -> str:
    name = os.path.basename(path)
    with open(path, encoding='utf-8') as fh:
        src = fh.read()

    if 'id:`%s`' % ID in src:
        return 'already patched'
    if 'id:`stalinium`' not in src:
        return 'no stalinium table (skipped)'

    m = re.search(r'([A-Za-z_$][\w$]*)\(\{id:`stalinium`', src)
    if not m:
        return 'stalinium entry pattern not found'

    helper = m.group(1)
    start = m.start(1)
    end = src.find('})', m.end())
    if end < 0:
        return 'end of stalinium entry not found'
    end += 2  # past "})"

    entry = helper + ENTRY_BODY
    if check:
        return 'needs patch (helper=%s)' % helper

    new_src = src[:end] + ',' + entry + src[end:]
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(new_src)
    return 'patched (helper=%s, +%d bytes)' % (helper, len(new_src) - len(src))


def bump_sw(path: str, check: bool) -> str:
    with open(path, encoding='utf-8') as fh:
        src = fh.read()
    m = re.search(r"const CACHE = '([^']+)';", src)
    if not m:
        return 'cache constant not found'
    if m.group(1).endswith('-longinus'):
        return 'already patched'
    if check:
        return 'needs patch (cache=%s)' % m.group(1)
    new_name = m.group(1) + '-longinus'
    src = src.replace(m.group(0), "const CACHE = '%s';" % new_name)
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(src)
    return 'patched (cache %s -> %s)' % (m.group(1), new_name)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()

    targets = []
    for pat in ('index-*.js', 'sim.worker-*.js', 'bondWorker.web-*.js'):
        targets += sorted(glob.glob(os.path.join(SITE, 'assets', pat)))
    if not targets:
        print('找不到 site/assets/*.js，先确认路径。', file=sys.stderr)
        return 1

    rc = 0
    for path in targets:
        msg = patch_js(path, args.check)
        print('%-28s %s' % (os.path.basename(path), msg))
        if msg.startswith(('no stalinium', 'stalinium entry pattern', 'end of')):
            rc = 2

    sw = os.path.join(SITE, 'sw.js')
    if os.path.isfile(sw):
        msg = bump_sw(sw, args.check)
        print('%-28s %s' % ('sw.js', msg))
        if 'not found' in msg:
            rc = 2
    return rc


if __name__ == '__main__':
    sys.exit(main())
