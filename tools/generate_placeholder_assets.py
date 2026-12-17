# -*- coding: utf-8 -*-
"""生成默认占位美术资源（只依赖 Pillow）。

用「径向渐变球体 + 高光 + 柔和投影」模拟预渲染的软 3D 风格，
输出透明 PNG。想换成真正的 3D 渲染图或手绘图时，按同名覆盖即可，
应用代码完全不用改。详见 resources/README.txt。

运行： python tools/generate_placeholder_assets.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "resources"
S = 320          # 输出画布
SS = 2           # 超采样倍数（抗锯齿）


# ----------------------------------------------------------------- 绘制工具

def rgba(hex_color: str, a: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def new_canvas() -> Image.Image:
    return Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))


def box(x1, y1, x2, y2):
    return tuple(int(v * SS) for v in (x1, y1, x2, y2))


class Painter:
    """在超采样画布上按 320 基准坐标作画，最后缩小输出。"""

    def __init__(self) -> None:
        self.img = new_canvas()

    def blob(self, xy, inner: str, outer: str, blur: float = 1.2):
        """带径向渐变的椭圆球，营造圆润体积感。"""
        x1, y1, x2, y2 = box(*xy)
        w, h = x2 - x1, y2 - y1
        if w <= 0 or h <= 0:
            return
        grad = Image.radial_gradient("L").resize((w, h), Image.LANCZOS)
        c_in = Image.new("RGBA", (w, h), rgba(inner))
        c_out = Image.new("RGBA", (w, h), rgba(outer))
        ball = Image.composite(c_out, c_in, grad)
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, w - 1, h - 1), fill=255)
        if blur:
            mask = mask.filter(ImageFilter.GaussianBlur(blur * SS))
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        layer.paste(ball, (x1, y1))
        alpha = Image.new("L", self.img.size, 0)
        alpha.paste(mask, (x1, y1))
        layer.putalpha(alpha)
        self.img = Image.alpha_composite(self.img, layer)

    def ellipse(self, xy, color: str, a: int = 255, blur: float = 0.0):
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.ellipse(box(*xy), fill=rgba(color, a))
        if blur:
            layer = layer.filter(ImageFilter.GaussianBlur(blur * SS))
        self.img = Image.alpha_composite(self.img, layer)

    def polygon(self, pts, color: str, a: int = 255):
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon([(int(x * SS), int(y * SS)) for x, y in pts], fill=rgba(color, a))
        self.img = Image.alpha_composite(self.img, layer)

    def arc(self, xy, start, end, color: str, width: int = 4, a: int = 255):
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).arc(box(*xy), start, end, fill=rgba(color, a), width=int(width * SS))
        self.img = Image.alpha_composite(self.img, layer)

    def line(self, pts, color: str, width: int = 3, a: int = 255):
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).line([(int(x * SS), int(y * SS)) for x, y in pts],
                                  fill=rgba(color, a), width=int(width * SS), joint="curve")
        self.img = Image.alpha_composite(self.img, layer)

    def highlight(self, xy, a: int = 95):
        """柔和白色高光。"""
        self.ellipse(xy, "#FFFFFF", a=a, blur=3.5)

    def output(self) -> Image.Image:
        return self.img.resize((S, S), Image.LANCZOS)


# ----------------------------------------------------------------- 宠物配色
THEME = {
    "cat": dict(body="#FFE2B8", edge="#F3B77C", belly="#FFF6E8", inner_ear="#FFB9C4",
                patch="#F8C892", cheek="#FF9FA8", eye="#4B3A38", nose="#E58C93",
                tail="#F7C48E", paw="#FFF3E0"),
    "dog": dict(body="#FBEDD6", edge="#E5C49A", belly="#FFFAF0", inner_ear="#D8A97C",
                patch="#E9C9A1", cheek="#FFA9A0", eye="#4B3A38", nose="#8C6A5A",
                tail="#EED4AF", paw="#FFF8EC"),
}


def draw_pet(species: str, frame: str) -> Image.Image:
    """绘制一只圆润柔软的坐姿宠物。frame 控制表情与姿态。"""
    t = THEME[species]
    p = Painter()

    # 姿态偏移：饥饿低头、害羞躲避（缩小侧移）、活泼上扬
    dy = 10 if frame == "hungry" else 0
    dx = -8 if frame == "shy" else 0
    scale = 0.94 if frame == "shy" else 1.0

    def T(xy):  # 应用姿态变换到矩形
        x1, y1, x2, y2 = xy
        cx = (x1 + x2) / 2
        return (cx + (x1 - cx) * scale + dx, y1 + dy, cx + (x2 - cx) * scale + dx, y2 + dy)

    # 地面柔和投影
    p.ellipse((72, 274, 250, 296), "#C9A98C", a=70, blur=7)

    # ---- 蓬松尾巴（画在身体后面）----
    if species == "cat":
        # 猫：长而蓬松、向上卷的尾巴
        p.blob(T((206, 168, 288, 252)), t["tail"], t["edge"], blur=2.5)
        p.blob(T((244, 118, 292, 190)), t["tail"], t["edge"], blur=2.5)
        p.highlight(T((252, 130, 278, 158)), a=60)
    else:
        # 狗：短而蓬松的团子尾，摇尾感
        p.blob(T((214, 188, 278, 246)), t["tail"], t["edge"], blur=2.5)
        p.highlight(T((228, 196, 252, 214)), a=60)

    # ---- 身体（大椭圆，坐姿）----
    p.blob(T((94, 158, 226, 278)), t["body"], t["edge"], blur=2.0)
    # 肚皮浅色区
    p.blob(T((122, 196, 198, 270)), t["belly"], t["body"], blur=3.0)
    # 身体高光
    p.highlight(T((110, 172, 152, 198)), a=70)

    # ---- 短腿 / 小爪 ----
    for xy in ((106, 238, 156, 282), (164, 238, 214, 282)):
        p.blob(T(xy), t["paw"], t["edge"], blur=1.6)
    # 玩耍时抬起一只前爪
    if frame == "play":
        p.blob((196, 176, 246, 222), t["paw"], t["edge"], blur=1.6)
        p.highlight((206, 182, 230, 198), a=75)
    else:
        p.blob(T((188, 216, 228, 252)), t["paw"], t["edge"], blur=1.6)

    # ---- 耳朵（先画，头部会盖住根部）----
    if species == "cat":
        # 小猫：圆润三角耳 + 粉嫩耳内
        p.polygon([(88 + dx, 96 + dy), (98 + dx, 38 + dy), (146 + dx, 78 + dy)], t["edge"])
        p.polygon([(232 + dx, 96 + dy), (222 + dx, 38 + dy), (174 + dx, 78 + dy)], t["edge"])
        p.polygon([(98 + dx, 90 + dy), (105 + dx, 54 + dy), (136 + dx, 82 + dy)], t["inner_ear"])
        p.polygon([(222 + dx, 90 + dy), (215 + dx, 54 + dy), (184 + dx, 82 + dy)], t["inner_ear"])
    else:
        # 小狗：垂垂的圆耳，蓬松毛发感
        p.blob(T((56, 82, 116, 196)), t["inner_ear"], t["edge"], blur=2.0)
        p.blob(T((204, 82, 264, 196)), t["inner_ear"], t["edge"], blur=2.0)
        p.highlight(T((68, 100, 96, 138)), a=45)

    # ---- 头（大圆，短毛 / 蓬松）----
    head = T((78, 56, 242, 212)) if species == "cat" else T((72, 52, 248, 216))
    p.blob(head, t["body"], t["edge"], blur=2.2)
    # 脸颊蓬松毛（狗更明显）
    if species == "dog":
        p.blob(T((72, 140, 122, 202)), t["body"], t["edge"], blur=3.0)
        p.blob(T((198, 140, 248, 202)), t["body"], t["edge"], blur=3.0)
    # 额头高光
    p.highlight(T((104, 74, 166, 108)), a=85)
    # 小狗额头小斑
    if species == "dog":
        p.blob(T((146, 66, 186, 104)), t["patch"], t["body"], blur=3.0)

    # ---- 眼睛 ----
    eye_y = 132 + dy
    l_eye = (112 + dx, eye_y - 20, 146 + dx, eye_y + 20)
    r_eye = (174 + dx, eye_y - 20, 208 + dx, eye_y + 20)
    eyes_closed = frame in ("blink", "happy")
    half_closed = frame in ("hungry", "shy", "tired")
    if eyes_closed:
        # 闭眼 / 眯眼笑：弯弯的弧线
        p.arc((112 + dx, eye_y - 16, 146 + dx, eye_y + 16), 200, 340, t["eye"], width=4)
        p.arc((174 + dx, eye_y - 16, 208 + dx, eye_y + 16), 200, 340, t["eye"], width=4)
    else:
        if half_closed:
            l_eye = (112 + dx, eye_y - 6, 146 + dx, eye_y + 14)
            r_eye = (174 + dx, eye_y - 6, 208 + dx, eye_y + 14)
        for e in (l_eye, r_eye):
            p.blob(e, "#5A4742", "#3A2D2B", blur=1.0)
        # 圆眼高光点（明亮治愈感）
        p.ellipse((120 + dx, eye_y - 14, 132 + dx, eye_y - 2), "#FFFFFF", a=225)
        p.ellipse((182 + dx, eye_y - 14, 194 + dx, eye_y - 2), "#FFFFFF", a=225)
        p.ellipse((134 + dx, eye_y + 4, 141 + dx, eye_y + 11), "#FFFFFF", a=130)
        p.ellipse((196 + dx, eye_y + 4, 203 + dx, eye_y + 11), "#FFFFFF", a=130)

    # ---- 腮红 ----
    blush_a = 155 if frame in ("happy", "shy") else 105
    p.ellipse((94 + dx, 158 + dy, 130 + dx, 178 + dy), t["cheek"], a=blush_a, blur=4)
    p.ellipse((190 + dx, 158 + dy, 226 + dx, 178 + dy), t["cheek"], a=blush_a, blur=4)

    # ---- 鼻子与嘴 ----
    nose_y = 162 + dy
    if species == "cat":
        p.polygon([(152 + dx, nose_y), (168 + dx, nose_y), (160 + dx, nose_y + 10)], t["nose"])
    else:
        p.blob((150 + dx, nose_y - 5, 170 + dx, nose_y + 8), t["nose"], "#6E5346", blur=0.8)
    if frame in ("happy", "play"):
        # 张嘴笑
        p.arc((146 + dx, nose_y + 6, 174 + dx, nose_y + 30), 0, 180, t["eye"], width=3)
        p.ellipse((152 + dx, nose_y + 16, 168 + dx, nose_y + 28), "#E8828E", a=190)
    elif frame in ("hungry", "tired", "shy"):
        p.arc((148 + dx, nose_y + 16, 172 + dx, nose_y + 32), 190, 350, t["eye"], width=3)
    else:
        p.arc((148 + dx, nose_y + 2, 160 + dx, nose_y + 18), 20, 160, t["eye"], width=3)
        p.arc((160 + dx, nose_y + 2, 172 + dx, nose_y + 18), 20, 160, t["eye"], width=3)

    # ---- 胡须（猫）/ 亲近小细节 ----
    if species == "cat":
        for yy in (154, 166):
            p.line([(96 + dx, yy + dy), (72 + dx, yy - 4 + dy)], "#C99873", width=2, a=150)
            p.line([(224 + dx, yy + dy), (248 + dx, yy - 4 + dy)], "#C99873", width=2, a=150)

    # ---- 表情附加物 ----
    if frame == "hungry":
        # 饿肚子的小气泡
        p.ellipse((240, 74, 268, 100), "#FFFFFF", a=175)
        p.ellipse((246, 80, 258, 90), "#E7C9A8", a=200)
    if frame == "shy":
        # 躲避时的小汗滴
        p.blob((236, 96, 252, 120), "#BFE3F5", "#9CCBE8", blur=1.0)
    if frame == "play":
        # 活泼的小星星
        for cx, cy in ((56, 92), (264, 66)):
            p.polygon([(cx, cy - 12), (cx + 4, cy - 3), (cx + 13, cy),
                       (cx + 4, cy + 3), (cx, cy + 12), (cx - 4, cy + 3),
                       (cx - 13, cy), (cx - 4, cy - 3)], "#FFE08A", a=225)

    return p.output()


# ----------------------------------------------------------------- 服装图层

def draw_outfit(key: str) -> Image.Image:
    """服装是透明叠加层，与宠物基础帧使用相同 320×320 坐标系。"""
    p = Painter()
    if key == "scarf":
        # 小围巾：绕脖子一圈 + 垂下的一角
        p.blob((110, 196, 212, 232), "#F7A9A0", "#E5807F", blur=1.5)
        p.blob((162, 216, 204, 272), "#F7A9A0", "#E5807F", blur=1.5)
        p.line([(126, 216), (196, 216)], "#FFD4C8", width=3, a=170)
        p.line([(172, 228), (172, 260)], "#FFD4C8", width=3, a=170)
        p.highlight((126, 202, 158, 216), a=75)
    elif key == "hoodie":
        # 卫衣：包住身体 + 帽子 + 小口袋
        p.blob((88, 162, 232, 280), "#A9C9EF", "#7EA9DC", blur=2.0)
        p.blob((112, 176, 208, 214), "#BBD6F5", "#94BBE9", blur=2.5)
        p.blob((126, 226, 194, 262), "#C6DDF7", "#A2C6EC", blur=2.0)
        p.line([(126, 232), (194, 232)], "#FFFFFF", width=3, a=150)
        p.highlight((104, 180, 136, 208), a=60)
    elif key == "graduation":
        # 学士帽：帽板 + 帽顶 + 流苏
        p.polygon([(160, 30), (252, 62), (160, 96), (68, 62)], "#4C5A78")
        p.blob((112, 48, 208, 92), "#5C6C90", "#3E4A66", blur=1.0)
        p.line([(232, 70), (240, 122)], "#F5C86B", width=4)
        p.blob((232, 116, 250, 136), "#F5C86B", "#E0A94C", blur=1.0)
        p.highlight((128, 52, 168, 68), a=55)
    elif key == "overalls":
        # 小背带：两条肩带 + 胸前口袋
        p.blob((106, 210, 214, 278), "#F3C98E", "#DCAA6B", blur=2.0)
        p.line([(124, 216), (118, 178)], "#E0B477", width=12)
        p.line([(196, 216), (202, 178)], "#E0B477", width=12)
        p.blob((140, 226, 180, 254), "#FFE6BD", "#EFCB98", blur=1.0)
        p.ellipse((126, 210, 136, 220), "#FFF0D0", a=230)
        p.ellipse((184, 210, 194, 220), "#FFF0D0", a=230)
    elif key == "birthday_hat":
        # 生日帽：圆锥 + 绒球 + 圆点
        p.polygon([(160, 18), (206, 92), (114, 92)], "#F7A9C0")
        p.blob((148, 8, 172, 32), "#FFE08A", "#F3C25C", blur=1.0)
        for cx, cy, c in ((146, 62, "#FFF3D0"), (172, 74, "#FFF3D0"), (160, 46, "#FFF3D0")):
            p.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), c, a=220)
        p.line([(114, 92), (206, 92)], "#FFE08A", width=5)
    elif key == "jacket":
        # 休闲外套：开襟 + 领子 + 小纽扣
        p.blob((86, 160, 234, 280), "#B9DCC4", "#8CBBA0", blur=2.0)
        p.polygon([(160, 176), (118, 196), (160, 276)], "#F6FBF3", a=225)
        p.polygon([(160, 176), (202, 196), (160, 276)], "#F6FBF3", a=225)
        p.polygon([(118, 170), (160, 196), (140, 208)], "#D8EDDF")
        p.polygon([(202, 170), (160, 196), (180, 208)], "#D8EDDF")
        for cy in (216, 238, 260):
            p.ellipse((156, cy, 164, cy + 8), "#E7B980", a=235)
        p.highlight((100, 178, 128, 202), a=55)
    return p.output()


# ----------------------------------------------------------------- 场景背景

def draw_scene(key: str) -> Image.Image:
    """场景画在宠物身后，整体柔和低对比，不抢宠物主体。"""
    p = Painter()
    if key == "hut":
        # 温暖小屋：圆角屋身 + 屋顶 + 窗 + 暖光
        p.blob((26, 92, 294, 292), "#FFF0DC", "#F6D9B8", blur=6.0)
        p.polygon([(20, 118), (160, 34), (300, 118)], "#E8A98C")
        p.blob((56, 150, 132, 214), "#FFE6A8", "#F3C979", blur=2.0)
        p.line([(94, 150), (94, 214)], "#D9A879", width=4)
        p.line([(56, 182), (132, 182)], "#D9A879", width=4)
        p.blob((196, 178, 264, 288), "#D9B08E", "#C1926F", blur=2.0)
        p.ellipse((240, 222, 250, 232), "#FFE6A8", a=230)
    elif key == "garden":
        # 午后花园：草地 + 云 + 小花
        p.blob((14, 226, 306, 306), "#D5EFCB", "#AEDDA8", blur=6.0)
        p.blob((38, 44, 122, 92), "#FFFFFF", "#F2F7FF", blur=3.0)
        p.blob((210, 30, 282, 74), "#FFFFFF", "#F2F7FF", blur=3.0)
        p.blob((256, 40, 296, 76), "#FFE9A8", "#F7CE74", blur=3.0)
        for cx, cy, c in ((48, 250, "#FFB3C1"), (88, 274, "#FFF0A8"), (252, 258, "#FFB3C1"),
                          (282, 288, "#FFF0A8"), (206, 282, "#C7B6F0")):
            for a in range(5):
                ang = a * math.pi * 2 / 5
                p.ellipse((cx + math.cos(ang) * 8 - 5, cy + math.sin(ang) * 8 - 5,
                           cx + math.cos(ang) * 8 + 5, cy + math.sin(ang) * 8 + 5), c, a=215)
            p.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), "#FFE9A8", a=235)
    return p.output()


# ----------------------------------------------------------------- 输出

def main() -> None:
    frames = ["idle", "blink", "happy", "hungry", "shy", "play"]
    for species in ("cat", "dog"):
        out = RES / "pets" / species
        out.mkdir(parents=True, exist_ok=True)
        for frame in frames:
            draw_pet(species, frame).save(out / f"{frame}.png")
        print(f"宠物资源: {out} ({len(frames)} 帧)")

    (RES / "outfits").mkdir(parents=True, exist_ok=True)
    for key in ("scarf", "hoodie", "graduation", "overalls", "birthday_hat", "jacket"):
        draw_outfit(key).save(RES / "outfits" / f"{key}.png")
    print("服装资源: 6 件")

    (RES / "scenes").mkdir(parents=True, exist_ok=True)
    for key in ("hut", "garden"):
        draw_scene(key).save(RES / "scenes" / f"{key}.png")
    print("场景资源: 2 个")

    # 应用图标：用小猫 idle 帧生成多尺寸 .ico
    ico = draw_pet("cat", "idle")
    (RES / "icons").mkdir(parents=True, exist_ok=True)
    ico.save(RES / "icons" / "app.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    ico.save(RES / "icons" / "app.png")
    print("图标: resources/icons/app.ico")
    print("全部占位资源生成完成 ✔")


if __name__ == "__main__":
    main()
