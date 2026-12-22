# -*- coding: utf-8 -*-
"""宠物状态模型：数值、情绪推导、自然衰减、JSON 存档。"""

from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field

from .config import (
    BUBBLES, CAT_STYLES, DECAY_PER_MINUTE, DEFAULT_CAT_STYLE,
    DEFAULT_OWNED_OUTFITS, DEFAULT_WEATHER, DIRTY_CLEANLINESS,
    FOODS, HAPPY_THRESHOLD, HUNGRY_SATIETY, LOW_ENERGY, MAX_STAT,
    OFFLINE_DECAY_FLOOR, OFFLINE_THRESHOLD_SEC,
    OUTFITS, PET_SCALE_DEFAULT, PET_SCALE_MAX, PET_SCALE_MIN,
    SAVE_FILE, WEATHERS,
)


def clamp(v: float) -> float:
    return max(0.0, min(MAX_STAT, v))


@dataclass
class PetState:
    """所有可持久化的数据集中在这里，方便 reset / save / load。"""
    species: str = "cat"                       # cat | dog
    cat_style: str = DEFAULT_CAT_STYLE          # 小猫造型 key（见 config.CAT_STYLES）
    energy: float = 82.0                       # 体力
    satiety: float = 78.0                      # 饱食度
    affection: float = 66.0                    # 好感度
    cleanliness: float = 88.0                  # 清洁度
    coins: int = 30                            # 金币（签到 / 商店用）
    outfits: list[str] = field(default_factory=lambda: ["scarf"])  # 当前穿戴（可组合）
    owned_outfits: list[str] = field(default_factory=lambda: list(DEFAULT_OWNED_OUTFITS))
    inventory: dict[str, int] = field(default_factory=dict)        # 食物库存
    scene: str = "none"
    weather: str = DEFAULT_WEATHER                 # 当前天气（见 config.WEATHERS）
    roam_enabled: bool = True                      # 是否自动在桌面散步（沿四周巡游）
    pet_scale: float = PET_SCALE_DEFAULT           # 宠物显示缩放（可拖动右下角调整）
    focus_mode: bool = False
    sign_in_date: str = ""                     # 上次签到日期 YYYY-MM-DD
    pos: list[int] | None = None               # 窗口位置 [x, y]，None 表示默认停靠角落
    last_tick: float = field(default_factory=time.time)            # 上次数值结算时间戳
    reminders: list[dict] = field(default_factory=list)            # 日程提醒

    # ------------------------------------------------------------ 存档
    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d["last_tick"] = time.time()
        return d

    def save(self) -> None:
        try:
            SAVE_FILE.write_text(
                json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError:
            pass  # 存档失败不影响宠物运行

    @classmethod
    def load(cls) -> "PetState":
        if not SAVE_FILE.exists():
            return cls()
        try:
            data = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
            st = cls()
            for k, v in data.items():
                if hasattr(st, k):
                    setattr(st, k, v)
            # 兼容旧存档 / 非法值，做一次清洗
            st.species = st.species if st.species in ("cat", "dog") else "cat"
            st.cat_style = st.cat_style if st.cat_style in CAT_STYLES else DEFAULT_CAT_STYLE
            st.weather = st.weather if st.weather in WEATHERS else DEFAULT_WEATHER
            st.roam_enabled = bool(st.roam_enabled)
            st.pet_scale = max(PET_SCALE_MIN, min(PET_SCALE_MAX, float(st.pet_scale)))
            for k in ("energy", "satiety", "affection", "cleanliness"):
                setattr(st, k, clamp(float(getattr(st, k))))
            st.outfits = [o for o in st.outfits if o in OUTFITS and o in st.owned_outfits]
            st.owned_outfits = [o for o in st.owned_outfits if o in OUTFITS]
            st.inventory = {k: int(v) for k, v in st.inventory.items() if k in FOODS and v > 0}
            st.coins = max(0, int(st.coins))
            # 离线期间按真实时间差结算衰减
            st.apply_decay(time.time() - float(st.last_tick))
            st.last_tick = time.time()
            return st
        except (OSError, ValueError, TypeError, AttributeError):
            return cls()

    def reset(self) -> None:
        """重置宠物（保留金币与已购服装，重置数值与外观）。"""
        fresh = PetState()
        self.species = fresh.species
        self.energy, self.satiety = fresh.energy, fresh.satiety
        self.affection, self.cleanliness = fresh.affection, fresh.cleanliness
        self.outfits, self.scene = ["scarf"], "none"
        self.weather, self.roam_enabled = DEFAULT_WEATHER, True
        self.pet_scale = PET_SCALE_DEFAULT
        self.inventory, self.focus_mode, self.reminders = {}, False, []
        self.pos = None
        self.last_tick = time.time()
        self.save()

    # ------------------------------------------------------------ 数值
    def apply_decay(self, seconds: float) -> None:
        """按经过的秒数自然衰减，支持离线结算。

        在线时正常衰减（可降到 0，让养成有意义）；离线超过阈值时给数值兜底，
        避免隔几天打开宠物就"饿到不想动 / 脏到躲起来"，看起来像没反应。
        """
        seconds = max(0.0, seconds)
        minutes = seconds / 60.0
        offline = seconds > OFFLINE_THRESHOLD_SEC
        for key, rate in DECAY_PER_MINUTE.items():
            val = clamp(getattr(self, key) - rate * minutes)
            if offline:
                val = max(OFFLINE_DECAY_FLOOR, val)
            setattr(self, key, val)

    def tick(self) -> None:
        """每秒由主窗口调用一次。"""
        now = time.time()
        self.apply_decay(now - self.last_tick)
        self.last_tick = now

    def feed(self, food_key: str) -> tuple[bool, str]:
        """喂食：返回 (是否成功, 提示语)。库存不足时可用金币直接购买一份。"""
        item = FOODS.get(food_key)
        if not item:
            return False, "没有这种食物…"
        if self.inventory.get(food_key, 0) <= 0:
            if self.coins < item["price"]:
                return False, "金币不够啦，先签到或陪我玩一会儿吧~"
            self.coins -= item["price"]
        else:
            self.inventory[food_key] -= 1
            if self.inventory[food_key] <= 0:
                self.inventory.pop(food_key, None)
        self.energy = clamp(self.energy + item["energy"])
        self.satiety = clamp(self.satiety + item["satiety"])
        self.affection = clamp(self.affection + item["affection"])
        if self.satiety >= 96:
            return True, random.choice(BUBBLES["full"])
        return True, item["tip"]

    def change(self, *, energy=0.0, satiety=0.0, affection=0.0, cleanliness=0.0) -> None:
        self.energy = clamp(self.energy + energy)
        self.satiety = clamp(self.satiety + satiety)
        self.affection = clamp(self.affection + affection)
        self.cleanliness = clamp(self.cleanliness + cleanliness)

    # ------------------------------------------------------------ 情绪 / 动画档位
    def mood(self) -> str:
        """状态决定动画档位，优先级：脏脏 > 饥饿 > 低落 > 活泼 > 平常。"""
        if self.cleanliness < DIRTY_CLEANLINESS:
            return "dirty"
        if self.satiety < HUNGRY_SATIETY:
            return "hungry"
        if self.energy < LOW_ENERGY:
            return "tired"
        avg = (self.energy + self.satiety + self.affection + self.cleanliness) / 4
        if avg >= HAPPY_THRESHOLD:
            return "lively"
        return "idle"

    def base_frame(self) -> str:
        """情绪对应的静态基础帧文件名（不含扩展名）。"""
        return {
            "dirty": "shy",       # 害羞 / 躲避
            "hungry": "hungry",   # 低头失落
            "tired": "hungry",
            "lively": "happy",    # 活泼、眯眼笑
            "idle": "idle",
        }[self.mood()]

    # ------------------------------------------------------------ 服装
    def toggle_outfit(self, key: str) -> tuple[bool, str]:
        """单独切换一件服装；返回 (是否穿上, 提示语)。"""
        if key not in OUTFITS:
            return False, ""
        if key not in self.owned_outfits:
            return False, "还没拥有这件衣服，去商店看看吧~"
        if key in self.outfits:
            self.outfits.remove(key)
            return False, f"脱下{OUTFITS[key]['name']}啦"
        self.outfits.append(key)
        return True, OUTFITS[key]["tip"]

    def buy_outfit(self, key: str) -> tuple[bool, str]:
        item = OUTFITS.get(key)
        if not item:
            return False, ""
        if key in self.owned_outfits:
            return False, "这件已经有啦"
        if self.coins < item["price"]:
            return False, "金币不够呀，明天再来签到~"
        self.coins -= item["price"]
        self.owned_outfits.append(key)
        return True, f"买到{item['name']}！{item['tip']}"

    def buy_food(self, key: str) -> tuple[bool, str]:
        item = FOODS.get(key)
        if not item:
            return False, ""
        if self.coins < item["price"]:
            return False, "金币不够啦"
        self.coins -= item["price"]
        self.inventory[key] = self.inventory.get(key, 0) + 1
        return True, f"{item['name']}放进小仓库啦（库存 {self.inventory[key]}）"

    # ------------------------------------------------------------ 签到
    def daily_sign_in(self) -> tuple[bool, str]:
        today = time.strftime("%Y-%m-%d")
        if self.sign_in_date == today:
            return False, "今天已经签到过啦，明天再来~"
        gain = random.randint(15, 30)
        self.coins += gain
        self.affection = clamp(self.affection + 3)
        self.sign_in_date = today
        return True, f"签到成功！+{gain} 金币，现在有 {self.coins} 枚~"

    # ------------------------------------------------------------ 状态文本
    def status_lines(self) -> list[tuple[str, float, str]]:
        """给状态面板用：(名称, 数值, 颜色)。"""
        from .config import COLORS
        return [
            ("体力",   self.energy,      COLORS["energy"]),
            ("饱食度", self.satiety,     COLORS["satiety"]),
            ("好感度", self.affection,   COLORS["affection"]),
            ("清洁度", self.cleanliness, COLORS["cleanliness"]),
        ]
