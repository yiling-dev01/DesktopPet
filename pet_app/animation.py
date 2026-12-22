# -*- coding: utf-8 -*-
"""轻量动画控制器：单个 30FPS 定时器 + 正弦缓动曲线，无视频/无 GIF 依赖。

版本三重点：
  * 行走时播放「四足循环走路帧」（由 gait.GaitEngine 网格形变生成，四肢交替
    抬起落下、身体起伏，步伐 0.55 倍平缓），不再只是整张图平移；
  * 停止移动时自动切「站立待机」（爪子轻轻交替微动 + 头部小幅左右张望）；
  * 表情区分清晰：开心 / 委屈 / 困倦 / 吃饱 / 惊讶 / 撒娇，动作与表情同步联动；
  * 心情高时走路带蹦跳、摇尾；心情低落时耷拉耳朵、动作放缓。

所有参数交给 AssetBank.compose 合成，缓存形变帧，CPU 占用低。
"""

from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QPixmap

from .config import (
    ANIM_TICK_MS, DIRTY_CLEANLINESS, IDLE_BLINK_MAX_MS, IDLE_BLINK_MIN_MS,
    IDLE_CYCLE_MS, WALK_CYCLE_MS,
)
from .gait import GAIT_FRAMES
from .resources import AssetBank
from .state import PetState

# 一次性动作时长（毫秒）
DURATIONS = {
    "blink": 260, "headshake": 900, "tailwag": 1100, "paw": 900,
    "wiggle": 900, "eat": 1400, "eat_full": 1000, "shy": 1100,
    "clean": 1200, "bounce": 700, "nuzzle": 1100, "sleepy": 1600,
    "surprised": 800, "sad": 1200, "dress": 1000,
}

# 动作 → 表情映射（动作与表情同步联动）
ACTION_EXPRESSION = {
    "eat":       "none",      # 进食阶段靠低头/咀嚼形变表达，末尾由 eat_full 接眯眼笑脸
    "eat_full":  "full",      # 吃饱：眯眼笑脸 + 满足音符
    "nuzzle":    "nuzzle",    # 蹭蹭撒娇：歪头 + 爱心
    "sad":       "sad",       # 委屈：耷拉耳朵 + 省略号
    "sleepy":    "sleepy",    # 困倦：眼皮下沉 + Zzz
    "surprised": "surprised", # 惊讶：上提 + 叹号
    "shy":       "shy",       # 害羞躲避
    "tailwag":   "happy",     # 开心摇尾
    "bounce":    "happy",     # 开心蹦跳
    "wiggle":    "happy",     # 换装转圈
    "dress":     "happy",     # 换装转身晃身
    "headshake": "happy",
    "paw":       "happy",
    "clean":     "happy",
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
        """播放一次性动作；未知动作名安全忽略。"""
        if action not in DURATIONS:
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
        gait_mode = "none"
        gait_phase = 0
        expression = ACTION_EXPRESSION.get(self.action or "", "none")

        style = self.state.cat_style if self.state.species == "cat" else "classic"
        mood = self.state.mood()
        sluggish = mood in ("hungry", "tired", "dirty")

        now = time.monotonic()
        if self.walking and self.action is None:
            # 行走：四足循环步态帧，步伐 0.55 倍；
            # 心情低落更慢、心情高时略快且偶尔蹦跳
            cycle = WALK_CYCLE_MS * (1.45 if sluggish else (0.85 if mood == "lively" else 1.0))
            gait_phase = int((now - self._epoch) * 1000 / cycle) % GAIT_FRAMES
            gait_mode = "walk"
            if sluggish and expression == "none":
                expression = "sad"       # 没精神地慢慢走，耳朵耷拉
            elif mood == "lively" and (gait_phase % 3 == 0):
                dy -= 5                  # 心情高：走两步蹦一下
                expression = "happy"
        elif not self.walking:
            # 站立待机：爪子微动 + 头部小幅左右张望
            gait_phase = int((now - self._epoch) * 1000 / IDLE_CYCLE_MS) % GAIT_FRAMES
            gait_mode = "idle"
            if expression == "none":
                if mood == "dirty":
                    expression = "shy"
                elif mood in ("hungry", "tired"):
                    expression = "sad"   # 委屈 / 无精打采

        # 3D 造型图只有静态一张，用轻微纵向形变模拟表情，避免"眨眼没反应"
        if style != "classic":
            if self.action == "blink":
                sy = 0.95
            elif self.action == "eat":
                sy = 0.97
            elif frame in ("hungry", "shy"):
                dy -= 4  # 低头失落 / 害羞下蹲

        dirty = self.state.cleanliness < DIRTY_CLEANLINESS
        flip = self.facing < 0  # 朝左走时水平镜像
        key = (self.state.species, style, frame, round(rot, 2), round(scale, 3),
               round(sy, 3), round(dx, 1), round(dy, 1), tuple(self.state.outfits),
               self.state.scene, dirty, flip, gait_mode, gait_phase, expression)
        if not force and key == self._last_key:
            return
        self._last_key = key
        pm = self.bank.compose(
            self.state.species, frame, self.state.outfits, self.state.scene,
            style=style, rotation=rot, scale=scale, sy=sy, dx=dx, dy=dy, dirty=dirty,
            flip=flip, gait_mode=gait_mode, gait_phase=gait_phase, expression=expression,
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
        if self.action is None and not self.walking:
            mood = self.state.mood()
            if mood == "lively" and random.random() < 0.5:
                self.play(random.choice(["tailwag", "paw", "headshake", "nuzzle", "bounce"]))
            elif mood in ("hungry", "tired") and random.random() < 0.45:
                self.play(random.choice(["sad", "sleepy"]))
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
                # 四足走路：轻微前倾摆动，步态帧由 gait 引擎生成
                stride = (now - self._epoch) * 2 * math.pi / 0.66
                rot = 2.2 * math.sin(stride) * self.facing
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
        elif a == "dress":                          # 换装：转身 + 晃身子过渡
            frame = "happy"
            # 先水平压扁模拟「转身」，再左右晃身
            turn = math.sin(math.pi * min(1.0, u * 2.0))
            scale *= max(0.18, 1.0 - 0.78 * turn)
            rot = 8 * math.sin(2 * math.pi * 2 * u) * decay
            dy -= 6 * env
        elif a == "eat":                            # 进食：低头扒拉食物 + 嘴巴咀嚼
            frame = "play"
            dy -= 5 * abs(math.sin(2 * math.pi * 2.5 * u)) * decay  # 一低头一抬头
            rot = 4 * math.sin(2 * math.pi * 2.5 * u) * decay
            scale += 0.02 * abs(math.sin(2 * math.pi * 5 * u))       # 咀嚼的细微鼓动
        elif a == "eat_full":                       # 吃饱：眯眼笑脸满足晃动
            frame = "happy"
            rot = 4 * math.sin(2 * math.pi * 2 * u) * decay
            dy -= 4 * env
            scale += 0.025 * env
        elif a == "nuzzle":                         # 抚摸：蹭蹭 + 歪头撒娇
            frame = "happy"
            rot = -8 * env + 3 * math.sin(2 * math.pi * 2 * u) * decay
            dx = 5 * math.sin(2 * math.pi * 2 * u) * decay
            dy -= 3 * env
        elif a == "sad":                            # 委屈：低头 + 轻轻缩一下
            frame = "hungry"
            dy += 6 * env
            scale -= 0.04 * env
        elif a == "sleepy":                         # 困倦：慢慢下沉、轻微晃
            frame = "hungry"
            dy += 7 * env
            rot = 2 * math.sin(2 * math.pi * u) * decay
        elif a == "surprised":                      # 惊讶：向上弹一下
            frame = "play"
            dy -= 14 * env
            scale += 0.06 * env
        elif a == "shy":                            # 脏脏时躲避
            frame = "shy"
            dx = -9 * env
            scale -= 0.03 * env
        elif a == "clean":                          # 清洁：抖抖毛
            frame = "happy"
            rot = 6 * math.sin(2 * math.pi * 3 * u) * decay
            scale += 0.02 * env
        elif a == "bounce":                         # 开心蹦跳
            frame = "happy"
            dy -= 12 * env
            scale += 0.03 * env
        return frame, rot, scale, dx, dy
