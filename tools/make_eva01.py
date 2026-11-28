#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 EVA 初号机蓝图（armor-simulator/designs v1，kind=target）。

输出：
  designs\\EVA-01.armorsandbox.json   游戏里 建造 → 打开文件 直接导入
  designs\\EVA-01.png                 预览图

画布：96 x 240 格，每格 20 mm → 1.92 m 宽、4.80 m 高（细长比例，接近参考图）。
配色：
  1 purple  2 green  3 black  4 white  5 core(橙)  6 eye(黄绿)
"""

from __future__ import annotations

import base64
import io
import json
import os

W, H = 96, 240
CELL = 0.02

PURPLE, GREEN, BLACK, WHITE, CORE, EYE = 1, 2, 3, 4, 5, 6
MID = W / 2.0

grid = [[0] * W for _ in range(H)]


def rect(x0, y0, x1, y1, m):
    for y in range(max(0, int(y0)), min(H, int(y1))):
        for x in range(max(0, int(x0)), min(W, int(x1))):
            grid[y][x] = m


def poly(points, m):
    ys = [p[1] for p in points]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        xs = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if y1 == y2:
                continue
            if min(y1, y2) <= y + 0.5 < max(y1, y2):
                t = (y + 0.5 - y1) / (y2 - y1)
                xs.append(x1 + (x2 - x1) * t)
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            for x in range(max(0, int(xs[i] + 0.5)), min(W, int(xs[i + 1] + 0.5) + 1)):
                grid[y][x] = m


def sym(points, m):
    poly(points, m)
    poly([(W - x, y) for (x, y) in points], m)


def sym_rect(x0, y0, x1, y1, m):
    rect(x0, y0, x1, y1, m)
    rect(W - x1, y0, W - x0, y1, m)


# ---------- 肩鳍：黑色主体 + 绿色外缘，高过头顶 ----------
sym([(6, 18), (30, 34), (30, 78), (10, 84), (6, 60)], BLACK)
sym([(6, 18), (12, 22), (12, 62), (8, 74)], GREEN)
sym([(10, 36), (26, 44), (26, 56), (10, 50)], GREEN)

# ---------- 头：小、前倾、单角 ----------
sym([(36, 60), (44, 52), (60, 52), (60, 76), (38, 78)], PURPLE)   # 头盔
poly([(36, 52), (30, 30), (36, 30), (44, 52)], PURPLE)            # 左角（向前上方）
poly([(32, 34), (35, 32), (40, 52), (37, 54)], GREEN)             # 角上的绿纹
poly([(40, 58), (56, 58), (54, 74), (42, 74)], WHITE)             # 面罩
rect(43, 62, 48, 66, EYE)                                          # 左眼
rect(50, 62, 56, 66, EYE)                                          # 右眼
rect(44, 69, 54, 73, BLACK)                                        # 口部
sym_rect(58, 58, 62, 74, GREEN)                                    # 颊甲

# ---------- 脖子 & 胸口 ----------
rect(42, 74, 54, 82, BLACK)
poly([(37, 82), (59, 82), (62, 100), (59, 122), (37, 122), (34, 100)], PURPLE)
poly([(41, 85), (55, 85), (52, 99), (44, 99)], GREEN)              # 胸口绿板
rect(44, 87, 52, 95, CORE)                                          # 橙色核心
sym([(35, 96), (40, 104), (40, 118), (34, 110)], GREEN)            # 侧面绿条

# ---------- 腰 ----------
poly([(38, 124), (58, 124), (56, 140), (40, 140)], BLACK)
sym_rect(40, 126, 44, 138, PURPLE)

# ---------- 手臂 ----------
sym([(22, 84), (34, 88), (32, 126), (20, 120)], PURPLE)            # 上臂
sym([(22, 104), (33, 108), (32, 114), (21, 110)], GREEN)           # 上臂绿环
sym_rect(18, 126, 32, 134, BLACK)                                  # 肘
sym([(18, 134), (33, 134), (33, 168), (17, 168)], PURPLE)          # 前臂
sym([(18, 150), (33, 150), (33, 158), (18, 158)], GREEN)           # 前臂绿环
sym_rect(16, 168, 32, 182, WHITE)                                  # 手

# ---------- 腿（两腿之间留 6 格空隙） ----------
sym([(37, 138), (45, 138), (44, 184), (36, 184)], PURPLE)          # 大腿
sym([(37, 148), (44, 148), (44, 156), (37, 156)], GREEN)
sym_rect(35, 184, 45, 196, BLACK)                                  # 膝
sym([(35, 188), (45, 188), (46, 194), (34, 194)], GREEN)           # 膝甲
sym([(34, 196), (46, 196), (47, 222), (33, 222)], PURPLE)          # 小腿
sym_rect(33, 208, 47, 214, GREEN)                                  # 小腿绿纹
sym_rect(33, 222, 47, 228, BLACK)                                  # 踝
sym([(27, 228), (47, 228), (48, 238), (25, 238)], PURPLE)          # 脚
sym_rect(25, 235, 48, 238, GREEN)                                  # 脚趾绿

# ---------- 描边（只描外轮廓） ----------
base = [row[:] for row in grid]
for y in range(H):
    for x in range(W):
        if base[y][x] == 0:
            continue
        edge = False
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < W and 0 <= ny < H) or base[ny][nx] == 0:
                edge = True
                break
        if edge and base[y][x] not in (BLACK, EYE, CORE):
            grid[y][x] = BLACK

# ---------- 输出 ----------
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(APP, 'designs')
os.makedirs(OUT, exist_ok=True)

raw = bytes(grid[y][x] for y in range(H) for x in range(W))
b64 = base64.b64encode(raw).decode()

design = {
    'format': 'armor-simulator/designs',
    'version': 1,
    'app': 'Armor Sandbox',
    'exported': '2026-11-28T05:30:00.000Z',
    'designs': [{
        'kind': 'target',
        'materials': {
            '1': 'eva_purple', '2': 'eva_green', '3': 'eva_black',
            '4': 'eva_white', '5': 'eva_core', '6': 'eva_eye',
        },
        'def': {
            'id': 'eva01',
            'name': 'EVA-01',
            'spec': {'kind': 'pixels', 'art': {'w': W, 'h': H, 'cell': CELL, 'data': {'$bytes': b64}}},
            'anchoring': 'base',
            'description': 'Evangelion Unit-01.',
            'tags': ['mine'],
        },
    }],
}

path = os.path.join(OUT, 'EVA-01.armorsandbox.json')
with io.open(path, 'w', encoding='utf-8') as fh:
    json.dump(design, fh, ensure_ascii=False, separators=(',', ':'))
# 旧名字的文件留着容易混淆，删掉
old = os.path.join(OUT, 'EVA-01.json')
if os.path.isfile(old):
    os.remove(old)

try:
    from PIL import Image
    pal = {0: (10, 12, 18), PURPLE: (98, 74, 154), GREEN: (58, 168, 90), BLACK: (30, 30, 36),
           WHITE: (222, 222, 226), CORE: (232, 96, 40), EYE: (242, 212, 84)}
    img = Image.new('RGB', (W, H))
    img.putdata([pal[grid[y][x]] for y in range(H) for x in range(W)])
    img.resize((W * 4, H * 4), Image.NEAREST).save(os.path.join(OUT, 'EVA-01.png'))
except Exception as exc:
    print('preview failed:', exc)

print('written:', path)
print('%.2f x %.2f m, %d x %d cells' % (W * CELL, H * CELL, W, H))
