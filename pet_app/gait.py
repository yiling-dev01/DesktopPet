# -*- coding: utf-8 -*-
"""四足步态与表情形变引擎（纯 Qt，无 numpy / 无额外依赖）。

背景：用户提供的 10 款 3D 小猫是单张静态 PNG，没有四肢分离的精灵帧。
为了让小猫「真的在迈步」而不是整张图平移，这里用**网格形变（mesh warp）**
把静态图切分成细密网格，按对角四足步态给每个网格施加不同的位移：

  * 下半身按左右/前后分成四组「足区」，对角两组同相、另两组反相，
    交替抬起、落下，形成四足循环的走路帧；
  * 身体随步频轻微上下起伏、左右微摆；
  * 头部与五官区域权重接近 0，绝不破坏原猫咪的五官、毛色和造型；
  * 停下时切「站立待机」：爪子轻轻交替微动 + 头部小幅左右张望。

所有形变结果按 (源图, 模式, 相位, 表情) 缓存，运行时只取帧，30FPS 不卡顿。
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

# 一个完整四足步态循环的帧数（6 帧，循环平滑且开销低）
GAIT_FRAMES = 6
# 步伐平缓倍率：走路速度 0.55 倍，不急不躁
GAIT_SPEED_FACTOR = 0.55


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    """平滑过渡：0..1，用于让形变边界柔和、不出现生硬裂缝。"""
    if edge0 == edge1:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _mesh_warp(
    base: QPixmap,
    field,
    cols: int = 64,
    rows: int = 26,
) -> QPixmap:
    """把 base 切成 cols×rows 网格，按 field(u, v) -> (dx, dy) 重绘。

    u, v 为网格中心的归一化坐标 (0..1)；dx/dy 为像素位移。
    位移场连续 + 每格放大约 1.6px 重叠，消除抗锯齿接缝与脚部撕裂。
    """
    w, h = base.width(), base.height()
    out = QPixmap(w, h)
    out.fill(Qt.transparent)
    cw, ch = w / cols, h / rows
    p = QPainter(out)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    for r in range(rows):
        y0 = r * ch
        v = (y0 + ch * 0.5) / h
        for c in range(cols):
            x0 = c * cw
            u = (x0 + cw * 0.5) / w
            dx, dy = field(u, v)
            src = QRectF(x0, y0, cw, ch)
            if abs(dx) < 0.05 and abs(dy) < 0.05:
                # 零位移区 1:1 原样绘制，避免重采样模糊五官
                dst = src
            else:
                dst = QRectF(x0 + dx, y0 + dy, cw + 1.6, ch + 1.6)
            p.drawPixmap(dst, base, src)
    p.end()
    return out


def _leg_weight(v: float) -> float:
    """足区权重：头部(上方)为 0，越靠近爪子(下方)越强。"""
    return _smoothstep(0.50, 0.82, v)


def _expr_offset(u: float, v: float, expression: str) -> tuple[float, float]:
    """表情带来的附加形变：耷拉耳朵、眯眼、困倦下沉、惊讶上提等。"""
    dx = dy = 0.0
    if expression in ("sad", "hungry", "shy"):
        # 耷拉耳朵：头顶左右两侧（耳朵所在）向下、向内压
        ear = _smoothstep(0.42, 0.06, v) * _smoothstep(0.16, 0.42, abs(u - 0.5))
        dy += 11.0 * ear
        dx += (-1 if u < 0.5 else 1) * -4.0 * ear  # 耳朵微微内收
    elif expression in ("happy", "full"):
        # 眯眼笑脸：眼睛一带轻微向中线收拢（压缩高度）
        eye = _smoothstep(0.24, 0.36, v) * _smoothstep(0.52, 0.38, v)
        dy += (0.38 - v) * 16.0 * eye
    elif expression == "sleepy":
        # 困倦：整体轻轻下沉、眼皮区域压缩
        dy += 3.0 * _smoothstep(0.10, 0.60, v)
        eye = _smoothstep(0.24, 0.36, v) * _smoothstep(0.52, 0.38, v)
        dy += (0.38 - v) * 12.0 * eye
    elif expression == "surprised":
        # 惊讶：头部轻轻上提、微微张开
        dy -= 5.0 * _smoothstep(0.55, 0.12, v)
    return dx, dy


def _left_weight(u: float) -> float:
    """左半身权重：u=0.5 附近平滑过渡（带宽约 0.06，避免硬跳变撕裂）。"""
    return _smoothstep(0.56, 0.44, u)


def _walk_field(phase: float, amp: float, expression: str):
    """生成四足循环走路形变场。

    对角四足步态：左前+右后一组、右前+左后一组，相位差 180°；
    在正面/微侧视角里表现为「左右脚交替抬起、落下」，配合身体上下起伏。
    横向用平滑过渡（非硬分段），因此无裂缝；头部权重为 0，五官不受影响。
    """
    def field(u: float, v: float) -> tuple[float, float]:
        ex, ey = _expr_offset(u, v, expression)
        lw = _leg_weight(v)
        wl = _left_weight(u)
        wr = 1.0 - wl

        # 身体起伏：一个步态周期上下两次；头部(v<0.45)权重 0，五官绝对不动
        bob = -3.0 * amp * (0.5 - 0.5 * math.cos(2.0 * phase)) * _smoothstep(0.42, 0.62, v)

        # 左右两组交替抬脚，幅度清晰可见
        lift_l = max(0.0, math.sin(phase)) * 13.0 * amp * lw
        lift_r = max(0.0, math.sin(phase + math.pi)) * 13.0 * amp * lw
        lift = wl * lift_l + wr * lift_r
        # 抬脚时向前迈、落地时收回（水平摆动）
        stride = (wl * math.cos(phase) + wr * math.cos(phase + math.pi)) * 3.5 * amp * lw

        # 身体整体轻微左右摇摆（脚部摆幅略大）
        sway = 1.4 * amp * math.sin(phase) * (0.3 + 0.7 * v)
        return ex + stride + sway, ey + bob - lift
    return field


def _idle_field(phase: float, expression: str):
    """站立待机：爪子轻轻交替微动 + 头部小幅左右张望。"""
    def field(u: float, v: float) -> tuple[float, float]:
        ex, ey = _expr_offset(u, v, expression)
        lw = _leg_weight(v)
        wl = _left_weight(u)
        # 爪子极轻微交替（平滑权重，只是"活着"的呼吸感）
        paw = (wl * max(0.0, math.sin(phase * 0.7)) +
               (1.0 - wl) * max(0.0, math.sin(phase * 0.7 + math.pi))) * 2.0 * lw
        # 头部左右张望：上半身整体缓慢平移，下半身几乎不动
        head = _smoothstep(0.60, 0.10, v)
        look = 3.2 * math.sin(phase * 0.55) * head
        # 呼吸起伏
        breath = 1.0 * math.sin(phase * 0.55)
        return ex + look, ey + breath - paw
    return field


# 情绪对应的漂浮符号颜色（几何绘制，不依赖字体，跨平台/离屏都清晰）
_EXPR_COLORS = {
    "happy":     "#F27B8B",
    "full":      "#F29B7B",
    "nuzzle":    "#F27B8B",
    "sad":       "#7E8FA6",
    "hungry":    "#7E8FA6",
    "sleepy":    "#7E8FA6",
    "surprised": "#EB9A3C",
    "shy":       "#C08E8E",
}


def _heart_path(cx: float, cy: float, r: float) -> QPainterPath:
    """用两段圆弧 + 尖角画一颗小爱心。"""
    path = QPainterPath()
    path.moveTo(cx, cy + r * 0.85)
    path.cubicTo(cx - r * 1.35, cy - r * 0.10, cx - r * 0.55, cy - r * 1.05, cx, cy - r * 0.35)
    path.cubicTo(cx + r * 0.55, cy - r * 1.05, cx + r * 1.35, cy - r * 0.10, cx, cy + r * 0.85)
    path.closeSubpath()
    return path


def _draw_symbol(pm: QPixmap, expression: str) -> QPixmap:
    """在头顶右上叠加柔和圆形底衬 + 几何表情符号，强化辨识度且不遮挡五官。"""
    color_s = _EXPR_COLORS.get(expression)
    if not color_s:
        return pm
    color = QColor(color_s)
    out = QPixmap(pm)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    cx, cy = pm.width() * 0.83, pm.height() * 0.20
    # 柔和奶白圆底衬
    p.setPen(QPen(QColor(255, 255, 255, 220), 1.5))
    p.setBrush(QColor(255, 250, 244, 230))
    p.drawEllipse(QRectF(cx - 23, cy - 23, 46, 46))
    p.setPen(Qt.NoPen)
    p.setBrush(color)

    if expression in ("happy", "nuzzle", "full"):
        # 爱心（吃饱时用音符状：爱心 + 小圆点装饰）
        p.drawPath(_heart_path(cx, cy + 2, 12))
        if expression == "full":
            p.drawEllipse(QRectF(cx + 9, cy - 14, 6, 6))
    elif expression in ("sad", "hungry", "shy"):
        # 三个委屈小圆点
        for dx in (-9, 0, 9):
            p.drawEllipse(QRectF(cx + dx - 3, cy - 3, 6, 6))
    elif expression == "surprised":
        # 感叹号：竖条 + 圆点
        p.drawRoundedRect(QRectF(cx - 2.5, cy - 12, 5, 15), 2, 2)
        p.drawEllipse(QRectF(cx - 2.5, cy + 6, 5, 5))
    elif expression == "sleepy":
        # Zzz：三段折线，大小递进
        p.setPen(QPen(color, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for ox, oy, sz in ((-10, 6, 9), (-2, -4, 12), (10, -16, 15)):
            p.drawPolyline([
                QPointF(cx + ox, cy + oy),
                QPointF(cx + ox + sz, cy + oy),
                QPointF(cx + ox, cy + oy + sz),
                QPointF(cx + ox + sz, cy + oy + sz),
            ])
    p.end()
    return out


class GaitEngine:
    """形变缓存：相同源图 + 模式 + 相位 + 表情只计算一次。"""

    def __init__(self) -> None:
        self._cache: dict[tuple, QPixmap] = {}

    def frame(
        self,
        base: QPixmap,
        *,
        mode: str = "none",
        phase: int = 0,
        expression: str = "none",
        n: int = GAIT_FRAMES,
    ) -> QPixmap:
        """产出一张形变帧。

        mode: "walk" 四足走路 | "idle" 站立待机 | "none" 静态
        phase: 0..n-1 的步态相位
        expression: 表情名，见 _expr_offset / _EXPR_SYMBOLS
        """
        if mode == "none" and expression == "none":
            return base
        phase %= max(1, n)
        key = (base.cacheKey(), mode, phase, expression, n)
        if key in self._cache:
            return self._cache[key]

        theta = 2.0 * math.pi * phase / max(1, n)
        if mode == "walk":
            pm = _mesh_warp(base, _walk_field(theta, 1.0, expression))
        elif mode == "idle":
            pm = _mesh_warp(base, _idle_field(theta, expression))
        else:
            pm = _mesh_warp(base, lambda u, v: _expr_offset(u, v, expression))
        pm = _draw_symbol(pm, expression)

        # 防止缓存无限增长
        if len(self._cache) > 400:
            self._cache.clear()
        self._cache[key] = pm
        return pm
