# -*- coding: utf-8 -*-
"""自检脚本：不弹窗，用 offscreen 平台验证资源、模块、交互与菜单。

运行： python tools/smoke_test.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402

from pet_app import config, state as state_mod  # noqa: E402

# 测试使用临时存档，不碰用户真实数据
state_mod.SAVE_FILE = Path(tempfile.gettempdir()) / "desktoppet_smoke.json"

from pet_app.animation import DURATIONS  # noqa: E402
from pet_app.config import CAT_STYLE_ORDER, FOOD_ORDER, OUTFIT_ORDER, SCENE_ORDER  # noqa: E402
from pet_app.menus import build_menu  # noqa: E402
from pet_app.pet_window import PetWindow  # noqa: E402
from pet_app.resources import AssetBank, FRAMES  # noqa: E402
from pet_app.state import PetState  # noqa: E402
from pet_app.widgets import ShopDialog  # noqa: E402


def check(cond, label: str) -> None:
    if not cond:
        raise AssertionError(label)
    print("  ok:", label)


def main() -> None:
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)

    # 1. 资源文件
    print("[1] 资源文件")
    for sp in ("cat", "dog"):
        for f in FRAMES:
            check((config.RES_DIR / "pets" / sp / f"{f}.png").exists(), f"{sp}/{f}.png")
    for k in OUTFIT_ORDER:
        check((config.RES_DIR / "outfits" / f"{k}.png").exists(), f"outfits/{k}.png")
    for k in SCENE_ORDER:
        if k != "none":
            check((config.RES_DIR / "scenes" / f"{k}.png").exists(), f"scenes/{k}.png")
    for k in CAT_STYLE_ORDER:
        if k != "classic":
            check((config.RES_DIR / "pets" / "cat" / "styles" / k / "idle.png").exists(),
                  f"style/{k}/idle.png")

    # 2. 合成
    print("[2] 图层合成")
    bank = AssetBank()
    pm = bank.compose("cat", "idle", ["scarf", "birthday_hat"], "hut", rotation=4, scale=1.02)
    check(not pm.isNull() and pm.width() == config.ASSET_SIZE, "合成帧尺寸正确")
    img = pm.toImage()
    check(img.pixelColor(160, 130).alpha() > 0, "宠物主体已绘制")
    check(bank.scene("none") is None, "none 场景不绘制背景")

    # 3. 状态模型
    print("[3] 状态模型")
    st = PetState()
    ok, msg = st.feed("cat_food")
    check(ok and st.satiety > 78, "喂食提升饱食度")
    check(st.mood() in ("lively", "idle", "dirty", "hungry", "tired"), "情绪推导")
    st.energy, st.cleanliness = 10, 20
    check(st.mood() == "dirty", "清洁度低 -> 脏脏害羞")
    st.cleanliness, st.satiety = 90, 10
    check(st.mood() == "hungry", "长期不喂 -> 饥饿")
    ok, _ = st.daily_sign_in()
    check(ok and st.coins > 30, "每日签到加金币")
    st.save()
    check(PetState.load().coins == st.coins, "存档读回一致")

    # 4. 主窗口与交互
    print("[4] 主窗口与交互")
    fresh = PetState()
    win = PetWindow(fresh, bank)
    check(win.isVisible(), "启动即显示宠物")
    check(not win.pet_label.pixmap().isNull(), "宠物 QLabel 已显示图片")
    for act in DURATIONS:
        win.anim.play(act)
        win.anim.render(force=True)
    check(True, "全部 9 种动画可播放")
    acts = win._actions()
    acts["pet"](); acts["play"](); acts["clean"]()
    acts["species"]("dog"); acts["species"]("cat")
    for k in CAT_STYLE_ORDER:
        acts["cat_style"](k)
    check(fresh.cat_style == CAT_STYLE_ORDER[-1] and fresh.species == "cat", "10 款造型均可切换")
    acts["outfit"]("scarf"); acts["clear_outfits"]()
    for k in FOOD_ORDER:
        acts["feed"](k)
    for k in SCENE_ORDER:
        acts["scene"](k)
    acts["status"](); check(win.status_panel.isVisible(), "状态面板可打开")
    acts["sign_in"](); acts["focus"](); acts["focus"]()
    win.open_shop(); check(win._shop is not None, "商店可打开")
    menu = build_menu(fresh, acts)
    check(isinstance(menu, QMenu) and len(menu.actions()) > 8, "右键菜单完整")
    acts["reset"]()
    check(fresh.species == "cat" and fresh.scene == "none", "重置宠物生效")
    check(True, "全部交互调用无异常")

    # 5. 动画循环运行一小段时间
    print("[5] 动画循环")
    win.anim.start()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(600, app.quit)
    app.exec()
    print("\n全部自检通过 ✔  可用 python main.py 启动应用")


if __name__ == "__main__":
    main()
