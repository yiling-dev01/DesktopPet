# -*- coding: utf-8 -*-
"""桌面悬浮宠物应用包。

模块职责：
    config.py     路径 / 数值 / 资源命名约定
    state.py      状态模型、情绪推导、衰减、JSON 存档
    resources.py  QPixmap 缓存与图层合成
    animation.py  30FPS 轻量动画控制器
    widgets.py    气泡、状态面板、商店窗口、Windows 不抢焦点处理
    menus.py      右键菜单
    extras.py     签到金币、专注模式、日程提醒
    pet_window.py 主窗口与交互
"""

__version__ = "1.0.0"
