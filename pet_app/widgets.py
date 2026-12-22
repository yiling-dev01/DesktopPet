# -*- coding: utf-8 -*-
"""自定义悬浮控件：无焦点透明窗、气泡文字、状态面板、商店窗口。"""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .config import (
    BUBBLE_DURATION_MS, BUBBLE_WIDTH_MAX, CAT_STYLES, COLORS,
    FOODS, FOOD_ORDER, OUTFITS, OUTFIT_ORDER, WEATHERS,
)
from .resources import AssetBank
from .state import PetState


# ----------------------------------------------------------------- Windows 底层
def apply_no_activate(widget: QWidget) -> None:
    """Windows 下设置 WS_EX_NOACTIVATE：窗口被点击/拖动时不抢占系统焦点，
    也不会把正在输入的其它窗口顶掉；WS_EX_TOOLWINDOW 让其不出现在任务栏。"""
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
        u32.SetWindowLongW(hwnd, -20, ex | 0x08000000 | 0x00000080)
    except Exception:
        pass  # 非 Windows 或调用失败时，Qt 的 WindowDoesNotAcceptFocus 仍生效


class FloatingWindow(QWidget):
    """所有悬浮层的公共基类：无边框、透明、置顶、不抢焦点。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
            Qt.Tool | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._drag_origin = None

    def showEvent(self, event) -> None:
        super().showEvent(event)
        apply_no_activate(self)

    # 面板类窗口支持拖动，避免挡住内容时无法挪开
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)


def _round_rect_path(rect, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


# ----------------------------------------------------------------- 气泡文字
class Bubble(FloatingWindow):
    """简短台词气泡，自动淡出隐藏。"""

    def __init__(self) -> None:
        super().__init__()
        self._text = ""
        self._alpha = 1.0
        self.setFixedWidth(BUBBLE_WIDTH_MAX)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._font = QFont("Microsoft YaHei", 10)

    def say(self, text: str, anchor_x: int, anchor_y: int) -> None:
        self._text = text
        self._alpha = 1.0
        fm = self.fontMetrics()
        # 估算宽度，避免气泡过宽
        w = min(BUBBLE_WIDTH_MAX, max(90, fm.horizontalAdvance(text) + 36))
        self.setFixedSize(w, 56)
        self.move(int(anchor_x - w / 2), int(anchor_y - 62))
        self.show()
        self.raise_()
        self.update()
        self._timer.start(BUBBLE_DURATION_MS)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(4, 4, -4, -14)
        path = _round_rect_path(rect, 15)
        # 底部小尖角
        tail = QPainterPath()
        cx = self.width() / 2
        tail.moveTo(cx - 9, rect.bottom() - 1)
        tail.lineTo(cx, self.height() - 5)
        tail.lineTo(cx + 9, rect.bottom() - 1)
        tail.closeSubpath()
        p.setPen(QPen(QColor(*COLORS["panel_edge"]), 1.5))
        p.setBrush(QColor(*COLORS["panel_bg"]))
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*COLORS["panel_bg"]))
        p.drawPath(tail)
        p.setPen(QColor(COLORS["text"]))
        p.setFont(self._font)
        p.drawText(rect.adjusted(10, 0, -10, 0), Qt.AlignCenter, self._text)
        p.end()


# ----------------------------------------------------------------- 状态面板
class StatusPanel(FloatingWindow):
    """体力 / 饱食度 / 好感度 / 清洁度 自绘进度条面板。"""

    def __init__(self, state: PetState) -> None:
        super().__init__()
        self.state = state
        self.setFixedSize(268, 246)
        self._font = QFont("Microsoft YaHei", 9)
        self._title_font = QFont("Microsoft YaHei", 11)
        self._title_font.setBold(True)

    def refresh(self) -> None:
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(4, 4, -4, -4)
        p.setPen(QPen(QColor(*COLORS["panel_edge"]), 1.6))
        p.setBrush(QColor(*COLORS["panel_bg"]))
        p.drawPath(_round_rect_path(rect, 18))

        p.setFont(self._title_font)
        p.setPen(QColor(COLORS["text"]))
        p.drawText(22, 34, "✦ 小家伙的状态")
        p.setFont(self._font)
        p.setPen(QColor(COLORS["text_soft"]))
        pet_name = ("小猫·" + CAT_STYLES.get(self.state.cat_style, {}).get("name", "经典")
                    if self.state.species == "cat" else "小狗")
        p.drawText(22, 54, f"{pet_name} · 心情：{mood_text(self.state.mood())} · 金币 {self.state.coins}")

        y = 74
        for name, value, color in self.state.status_lines():
            p.setPen(QColor(COLORS["text"]))
            p.drawText(22, y + 12, name)
            p.setPen(QColor(COLORS["text_soft"]))
            p.drawText(228, y + 12, f"{int(value)}")
            bar = QPainterPath()
            bar.addRoundedRect(22, y + 20, 224, 10, 5, 5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLORS["bar_bg"]))
            p.drawPath(bar)
            fill = QPainterPath()
            fill.addRoundedRect(22, y + 20, max(2, 224 * value / 100.0), 10, 5, 5)
            p.setBrush(QColor(color))
            p.drawPath(fill)
            y += 42

        p.setPen(QColor(COLORS["text_soft"]))
        wname = WEATHERS.get(self.state.weather, {}).get("name", "晴天")
        roam = "散步中" if self.state.roam_enabled else "站着不动"
        p.drawText(22, 236, f"天气：{wname} · {roam} · 点击关闭")
        p.end()

    def mousePressEvent(self, event) -> None:
        self.hide()
        super().mousePressEvent(event)


def mood_text(mood: str) -> str:
    return {"lively": "活泼开心", "idle": "平静放松", "hungry": "饿饿没精神",
            "tired": "有点累了", "dirty": "脏脏害羞"}.get(mood, "平静放松")


# ----------------------------------------------------------------- 商店
QSS = """
QDialog#Shop { background: transparent; }
QFrame#Card {
    background: rgba(255,252,246,244); border: 1.5px solid #FFCDA0; border-radius: 16px;
}
QLabel { color: #6B5344; font-family: 'Microsoft YaHei'; font-size: 10pt; background: transparent; }
QLabel#Title { font-size: 13pt; font-weight: bold; }
QPushButton {
    background: #F7B267; color: white; border: none; border-radius: 9px;
    padding: 4px 10px; font-family: 'Microsoft YaHei'; font-size: 9pt;
}
QPushButton:hover { background: #F2A38B; }
QPushButton:disabled { background: #DDD2C6; color: #9C8B7C; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { width: 7px; background: transparent; }
QScrollBar::handle:vertical { background: #E8D5BF; border-radius: 3px; }
"""


class ShopDialog(QDialog):
    """每日签到金币可购买食物与服装；食物买下后进库存，也可直接喂食。"""

    def __init__(self, state: PetState, on_feed, on_wear, on_message, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.on_feed = on_feed
        self.on_wear = on_wear
        self.on_message = on_message
        self.setObjectName("Shop")
        self.setWindowTitle("小卖部")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(330, 470)
        self.setStyleSheet(QSS)
        self._drag_origin = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        card = QFrame(self)
        card.setObjectName("Card")
        outer.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 14)

        head = QHBoxLayout()
        self.title = QLabel("✦ 小卖部")
        self.title.setObjectName("Title")
        self.coin_label = QLabel()
        close = QPushButton("×")
        close.setFixedSize(28, 26)
        close.clicked.connect(self.close)
        head.addWidget(self.title); head.addStretch(1)
        head.addWidget(self.coin_label); head.addWidget(close)
        lay.addLayout(head)

        tip = QLabel("每天签到可得金币，买点好吃的和新衣服吧~")
        tip.setStyleSheet("color:#A38B78; font-size:9pt;")
        lay.addWidget(tip)

        area = QScrollArea(); area.setWidgetResizable(True)
        inner = QWidget(); self.rows = QVBoxLayout(inner)
        self.rows.setContentsMargins(2, 4, 4, 4)
        self.rows.setSpacing(4)
        area.setWidget(inner)
        lay.addWidget(area, 1)
        self._build_rows()

    def _section(self, text: str) -> None:
        lb = QLabel(text)
        lb.setStyleSheet("font-weight:bold; color:#E39A73; font-size:10pt; margin-top:6px;")
        self.rows.addWidget(lb)

    def _build_rows(self) -> None:
        while self.rows.count():
            item = self.rows.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.coin_label.setText(f"金币 {self.state.coins}")

        self._section("食物 · 买了就喂 / 存进小仓库")
        for key in FOOD_ORDER:
            item = FOODS[key]
            stock = self.state.inventory.get(key, 0)
            btn = QPushButton("喂食" if stock else f"买 {item['price']}")
            btn.setFixedWidth(74)
            btn.setEnabled(stock > 0 or self.state.coins >= item["price"])
            btn.clicked.connect(lambda _=False, k=key, b=btn: self._food(k, b))
            self._row(f"{item['name']}  (库存 {stock})", f"体力+{item['energy']} 饱食+{item['satiety']} 好感+{item['affection']}", btn)

        self._section("服装 · 买下后可在换装菜单里搭配")
        for key in OUTFIT_ORDER:
            item = OUTFITS[key]
            owned = key in self.state.owned_outfits
            worn = key in self.state.outfits
            if owned:
                btn = QPushButton("脱下" if worn else "穿上")
                btn.clicked.connect(lambda _=False, k=key, b=btn: self._wear(k, b))
            else:
                btn = QPushButton(f"买 {item['price']}")
                btn.setEnabled(self.state.coins >= item["price"])
                btn.clicked.connect(lambda _=False, k=key, b=btn: self._buy(k, b))
            btn.setFixedWidth(74)
            self._row(item["name"], "已拥有" if owned else "未拥有", btn)
        self.rows.addStretch(1)

    def _row(self, name: str, note: str, btn: QPushButton) -> None:
        line = QFrame(); line.setStyleSheet("background:#FBF3E9; border-radius:8px;")
        h = QHBoxLayout(line); h.setContentsMargins(9, 5, 7, 5)
        left = QVBoxLayout(); left.setSpacing(0)
        n = QLabel(name); n.setStyleSheet("font-size:10pt;")
        d = QLabel(note); d.setStyleSheet("color:#A38B78; font-size:8pt;")
        left.addWidget(n); left.addWidget(d)
        h.addLayout(left, 1); h.addWidget(btn)
        line.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.rows.addWidget(line)

    def _refresh(self) -> None:
        self.state.save()
        self._build_rows()

    def _food(self, key: str, btn) -> None:
        if self.state.inventory.get(key, 0) > 0:
            self.on_feed(key)          # 库存里的直接喂
        else:
            ok, msg = self.state.buy_food(key)
            self.on_message(msg)
        self._refresh()

    def _buy(self, key: str, btn) -> None:
        ok, msg = self.state.buy_outfit(key)
        self.on_message(msg)
        self._refresh()

    def _wear(self, key: str, btn) -> None:
        ok, msg = self.state.toggle_outfit(key)
        self.on_wear(key)
        self.on_message(msg)
        self._refresh()

    # 让无边框商店可拖动
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)


# ----------------------------------------------------------------- 换装面板（可预览）
class WardrobeDialog(QDialog):
    """换装面板：每套衣服都显示「小猫试穿」缩略预览，点击即时穿脱。

    预览用 AssetBank.compose 将当前宠物造型与单件衣服合成，不改动真实存档；
    因此换装时不会破坏原猫咪五官与毛色，只是叠加服装图层。
    """

    def __init__(self, state: PetState, bank: AssetBank, on_wear, on_clear, on_message,
                 parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.bank = bank
        self.on_wear = on_wear
        self.on_clear = on_clear
        self.on_message = on_message
        self.setObjectName("Shop")
        self.setWindowTitle("换装间")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(360, 520)
        self.setStyleSheet(QSS)
        self._drag_origin = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        card = QFrame(self)
        card.setObjectName("Card")
        outer.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 14)

        head = QHBoxLayout()
        self.title = QLabel("✦ 换装间 · 试穿预览")
        self.title.setObjectName("Title")
        self.coin_label = QLabel()
        close = QPushButton("×")
        close.setFixedSize(28, 26)
        close.clicked.connect(self.close)
        head.addWidget(self.title); head.addStretch(1)
        head.addWidget(self.coin_label); head.addWidget(close)
        lay.addLayout(head)

        tip = QLabel("点一下就能穿/脱，可任意组合，小猫会转身晃身给你看~")
        tip.setStyleSheet("color:#A38B78; font-size:9pt;")
        lay.addWidget(tip)

        area = QScrollArea(); area.setWidgetResizable(True)
        inner = QWidget(); self.rows = QVBoxLayout(inner)
        self.rows.setContentsMargins(2, 4, 4, 4)
        self.rows.setSpacing(5)
        area.setWidget(inner)
        lay.addWidget(area, 1)

        clear_btn = QPushButton("全部脱下")
        clear_btn.clicked.connect(self._clear)
        lay.addWidget(clear_btn)
        self._build_rows()

    def _preview(self, key: str) -> QPixmap:
        """合成「当前宠物 + 单件衣服」的试穿缩略图。"""
        style = self.state.cat_style if self.state.species == "cat" else "classic"
        pm = self.bank.compose(
            self.state.species, "idle", [key], "none", style=style,
        )
        return pm.scaled(62, 62, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def _build_rows(self) -> None:
        while self.rows.count():
            item = self.rows.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.coin_label.setText(f"金币 {self.state.coins}")

        for key in OUTFIT_ORDER:
            item = OUTFITS[key]
            owned = key in self.state.owned_outfits
            worn = key in self.state.outfits
            if owned:
                btn = QPushButton("脱下" if worn else "穿上")
                btn.clicked.connect(lambda _=False, k=key: self._wear(k))
            else:
                btn = QPushButton(f"买 {item['price']}")
                btn.setEnabled(self.state.coins >= item["price"])
                btn.clicked.connect(lambda _=False, k=key: self._buy(k))
            btn.setFixedWidth(66)

            line = QFrame()
            line.setStyleSheet("background:#FBF3E9; border-radius:8px;")
            h = QHBoxLayout(line); h.setContentsMargins(8, 5, 7, 5)
            pic = QLabel()
            pic.setPixmap(self._preview(key))
            pic.setFixedSize(62, 62)
            h.addWidget(pic)
            left = QVBoxLayout(); left.setSpacing(1)
            n = QLabel(("✓ " if worn else "") + item["name"])
            n.setStyleSheet("font-size:10pt; font-weight:bold;" if worn else "font-size:10pt;")
            d = QLabel(item["tip"] if owned else f"未拥有 · {item['price']} 金币")
            d.setStyleSheet("color:#A38B78; font-size:8pt;")
            left.addWidget(n); left.addWidget(d)
            h.addLayout(left, 1); h.addWidget(btn)
            line.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.rows.addWidget(line)
        self.rows.addStretch(1)

    def _refresh(self) -> None:
        self.state.save()
        self._build_rows()

    def _wear(self, key: str) -> None:
        self.on_wear(key)           # 由主窗口切换 + 播换装动画
        self._refresh()

    def _buy(self, key: str) -> None:
        ok, msg = self.state.buy_outfit(key)
        self.on_message(msg)
        if ok:
            self.on_wear(key)
        self._refresh()

    def _clear(self) -> None:
        self.on_clear()
        self._refresh()
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)
