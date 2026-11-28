#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""加入 EVA 初号机配色的一组材质（只改数据，不动物理逻辑）。

6 种材质：
  eva_purple  初号机紫装甲（主色）
  eva_green   荧光绿（胸口/肩甲/小腿的绿色条纹）
  eva_black   黑色关节与内衬（软一些）
  eva_white   脸罩/手掌的白色装甲
  eva_core    S2 机关 / 核心的橙红色
  eva_eye     眼睛的荧光黄（自发光感）

用法（在 ArmorSandbox-PC 目录里）：
    python tools\\add_eva_materials.py
"""

import glob
import io
import os
import re
import sys

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(APP, 'site', 'assets')

MATS = [
    # id, name, color, extra
    ('eva_purple', 'EVA-01 Purple Armor', [98, 74, 154],
     'density:2600,youngModulus:9e10,yieldStrength:14e8,tensileStrength:18e8,'
     'compressiveStrength:3e9,ductility:.12,weibullModulus:12,friction:.45,damping:.05,'
     'specificHeat:900,thermalConductivity:12,meltingPoint:2200,boilingPoint:3000'),
    ('eva_green', 'EVA-01 Green Trim', [58, 168, 90],
     'density:2500,youngModulus:8e10,yieldStrength:12e8,tensileStrength:16e8,'
     'compressiveStrength:26e8,ductility:.1,weibullModulus:12,friction:.45,damping:.05,'
     'specificHeat:880,thermalConductivity:12,meltingPoint:2200,boilingPoint:3000'),
    ('eva_black', 'EVA-01 Joint Rubber', [32, 32, 38],
     'density:1300,youngModulus:2e9,yieldStrength:8e7,tensileStrength:2.2e8,'
     'compressiveStrength:4e8,ductility:.4,weibullModulus:8,friction:.9,damping:.2,'
     'specificHeat:1500,thermalConductivity:.3,meltingPoint:600,boilingPoint:900'),
    ('eva_white', 'EVA-01 Face Plate', [222, 222, 226],
     'density:3000,youngModulus:1.6e11,yieldStrength:9e8,tensileStrength:7e8,'
     'compressiveStrength:4e9,ductility:.02,weibullModulus:10,friction:.3,damping:.02,'
     'specificHeat:750,thermalConductivity:8,meltingPoint:2400,boilingPoint:3200'),
    ('eva_core', 'EVA-01 Core', [232, 96, 40],
     'density:5200,youngModulus:1.4e11,yieldStrength:1e9,tensileStrength:1.1e9,'
     'compressiveStrength:3e9,ductility:.2,weibullModulus:10,friction:.4,damping:.08,'
     'specificHeat:600,thermalConductivity:60,meltingPoint:2800,boilingPoint:4200'),
    ('eva_eye', 'EVA-01 Eye', [242, 212, 84],
     'density:2000,youngModulus:5e9,yieldStrength:3e8,tensileStrength:3e8,'
     'compressiveStrength:6e8,ductility:.05,weibullModulus:10,friction:.3,damping:.05,'
     'specificHeat:700,thermalConductivity:20,meltingPoint:1800,boilingPoint:2600'),
]


def main() -> int:
    files = [p for p in glob.glob(os.path.join(SITE, '*.js'))
             if any(k in os.path.basename(p) for k in ('index-', 'sim.worker-', 'bondWorker.web-'))]
    if not files:
        print('找不到 site/assets/*.js', file=sys.stderr)
        return 1

    for path in files:
        s = io.open(path, encoding='utf-8').read()
        if 'id:`eva_purple`' in s:
            print('%-26s 已有 eva 材质' % os.path.basename(path))
            continue

        m = re.search(r'([A-Za-z_$][\w$]*)\(\{id:`bedrock`', s)
        if not m:
            print('%-26s 找不到 bedrock 锚点' % os.path.basename(path))
            continue
        helper = m.group(1)

        # bedrock 条目的结尾 "})" 后面接 "]" 或 ","
        start = s.find('({id:`bedrock`', m.start())
        end = s.find('})', start) + 2

        block = ''.join(
            ',%s({id:`%s`,name:`%s`,category:`metal`,color:%s,variation:.05,%s,'
            'description:`EVA 初号机专用材质。`})' % (helper, mid, name, color, extra)
            for mid, name, color, extra in MATS
        )
        s = s[:end] + block + s[end:]
        io.open(path, 'w', encoding='utf-8', newline='').write(s)
        print('%-26s 加入 6 种 eva 材质（helper=%s）' % (os.path.basename(path), helper))

    # 缓存版本 +1
    sw = os.path.join(APP, 'site', 'sw.js')
    t = io.open(sw, encoding='utf-8').read()
    mm = re.search(r"const CACHE = '([^']+)';", t)
    t = t.replace(mm.group(0), "const CACHE = 'armor-simulator-v5-eva01';")
    io.open(sw, 'w', encoding='utf-8', newline='').write(t)
    print('cache -> armor-simulator-v5-eva01')
    return 0


if __name__ == '__main__':
    sys.exit(main())
