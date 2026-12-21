# -*- coding: utf-8 -*-
"""资源加载与图层合成。

设计要点：宠物基础帧、服装层、场景层都是同尺寸透明 PNG，用 QPainter
按固定顺序叠加，因此换装可以「任意单独或组合切换」，不需要为每个组合出图。
所有图片带缓存，缺失时自动回退，极端情况下用程序绘制兜底，保证应用始终可运行。
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QPixmap, QRadialGradient, QTransform

from .config import ASSET_SIZE, OUTFITS_DIR, PETS_DIR, SCENES_DIR

# 服装叠加顺序：先身上、再脖子、最后头顶（后画的盖在上面）
OUTFIT_DRAW_ORDER = ["hoodie", "overalls", "jacket", "scarf", "graduation", "birthday_hat"]
FRAMES = ("idle", "blink", "happy", "hungry", "shy", "play")


def _fallback_pet(species: str) -> QPixmap:
    """资源文件全部缺失时的程序化兜底：画一只软软的渐变团子。"""
    s = ASSET_SIZE
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QRadialGradient(s * 0.42, s * 0.35, s * 0.08, s * 0.5, s * 0.55, s * 0.42)
    if species == "cat":
        g.setColorAt(0, QColor("#FFE8C6")); g.setColorAt(1, QColor("#EFAF76"))
    else:
        g.setColorAt(0, QColor("#FFF6E6")); g.setColorAt(1, QColor("#E0BE93"))
    p.setBrush(g); p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(s * 0.22, s * 0.14, s * 0.56, s * 0.56))
    p.drawEllipse(QRectF(s * 0.28, s * 0.5, s * 0.44, s * 0.38))
    p.setBrush(QColor("#4B3A38"))
    p.drawEllipse(QRectF(s * 0.36, s * 0.33, s * 0.07, s * 0.09))
    p.drawEllipse(QRectF(s * 0.57, s * 0.33, s * 0.07, s * 0.09))
    p.end()
    return pm


class AssetBank:
    """QPixmap 缓存 + 合成器。"""

    def __init__(self) -> None:
        self._cache: dict[str, QPixmap] = {}

    def _load(self, path) -> QPixmap | None:
        key = str(path)
        if key not in self._cache:
            pm = QPixmap(key)
            self._cache[key] = pm if not pm.isNull() else QPixmap()
        pm = self._cache[key]
        return pm if not pm.isNull() else None

    def frame(self, species: str, frame: str, style: str = "classic") -> QPixmap:
        """取宠物帧；小猫造型优先用造型目录，缺帧回退到造型 idle，再回退经典帧。"""
        if species == "cat" and style and style != "classic":
            # 造型图：resources/pets/cat/styles/<style>/<frame>.png
            for name in (frame, "idle"):
                pm = self._load(PETS_DIR / "cat" / "styles" / style / f"{name}.png")
                if pm:
                    return pm
        # 经典帧（含小狗）
        for name in (frame, "idle"):
            pm = self._load(PETS_DIR / species / f"{name}.png")
            if pm:
                return pm
        key = f"@fallback/{species}"
        if key not in self._cache:
            self._cache[key] = _fallback_pet(species)
        return self._cache[key]

    def outfit(self, key: str) -> QPixmap | None:
        return self._load(OUTFITS_DIR / f"{key}.png")

    def scene(self, key: str) -> QPixmap | None:
        if key == "none":
            return None
        return self._load(SCENES_DIR / f"{key}.png")

    def compose(
        self,
        species: str,
        frame: str,
        outfits: list[str],
        scene: str = "none",
        *,
        style: str = "classic",
        rotation: float = 0.0,
        scale: float = 1.0,
        sy: float = 1.0,
        dx: float = 0.0,
        dy: float = 0.0,
        dirty: bool = False,
        flip: bool = False,
    ) -> QPixmap:
        """合成一帧画面。rotation/scale/dx/dy 用于摇头、摇尾、抬爪等轻微动画；
        flip=True 时水平镜像整只宠物（含服装），用于散步时切换左右朝向。"""
        s = ASSET_SIZE
        out = QPixmap(s, s)
        out.fill(Qt.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        # 1) 场景背景（不参与宠物变换，保持静止）
        bg = self.scene(scene)
        if bg:
            painter.drawPixmap(0, 0, bg)

        # 2) 宠物 + 服装画到临时图层，便于叠加「脏脏」效果
        layer = QPixmap(s, s)
        layer.fill(Qt.transparent)
        lp = QPainter(layer)
        lp.setRenderHint(QPainter.Antialiasing)
        lp.setRenderHint(QPainter.SmoothPixmapTransform)
        tr = QTransform()
        tr.translate(s / 2 + dx, s / 2 + dy)
        tr.rotate(rotation)
        tr.scale(scale * (-1 if flip else 1), scale * sy)
        tr.translate(-s / 2, -s / 2)
        lp.setTransform(tr)
        lp.drawPixmap(0, 0, self.frame(species, frame, style))
        for key in OUTFIT_DRAW_ORDER:
            if key in outfits:
                opm = self.outfit(key)
                if opm:
                    lp.drawPixmap(0, 0, opm)

        # 3) 清洁度低：在宠物不透明区域上叠柔和灰点（脏脏、害羞的感觉）
        if dirty:
            lp.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            lp.setPen(Qt.NoPen)
            for cx, cy, r in ((112, 196, 15), (188, 232, 12), (146, 246, 10),
                              (206, 176, 9), (98, 148, 8)):
                lp.setBrush(QColor(150, 132, 112, 46))
                lp.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
            lp.setCompositionMode(QPainter.CompositionMode_SourceOver)
        lp.end()

        painter.drawPixmap(0, 0, layer)
        painter.end()
        return out
