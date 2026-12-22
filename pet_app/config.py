# -*- coding: utf-8 -*-
"""全局配置：路径、尺寸、数值表。

图片路径规则（很重要，替换美术资源时按此约定命名即可）：
    resources/pets/<cat|dog>/<frame>.png       宠物基础帧，透明背景，正方形画布
    resources/outfits/<outfit_key>.png         服装叠加层，与基础帧同尺寸、同坐标系
    resources/scenes/<scene_key>.png           场景背景，透明 PNG
    resources/icons/app.ico                    应用图标

帧名 frame 取值：idle / blink / happy / hungry / shy / play
所有 PNG 建议为 ASSET_SIZE × ASSET_SIZE 的 RGBA 图，主体居中、四周留透明边距。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# ---------------------------------------------------------------- 路径配置

def _app_base_dir() -> Path:
    """开发模式取项目根目录；打包后取 _MEIPASS（PyInstaller onedir 的 _internal）。

    安装包会额外在 exe 同级放一份 resources/ 目录，若它存在则优先使用，
    这样用户可以直接替换美术资源，无需重新打包。
    """
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        if (exe_dir / "resources" / "pets").is_dir():
            return exe_dir
        return Path(getattr(sys, "_MEIPASS"))  # type: ignore[arg-type]
    return Path(__file__).resolve().parent.parent


BASE_DIR: Path = _app_base_dir()
RES_DIR: Path = BASE_DIR / "resources"
PETS_DIR: Path = RES_DIR / "pets"
OUTFITS_DIR: Path = RES_DIR / "outfits"
SCENES_DIR: Path = RES_DIR / "scenes"
ICONS_DIR: Path = RES_DIR / "icons"


def user_data_dir() -> Path:
    """用户数据目录（存档、提醒）。安装到 Program Files 时程序目录通常只读，
    因此存档必须写到用户目录，保证打包安装后状态可以正常持久化。"""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) / "DesktopPet" if appdata else Path.home() / ".desktoppet"
    base.mkdir(parents=True, exist_ok=True)
    return base


DATA_DIR: Path = user_data_dir()
SAVE_FILE: Path = DATA_DIR / "pet_save.json"

# ---------------------------------------------------------------- 尺寸配置

ASSET_SIZE = 320          # 单张资源画布尺寸（像素）
WINDOW_SIZE = 300         # 悬浮窗尺寸（略小于画布，边缘留透明过渡）
BUBBLE_WIDTH_MAX = 230

# ---------------------------------------------------------------- 数值配置

MAX_STAT = 100.0

# 每分钟的自然衰减量（不喂/不清洁/不互动时缓慢下降）
DECAY_PER_MINUTE = {
    "energy": 0.35,
    "satiety": 0.75,
    "affection": 0.12,
    "cleanliness": 0.30,
}

# 情绪判定阈值
HUNGRY_SATIETY = 30.0     # 饱食度低于此值：饥饿、低头失落
DIRTY_CLEANLINESS = 35.0  # 清洁度低于此值：脏脏、害羞、躲避
LOW_ENERGY = 25.0         # 体力低于此值：无精打采
HAPPY_THRESHOLD = 70.0    # 四项均值高于此值：活泼互动

# 食物表：energy/satiety/affection 为单次增量，price 为商店价格（金币）
FOODS: dict[str, dict] = {
    "cat_food":  {"name": "猫粮",     "energy": 8,  "satiety": 22, "affection": 3,  "price": 6,  "tip": "咔嚓咔嚓，好香呀~"},
    "dog_food":  {"name": "狗粮",     "energy": 9,  "satiety": 23, "affection": 3,  "price": 6,  "tip": "汪！这个我喜欢！"},
    "fish":      {"name": "小鱼干",   "energy": 6,  "satiety": 14, "affection": 9,  "price": 10, "tip": "小鱼干！眼睛亮了✨"},
    "bone":      {"name": "骨头",     "energy": 7,  "satiety": 15, "affection": 8,  "price": 10, "tip": "抱着骨头不肯放手~"},
    "milk":      {"name": "牛奶",     "energy": 12, "satiety": 12, "affection": 6,  "price": 8,  "tip": "呼噜呼噜…暖暖的"},
    "cookie":    {"name": "小饼干",   "energy": 5,  "satiety": 9,  "affection": 11, "price": 9,  "tip": "甜甜的，再来一块嘛！"},
}
FOOD_ORDER = list(FOODS.keys())

# 服装表：key 同时对应 resources/outfits/<key>.png 文件名
OUTFITS: dict[str, dict] = {
    "scarf":        {"name": "小围巾",   "price": 20, "tip": "围上小围巾，暖乎乎的~"},
    "hoodie":       {"name": "卫衣",     "price": 45, "tip": "今天也要元气满满！"},
    "graduation":   {"name": "学士帽",   "price": 60, "tip": "毕业快乐！喵/汪！"},
    "overalls":     {"name": "小背带",   "price": 40, "tip": "背带裤一穿，出门遛弯~"},
    "birthday_hat": {"name": "生日帽",   "price": 30, "tip": "今天是谁的生日呀？"},
    "jacket":       {"name": "休闲外套", "price": 50, "tip": "散步穿搭，完成！"},
}
OUTFIT_ORDER = list(OUTFITS.keys())
# 默认免费拥有的服装（其余需要金币在商店购买）
DEFAULT_OWNED_OUTFITS = ["scarf", "birthday_hat"]

# 场景表：key 同时对应 resources/scenes/<key>.png，none 表示不画背景
SCENES: dict[str, dict] = {
    "none":    {"name": "纯净桌面", "tip": "干干净净，只有我陪你~"},
    "hut":     {"name": "温暖小屋", "tip": "小屋里暖灯亮着呢"},
    "garden":  {"name": "午后花园", "tip": "阳光和青草的味道~"},
}
SCENE_ORDER = list(SCENES.keys())

# ---------------------------------------------------------------- 天气系统
# 天气为全屏氛围层：clear 不画粒子；其余由 weather.py 用 QPainter 程序化绘制，无需图片资源。
# density 为粒子基准数量（会按屏幕面积缩放），speed 为下落速度像素/帧。
WEATHERS: dict[str, dict] = {
    "clear":  {"name": "晴天",   "tip": "太阳暖暖的，出去走走吧~", "density": 0,   "speed": 0.0},
    "snow":   {"name": "下雪",   "tip": "下雪啦！接一片雪花吧 ❄", "density": 130, "speed": 1.4},
    "rain":   {"name": "下雨",   "tip": "淅淅沥沥，听雨声~",        "density": 150, "speed": 7.5},
    "petals": {"name": "樱花",   "tip": "樱花飘落，春天来了~",      "density": 70,  "speed": 1.1},
    "leaves": {"name": "落叶",   "tip": "秋风起，叶子黄了~",        "density": 55,  "speed": 1.0},
}
WEATHER_ORDER = list(WEATHERS.keys())
DEFAULT_WEATHER = "snow"  # 默认下雪：启动即可看到雪花飘落，直观体现天气系统

# 离线衰减保底：长时间不打开时数值不会掉到此值以下，避免一开机就"饿到不想动"
OFFLINE_DECAY_FLOOR = 45.0
OFFLINE_THRESHOLD_SEC = 300.0  # 超过 5 分钟视为离线结算

# ---------------------------------------------------------------- 漫游配置
ROAM_STEP_MS = 40            # 漫游位移定时器间隔（毫秒）
# 步伐平缓：0.55 倍速度（相对原先 2.2 px/步）
ROAM_SPEED = 1.2             # 每步水平移动像素（约 30 px/s，四足慢步）
WALK_SPEED_FACTOR = 0.55     # 走路速度倍率（心情高时略快，低落时更慢）
WALK_CYCLE_MS = 660          # 一个四足步态循环时长（6 帧 × 110 ms，平缓）
IDLE_CYCLE_MS = 2400         # 站立待机（爪子微动 + 张望）循环时长
ROAM_PAUSE_MIN_MS = 1800     # 到达目标后停留区间
ROAM_PAUSE_MAX_MS = 5000
ROAM_RESUME_MS = 6000        # 手动拖拽后暂停漫游的时长
ROAM_EDGE_MARGIN = 24        # 距屏幕边缘留白，避免贴边
ROAM_GROUND_RATIO = 0.72     # 活动区域下沿占屏高比例（给任务栏留空）
# 沿桌面四周巡游：轨道内缩，绕屏幕四边行走，到角落转向
ROAM_TRACK_INSET = 30        # 轨道距屏幕可用区边缘的距离

# 宠物缩放（可拖动右下角手柄或菜单调整）
PET_SCALE_MIN = 0.5          # 最小 50%
PET_SCALE_MAX = 1.8          # 最大 180%
PET_SCALE_DEFAULT = 0.78     # 默认比原先小一圈，更轻盈不挡内容
PET_SCALE_STEPS = [0.6, 0.78, 1.0, 1.25, 1.5]

# ---------------------------------------------------------------- 小猫造型
# 造型图片路径：resources/pets/cat/styles/<key>/<frame>.png
# 由 tools/prepare_cat_styles.py 从用户提供的 3D 建模图抠图生成。
# "classic" 是程序生成的默认占位小猫（resources/pets/cat/*.png）。
CAT_STYLES: dict[str, dict] = {
    "classic":      {"name": "经典小猫",   "desc": "圆眼短毛·蓬松尾", "builtin": True},
    "siamese":      {"name": "暹罗小猫",   "desc": "奶油身体·深棕重点色"},
    "orange_ball":  {"name": "橘白球球",   "desc": "抱着毛线球玩耍"},
    "gray_bow":     {"name": "灰蓝蝴蝶结", "desc": "戴红蝴蝶结挥手"},
    "gray_wave":    {"name": "灰白招财猫", "desc": "抬爪打招呼"},
    "black_star":   {"name": "黑煤球抱星", "desc": "抱着小星星"},
    "orange_smile": {"name": "橘座微笑",   "desc": "橘色虎斑·眯眼笑"},
    "tabby":        {"name": "棕虎斑",     "desc": "条纹虎斑·端坐"},
    "cow_bell":     {"name": "奶牛铃铛",   "desc": "黑白配色·金铃铛"},
    "cream_hat":    {"name": "奶油毛线帽", "desc": "戴米色毛线帽"},
    "calico_stretch": {"name": "三花伸懒腰", "desc": "三花色·翘尾伸展"},
}
CAT_STYLE_ORDER = list(CAT_STYLES.keys())
DEFAULT_CAT_STYLE = "siamese"

# ---------------------------------------------------------------- 外观配置
# 明亮治愈的配色（浅色主题）
COLORS = {
    "panel_bg":    (255, 252, 246, 232),
    "panel_edge":  (255, 205, 160, 220),
    "text":        "#6B5344",
    "text_soft":   "#A38B78",
    "bar_bg":      "#F1E6DA",
    "energy":      "#F7B267",
    "satiety":     "#F58E9B",
    "affection":   "#A8C8F0",
    "cleanliness": "#9FD8C0",
    "accent":      "#F2A38B",
}

# 气泡台词：按情绪分组，随机抽取
BUBBLES = {
    "pet":     ["呼噜呼噜~", "摸摸头好舒服", "嘿嘿，再摸一下嘛", "蹭蹭你的手", "今天也很喜欢你！"],
    "feed":    ["吃饱啦，好幸福！", "嗷呜~太好吃啦", "尾巴摇成小风扇", "眯起眼睛享受中…", "还要一点点！"],
    "full":    ["已经吃撑啦…", "打个小饱嗝~", "肚子圆滚滚的"],
    "play":    ["接住啦！", "再来一次！", "蹦蹦跳跳~", "抬抬小前爪！"],
    "clean":   ["洗干净香喷喷！", "亮晶晶的毛发~", "别看我，有点害羞…"],
    "hungry":  ["肚子咕咕叫了…", "有好吃的吗…", "没力气动了…"],
    "dirty":   ["身上脏脏的…", "呜…先别看我", "想躲起来一下"],
    "outfit":  ["新衣服好看吗？", "转个圈给你看~", "搭配完成！"],
    "switch":  ["换我来陪你啦！", "初次见面，请多关照~"],
    "signin":  ["今天也签到啦！", "攒金币买好吃的~"],
    "focus":   ["一起专心一会儿吧", "我不吵你，安静陪着"],
    "remind":  ["该休息一下咯~"],
    "walk":    ["出去溜达一圈~", "散步散步，喵~", "看看窗外的风景", "今天天气不错呢"],
    "weather": ["雪花好漂亮！", "接住一片小雪花~", "下雨啦，躲躲雨", "花瓣落在头上了！"],
    # 版本三：细腻的表情/互动台词
    "nuzzle":  ["蹭蹭你~", "最喜欢被摸摸了", "喵呜…再揉揉嘛", "歪头杀 ✦"],
    "eat":     ["低头扒拉两下…", "吧唧吧唧，嚼~嚼~", "嗯~香喷喷！"],
    "full":    ["吃饱啦，眯会儿眼~", "肚子圆滚滚，好满足 ♪", "打个小饱嗝~"],
    "dress":   ["转个圈给你看~", "晃晃身子，好看吗？", "新搭配，元气满满！"],
    "sad":     ["耳朵耷拉下来了…", "有点委屈呜…", "肚子饿，没力气玩…"],
    "sleepy":  ["哈欠…有点困 z", "眯一会儿就好 z", "陪你打个小盹…"],
    "surprise":["诶？！吓我一跳", "呀！什么情况！", "喵？！"],
    "bounce":  ["蹦蹦跳跳好开心！", "尾巴摇成小风扇~", "今天心情超好 ✦"],
}

# 动画帧率与时长（毫秒）
ANIM_TICK_MS = 33          # 约 30 FPS，轻量
IDLE_BLINK_MIN_MS = 2600   # 随机眨眼间隔
IDLE_BLINK_MAX_MS = 6000
BUBBLE_DURATION_MS = 2200
STATUS_TICK_MS = 1000
