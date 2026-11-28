#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""加入 AT 力场材质（基于原版 field_generator 的 electric:{kind:'field'} 机制）。

两款：
  eva_at_field       接电的力场泡（橙色、半透明），通电压住外面一切
  eva_at_field_hard  常开、不可破坏、不可推动的力场壁（不用接电，画成墙即可）

用法（在 ArmorSandbox-PC 目录里）：
    python tools\\add_at_field.py
"""

import glob
import io
import os
import re
import sys

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(APP, 'site', 'assets')

MATS = [
    (
        'eva_at_field',
        'AT Field',
        '[255,150,60]',
        'alpha:.5,variation:.03,density:1200,youngModulus:2e11,yieldStrength:1e9,'
        'tensileStrength:12e8,compressiveStrength:3e9,ductility:.08,weibullModulus:12,'
        'specificHeat:800,thermalConductivity:5,meltingPoint:1e5,boilingPoint:2e5,'
        "electric:{kind:`field`,resistance:.35}",
        'A barrier of the soul. Wire it to a battery or a high-voltage generator and it '
        'raises an orange wall of light: shells, blasts, beams and debris stop at its face '
        'while it has power. Draw it bigger and the field reaches further.',
    ),
    (
        'eva_at_field_hard',
        'AT Field (absolute)',
        '[255,170,90]',
        'alpha:.35,variation:.03,density:1200,youngModulus:3e11,yieldStrength:25e8,'
        'tensileStrength:3e9,compressiveStrength:8e9,ductility:.06,weibullModulus:16,'
        'specificHeat:800,thermalConductivity:5,meltingPoint:1e5,boilingPoint:2e5,'
        'indestructible:!0,kinematic:!0',
        'The AT field held at full strength: it needs no power, it is never broken and '
        'nothing moves it. Paint it as a wall and everything stops against it.',
    ),
]


def main() -> int:
    files = [p for p in glob.glob(os.path.join(SITE, '*.js'))
             if any(k in os.path.basename(p) for k in ('index-', 'sim.worker-', 'bondWorker.web-'))]
    if not files:
        print('找不到 site/assets/*.js', file=sys.stderr)
        return 1

    for path in files:
        s = io.open(path, encoding='utf-8').read()
        missing = [m for m in MATS if 'id:`%s`' % m[0] not in s]
        if not missing:
            print('%-26s 已有 AT 力场材质' % os.path.basename(path))
            continue
        anchor = re.search(r'([A-Za-z_$][\w$]*)\(\{id:`bedrock`', s)
        if not anchor:
            print('%-26s 找不到锚点' % os.path.basename(path))
            continue
        helper = anchor.group(1)
        start = s.find('({id:`bedrock`', anchor.start())
        end = s.find('})', start) + 2
        block = ''
        for mid, name, color, extra, desc in missing:
            block += (',%s({id:`%s`,name:`%s`,category:`scifi`,color:%s,%s,'
                      'description:`%s`})' % (helper, mid, name, color, extra, desc))
        s = s[:end] + block + s[end:]
        io.open(path, 'w', encoding='utf-8', newline='').write(s)
        print('%-26s 加入 %d 款 AT 力场' % (os.path.basename(path), len(missing)))

    sw = os.path.join(APP, 'site', 'sw.js')
    t = io.open(sw, encoding='utf-8').read()
    m = re.search(r"const CACHE = '([^']+)';", t)
    t = t.replace(m.group(0), "const CACHE = 'armor-simulator-v5-atfield';")
    io.open(sw, 'w', encoding='utf-8', newline='').write(t)
    print('cache -> armor-simulator-v5-atfield')
    return 0


if __name__ == '__main__':
    sys.exit(main())
