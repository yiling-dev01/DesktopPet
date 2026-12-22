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
from pet_app.config import (  # noqa: E402
    CAT_STYLE_ORDER, FOOD_ORDER, OUTFIT_ORDER, SCENE_ORDER, WEATHER_ORDER,
)
from pet_app.menus import build_menu  # noqa: E402
from pet_app.pet_window import PetWindow  # noqa: E402
from pet_app.resources import AssetBank, FRAMES  # noqa: E402
from pet_app.state import PetState  # noqa: E402
from pet_app.weather import WeatherLayer  # noqa: E402
from pet_app.gait import GAIT_FRAMES, GaitEngine  # noqa: E402
from pet_app.widgets import ShopDialog, WardrobeDialog  # noqa: E402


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

    # 4. 天气系统
    print("[4] 天气系统")
    weather = WeatherLayer("clear")
    check(not weather._particles, "晴天无粒子")
    for k in WEATHER_ORDER:
        weather.set_weather(k)
        if k == "clear":
            check(not weather._particles, f"{k} 无粒子")
        else:
            check(len(weather._particles) > 0, f"{k} 生成粒子")
    weather.gust(500, 400)  # 互动吹散，不抛异常
    check(True, "天气互动吹散正常")
    weather.set_weather("snow")

    # 5. 四足步态与表情形变
    print("[5] 四足步态 / 表情形变")
    ge = GaitEngine()
    base = bank.frame("cat", "idle", "siamese")
    walk_pm = ge.frame(base, mode="walk", phase=0, expression="none")
    check(not walk_pm.isNull() and walk_pm.size() == base.size(), "走路帧尺寸正确")
    # 不同相位应产出不同帧（四肢交替，非单纯平移）
    f0 = ge.frame(base, mode="walk", phase=0).toImage()
    f3 = ge.frame(base, mode="walk", phase=GAIT_FRAMES // 2).toImage()
    diff = sum(1 for y in range(200, 300, 8) for x in range(60, 260, 8)
               if f0.pixelColor(x, y) != f3.pixelColor(x, y))
    check(diff > 20, "四足步态不同相位脚部确实形变（非单纯平移）")
    # 头部区域应基本不受形变影响，五官毛色不被破坏
    head_diff = sum(1 for y in range(40, 110, 8) for x in range(100, 220, 8)
                    if f0.pixelColor(x, y) != base.toImage().pixelColor(x, y))
    check(head_diff < 10, "头部五官区域保持不变形")
    idle_pm = ge.frame(base, mode="idle", phase=1)
    check(not idle_pm.isNull(), "站立待机帧可生成")
    for expr in ("happy", "full", "sad", "sleepy", "surprised", "nuzzle", "shy"):
        em = ge.frame(base, mode="idle", phase=0, expression=expr)
        check(not em.isNull(), f"表情 {expr} 可生成")
    check(ge.frame(base, mode="walk", phase=0) is ge.frame(base, mode="walk", phase=0),
          "形变帧命中缓存")

    # 6. 主窗口与交互
    print("[6] 主窗口与交互")
    fresh = PetState()
    win = PetWindow(fresh, bank, weather)
    check(win.isVisible(), "启动即显示宠物")
    check(not win.pet_label.pixmap().isNull(), "宠物 QLabel 已显示图片")
    for act in DURATIONS:
        win.anim.play(act)
        win.anim.render(force=True)
    check(True, f"全部 {len(DURATIONS)} 种动画可播放")
    acts = win._actions()
    # 四足走路 / 待机切换
    win.anim.set_walking(True, 1)
    win.anim.render(force=True)
    check(win.anim.walking, "进入行走状态")
    win.anim.set_walking(False, 1)
    win.anim.render(force=True)
    check(not win.anim.walking, "停止切回站立待机")
    # 调整大小
    acts["scale"](1.25)
    check(abs(fresh.pet_scale - 1.25) < 0.02 and win._size > 0, "调整大小生效")
    acts["scale"](0.78)
    # 沿边巡游轨道
    track = win._roam_track()
    check(track is not None and track[2] > track[0], "桌面四周巡游轨道有效")
    corners = win._corner_points(track)
    check(len(corners) == 4, "四个转向角点存在")
    # 换装面板（可预览）
    acts["wardrobe"]()
    check(win._wardrobe is not None and win._wardrobe.isVisible(), "换装面板可打开")
    check(win._wardrobe.rows.count() > 0, "换装面板含可预览服装")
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
    for k in WEATHER_ORDER:
        acts["weather"](k)
    check(fresh.weather == WEATHER_ORDER[-1], "全部天气可切换")
    # 漫游：开/关、朝向翻转、合成镜像
    acts["roam"](True); check(fresh.roam_enabled and win._roam_timer.isActive(), "自动散步开启")
    win.anim.set_walking(True, -1)
    win.anim.render(force=True)
    check(win.anim.walking and win.anim.facing == -1, "行走朝向翻转生效")
    flipped = bank.compose("cat", "play", [], "none", flip=True)
    check(not flipped.isNull(), "镜像合成帧正常")
    win.anim.set_walking(False, 1)
    acts["roam"](False); check(not fresh.roam_enabled, "自动散步关闭")
    acts["status"](); check(win.status_panel.isVisible(), "状态面板可打开")
    for m in ("sad", "sleepy", "surprised", "bounce", "happy"):
        acts["mood"](m)
    check(True, "五种情绪动作可触发")
    acts["sign_in"](); acts["focus"](); acts["focus"]()
    win.open_shop(); check(win._shop is not None, "商店可打开")
    menu = build_menu(fresh, acts)
    check(isinstance(menu, QMenu) and len(menu.actions()) > 8, "右键菜单完整")
    acts["reset"]()
    check(fresh.species == "cat" and fresh.scene == "none", "重置宠物生效")
    check(True, "全部交互调用无异常")

    # 7. 动画循环运行一小段时间
    print("[7] 动画循环")
    win.anim.start()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(600, app.quit)
    app.exec()
    print("\n全部自检通过 ✔  可用 python main.py 启动应用")


if __name__ == "__main__":
    main()
