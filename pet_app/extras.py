# -*- coding: utf-8 -*-
"""可选扩展：每日签到、专注模式、日程提醒。

这些功能都挂在同一个 1 秒主循环上，不额外开线程，保持轻量。
"""

from __future__ import annotations

import time

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QInputDialog, QMessageBox

from .config import BUBBLES
from .state import PetState

FOCUS_MINUTES = 25


class Extras(QObject):
    """由主窗口持有，提供签到 / 专注 / 提醒的业务逻辑。"""

    def __init__(self, state: PetState, say, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.say = say                       # say(text) 气泡回调
        self.focus_left = 0                  # 剩余秒数
        self._focus_timer = QTimer(self)
        self._focus_timer.setInterval(1000)
        self._focus_timer.timeout.connect(self._focus_tick)
        if state.focus_mode:
            self.focus_left = FOCUS_MINUTES * 60
            self._focus_timer.start()

    # ------------------------------------------------------------ 签到
    def sign_in(self) -> None:
        ok, msg = self.state.daily_sign_in()
        self.say(msg)
        self.state.save()

    # ------------------------------------------------------------ 专注模式
    def toggle_focus(self) -> None:
        if self.state.focus_mode:
            self.state.focus_mode = False
            self.focus_left = 0
            self._focus_timer.stop()
            self.say("专注结束啦，一起伸个懒腰~")
        else:
            self.state.focus_mode = True
            self.focus_left = FOCUS_MINUTES * 60
            self._focus_timer.start()
            self.say(BUBBLES["focus"][0])
        self.state.save()

    def _focus_tick(self) -> None:
        self.focus_left -= 1
        if self.focus_left <= 0:
            self.state.focus_mode = False
            self._focus_timer.stop()
            # 专注完成奖励一点金币和好感
            self.state.coins += 10
            self.state.change(affection=2)
            self.say("专注完成！奖励 10 金币，休息一下吧~")
            self.state.save()
        elif self.focus_left % 300 == 0:
            self.say(f"还有 {self.focus_left // 60} 分钟，我安静陪着你")

    # ------------------------------------------------------------ 日程提醒
    def add_reminder(self, parent=None) -> None:
        text, ok = QInputDialog.getText(parent, "添加日程提醒", "提醒内容（例如：喝水、站起来走走）：")
        if not ok or not text.strip():
            return
        clock, ok2 = QInputDialog.getText(parent, "添加日程提醒", "提醒时间，24 小时制 HH:MM（例如 15:30）：")
        if not ok2:
            return
        try:
            hh, mm = clock.strip().split(":")
            hh, mm = int(hh), int(mm)
            assert 0 <= hh < 24 and 0 <= mm < 60
            clock = f"{hh:02d}:{mm:02d}"
        except (ValueError, AssertionError):
            QMessageBox.information(parent, "提示", "时间格式不对，请写成 15:30 这样~")
            return
        self.state.reminders.append({"time": clock, "text": text.strip(), "date": ""})
        self.state.save()
        self.say(f"记下啦，{clock} 提醒你{text.strip()}！")

    def list_reminders(self, parent=None) -> None:
        if self.state.reminders:
            lines = "\n".join(f"· {r['time']}  {r['text']}" for r in self.state.reminders)
            box = QMessageBox(parent)
            box.setWindowTitle("日程提醒")
            box.setText(f"当前提醒：\n\n{lines}\n\n要清空全部提醒吗？")
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.button(QMessageBox.Yes).setText("清空")
            box.button(QMessageBox.No).setText("保留")
            if box.exec() == QMessageBox.Yes:
                self.state.reminders.clear()
                self.state.save()
                self.say("提醒清空啦~")
        else:
            self.say("还没有日程提醒哦")

    def check_reminders(self) -> None:
        """每秒由主窗口调用；到点弹一次气泡，同一天不重复。"""
        now = time.strftime("%H:%M")
        today = time.strftime("%Y-%m-%d")
        for r in self.state.reminders:
            if r.get("date") == today:
                continue
            if r["time"] <= now:
                r["date"] = today
                self.say(f"⏰ {r['text']} · {BUBBLES['remind'][0]}")
                self.state.save()

    # ------------------------------------------------------------ 状态文本
    def focus_text(self) -> str:
        return f"专注中 {self.focus_left // 60}:{self.focus_left % 60:02d}" if self.state.focus_mode else ""
