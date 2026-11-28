#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把参考图转成 EVA 蓝图（像素画），并补齐明暗用的同族材质。

做三件事：
  1. 往材质表里补 4 种明暗材质（深紫/浅紫/深绿/灰），这样像素画有层次；
  2. 读参考图，抠掉白底、只留主体那一只；
  3. 按像素做颜色聚类，映射到 10 种材质，输出 designs\\EVA-01.armorsandbox.json

用法：
    python tools\\image_to_eva.py  [图片路径]
默认读 ..\\..\\reference-eva01.png 或环境变量 EVA_REF。
"""

from __future__ import annotations

import base64
import glob
import io
import json
import os
import re
import sys
from collections import deque

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(APP, 'site', 'assets')

# 材质顺序即调色板序号 1..N
MATS = [
    ('eva_purple', 'EVA-01 Purple Armor', (98, 74, 154),
     'density:2200,youngModulus:15e10,yieldStrength:25e8,tensileStrength:3e9,'
     'compressiveStrength:6e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:900,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_purple_dark', 'EVA-01 Purple Shadow', (60, 44, 96),
     'density:2200,youngModulus:15e10,yieldStrength:25e8,tensileStrength:3e9,'
     'compressiveStrength:6e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:900,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_purple_light', 'EVA-01 Purple Highlight', (140, 118, 196),
     'density:2200,youngModulus:15e10,yieldStrength:25e8,tensileStrength:3e9,'
     'compressiveStrength:6e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:900,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_green', 'EVA-01 Green Trim', (58, 168, 90),
     'density:2100,youngModulus:14e10,yieldStrength:22e8,tensileStrength:26e8,'
     'compressiveStrength:5e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:880,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_green_dark', 'EVA-01 Green Shadow', (32, 104, 56),
     'density:2100,youngModulus:14e10,yieldStrength:22e8,tensileStrength:26e8,'
     'compressiveStrength:5e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:880,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_black', 'EVA-01 Joint Rubber', (32, 32, 38),
     'density:1100,youngModulus:15e8,yieldStrength:6e7,tensileStrength:3e8,'
     'compressiveStrength:5e8,ductility:.45,weibullModulus:8,friction:.9,damping:.2,'
     'specificHeat:1500,thermalConductivity:.3,meltingPoint:600,boilingPoint:900'),
    ('eva_grey', 'EVA-01 Grey Plate', (110, 110, 122),
     'density:2400,youngModulus:16e10,yieldStrength:15e8,tensileStrength:18e8,'
     'compressiveStrength:5e9,ductility:.08,weibullModulus:10,friction:.4,damping:.03,'
     'specificHeat:800,thermalConductivity:10,meltingPoint:2500,boilingPoint:3400'),
    ('eva_white', 'EVA-01 Face Plate', (222, 222, 226),
     'density:2400,youngModulus:20e10,yieldStrength:14e8,tensileStrength:9e8,'
     'compressiveStrength:5e9,ductility:.02,weibullModulus:10,friction:.3,damping:.02,'
     'specificHeat:750,thermalConductivity:8,meltingPoint:2800,boilingPoint:3800'),
    ('eva_core', 'EVA-01 Core', (232, 96, 40),
     'density:8000,youngModulus:18e10,yieldStrength:2e9,tensileStrength:2.2e9,'
     'compressiveStrength:6e9,ductility:.2,weibullModulus:10,friction:.4,damping:.08,'
     'specificHeat:600,thermalConductivity:60,meltingPoint:3200,boilingPoint:4800'),
    ('eva_eye', 'EVA-01 Eye', (242, 212, 84),
     'density:2000,youngModulus:5e9,yieldStrength:3e8,tensileStrength:3e8,'
     'compressiveStrength:6e8,ductility:.05,weibullModulus:10,friction:.3,damping:.05,'
     'specificHeat:700,thermalConductivity:20,meltingPoint:1800,boilingPoint:2600'),
]

PALETTE = np.array([m[2] for m in MATS], dtype=np.float32)


def add_materials() -> None:
    files = [p for p in glob.glob(os.path.join(SITE, '*.js'))
             if any(k in os.path.basename(p) for k in ('index-', 'sim.worker-', 'bondWorker.web-'))]
    for path in files:
        s = io.open(path, encoding='utf-8').read()
        m = re.search(r'([A-Za-z_$][\w$]*)\(\{id:`bedrock`', s)
        if not m:
            continue
        helper = m.group(1)
        missing = [x for x in MATS if 'id:`%s`' % x[0] not in s]
        if not missing:
            print('%-26s 材质齐全' % os.path.basename(path))
            continue
        start = s.find('({id:`bedrock`', m.start())
        end = s.find('})', start) + 2
        block = ''.join(
            ',%s({id:`%s`,name:`%s`,category:`metal`,color:[%d,%d,%d],variation:.03,%s,'
            'description:`EVA 初号机专用材质。`})'
            % (helper, mid, name, c[0], c[1], c[2], extra)
            for mid, name, c, extra in missing
        )
        s = s[:end] + block + s[end:]
        io.open(path, 'w', encoding='utf-8', newline='').write(s)
        print('%-26s 补 %d 种材质' % (os.path.basename(path), len(missing)))

    sw = os.path.join(APP, 'site', 'sw.js')
    t = io.open(sw, encoding='utf-8').read()
    mm = re.search(r"const CACHE = '([^']+)';", t)
    t = t.replace(mm.group(0), "const CACHE = 'armor-simulator-v5-eva03';")
    io.open(sw, 'w', encoding='utf-8', newline='').write(t)
    print('cache -> armor-simulator-v5-eva03')


def update_material_colors(colors: dict) -> None:
    """把材质表里对应材质的 color 改成图片里的实际平均色。"""
    files = [p for p in glob.glob(os.path.join(SITE, '*.js'))
             if any(k in os.path.basename(p) for k in ('index-', 'sim.worker-', 'bondWorker.web-'))]
    for path in files:
        s = io.open(path, encoding='utf-8').read()
        changed = False
        for idx, rgb in colors.items():
            mid = MATS[idx - 1][0]
            pos = s.find('id:`%s`' % mid)
            if pos < 0:
                continue
            cm = re.compile(r'color:\[\d+,\d+,\d+\]').search(s, pos)
            if not cm or cm.start() - pos > 400:
                continue
            new = 'color:[%d,%d,%d]' % rgb
            if s[cm.start():cm.end()] != new:
                s = s[:cm.start()] + new + s[cm.end():]
                changed = True
        if changed:
            io.open(path, 'w', encoding='utf-8', newline='').write(s)
            print('%-26s 更新材质颜色 %d 个' % (os.path.basename(path), len(colors)))


def largest_component(mask: np.ndarray) -> np.ndarray:
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    best = None
    best_area = 0
    for sy in range(h):
        for sx in range(w):
            if not mask[sy, sx] or seen[sy, sx]:
                continue
            q = deque([(sy, sx)])
            seen[sy, sx] = True
            pts = []
            while q:
                y, x = q.popleft()
                pts.append((y, x))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            if len(pts) > best_area:
                best_area = len(pts)
                best = pts
    out = np.zeros_like(mask, dtype=bool)
    for (y, x) in best or []:
        out[y, x] = True
    return out


def kmeans(px: np.ndarray, k: int, iters: int = 40) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(7)
    idx = rng.choice(len(px), k, replace=False)
    c = px[idx].astype(np.float32)
    for _ in range(iters):
        d = ((px[:, None, :] - c[None, :, :]) ** 2).sum(2)
        lab = d.argmin(1)
        for j in range(k):
            sel = px[lab == j]
            if len(sel):
                c[j] = sel.mean(0)
    return c, lab


def convert(src: str) -> int:
    im = Image.open(src).convert('RGB')
    arr = np.asarray(im).astype(np.int16)
    near_white = (arr[:, :, 0] >= 238) & (arr[:, :, 1] >= 238) & (arr[:, :, 2] >= 238)
    mask = ~near_white
    mask = largest_component(mask)

    ys, xs = np.where(mask)
    if len(ys) == 0:
        print('没有找到主体', file=sys.stderr)
        return 1
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    mask = mask[y0:y1, x0:x1]
    arr = arr[y0:y1, x0:x1]
    h, w = mask.shape

    px = arr[mask].astype(np.float32)
    cents, lab = kmeans(px, len(MATS))
    # 每个聚类 → 最接近的材质
    d = ((cents[:, None, :] - PALETTE[None, :, :]) ** 2).sum(2)
    cluster_to_mat = d.argmin(1)
    mat_of_pixel = (cluster_to_mat[lab] + 1).astype(np.int16)

    # ---- 去掉白色/浅灰：把这些像素并入最近的“有色”材质 ----
    keep = []
    for i, (mid, name, rgb, _extra) in enumerate(MATS):
        r, g, b = rgb
        mx, mn = max(rgb), min(rgb)
        sat = 0 if mx == 0 else (mx - mn) / mx
        bright = mx / 255.0
        is_white = sat < 0.16 and bright > 0.55
        if not is_white:
            keep.append(i + 1)
    if not keep:
        keep = list(range(1, len(MATS) + 1))
    keep_pal = np.array([MATS[i - 1][2] for i in keep], dtype=np.float32)
    white_mask = np.isin(mat_of_pixel, [i for i in range(1, len(MATS) + 1) if i not in keep])
    if white_mask.any():
        src = px[white_mask]
        dd = ((src[:, None, :] - keep_pal[None, :, :]) ** 2).sum(2)
        mat_of_pixel[white_mask] = np.array(keep, dtype=np.int16)[dd.argmin(1)]
        print('白色/浅灰像素并入主体:', int(white_mask.sum()))

    out = np.zeros((h, w), dtype=np.uint8)
    out.ravel()[np.flatnonzero(mask.ravel())] = mat_of_pixel.astype(np.uint8)

    # 用图片里的真实平均色反写材质颜色，保证游戏里显示的颜色和原图一致
    mean_colors = {}
    for mi in range(1, len(MATS) + 1):
        sel = px[mat_of_pixel == mi]
        if len(sel):
            mean_colors[mi] = tuple(int(round(v)) for v in sel.mean(0))
    update_material_colors(mean_colors)
    for idx, rgb in mean_colors.items():
        MATS[idx - 1] = (MATS[idx - 1][0], MATS[idx - 1][1], rgb, MATS[idx - 1][3])

    # 轻微清理：把 4 邻域全不同色的孤立点并到邻居颜色
    src_grid = out.copy()
    n_same = np.zeros(out.shape, dtype=np.int16)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        n_same += (np.roll(src_grid, (dy, dx), (0, 1)) == src_grid)
    lonely = (src_grid > 0) & (n_same == 0)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nb = np.roll(src_grid, (dy, dx), (0, 1))
        fill = lonely & (out == src_grid) & (nb > 0)
        out[fill] = nb[fill]

    # 输出
    os.makedirs(os.path.join(APP, 'designs'), exist_ok=True)
    raw = out.tobytes()
    b64 = base64.b64encode(raw).decode()
    design = {
        'format': 'armor-simulator/designs',
        'version': 1,
        'app': 'Armor Sandbox',
        'exported': '2026-11-28T06:00:00.000Z',
        'designs': [{
            'kind': 'target',
            'materials': {str(i + 1): MATS[i][0] for i in range(len(MATS))},
            'def': {
                'id': 'eva01',
                'name': 'EVA-01',
                'spec': {'kind': 'pixels', 'art': {'w': w, 'h': h, 'cell': 0.008,
                                                   'data': {'$bytes': b64}}},
                'anchoring': 'base',
                'description': 'Evangelion Unit-01, traced from the reference art.',
                'tags': ['mine'],
            },
        }],
    }
    dst = os.path.join(APP, 'designs', 'EVA-01.armorsandbox.json')
    with io.open(dst, 'w', encoding='utf-8') as fh:
        json.dump(design, fh, ensure_ascii=False, separators=(',', ':'))

    # 预览
    prev = np.zeros((h, w, 3), dtype=np.uint8)
    for i in range(len(MATS)):
        prev[out == i + 1] = MATS[i][2]
    prev_path = os.path.join(APP, 'designs', 'EVA-01-preview.png')
    Image.fromarray(prev).save(prev_path)
    print('preview:', prev_path)

    print('grid %dx%d  (%.2f x %.2f m)' % (w, h, w * 0.008, h * 0.008))
    print('filled cells:', int((out > 0).sum()))
    print('written:', dst)
    return 0


if __name__ == '__main__':
    add_materials()
    src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('EVA_REF')
    if not src or not os.path.isfile(src):
        print('需要参考图路径', file=sys.stderr)
        sys.exit(1)
    sys.exit(convert(src))
