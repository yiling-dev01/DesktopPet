# -*- coding: utf-8 -*-
"""悬浮宠物主窗口。

窗口行为：无边框 + 透明背景 + 始终置顶 + 不抢系统焦点 + 默认停靠桌面角落 +
鼠标拖拽移动（移动距离小于阈值时判定为点击抚摸），启动即显示，无需任何配置。
"""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QMouseEvent, QPixmap
from PySide6.QtWidgets import QApplication, QLabel

from .animation import AnimationController
from .config import (
    BUBBLES, CAT_STYLES, ROAM_EDGE_MARGIN, ROAM_GROUND_RATIO, ROAM_PAUSE_MAX_MS,
    ROAM_PAUSE_MIN_MS, ROAM_RESUME_MS, ROAM_SPEED, ROAM_STEP_MS,
    SCENES, STATUS_TICK_MS, WEATHERS, WINDOW_SIZE,
)
from .extras import Extras
from .menus import build_menu
from .resources import AssetBank
from .state import PetState
from .weather import WeatherLayer
from .widgets import Bubble, FloatingWindow, ShopDialog, StatusPanel, apply_no_activate

DRAG_THRESHOLD = 5  # 像素：小于此距离视为点击而非拖动


class PetWindow(FloatingWindow):
    def __init__(self, state: PetState, bank: AssetBank, weather: WeatherLayer | None = None) -> None:
        super().__init__()
        self.state = state
        self.bank = bank
        self.weather = weather
        self.setWindowTitle("桌面小宠物")
        self.setFixedSize(WINDOW_SIZE, WINDOW_SIZE)

        # 宠物图层：QLabel + QPixmap，四周透明像素自然形成柔和边缘
        self.pet_label = QLabel(self)
        self.pet_label.setGeometry(0, 0, WINDOW_SIZE, WINDOW_SIZE)
        self.pet_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)  # 鼠标事件交给窗口
        self.pet_label.setAlignment(Qt.AlignCenter)

        self.bubble = Bubble()
        self.status_panel = StatusPanel(state)
        self._shop: ShopDialog | None = None

        self.anim = AnimationController(bank, state, self)
        self.anim.frame_ready.connect(self._on_frame)
        self.extras = Extras(state, self.say, self)

        # 交互与拖拽状态
        self._drag_origin = None
        self._press_global = None
        self._moved = False

        # 漫游状态：_roam_target 为当前目标屏幕坐标，None 表示停留中
        self._roam_target: QPoint | None = None
        self._roam_facing = 1
        self._pause_until = 0.0  # monotonic 时间戳，之前暂停漫游到此为止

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
        x, y = g.right() - WINDOW_SIZE - 12, g.bottom() - WINDOW_SIZE - 8
        pos = self.state.pos
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            px, py = int(pos[0]), int(pos[1])
            if g.left() <= px <= g.right() - 40 and g.top() <= py <= g.bottom() - 40:
                x, y = px, py
        self.move(x, y)

    def _on_frame(self, pm: QPixmap) -> None:
        """动画引擎产出的一帧：缩放到窗口尺寸后显示。"""
        scaled = pm.scaled(WINDOW_SIZE, WINDOW_SIZE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.pet_label.setPixmap(scaled)

    # ------------------------------------------------------------ 漫游散步
    def _roam_area(self) -> tuple[int, int, int, int] | None:
        """返回宠物可活动的屏幕矩形 (left, top, right, bottom)。"""
        screen = QApplication.primaryScreen() or (QGuiApplication.screens() or [None])[0]
        if screen is None:
            return None
        g = screen.availableGeometry()
        left, right = g.left() + ROAM_EDGE_MARGIN, g.right() - WINDOW_SIZE - ROAM_EDGE_MARGIN
        top = g.top() + ROAM_EDGE_MARGIN
        bottom = g.top() + int(g.height() * ROAM_GROUND_RATIO) - WINDOW_SIZE
        if right < left or bottom < top:
            return None
        return left, top, right, bottom

    def _sluggish(self) -> bool:
        """状态差（饥饿/疲惫/脏）时改为慢悠悠地挪动，而不是彻底定住。"""
        return self.state.mood() in ("hungry", "tired", "dirty")

    def _sync_roam(self) -> None:
        """按存档开关启停漫游；状态差时降速而非停用。"""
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
        self._sync_roam()
        self.say("我来回走走~" if enabled else "我就在这儿陪你~")
        self._after_change()

    def _pick_roam_target(self, area: tuple[int, int, int, int]) -> None:
        """随机挑一个目标点，偏向水平移动（更像散步），并更新朝向。"""
        import time as _time
        left, top, right, bottom = area
        cx = self.x()
        # 状态差时步子迈得短一些，看起来没精神但仍在慢慢走动
        span = (25, 120) if self._sluggish() else (40, 360)
        # 70% 概率沿水平方向走一段，30% 完全随机
        if random.random() < 0.7:
            tx = cx + random.choice([-1, 1]) * random.randint(*span)
            ty = self.y() + random.randint(-40, 40)
        else:
            tx, ty = random.randint(left, right), random.randint(top, bottom)
        self._roam_target = QPoint(max(left, min(right, tx)), max(top, min(bottom, ty)))
        self._roam_facing = 1 if self._roam_target.x() >= cx else -1
        self.anim.set_walking(True, self._roam_facing)

    def _on_roam_step(self) -> None:
        import time as _time
        area = self._roam_area()
        if area is None:
            return
        if not self.state.roam_enabled:
            self._sync_roam()
            return
        if _time.monotonic() < self._pause_until:
            if self.anim.walking:
                self.anim.set_walking(False, self._roam_facing)
            return

        if self._roam_target is None:
            # 停留结束才出发：用定时器的一次性回调安排停留
            if not hasattr(self, "_roam_wait") or self._roam_wait is None:
                self._roam_wait = QTimer(self)
                self._roam_wait.setSingleShot(True)
                self._roam_wait.timeout.connect(self._on_roam_pause_done)
            if not self._roam_wait.isActive():
                lo, hi = (ROAM_PAUSE_MIN_MS, ROAM_PAUSE_MAX_MS)
                if self._sluggish():
                    lo, hi = int(hi * 0.7), int(hi * 1.3)  # 没精神时多歇一会儿
                self._roam_wait.start(random.randint(lo, hi))
                self.anim.set_walking(False, self._roam_facing)
            return

        # 朝目标逐帧移动（低落时步速放缓）
        dx = self._roam_target.x() - self.x()
        dy = self._roam_target.y() - self.y()
        step = ROAM_SPEED * (0.55 if self._sluggish() else 1.0)
        if abs(dx) > step:
            self.move(self.x() + (step if dx > 0 else -step), self.y())
        elif abs(dy) > step:
            self.move(self.x(), self.y() + (step if dy > 0 else -step))
        else:
            self.move(self._roam_target.x(), self._roam_target.y())
            self._roam_target = None  # 到达，进入停留
            self.anim.set_walking(False, self._roam_facing)

        # 气泡跟随宠物
        if self.bubble.isVisible():
            self.bubble.move(self.x() + WINDOW_SIZE // 2 - self.bubble.width() // 2,
                             self.y() - 42)

    def _on_roam_pause_done(self) -> None:
        import time as _time
        if self.state.roam_enabled and _time.monotonic() >= self._pause_until:
            area = self._roam_area()
            if area:
                self._pick_roam_target(area)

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
        self.bubble.say(text, self.x() + WINDOW_SIZE // 2, self.y() + 20)

    def show_status(self) -> None:
        screen = QApplication.primaryScreen()
        g = screen.availableGeometry() if screen else None
        x = self.x() - self.status_panel.width() - 8
        y = self.y() - 20
        if g:
            if x < g.left():
                x = self.x() + WINDOW_SIZE + 8
            x = min(x, g.right() - self.status_panel.width())
            y = max(g.top(), min(y, g.bottom() - self.status_panel.height()))
        self.status_panel.move(x, y)
        self.status_panel.refresh()
        self.status_panel.show()
        self.status_panel.raise_()

    # ------------------------------------------------------------ 鼠标：拖拽与点击
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            import time as _time
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._press_global = event.globalPosition().toPoint()
            self._moved = False
            # 用户要手动控制：暂停自动漫游一段时间
            self._pause_until = _time.monotonic() + ROAM_RESUME_MS / 1000.0
            self._roam_target = None
            self.anim.set_walking(False, self._roam_facing)
        # 不调用基类拖动逻辑，本窗口单独处理以区分点击

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            gp = event.globalPosition().toPoint()
            if (gp - self._press_global).manhattanLength() > DRAG_THRESHOLD:
                self._moved = True
                # 拖动时气泡和状态面板不跟随，松开后再归位，保持轻量
                self.bubble.hide()
            if self._moved:
                self.move(gp - self._drag_origin)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton and not self._moved:
            self.pet()               # 单击宠物 = 抚摸
        if self._moved:
            self._save()             # 记住新位置
        self._drag_origin = None
        self._press_global = None
        self._moved = False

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
            self.weather.gust(self.x() + WINDOW_SIZE // 2, self.y() + WINDOW_SIZE // 2,
                              radius=160, force=force)

    def pet(self) -> None:
        self.state.change(affection=2.0, energy=-0.2)
        self.anim.play(random.choice(["headshake", "paw", "blink", "tailwag"]))
        self.say(random.choice(BUBBLES["pet"]))
        self._gust_here()
        self._after_change()

    def feed(self, key: str) -> None:
        ok, msg = self.state.feed(key)
        self.say(msg)
        if not ok:
            return
        self.anim.play("eat")
        # 吃饱后的开心 / 摇尾 / 眯眼反馈
        wag = "tailwag" if self.state.species == "dog" else "wiggle"
        QTimer.singleShot(750, lambda a=wag: self.anim.play(a))
        self._after_change()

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
            self.anim.play("wiggle")   # 换装的可爱动画反馈
        elif not msg:
            self.say("还没拥有这件衣服，去小卖部看看吧~")
        self._after_change()

    def clear_outfits(self) -> None:
        self.state.outfits = []
        self.say("全部脱下，清爽！")
        self.anim.play("wiggle")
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
        self.place_default()
        self.anim.play("wiggle")
        if self.weather is not None:
            self.weather.set_weather(self.state.weather)
        self._sync_roam()
        self.say("重新认识一下吧，请多关照~")
        self._after_change()

    # ------------------------------------------------------------ 商店 / 扩展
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
        self.anim.play("wiggle")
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
            "sign_in": self.extras.sign_in,
            "shop": self.open_shop,
            "focus": self.extras.toggle_focus,
            "add_reminder": lambda: self.extras.add_reminder(None),
            "list_reminders": lambda: self.extras.list_reminders(None),
            "reset": self.reset_pet,
            "quit": self.quit_app,
        }
