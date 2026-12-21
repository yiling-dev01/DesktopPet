# -*- coding: utf-8 -*-
"""全屏天气氛围层。

一块覆盖整个虚拟桌面的透明置顶窗口，用 QPainter 程序化绘制雪花 / 雨滴 /
樱花 / 落叶粒子。关键点：

* 鼠标完全穿透（WA_TransparentForMouseEvents + Windows WS_EX_TRANSPARENT），
  因此不会挡住桌面图标、其它窗口，也不影响宠物本体的点击与拖拽。
* 不抢焦点（WS_EX_NOACTIVATE + WindowDoesNotAcceptFocus），不进任务栏。
* 只有一个 ~30FPS 定时器，粒子数量按屏幕面积自适应，CPU 占用很低。
* 可通过 gust(x, y) 与宠物互动：宠物被抚摸 / 玩耍时，在它附近"吹散"粒子。
"""

from __future__ import annotations

import math
import random
import sys

from PySide6.QtCore import QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .config import WEATHERS


def _apply_click_through(widget: QWidget) -> None:
    """Windows 下追加 WS_EX_TRANSPARENT，让鼠标事件彻底穿透到下层窗口。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.windll.user32
        u32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u32.GetWindowLongW.restype = ctypes.c_long
        u32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        u32.SetWindowLongW.restype = ctypes.c_long
        hwnd = wintypes.HWND(int(widget.winId()))
        ex = u32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        # WS_EX_TRANSPARENT(0x20) | WS_EX_NOACTIVATE(0x08000000) | WS_EX_TOOLWINDOW(0x80)
        u32.SetWindowLongW(hwnd, -20, ex | 0x00000020 | 0x08000000 | 0x00000080)
    except Exception:
        pass  # 非 Windows 或失败时，Qt 的 WA_TransparentForMouseEvents 仍生效


class _Particle:
    """单个粒子的极简状态容器（用 __slots__ 省内存）。"""

    __slots__ = ("x", "y", "r", "vy", "vx", "phase", "sway", "alpha", "spin")

    def __init__(self, w: int, h: int, kind: str, speed: float) -> None:
        self.x = random.uniform(0, w)
        self.y = random.uniform(-h, h)  # 初始分散在屏幕上下，避免开局"空窗"
        self.phase = random.uniform(0, 2 * math.pi)
        self.sway = random.uniform(0.3, 1.4)
        self.vx = 0.0
        self.spin = random.uniform(-0.05, 0.05)
        self.alpha = random.randint(150, 235)
        if kind == "rain":
            self.r = random.uniform(0.8, 1.4)      # 线宽
            self.vy = speed * random.uniform(0.85, 1.25)
        elif kind == "snow":
            self.r = random.uniform(1.8, 4.6)      # 半径
            self.vy = speed * random.uniform(0.6, 1.3)
        elif kind == "petals":
            self.r = random.uniform(3.5, 6.5)
            self.vy = speed * random.uniform(0.7, 1.2)
        else:  # leaves
            self.r = random.uniform(4.0, 7.0)
            self.vy = speed * random.uniform(0.7, 1.2)

    def reset_top(self, w: int, h: int, kind: str, speed: float) -> None:
        self.x = random.uniform(0, w)
        self.y = random.uniform(-40, -10)
        self.vx = 0.0
        if kind == "rain":
            self.vy = speed * random.uniform(0.85, 1.25)
        elif kind == "snow":
            self.vy = speed * random.uniform(0.6, 1.3)
        else:
            self.vy = speed * random.uniform(0.7, 1.2)


class WeatherLayer(QWidget):
    """覆盖全屏的天气粒子窗口；weather 为 WEATHERS 中的 key。"""

    def __init__(self, weather: str = "clear") -> None:
        super().__init__()
        self.weather = weather if weather in WEATHERS else "clear"
        self._rect = self._desktop_rect()
        self.setGeometry(self._rect)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
            Qt.Tool | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)  # 鼠标穿透
        self.setWindowTitle("天气氛围层")

        self._particles: list[_Particle] = []
        self._tick_count = 0

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30FPS
        self._timer.timeout.connect(self._on_tick)

        self._rebuild()

    # ------------------------------------------------------------ 屏幕
    @staticmethod
    def _desktop_rect() -> QRect:
        screens = QGuiApplication.screens()
        if not screens:
            return QRect(0, 0, 1920, 1080)
        rect = screens[0].geometry()
        for s in screens[1:]:
            rect = rect.united(s.geometry())
        return rect

    def refresh_geometry(self) -> None:
        """分辨率变化时重新铺满虚拟桌面并重建粒子。"""
        self._rect = self._desktop_rect()
        self.setGeometry(self._rect)
        self._rebuild()

    # ------------------------------------------------------------ 生命周期
    def start(self) -> None:
        self.show()
        _apply_click_through(self)
        if self._particles:
            self._timer.start()
        else:
            self.hide()  # 晴天没必要显示空窗口

    def stop(self) -> None:
        self._timer.stop()
        self.hide()

    def set_weather(self, key: str) -> None:
        if key not in WEATHERS:
            return
        self.weather = key
        self._rebuild()
        if key == "clear":
            self._timer.stop()
            self.hide()
        else:
            self.show()
            self.raise_()
            _apply_click_through(self)  # show/raise 后 Windows 可能重置扩展样式
            self._timer.start()

    # ------------------------------------------------------------ 粒子
    def _rebuild(self) -> None:
        self._particles.clear()
        cfg = WEATHERS[self.weather]
        density = cfg["density"]
        if density <= 0:
            return
        w, h = self._rect.width(), self._rect.height()
        # 按屏幕面积相对 1920×1080 缩放，限制在合理区间
        scale = max(0.5, min(2.2, (w * h) / (1920 * 1080)))
        count = int(density * scale)
        kind = self.weather
        self._particles = [_Particle(w, h, kind, cfg["speed"]) for _ in range(count)]

    def gust(self, x: int, y: int, radius: float = 150.0, force: float = 6.0) -> None:
        """互动：以屏幕坐标 (x, y) 为中心吹散附近粒子（宠物互动时调用）。"""
        cx, cy = x - self._rect.left(), y - self._rect.top()
        for p in self._particles:
            dx = p.x - cx
            dy = p.y - cy
            d2 = dx * dx + dy * dy
            if d2 < radius * radius and d2 > 1:
                d = math.sqrt(d2)
                p.vx += (dx / d) * force * (1 - d / radius)
                p.vy += (dy / d) * force * 0.4 * (1 - d / radius)

    def _on_tick(self) -> None:
        self._tick_count += 1
        w, h = self._rect.width(), self._rect.height()
        kind = self.weather
        speed = WEATHERS[kind]["speed"]
        for p in self._particles:
            p.phase += 0.02 * p.sway
            p.x += math.sin(p.phase) * (0.6 if kind != "rain" else 0.15) + p.vx
            p.y += p.vy
            p.vx *= 0.92  # 吹散力缓慢衰减
            if p.y > h + 12:
                p.reset_top(w, h, kind, speed)
            if p.x < -20:
                p.x = w + 10
            elif p.x > w + 20:
                p.x = -10
            if kind in ("petals", "leaves"):
                p.phase += p.spin
        self.update()

    # ------------------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._particles:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        kind = self.weather

        if kind == "snow":
            for q in self._particles:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, int(q.alpha * 0.35)))
                p.drawEllipse(QPointF(q.x, q.y), q.r * 1.9, q.r * 1.9)
                p.setBrush(QColor(255, 255, 255, q.alpha))
                p.drawEllipse(QPointF(q.x, q.y), q.r, q.r)

        elif kind == "rain":
            pen = QPen(QColor(198, 224, 255, 165), 1.2)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            for q in self._particles:
                p.drawLine(QPointF(q.x, q.y), QPointF(q.x - 2.5, q.y + 15))

        elif kind == "petals":
            for q in self._particles:
                p.save()
                p.translate(QPointF(q.x, q.y))
                p.rotate(math.degrees(q.phase))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 183, 205, q.alpha))
                p.drawEllipse(QPointF(0, 0), q.r, q.r * 0.55)
                p.restore()

        elif kind == "leaves":
            for q in self._particles:
                p.save()
                p.translate(QPointF(q.x, q.y))
                p.rotate(math.degrees(q.phase))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(226, 158, 84, q.alpha))
                p.drawEllipse(QPointF(0, 0), q.r, q.r * 0.5)
                p.restore()
        p.end()
