# -*- coding: utf-8 -*-
"""桌面悬浮宠物 · 程序入口。

启动后直接显示宠物，无需登录或任何配置。
开发运行： python main.py
打包运行： build/build_exe.bat 生成 dist/DesktopPet/DesktopPet.exe
"""

from __future__ import annotations

import sys

from PySide6.QtCore import QSharedMemory
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from pet_app.config import ICONS_DIR, WEATHERS, WEATHER_ORDER
from pet_app.pet_window import PetWindow
from pet_app.resources import AssetBank
from pet_app.state import PetState
from pet_app.weather import WeatherLayer


def build_tray(app: QApplication, win: PetWindow) -> QSystemTrayIcon | None:
    """系统托盘：因为窗口无任务栏图标，托盘是隐藏后找回/退出的入口。"""
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None
    icon_path = ICONS_DIR / "app.ico"
    tray = QSystemTrayIcon(QIcon(str(icon_path)) if icon_path.exists() else QIcon(), app)
    tray.setToolTip("桌面小宠物 · 右键查看更多")
    menu = QMenu()
    menu.addAction("显示 / 隐藏宠物", lambda: win.hide() if win.isVisible() else win.show())
    menu.addAction("查看状态", win.show_status)
    menu.addAction("抚摸一下", win.pet)
    menu.addSeparator()
    menu.addAction("每日签到", win.extras.sign_in)
    menu.addAction("换装间（可预览）", win.open_wardrobe)
    menu.addAction("打开小卖部", win.open_shop)
    menu.addSeparator()
    # 天气快捷切换
    wmenu = menu.addMenu("天气")
    for key in WEATHER_ORDER:
        wmenu.addAction(WEATHERS[key]["name"],
                        lambda _=False, k=key: win.set_weather(k))
    menu.addAction("自动散步：开 / 关",
                   lambda: win.set_roam(not win.state.roam_enabled))
    menu.addSeparator()
    menu.addAction("退出应用", win.quit_app)
    tray.setContextMenu(menu)
    def on_tray(reason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            win.show()
            win.raise_()
    tray.activated.connect(on_tray)
    tray.show()
    return tray


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("DesktopPet")
    app.setOrganizationName("DesktopPet")
    app.setQuitOnLastWindowClosed(False)  # 气泡/面板等临时窗口关闭时不退出

    # 单实例：避免重复启动出现多只宠物
    guard = QSharedMemory("DesktopPet_SingleInstance_v1")
    if not guard.create(1):
        QMessageBox.information(None, "桌面小宠物", "小宠物已经在桌面上陪你啦~")
        return 0

    state = PetState.load()
    bank = AssetBank()
    weather = WeatherLayer(state.weather)
    weather.start()
    win = PetWindow(state, bank, weather)
    tray = build_tray(app, win)  # 保持局部变量引用，防止被回收
    app.aboutToQuit.connect(win._save)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
