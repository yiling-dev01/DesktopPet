# -*- coding: utf-8 -*-
"""右键菜单：所有功能的统一入口。构建逻辑与主窗口解耦，便于扩展。"""

from __future__ import annotations

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu

from .config import (
    CAT_STYLES, CAT_STYLE_ORDER, FOODS, FOOD_ORDER, ICONS_DIR,
    OUTFITS, OUTFIT_ORDER, PET_SCALE_STEPS, SCENES, SCENE_ORDER,
    WEATHERS, WEATHER_ORDER,
)
from .state import PetState

MENU_QSS = """
QMenu {
    background: #FFFDF8; border: 1px solid #F2D3B6; border-radius: 10px;
    padding: 5px 3px; color: #6B5344; font-family: 'Microsoft YaHei'; font-size: 10pt;
}
QMenu::item { padding: 5px 26px 5px 22px; border-radius: 6px; }
QMenu::item:selected { background: #FCE9D6; color: #C57A55; }
QMenu::item:checked { color: #E08A62; }
QMenu::separator { height: 1px; background: #F3E4D5; margin: 4px 8px; }
QMenu::indicator { width: 14px; height: 14px; left: 6px; }
"""


def _add(menu: QMenu, text: str, callback, *, checkable=False, checked=False) -> QAction:
    act = QAction(text, menu)
    act.setCheckable(checkable)
    if checkable:
        act.setChecked(checked)
    act.triggered.connect(callback)
    menu.addAction(act)
    return act


def build_menu(state: PetState, actions: dict) -> QMenu:
    """actions 为主窗口提供的回调字典，键名见 pet_window.PetWindow._actions()。"""
    menu = QMenu()
    menu.setStyleSheet(MENU_QSS)
    icon = ICONS_DIR / "app.ico"
    if icon.exists():
        menu.setIcon(QIcon(str(icon)))
    menu.setTitle("桌面小宠物")

    # 切换小猫 / 小狗
    m = menu.addMenu("切换宠物")
    m.setStyleSheet(MENU_QSS)
    _add(m, "小猫 · 圆眼蓬松尾", lambda _=False: actions["species"]("cat"),
         checkable=True, checked=state.species == "cat")
    _add(m, "小狗 · 圆脸短腿", lambda _=False: actions["species"]("dog"),
         checkable=True, checked=state.species == "dog")

    # 小猫造型（10 款 3D 建模 + 经典占位款）
    ms = menu.addMenu("选择小猫造型")
    ms.setStyleSheet(MENU_QSS)
    for key in CAT_STYLE_ORDER:
        item = CAT_STYLES[key]
        label = f"{item['name']} · {item['desc']}"
        _add(ms, label, lambda _=False, k=key: actions["cat_style"](k),
             checkable=True, checked=(state.species == "cat" and state.cat_style == key))

    # 换装（可勾选，支持任意组合）
    m = menu.addMenu("换装搭配")
    m.setStyleSheet(MENU_QSS)
    for key in OUTFIT_ORDER:
        item = OUTFITS[key]
        label = item["name"] if key in state.owned_outfits else f"{item['name']}（未拥有）"
        _add(m, label, lambda _=False, k=key: actions["outfit"](k),
             checkable=True, checked=key in state.outfits)
    m.addSeparator()
    _add(m, "打开换装间（可预览）…", actions["wardrobe"])
    _add(m, "全部脱下", actions["clear_outfits"])

    # 喂食
    m = menu.addMenu("喂食")
    m.setStyleSheet(MENU_QSS)
    for key in FOOD_ORDER:
        stock = state.inventory.get(key, 0)
        suffix = f"（库存 {stock}）" if stock else f"（{FOODS[key]['price']} 金币）"
        _add(m, FOODS[key]["name"] + suffix, lambda _=False, k=key: actions["feed"](k))
    m.addSeparator()
    _add(m, "打开小卖部…", actions["shop"])

    menu.addSeparator()
    _add(menu, "抚摸一下", actions["pet"])
    _add(menu, "一起玩耍", actions["play"])
    _add(menu, "洗个香香澡", actions["clean"])
    _add(menu, "查看状态", actions["status"])

    # 场景
    m = menu.addMenu("切换场景")
    m.setStyleSheet(MENU_QSS)
    for key in SCENE_ORDER:
        _add(m, SCENES[key]["name"], lambda _=False, k=key: actions["scene"](k),
             checkable=True, checked=state.scene == key)

    # 天气（全屏氛围：雪 / 雨 / 樱花 / 落叶）
    mw = menu.addMenu("天气")
    mw.setStyleSheet(MENU_QSS)
    for key in WEATHER_ORDER:
        _add(mw, WEATHERS[key]["name"], lambda _=False, k=key: actions["weather"](k),
             checkable=True, checked=state.weather == key)

    # 自动散步开关
    _add(menu, "自动散步（沿桌面四周巡游）", lambda _=False: actions["roam"](not state.roam_enabled),
         checkable=True, checked=state.roam_enabled)

    # 调整大小（也可直接拖动宠物右下角手柄自由缩放）
    ms = menu.addMenu("调整大小")
    ms.setStyleSheet(MENU_QSS)
    for s in PET_SCALE_STEPS:
        _add(ms, f"{int(s * 100)}%", lambda _=False, v=s: actions["scale"](v),
             checkable=True, checked=abs(state.pet_scale - s) < 0.02)
    ms.addSeparator()
    _add(ms, "提示：拖动右下角小圆点可自由缩放", actions["status"])

    # 可选扩展
    m = menu.addMenu("更多")
    m.setStyleSheet(MENU_QSS)
    _add(m, "每日签到领金币", actions["sign_in"])
    _add(m, "小卖部 / 商店", actions["shop"])
    _add(m, "专注模式（25 分钟）", actions["focus"],
         checkable=True, checked=state.focus_mode)
    _add(m, "添加日程提醒…", actions["add_reminder"])
    _add(m, "查看 / 清空提醒", actions["list_reminders"])

    menu.addSeparator()
    _add(menu, "重置宠物", actions["reset"])
    _add(menu, "退出应用", actions["quit"])
    return menu
