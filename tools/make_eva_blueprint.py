#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按参考图生成 EVA 初号机蓝图，使用最终确定的 9 种材质。

尺寸：高度 45 m（和 40.56 m 的朗基努斯枪同一量级），每格 = 45/h 米。

用法：
    python tools\\make_eva_blueprint.py <参考图路径>
输出：
    designs\\EVA-01.armorsandbox.json
    designs\\EVA-01-preview.png
"""

from __future__ import annotations

import base64
import glob
import io
import json
import os
import re
import sys

import numpy as np
from PIL import Image

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(APP, 'site', 'assets')

EVA_HEIGHT_M = 45.0

# (id, 显示名, (r,g,b), 物理参数)
MATS = [
    ('eva_purple_light', 'EVA-01 Purple Light', (0x74, 0x5F, 0x8F),
     'density:2200,youngModulus:15e10,yieldStrength:25e8,tensileStrength:3e9,'
     'compressiveStrength:6e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:900,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_purple', 'EVA-01 Purple', (0x45, 0x37, 0x59),
     'density:2200,youngModulus:15e10,yieldStrength:25e8,tensileStrength:3e9,'
     'compressiveStrength:6e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:900,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_purple_dark', 'EVA-01 Purple Shadow', (0x35, 0x2C, 0x43),
     'density:2200,youngModulus:15e10,yieldStrength:25e8,tensileStrength:3e9,'
     'compressiveStrength:6e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:900,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_green_light', 'EVA-01 Green Light', (0x5E, 0xC5, 0x5F),
     'density:2100,youngModulus:14e10,yieldStrength:22e8,tensileStrength:26e8,'
     'compressiveStrength:5e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:880,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_green', 'EVA-01 Green', (0x3D, 0x8A, 0x3E),
     'density:2100,youngModulus:14e10,yieldStrength:22e8,tensileStrength:26e8,'
     'compressiveStrength:5e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:880,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_green_dark', 'EVA-01 Green Shadow', (0x23, 0x2A, 0x25),
     'density:2100,youngModulus:14e10,yieldStrength:22e8,tensileStrength:26e8,'
     'compressiveStrength:5e9,ductility:.1,weibullModulus:14,friction:.45,damping:.05,'
     'specificHeat:880,thermalConductivity:12,meltingPoint:2600,boilingPoint:3600'),
    ('eva_black', 'EVA-01 Black', (0x0A, 0x0C, 0x0C),
     'density:1100,youngModulus:15e8,yieldStrength:6e7,tensileStrength:3e8,'
     'compressiveStrength:5e8,ductility:.45,weibullModulus:8,friction:.9,damping:.2,'
     'specificHeat:1500,thermalConductivity:.3,meltingPoint:600,boilingPoint:900'),
    ('eva_amber', 'EVA-01 Amber', (0xAD, 0x7C, 0x3D),
     'density:8000,youngModulus:18e10,yieldStrength:2e9,tensileStrength:22e8,'
     'compressiveStrength:6e9,ductility:.2,weibullModulus:10,friction:.4,damping:.08,'
     'specificHeat:600,thermalConductivity:60,meltingPoint:3200,boilingPoint:4800'),
    ('eva_white', 'EVA-01 White', (0xCD, 0xCA, 0xD0),
     'density:2400,youngModulus:20e10,yieldStrength:14e8,tensileStrength:9e8,'
     'compressiveStrength:5e9,ductility:.02,weibullModulus:10,friction:.3,damping:.02,'
     'specificHeat:750,thermalConductivity:8,meltingPoint:2800,boilingPoint:3800'),
]

WHITE_IDX = len(MATS)          # eva_white 是第 9 个，填色时不用
PALETTE = np.array([m[2] for m in MATS], dtype=np.float32)


def ensure_materials() -> None:
    """把缺的材质补进三份材质表，并把颜色强制写成确定的色号。"""
    files = [p for p in glob.glob(os.path.join(SITE, '*.js'))
             if any(k in os.path.basename(p) for k in ('index-', 'sim.worker-', 'bondWorker.web-'))]
    for path in files:
        s = io.open(path, encoding='utf-8').read()
        anchor = re.search(r'([A-Za-z_$][\w$]*)\(\{id:`bedrock`', s)
        if not anchor:
            continue
        helper = anchor.group(1)
        missing = [m for m in MATS if 'id:`%s`' % m[0] not in s]
        if missing:
            start = s.find('({id:`bedrock`', anchor.start())
            end = s.find('})', start) + 2
            block = ''.join(
                ',%s({id:`%s`,name:`%s`,category:`metal`,color:[%d,%d,%d],variation:.03,%s,'
                'description:`EVA 初号机专用材质。`})'
                % (helper, mid, name, c[0], c[1], c[2], extra)
                for mid, name, c, extra in missing)
            s = s[:end] + block + s[end:]
        # 颜色强制对齐
        for mid, _name, c, _extra in MATS:
            pos = s.find('id:`%s`' % mid)
            if pos < 0:
                continue
            cm = re.compile(r'color:\[\d+,\d+,\d+\]').search(s, pos)
            if cm and cm.start() - pos < 500:
                s = s[:cm.start()] + 'color:[%d,%d,%d]' % c + s[cm.end():]
        io.open(path, 'w', encoding='utf-8', newline='').write(s)
        print('%-26s 材质齐备 %d 种' % (os.path.basename(path), len(MATS)))

    sw = os.path.join(APP, 'site', 'sw.js')
    t = io.open(sw, encoding='utf-8').read()
    m = re.search(r"const CACHE = '([^']+)';", t)
    t = t.replace(m.group(0), "const CACHE = 'armor-simulator-v5-eva06';")
    io.open(sw, 'w', encoding='utf-8', newline='').write(t)
    print('cache -> armor-simulator-v5-eva04')


def kmeans(px: np.ndarray, k: int, iters: int = 50) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(5)
    c = px[rng.choice(len(px), k, replace=False)].astype(np.float32)
    for _ in range(iters):
        d = ((px[:, None, :] - c[None, :, :]) ** 2).sum(2)
        lab = d.argmin(1)
        for j in range(k):
            sel = px[lab == j]
            if len(sel):
                c[j] = sel.mean(0)
    return c, lab


def largest_component(mask: np.ndarray) -> np.ndarray:
    """只保留面积最大的连通块（去掉参考图里旁边露出的另一只 EVA）。"""
    from collections import deque
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    best, best_area = None, 0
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
                best_area, best = len(pts), pts
    out = np.zeros_like(mask, dtype=bool)
    for (y, x) in best or []:
        out[y, x] = True
    return out


def convert(src: str) -> int:
    im = Image.open(src).convert('RGB')
    arr = np.asarray(im).astype(np.int16)
    bg = (arr[:, :, 0] >= 238) & (arr[:, :, 1] >= 238) & (arr[:, :, 2] >= 238)
    mask = largest_component(~bg)

    ys, xs = np.where(mask)
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    mask = mask[y0:y1, x0:x1]
    arr = arr[y0:y1, x0:x1]
    h, w = mask.shape

    px = arr[mask].astype(np.float32)
    cents, lab = kmeans(px, 10)
    d = ((cents[:, None, :] - PALETTE[None, :, :]) ** 2).sum(2)
    mat_of_pixel = (d.argmin(1)[lab] + 1).astype(np.int16)

    # 白色并入最近的“有色”材质
    keep = list(range(1, WHITE_IDX))
    keep_pal = PALETTE[[i - 1 for i in keep]]
    white = (mat_of_pixel == WHITE_IDX)
    if white.any():
        dd = ((px[white][:, None, :] - keep_pal[None, :, :]) ** 2).sum(2)
        mat_of_pixel[white] = np.array(keep, dtype=np.int16)[dd.argmin(1)]
        print('白色像素并入主体:', int(white.sum()))

    out = np.zeros((h, w), dtype=np.uint8)
    out.ravel()[np.flatnonzero(mask.ravel())] = mat_of_pixel.astype(np.uint8)

    # ---- 胸口核心处放一小块 AT 力场（免接电、半径放大覆盖全身） ----
    AT_ID = 10
    am = np.where(out == 8)          # 8 = eva_amber，胸口橙色核心
    if len(am[0]):
        keep_y = am[0] < h * 0.45    # 只取胸口那一块，忽略脚踝的橙色点缀
        yy_ = am[0][keep_y] if keep_y.any() else am[0]
        xx_ = am[1][keep_y] if keep_y.any() else am[1]
        cy = int(np.median(yy_))
        cx = int(np.median(xx_))
        half = 4                      # 9x9 格，约 0.63 x 0.63 m
        for yy in range(cy - half, cy + half + 1):
            for xx in range(cx - half, cx + half + 1):
                if 0 <= yy < h and 0 <= xx < w and out[yy, xx] != 0:
                    out[yy, xx] = AT_ID

        # 电源包：电池 + 两条红色导线（左右各一条，和力场块构成回路）
        BAT_ID, WIRE_ID = 11, 12
        by0, by1 = cy + half + 3, cy + half + 7       # 电池 7x4
        bx0, bx1 = cx - 3, cx + 4
        for yy in range(by0, by1):
            for xx in range(bx0, bx1):
                if 0 <= yy < h and 0 <= xx < w:
                    out[yy, xx] = BAT_ID
        # 左导线：力场左下 → 电池左端
        for yy in range(cy + half + 1, by0 + 1):
            for xx in (cx - half, cx - half + 1):
                if 0 <= yy < h and 0 <= xx < w:
                    out[yy, xx] = WIRE_ID
        # 右导线：力场右下 → 电池右端
        for yy in range(cy + half + 1, by0 + 1):
            for xx in (cx + half - 1, cx + half):
                if 0 <= yy < h and 0 <= xx < w:
                    out[yy, xx] = WIRE_ID
        print('AT 力场核心 + 电池供电 placed at', cx, cy)


    cell = EVA_HEIGHT_M / h
    raw = out.tobytes()
    design = {
        'format': 'armor-simulator/designs',
        'version': 1,
        'app': 'Armor Sandbox',
        'exported': '2026-11-28T07:00:00.000Z',
        'designs': [{
            'kind': 'target',
            'materials': {str(i + 1): MATS[i][0] for i in range(len(MATS))} | {'10': 'eva_at_field', '11': 'battery', '12': 'wire_red'},
            'def': {
                'id': 'eva01',
                'name': 'EVA-01',
                'spec': {'kind': 'pixels',
                         'art': {'w': w, 'h': h, 'cell': cell,
                                 'data': {'$bytes': base64.b64encode(raw).decode()}}},
                'anchoring': 'base',
                'description': 'Evangelion Unit-01, traced from the reference art. 45 m tall.',
                'tags': ['mine'],
            },
        }],
    }
    dst = os.path.join(APP, 'designs', 'EVA-01.armorsandbox.json')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with io.open(dst, 'w', encoding='utf-8') as fh:
        json.dump(design, fh, ensure_ascii=False, separators=(',', ':'))

    prev = np.zeros((h, w, 3), dtype=np.uint8)
    for i in range(len(MATS)):
        prev[out == i + 1] = MATS[i][2]
    prev[out == 10] = (255, 150, 60)
    prev[out == 11] = (60, 160, 90)
    prev[out == 12] = (205, 40, 40)
    Image.fromarray(prev).save(os.path.join(APP, 'designs', 'EVA-01-preview.png'))

    print('grid %dx%d  cell=%.5f m  -> %.2f x %.2f m' % (w, h, cell, w * cell, h * cell))
    print('filled cells:', int((out > 0).sum()))
    print('materials used:', sorted(set(out.ravel().tolist())))
    print('written:', dst)
    return 0


if __name__ == '__main__':
    ensure_materials()
    src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('EVA_REF')
    if not src or not os.path.isfile(src):
        print('需要参考图路径', file=sys.stderr)
        sys.exit(1)
    sys.exit(convert(src))
