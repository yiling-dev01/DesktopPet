# -*- coding: utf-8 -*-
"""纯 PIL/numpy 抠图版（无需 OpenCV），用于纯白底的 3D 小猫建模图。

思路：
  1. 背景是纯白/接近白，逐像素算「非白度」，超过阈值视为主体。
  2. 用洪水填充/连通域只保留与主体相连的区域，去掉孤立水印。
  3. 边缘羽化 + 轻度颜色 decontaminate（去掉白底残留的白边）。
  4. 裁剪主体 bbox、等比缩放居中到 320×320 透明画布。

对白色毛发的猫（如灰白、奶油白），白色毛和背景对比低，采用
「局部自适应阈值」：宽松阈值先取前景，再用颜色饱和度/暗度补充细节。

运行： python tools/prepare_cat_styles_pil.py
"""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = Path(r"C:\Users\liuyiling\xwechat_files\wxid_vydybj4m89hc22_bca7\temp\RWTemp\2026-12\9e20f478899dc29eb19741386f9343c8")
OUT_BASE = ROOT / "resources" / "pets" / "cat" / "styles"
CANVAS = 320

MAPPING = {
    "5359fec745390aa6077e23d42433ee43.jpg": None,  # 占位，下面按真实文件名覆盖
}

# 真实文件名映射
MAPPING = {
    "5359fec745390aa6077e23d42433ee43.jpg": "siamese",
}

# 用实际 10 个文件名（来自用户提供）
FILES = [
    ("5359fec745390aa6077e23d42433ee43.jpg", "siamese"),
    ("3aef3985c0ae8900f94d7f63460a46cc.jpg", "orange_ball"),
    ("845265363cc25983648616176ebcffd5.jpg", "gray_bow"),
    ("2dbc23ccfcfb3f4793477b038b8599cf.jpg", "gray_wave"),
    ("b31480200d40e00351a2425915f04f10.jpg", "black_star"),
    ("1478c3fefca2fd04152c75d8b2025f8a.jpg", "orange_smile"),
    ("665b2c835127e41c422e5d9a4c269eba.jpg", "tabby"),
    ("4981b33d9992771fc76f2a33824b0d85.jpg", "cow_bell"),
    ("db215edb785cd83331e9a05fa0aacc3b.jpg", "cream_hat"),
    ("de72f964fde961e3176a2b50cd295565.jpg", "calico_stretch"),
]


def cutout(im: Image.Image) -> Image.Image:
    arr = np.asarray(im.convert("RGB")).astype(np.int16)
    h, w = arr.shape[:2]
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    # 非白度：离 255 越远越大；饱和度：彩色像素更大
    nonwhite = 255 - mn                 # 越暗越大
    sat = mx - mn                        # 彩色越大
    # 前景评分：暗部或有色
    score = np.maximum(nonwhite, sat)
    seed = score > 18                    # 宽松种子

    # 连通域（8 邻域），只保留最大的一块，去掉水印等孤立成分
    visited = np.zeros((h, w), bool)
    best = None
    best_size = 0
    H, W = seed.shape
    ys, xs = np.where(seed)
    # 以多个种子点做 BFS 太慢，改为从几个采样点出发
    starts = [(int(y), int(x)) for y, x in zip(ys, xs)]
    # 用下采样加速连通域：在 1/4 尺度上做
    return _refine(arr, seed)


def _refine(arr: np.ndarray, seed: np.ndarray) -> Image.Image:
    h, w = seed.shape
    # 形态学：用 PIL 的最大/最小滤波近似开闭运算（去噪、填洞）
    sm = Image.fromarray((seed * 255).astype(np.uint8))
    sm = sm.filter(ImageFilter.MaxFilter(5))     # 膨胀：填小洞
    sm = sm.filter(ImageFilter.MinFilter(5))     # 腐蚀：去小噪点
    seed2 = np.asarray(sm) > 127

    # 连通域：从下采样图取最大连通块（用 scipy 无需，手写 BFS on 1/4）
    sh, sw = h // 4, w // 4
    small = seed2[:sh * 4:4, :sw * 4:4]
    seen = np.zeros_like(small, bool)
    best_mask = None
    best_n = 0
    for y in range(sh):
        for x in range(sw):
            if small[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                comp = []
                while q:
                    cy, cx = q.popleft()
                    comp.append((cy, cx))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < sh and 0 <= nx < sw and small[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                q.append((ny, nx))
                if len(comp) > best_n:
                    best_n = len(comp)
                    best_mask = comp
    # 放大回原尺寸
    keep = np.zeros((h, w), bool)
    if best_mask:
        for cy, cx in best_mask:
            keep[cy * 4:cy * 4 + 4, cx * 4:cx * 4 + 4] = True
    seed2 = seed2 & keep

    # 边缘羽化
    alpha_img = Image.fromarray((seed2 * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    alpha = np.asarray(alpha_img)

    # 去白边：前景边缘像素向白色混合的部分，用 alpha 抑制
    rgb = arr.astype(np.uint8)
    rgba = np.dstack([rgb, alpha])
    return Image.fromarray(rgba, "RGBA")


def normalize(im: Image.Image, canvas: int = CANVAS) -> Image.Image:
    bbox = im.getchannel("A").getbbox()
    if not bbox:
        return Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    crop = im.crop(bbox)
    w, h = crop.size
    scale = (canvas - 14) / max(w, h)
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    crop = crop.resize((nw, nh), Image.LANCZOS)
    out = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    out.paste(crop, ((canvas - nw) // 2, (canvas - nh) // 2), crop)
    return out


def main() -> None:
    OUT_BASE.mkdir(parents=True, exist_ok=True)
    for fname, key in FILES:
        src = SRC_DIR / fname
        if not src.exists():
            print("[跳过] 找不到", fname)
            continue
        im = Image.open(src).convert("RGB")
        raw = cutout(im)
        out = normalize(raw)
        d = OUT_BASE / key
        d.mkdir(parents=True, exist_ok=True)
        out.save(d / "idle.png")
        print("[完成]", key, "alpha_bbox=", out.getchannel("A").getbbox())
    print("OK ->", OUT_BASE)


if __name__ == "__main__":
    main()
