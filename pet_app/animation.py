# -*- coding: utf-8 -*-
"""轻量动画控制器：单个 30FPS 定时器 + 正弦缓动曲线，无视频/无 GIF 依赖。

所有动作都只是「换帧 + 轻微旋转/缩放/位移」，参数交给 AssetBank.compose 合成，
因此 CPU 占用很低，同时能表达眨眼、摇头、摇尾、抬前爪、开心弹跳等反馈。
"""

from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QPixmap

from .config import (
    ANIM_TICK_MS, DIRTY_CLEANLINESS, IDLE_BLINK_MAX_MS, IDLE_BLINK_MIN_MS,
)
from .resources import AssetBank
from .state import PetState

# 动作时长（毫秒）
DURATIONS = {
    "blink": 260, "headshake": 900, "tailwag": 1100, "paw": 900,
    "wiggle": 900, "eat": 1200, "shy": 1100, "clean": 1200, "bounce": 700,
    "walk": 600,  # 散步小跑（持续动作，由 walking 标志循环驱动）
}


class AnimationController(QObject):
    """emit frame_ready(QPixmap)，主窗口只需 setPixmap。"""

    frame_ready = Signal(QPixmap)

    def __init__(self, bank: AssetBank, state: PetState, parent=None) -> None:
        super().__init__(parent)
        self.bank = bank
        self.state = state
        self.action: str | None = None
        self._t0 = 0.0
        self._epoch = time.monotonic()
        self._last_key: tuple | None = None
        # 漫游状态：walking 为是否处于行走中，facing 为朝向（1 右 / -1 左）
        self.walking: bool = False
        self.facing: int = 1

        self._timer = QTimer(self)
        self._timer.setInterval(ANIM_TICK_MS)
        self._timer.timeout.connect(self._on_tick)

        # 待机随机动作（眨眼 / 活泼时的小动作）
        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.timeout.connect(self._idle_action)
        self._schedule_idle()

    # ------------------------------------------------------------ 对外接口
    def start(self) -> None:
        self._timer.start()
        self._schedule_idle()
        self.render(force=True)

    def stop(self) -> None:
        self._timer.stop()
        self._idle_timer.stop()

    def play(self, action: str) -> None:
        """播放一次性动作；未知动作名安全忽略。walk 由 set_walking 管理，不直接播放。"""
        if action not in DURATIONS or action == "walk":
            return
        self.action = action
        self._t0 = time.monotonic()
        self.render(force=True)

    def set_walking(self, walking: bool, facing: int = 1) -> None:
        """开始/停止散步，并设置朝向；朝向翻转会立即重绘。"""
        facing = 1 if facing >= 0 else -1
        if self.walking == walking and self.facing == facing:
            return
        self.walking = walking
        self.facing = facing
        self.render(force=True)

    def render(self, force: bool = False) -> None:
        """按当前状态计算一帧并发出信号；参数无变化时跳过合成以省 CPU。"""
        frame, rot, scale, dx, dy = self._params()
        sy = 1.0
        style = self.state.cat_style if self.state.species == "cat" else "classic"
        # 3D 造型图只有静态一张，用轻微纵向形变模拟表情，避免"眨眼没反应"
        if style != "classic":
            if self.action == "blink":
                sy = 0.95
            elif self.action == "eat":
                sy = 0.97
            elif frame in ("hungry", "shy"):
                dy -= 4  # 低头失落 / 害羞下蹲
            if self.walking and frame == "play":
                sy = 0.97  # 小跑时轻微起伏
        dirty = self.state.cleanliness < DIRTY_CLEANLINESS
        flip = self.facing < 0  # 朝左走时水平镜像
        key = (self.state.species, style, frame, round(rot, 2), round(scale, 3),
               round(sy, 3), round(dx, 1), round(dy, 1), tuple(self.state.outfits),
               self.state.scene, dirty, flip)
        if not force and key == self._last_key:
            return
        self._last_key = key
        pm = self.bank.compose(
            self.state.species, frame, self.state.outfits, self.state.scene,
            style=style, rotation=rot, scale=scale, sy=sy, dx=dx, dy=dy, dirty=dirty,
            flip=flip,
        )
        self.frame_ready.emit(pm)

    def mood_changed(self) -> None:
        """状态/换装/切场景后强制重绘。"""
        self.render(force=True)

    # ------------------------------------------------------------ 内部
    def _on_tick(self) -> None:
        if self.action and time.monotonic() - self._t0 >= DURATIONS[self.action] / 1000.0:
            self.action = None
        self.render()

    def _schedule_idle(self) -> None:
        self._idle_timer.start(random.randint(IDLE_BLINK_MIN_MS, IDLE_BLINK_MAX_MS))

    def _idle_action(self) -> None:
        if self.action is None:
            mood = self.state.mood()
            if mood == "lively" and random.random() < 0.45:
                self.play(random.choice(["tailwag", "paw", "headshake"]))
            elif mood == "dirty" and random.random() < 0.4:
                self.play("shy")
            else:
                self.play("blink")
        self._schedule_idle()

    def _params(self) -> tuple[str, float, float, float, float]:
        """返回 (帧名, 旋转角, 缩放, x位移, y位移)。"""
        now = time.monotonic()
        mood = self.state.mood()
        # 待机呼吸：不同情绪的幅度不同，状态好时更活泼
        amp = {"lively": 1.8, "idle": 1.0, "hungry": 0.35,
               "tired": 0.3, "dirty": 0.5}.get(mood, 1.0)
        phase = (now - self._epoch) * 2 * math.pi / 2.8
        scale = 1.0 + 0.012 * amp * math.sin(phase)
        dy = 1.5 * amp * math.sin(phase)
        rot = dx = 0.0
        frame = self.state.base_frame()

        if self.action is None:
            if self.walking:
                # 小跑：两步一循环的上下颠簸 + 轻微前倾摆动
                stride = (now - self._epoch) * 2 * math.pi / 0.42
                frame = "play"                      # 抬爪跑动帧
                dy -= 6 * abs(math.sin(stride))     # 始终向上跳，像踮脚小跑
                rot = 3.5 * math.sin(stride) * self.facing
                scale += 0.02 * abs(math.sin(stride))
            elif mood == "dirty":
                dx = 2.5 * math.sin(phase * 0.5)   # 害羞地小幅躲闪
            return frame, rot, scale, dx, dy

        a = self.action
        u = min(1.0, (now - self._t0) / (DURATIONS[a] / 1000.0))
        env = math.sin(math.pi * u)                 # 0→1→0 的柔和包络
        decay = 1.0 - u

        if a == "blink":
            frame = "blink"
        elif a == "headshake":                      # 摇头
            rot = 9 * math.sin(2 * math.pi * 3 * u) * decay
        elif a == "tailwag":                        # 摇尾 / 开心
            frame = "happy"
            rot = 4.5 * math.sin(2 * math.pi * 4 * u) * decay
            scale += 0.018 * math.sin(2 * math.pi * 4 * u)
        elif a == "paw":                            # 抬前爪
            frame = "play"
            dy -= 12 * env
            rot = -3 * env
        elif a == "wiggle":                         # 换装反馈：转个小圈
            frame = "happy"
            rot = 7 * math.sin(2 * math.pi * 1.5 * u) * decay
            scale += 0.055 * env
            dy -= 7 * env
        elif a == "eat":                            # 吃东西：一点一点点头
            frame = "happy"
            dy -= 4 * abs(math.sin(2 * math.pi * 2 * u)) * decay
            rot = 2 * math.sin(2 * math.pi * 2 * u) * decay
        elif a == "shy":                            # 脏脏时躲避
            frame = "shy"
            dx = -9 * env
            scale -= 0.03 * env
        elif a == "clean":                          # 清洁：抖抖毛
            frame = "happy"
            rot = 6 * math.sin(2 * math.pi * 3 * u) * decay
            scale += 0.02 * env
        elif a == "bounce":
            frame = "happy"
            dy -= 10 * env
            scale += 0.03 * env
        return frame, rot, scale, dx, dy
