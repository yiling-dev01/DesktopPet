# -*- coding: utf-8 -*-
"""悬浮宠物主窗口。

窗口行为：无边框 + 透明背景 + 始终置顶 + 不抢系统焦点 + 默认停靠桌面角落 +
鼠标拖拽移动（移动距离小于阈值时判定为点击抚摸），启动即显示，无需任何配置。
"""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QMouseEvent, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QApplication, QLabel

from .animation import AnimationController
from .config import (
    BUBBLES, CAT_STYLES, PET_SCALE_MAX, PET_SCALE_MIN, ROAM_PAUSE_MAX_MS,
    ROAM_PAUSE_MIN_MS, ROAM_RESUME_MS, ROAM_SPEED, ROAM_STEP_MS,
    ROAM_TRACK_INSET, SCENES, STATUS_TICK_MS, WEATHERS, WINDOW_SIZE,
)
from .extras import Extras
from .menus import build_menu
from .resources import AssetBank
from .state import PetState
from .weather import WeatherLayer
from .widgets import (
    Bubble, FloatingWindow, ShopDialog, StatusPanel, WardrobeDialog, apply_no_activate,
)

DRAG_THRESHOLD = 5       # 像素：小于此距离视为点击而非拖动
GRIP_SIZE = 26           # 右下角缩放手柄命中区域（像素）
GRIP_VISIBLE = 14        # 手柄小圆点绘制直径


class _SizeGrip(QLabel):
    """右下角半透明小圆点：提示可拖动缩放；鼠标事件穿透给主窗口统一处理。"""

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setFixedSize(GRIP_SIZE, GRIP_SIZE)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # 淡橙色圆角小把手 + 两个小箭头，提示"可拖大拖小"
        p.setPen(QColor(242, 163, 139, 220))
        p.setBrush(QColor(255, 240, 228, 200))
        path = QPainterPath()
        path.addRoundedRect(6, 6, GRIP_VISIBLE, GRIP_VISIBLE, 6, 6)
        p.drawPath(path)
        p.setPen(QColor(214, 130, 96, 230))
        c = 6 + GRIP_VISIBLE / 2
        p.drawLine(int(c - 3), int(c + 2), int(c + 3), int(c - 4))
        p.end()


class PetWindow(FloatingWindow):
    def __init__(self, state: PetState, bank: AssetBank, weather: WeatherLayer | None = None) -> None:
        super().__init__()
        self.state = state
        self.bank = bank
        self.weather = weather
        self.setWindowTitle("桌面小宠物")
        self._size = int(round(WINDOW_SIZE * state.pet_scale))
        self.resize(self._size, self._size)

        # 宠物图层：QLabel + QPixmap，四周透明像素自然形成柔和边缘
        self.pet_label = QLabel(self)
        self.pet_label.setGeometry(0, 0, self._size, self._size)
        self.pet_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)  # 鼠标事件交给窗口
        self.pet_label.setAlignment(Qt.AlignCenter)
        # 右下角缩放手柄（提示可拖动改变大小）
        self._grip = _SizeGrip(self)
        self._grip.move(self._size - GRIP_SIZE, self._size - GRIP_SIZE)

        self.bubble = Bubble()
        self.status_panel = StatusPanel(state)
        self._shop: ShopDialog | None = None
        self._wardrobe: WardrobeDialog | None = None

        self.anim = AnimationController(bank, state, self)
        self.anim.frame_ready.connect(self._on_frame)
        self.extras = Extras(state, self.say, self)

        # 交互与拖拽状态
        self._drag_origin = None
        self._press_global = None
        self._moved = False
        self._resizing = False
        self._resize_origin = None
        self._resize_start_size = self._size

        # 漫游状态：沿桌面四周矩形轨道巡游，_roam_corner 为下一个目标角点索引
        self._roam_target: QPoint | None = None
        self._roam_corner = 0
        self._roam_dir = 1          # 1 顺时针 / -1 逆时针
        self._roam_facing = 1
        self._pause_until = 0.0     # monotonic 时间戳，之前暂停漫游到此为止

        self._setup_timers()
        self.place_default()
        self.show()
        apply_no_activate(self)
        self.anim.start()
        # 天气层：同步存档中的天气并启动
        if self.weather is not None:
            self.weather.set_weather(self.state.weather)
        self._sync_roam()
        self.say("我来陪你啦~ ✦")

    # ------------------------------------------------------------ 初始化
    def _setup_timers(self) -> None:
        # 每秒：数值衰减、提醒检查、状态面板刷新
        self._tick = QTimer(self)
        self._tick.setInterval(STATUS_TICK_MS)
        self._tick.timeout.connect(self._on_status_tick)
        self._tick.start()
        # 每 30 秒自动存档，避免意外退出丢失养成进度
        self._save_timer = QTimer(self)
        self._save_timer.setInterval(30_000)
        self._save_timer.timeout.connect(self._save)
        self._save_timer.start()
        # 漫游：逐帧朝目标点移动
        self._roam_timer = QTimer(self)
        self._roam_timer.setInterval(ROAM_STEP_MS)
        self._roam_timer.timeout.connect(self._on_roam_step)

    def place_default(self) -> None:
        """默认停靠桌面右下角；有存档位置且仍在屏幕内时沿用存档位置。"""
        screens = QGuiApplication.screens()
        screen = QApplication.primaryScreen() or (screens[0] if screens else None)
        if screen is None:
            self.move(200, 200)
            return
        g = screen.availableGeometry()
        x, y = g.right() - self._size - 12, g.bottom() - self._size - 8
        pos = self.state.pos
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            px, py = int(pos[0]), int(pos[1])
            if g.left() <= px <= g.right() - 40 and g.top() <= py <= g.bottom() - 40:
                x, y = px, py
        self.move(x, y)

    def _on_frame(self, pm: QPixmap) -> None:
        """动画引擎产出的一帧：缩放到当前窗口尺寸后显示。"""
        scaled = pm.scaled(self._size, self._size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.pet_label.setPixmap(scaled)

    # ------------------------------------------------------------ 大小调整
    def set_pet_scale(self, scale: float) -> None:
        """按倍率调整宠物大小（菜单调用），并持久化。"""
        self._apply_size(int(round(WINDOW_SIZE * max(PET_SCALE_MIN, min(PET_SCALE_MAX, scale)))))

    def _apply_size(self, size: int) -> None:
        size = max(int(WINDOW_SIZE * PET_SCALE_MIN), min(int(WINDOW_SIZE * PET_SCALE_MAX), size))
        if size == self._size:
            return
        self._size = size
        self.state.pet_scale = size / WINDOW_SIZE
        self.resize(size, size)
        self.pet_label.setGeometry(0, 0, size, size)
        self._grip.move(size - GRIP_SIZE, size - GRIP_SIZE)
        self.anim.mood_changed()
        self._save()

    # ------------------------------------------------------------ 沿桌面四周巡游
    def _roam_track(self) -> tuple[int, int, int, int] | None:
        """返回宠物巡游的矩形轨道 (left, top, right, bottom)。

        沿屏幕可用区四边内缩一条轨道，宠物顺时针/逆时针绕行，
        到角落转向，始终贴着桌面四周，不会跑到屏幕中央挡内容。
        """
        screen = QApplication.primaryScreen() or (QGuiApplication.screens() or [None])[0]
        if screen is None:
            return None
        g = screen.availableGeometry()
        inset = ROAM_TRACK_INSET
        s = self._size
        left = g.left() + inset
        right = g.right() - s - inset
        top = g.top() + inset
        bottom = g.bottom() - s - inset
        if right < left or bottom < top:
            return None
        return left, top, right, bottom

    def _corner_points(self, track: tuple[int, int, int, int]) -> list[QPoint]:
        """矩形轨道的四个角点（顺时针：左上→右上→右下→左下）。"""
        l, t, r, b = track
        return [QPoint(l, t), QPoint(r, t), QPoint(r, b), QPoint(l, b)]

    def _snap_to_track(self, track: tuple[int, int, int, int]) -> None:
        """把宠物吸附到最近的轨道边上（从中间拖回来时保持沿边走）。"""
        l, t, r, b = track
        x, y = self.x(), self.y()
        # 计算到四条边的距离，选最近的边吸附
        d = (abs(x - l), abs(y - t), abs(r - x), abs(b - y))
        i = d.index(min(d))
        if i == 0:
            self.move(l, max(t, min(b, y)))
        elif i == 1:
            self.move(max(l, min(r, x)), t)
        elif i == 2:
            self.move(r, max(t, min(b, y)))
        else:
            self.move(max(l, min(r, x)), b)

    def _sluggish(self) -> bool:
        """状态差（饥饿/疲惫/脏）时改为慢悠悠地挪动，而不是彻底定住。"""
        return self.state.mood() in ("hungry", "tired", "dirty")

    def _sync_roam(self) -> None:
        """按存档开关启停沿边巡游；状态差时降速而非停用。"""
        import time as _time
        if not self.state.roam_enabled:
            self._roam_timer.stop()
            self.anim.set_walking(False, self._roam_facing)
            self._roam_target = None
        else:
            self._roam_timer.start()
            if _time.monotonic() < self._pause_until:
                self.anim.set_walking(False, self._roam_facing)  # 暂停期先停
            elif self._roam_target is None:
                self.anim.set_walking(False, self._roam_facing)

    def set_roam(self, enabled: bool) -> None:
        self.state.roam_enabled = bool(enabled)
        self._roam_target = None
        if enabled:
            track = self._roam_track()
            if track:
                self._snap_to_track(track)  # 开启巡游时先回到桌边
        self._sync_roam()
        self.say("我沿桌子边边走走~" if enabled else "我就在这儿陪你~")
        self._after_change()

    def _pick_roam_target(self, track: tuple[int, int, int, int]) -> None:
        """选轨道上的下一个角点作为目标，沿桌面边缘行走、到角落转向。"""
        l, t, r, b = track
        # 不在轨道四边上（首次/被拖回中间）时先吸附到最近边，保证严格沿边
        on_edge = (abs(self.x() - l) <= 2 or abs(self.x() - r) <= 2 or
                   abs(self.y() - t) <= 2 or abs(self.y() - b) <= 2)
        if not on_edge:
            self._snap_to_track(track)
        corners = self._corner_points(track)
        # 首次出发：按当前所在边选「前方角点」，绝不横穿屏幕中央
        if not hasattr(self, "_roam_started") or not self._roam_started:
            if abs(self.y() - t) <= 2:
                edge = 0          # 上边
            elif abs(self.x() - r) <= 2:
                edge = 1          # 右边
            elif abs(self.y() - b) <= 2:
                edge = 2          # 下边
            else:
                edge = 3          # 左边
            self._roam_corner = (edge + (1 if self._roam_dir > 0 else 0)) % 4
            self._roam_started = True
        target = corners[self._roam_corner]
        self._roam_target = target
        self._roam_facing = 1 if target.x() >= self.x() else -1
        self.anim.set_walking(True, self._roam_facing)

    def _on_roam_step(self) -> None:
        import time as _time
        track = self._roam_track()
        if track is None:
            return
        if not self.state.roam_enabled:
            self._sync_roam()
            return
        if _time.monotonic() < self._pause_until:
            if self.anim.walking:
                self.anim.set_walking(False, self._roam_facing)
            return

        if self._roam_target is None:
            # 停留结束才出发
            if not hasattr(self, "_roam_wait") or self._roam_wait is None:
                self._roam_wait = QTimer(self)
                self._roam_wait.setSingleShot(True)
                self._roam_wait.timeout.connect(self._on_roam_pause_done)
            if not self._roam_wait.isActive():
                lo, hi = (ROAM_PAUSE_MIN_MS, ROAM_PAUSE_MAX_MS)
                if self._sluggish():
                    lo, hi = int(hi * 0.7), int(hi * 1.3)
                self._roam_wait.start(random.randint(lo, hi))
                self.anim.set_walking(False, self._roam_facing)
            return

        # 沿轨道朝角点逐帧移动（低落时步速放缓）
        dx = self._roam_target.x() - self.x()
        dy = self._roam_target.y() - self.y()
        step = ROAM_SPEED * (0.55 if self._sluggish() else 1.0)
        if abs(dx) > step:
            self.move(self.x() + (step if dx > 0 else -step), self.y())
        elif abs(dy) > step:
            self.move(self.x(), self.y() + (step if dy > 0 else -step))
        else:
            self.move(self._roam_target.x(), self._roam_target.y())
            self._roam_target = None  # 到达角落，进入停留并准备转向
            # 到角落转向：偶尔换绕行方向，避免永远一个方向
            if random.random() < 0.12:
                self._roam_dir *= -1
            self._roam_corner = (self._roam_corner + self._roam_dir) % 4
            self.anim.set_walking(False, self._roam_facing)

        # 气泡跟随宠物
        if self.bubble.isVisible():
            self.bubble.move(self.x() + self._size // 2 - self.bubble.width() // 2,
                             self.y() - 42)

    def _on_roam_pause_done(self) -> None:
        import time as _time
        if self.state.roam_enabled and _time.monotonic() >= self._pause_until:
            track = self._roam_track()
            if track:
                self._pick_roam_target(track)

    def set_weather(self, key: str) -> None:
        """切换天气（全屏氛围层），并让宠物说一句话。"""
        if key not in WEATHERS:
            return
        self.state.weather = key
        if self.weather is not None:
            self.weather.set_weather(key)
        self.say(WEATHERS[key]["tip"])
        if key != "clear":
            self.anim.play("bounce")
        self._after_change()

    def _save(self) -> None:
        self.state.pos = [self.x(), self.y()]
        self.state.save()

    # ------------------------------------------------------------ 气泡与面板
    def say(self, text: str) -> None:
        self.bubble.say(text, self.x() + self._size // 2, self.y() + 20)

    def show_status(self) -> None:
        screen = QApplication.primaryScreen()
        g = screen.availableGeometry() if screen else None
        x = self.x() - self.status_panel.width() - 8
        y = self.y() - 20
        if g:
            if x < g.left():
                x = self.x() + self._size + 8
            x = min(x, g.right() - self.status_panel.width())
            y = max(g.top(), min(y, g.bottom() - self.status_panel.height()))
        self.status_panel.move(x, y)
        self.status_panel.refresh()
        self.status_panel.show()
        self.status_panel.raise_()

    # ------------------------------------------------------------ 鼠标：拖拽 / 缩放 / 抚摸
    def _on_grip(self, event: QMouseEvent) -> bool:
        """判断鼠标是否落在右下角缩放手柄区域。"""
        pos = event.position().toPoint()
        return pos.x() >= self._size - GRIP_SIZE and pos.y() >= self._size - GRIP_SIZE

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            import time as _time
            self._press_global = event.globalPosition().toPoint()
            self._moved = False
            if self._on_grip(event):
                # 进入缩放模式：拖动右下角手柄自由调整大小
                self._resizing = True
                self._resize_origin = self._press_global
                self._resize_start_size = self._size
            else:
                self._resizing = False
                self._drag_origin = self._press_global - self.frameGeometry().topLeft()
            # 用户要手动控制：暂停自动漫游一段时间
            self._pause_until = _time.monotonic() + ROAM_RESUME_MS / 1000.0
            self._roam_target = None
            self.anim.set_walking(False, self._roam_facing)
        # 不调用基类拖动逻辑，本窗口单独处理以区分点击

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.LeftButton:
            gp = event.globalPosition().toPoint()
            if self._resizing and self._resize_origin is not None:
                # 沿右下方向拖动增大、左上方向拖动缩小
                delta = ((gp.x() - self._resize_origin.x()) +
                         (gp.y() - self._resize_origin.y())) / 2.0
                self._apply_size(int(round(self._resize_start_size + delta)))
                self.bubble.hide()
                return
            if self._drag_origin is not None:
                if (gp - self._press_global).manhattanLength() > DRAG_THRESHOLD:
                    self._moved = True
                    self.bubble.hide()
                if self._moved:
                    self.move(gp - self._drag_origin)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            if self._resizing:
                # 缩放结束：轻弹一下反馈并记住大小
                self._resizing = False
                self.anim.play("bounce")
                self.say("大小合适吗？可以再拖角角调~")
            elif not self._moved:
                self.pet()               # 单击宠物 = 抚摸
            if self._moved:
                self._save()             # 记住新位置
        self._drag_origin = None
        self._press_global = None
        self._moved = False
        self._resizing = False

    def contextMenuEvent(self, event) -> None:
        menu = build_menu(self.state, self._actions())
        menu.exec(event.globalPosition().toPoint())

    # ------------------------------------------------------------ 状态循环
    def _on_status_tick(self) -> None:
        self.state.tick()
        self.extras.check_reminders()
        self._sync_roam()  # 饥饿/疲惫时自动停下散步
        if self.status_panel.isVisible():
            self.status_panel.refresh()

    def _after_change(self) -> None:
        """任何会影响画面/数值的操作后统一收尾。"""
        self.anim.mood_changed()
        self._sync_roam()  # 心情变化会影响是否想散步
        if self.status_panel.isVisible():
            self.status_panel.refresh()
        self.state.save()

    # ------------------------------------------------------------ 互动动作
    def _gust_here(self, force: float = 6.0) -> None:
        """互动时在宠物位置吹散天气粒子（仅下雪/花瓣/落叶有意义）。"""
        if self.weather is not None and self.weather.weather != "clear":
            self.weather.gust(self.x() + self._size // 2, self.y() + self._size // 2,
                              radius=160, force=force)

    def pet(self) -> None:
        """抚摸：蹭蹭、歪头、眨眼、撒娇表情，好感度上升。"""
        self.state.change(affection=2.5, energy=-0.2)
        self.anim.play("nuzzle" if random.random() < 0.6 else
                       random.choice(["headshake", "paw", "blink", "tailwag"]))
        self.say(random.choice(BUBBLES["pet"] + BUBBLES["nuzzle"]))
        self._gust_here()
        self._after_change()

    def feed(self, key: str) -> None:
        """喂食分阶段：低头扒拉食物 → 咀嚼（eat）→ 眯眼笑脸（eat_full）+ 吃饱气泡。

        饱食度 / 体力 / 好感度由 state.feed 同步更新并存档。
        """
        ok, msg = self.state.feed(key)
        if not ok:
            self.say(msg)
            return
        self.anim.play("eat")
        self.say(random.choice(BUBBLES["eat"]))  # 低头扒拉 / 咀嚼阶段
        # 进食结束后切「眯眼笑脸」并弹出吃饱提示
        QTimer.singleShot(1350, lambda: self._feed_full(msg))
        self._after_change()

    def _feed_full(self, msg: str = "") -> None:
        self.anim.play("eat_full")
        self.say(msg if msg in BUBBLES["full"] else random.choice(BUBBLES["full"]))
        if self.state.species == "dog":
            QTimer.singleShot(950, lambda: self.anim.play("tailwag"))

    def show_mood(self, kind: str) -> None:
        """主动展示某种情绪（委屈 / 困倦 / 惊讶 / 开心蹦跳），动作与表情联动。"""
        action = {"sad": "sad", "sleepy": "sleepy", "surprised": "surprised",
                  "bounce": "bounce", "happy": "tailwag"}.get(kind)
        if action:
            self.anim.play(action)
            pool = BUBBLES.get(kind) or BUBBLES.get("bounce")
            if pool:
                self.say(random.choice(pool))

    def play(self) -> None:
        if self.state.energy < 12 or self.state.satiety < 10:
            self.say("有点没力气…先吃点东西吧")
            self.anim.play("shy")
            return
        self.state.change(energy=-6, affection=5, satiety=-2)
        self.anim.play("paw")
        QTimer.singleShot(600, lambda: self.anim.play("bounce"))  # noqa: E731
        self.say(random.choice(BUBBLES["play"]))
        self._gust_here(force=10)  # 玩耍时把雪花 / 花瓣扬起来
        self._after_change()

    def clean(self) -> None:
        self.state.change(cleanliness=45, affection=2)
        self.anim.play("clean")
        self.say(random.choice(BUBBLES["clean"]))
        self._gust_here(force=4)
        self._after_change()

    def toggle_outfit(self, key: str) -> None:
        worn, msg = self.state.toggle_outfit(key)
        if msg:
            self.say(msg)
        if worn:
            self.anim.play("dress")    # 转身 + 晃身子的换装过渡
            QTimer.singleShot(500, lambda: self.say(random.choice(BUBBLES["dress"])))
        elif not msg:
            self.say("还没拥有这件衣服，去小卖部看看吧~")
        self._after_change()

    def clear_outfits(self) -> None:
        self.state.outfits = []
        self.say("全部脱下，清爽！")
        self.anim.play("dress")
        self._after_change()

    def switch_species(self, species: str) -> None:
        if species not in ("cat", "dog"):
            return
        self.state.species = species
        self.anim.play("wiggle")
        self.say(random.choice(BUBBLES["switch"]))
        self._after_change()

    def switch_cat_style(self, key: str) -> None:
        """切换小猫造型（10 款 3D 建模 + 经典款）。"""
        if key not in CAT_STYLES:
            return
        self.state.species = "cat"
        self.state.cat_style = key
        self.anim.play("wiggle")
        self.say(f"换上「{CAT_STYLES[key]['name']}」造型啦~")
        self._after_change()

    def set_scene(self, key: str) -> None:
        if key not in SCENES:
            return
        self.state.scene = key
        self.say(SCENES[key]["tip"])
        self.anim.play("bounce")
        self._after_change()

    def reset_pet(self) -> None:
        self.state.reset()
        self._apply_size(int(round(WINDOW_SIZE * self.state.pet_scale)))
        self.place_default()
        self.anim.play("wiggle")
        if self.weather is not None:
            self.weather.set_weather(self.state.weather)
        self._sync_roam()
        self.say("重新认识一下吧，请多关照~")
        self._after_change()

    # ------------------------------------------------------------ 商店 / 换装 / 扩展
    def open_wardrobe(self) -> None:
        """打开带试穿预览的换装面板。"""
        if self._wardrobe is not None and self._wardrobe.isVisible():
            self._wardrobe.raise_()
            return
        self._wardrobe = WardrobeDialog(
            self.state, self.bank,
            on_wear=self.toggle_outfit,
            on_clear=self.clear_outfits,
            on_message=self.say,
            parent=None,
        )
        self._wardrobe.show()

    def open_shop(self) -> None:
        if self._shop is not None and self._shop.isVisible():
            self._shop.raise_()
            return
        self._shop = ShopDialog(
            self.state,
            on_feed=self.feed,
            on_wear=self._shop_wear_feedback,
            on_message=self.say,
            parent=None,
        )
        self._shop.show()

    def _shop_wear_feedback(self, key: str) -> None:
        """商店里已由 state.toggle_outfit 完成切换，这里只负责动画。"""
        self.anim.play("dress")
        self._after_change()

    def quit_app(self) -> None:
        self._save()
        self.anim.stop()
        self._roam_timer.stop()
        if self.weather is not None:
            self.weather.stop()
        self.bubble.hide()
        self.status_panel.hide()
        QApplication.instance().quit()

    def closeEvent(self, event) -> None:
        self._save()
        super().closeEvent(event)

    # ------------------------------------------------------------ 菜单回调表
    def _actions(self) -> dict:
        return {
            "species": self.switch_species,
            "cat_style": self.switch_cat_style,
            "outfit": self.toggle_outfit,
            "clear_outfits": self.clear_outfits,
            "feed": self.feed,
            "pet": self.pet,
            "play": self.play,
            "clean": self.clean,
            "status": self.show_status,
            "scene": self.set_scene,
            "weather": self.set_weather,
            "roam": self.set_roam,
            "scale": self.set_pet_scale,
            "wardrobe": self.open_wardrobe,
            "mood": self.show_mood,
            "sign_in": self.extras.sign_in,
            "shop": self.open_shop,
            "focus": self.extras.toggle_focus,
            "add_reminder": lambda: self.extras.add_reminder(None),
            "list_reminders": lambda: self.extras.list_reminders(None),
            "reset": self.reset_pet,
            "quit": self.quit_app,
        }
