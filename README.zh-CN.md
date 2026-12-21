# DesktopPet · 桌面悬浮小宠物

**DesktopPet 是一款免费、开源的 Windows 10 / 11 桌面宠物软件（x64）。** 它以无边框、透明背景、始终置顶的窗口陪在你屏幕上，而且永远不会抢走你的键盘焦点。你可以从 10 款精致的 3D 风格小猫或一只活泼小狗中挑选，看它**自己在桌面上跑来跑去**，切换**天气**（下雪、下雨、樱花、落叶全屏飘落，还能和它互动），任意搭配 6 件衣服，喂 6 种食物，看四项数值如何驱动生动的表情动画。基于 Python + PySide6 开发——无需登录、无需配置，启动即出现。

[English README](README.md) · [10 款小猫造型预览](docs/styles-preview.png) · [快速开始](#如何在-windows-桌面上养一只宠物) · [功能介绍](#我的桌宠能做什么) · [常见问题](#常见问题) · [源码构建](#从源码构建)

![10 款可选 3D 小猫造型](docs/styles-preview.png)

---

## 如何在 Windows 桌面上养一只宠物？

三种方式，从最快到最持久：

1. **源码运行（Python 3.10+）**：双击 `build\安装依赖.bat`，一次性完成建虚拟环境、装依赖、生成资源和自检；再双击 `build\运行宠物.bat` 即可无黑框启动。
2. **绿色版（免安装，可放 U 盘）**：运行 `build\build_exe.bat`，把整个 `dist\DesktopPet\` 目录拷到任何地方即可。使用 PyInstaller `onedir` 打包，关闭 UPX。
3. **安装包（Windows 10/11 x64）**：运行 `build\build_exe.bat`，用 Inno Setup 6 打开 `build\installer.iss` 按 Ctrl+F9 编译。默认装到 `%LOCALAPPDATA%\Programs\DesktopPet`，普通用户权限即可，不弹 UAC。

启动即显示宠物，没有账号、登录或配置向导。中文命令行为：

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools\generate_placeholder_assets.py
.venv\Scripts\python.exe main.py
```

---

## 我的桌宠能做什么？

### 10 款 3D 小猫任选，还有小狗

右键宠物 → **切换宠物 → 选择小猫造型**。10 款造型为：暹罗、橘团、灰蝶结、灰波纹、黑星、橘笑、虎斑、奶牛铃、奶油帽、三花。每张都是从 3D 风格渲染图抠出的透明 PNG，突出圆眼、短毛蓬松、上卷尾巴与坐姿。小狗则是圆脸、短腿、垂耳蓬松毛、亲近表情。选择会写入存档，下次启动保持。

### 它会自己在桌面上散步

默认情况下，宠物会**自己在桌面上溜达**：在屏幕下方区域随机挑一个地点，迈着小跑的步子走过去（会按行进方向左右转身、图片水平翻转），停一会儿，再晃到别处。你手动拖它时会暂停散步几秒，把控制权交给你。饿了、累了或脏了它会停下来休息，照顾好它又会重新到处跑。随时可右键 → **自动散步（在桌面跑来跑去）** 开关。

### 切换天气：下雪、下雨、樱花、落叶

右键 → **天气** 可切换全屏氛围。粒子用 `QPainter` 画在一层透明、鼠标穿透、始终置顶的窗口上，绝不挡鼠标、不抢焦点：

- ❄ **下雪** —— 轻柔飘落的雪花
- 🌧 **下雨** —— 斜落的雨丝
- 🌸 **樱花** —— 粉色花瓣
- 🍂 **落叶** —— 秋日黄叶
- ☀ **晴天** —— 不画粒子

天气**可互动**：抚摸、喂食或陪它玩耍时，附近的雪花和花瓣会被吹散。选择的天气会存档，下次启动自动恢复。

### 6 件衣服，任意组合

**小围巾、卫衣、学士帽、小背带、生日帽、休闲外套**。每件都是独立勾选，穿一件或全穿都行。衣服是透明 PNG 图层，用 `QPainter` 按固定顺序叠加到底图上，不需要为每种组合出一张图。换装时宠物会转圈庆祝。

### 喂它，养成四项数值

食物有 **猫粮、狗粮、小鱼干、骨头、牛奶、小饼干**，每种提升体力、饱食度与好感度。吃饱会摇尾、眯眼或冒开心气泡；长期不喂会低头、没精打采。四项数值按真实时间自然衰减（离线也会结算），存档为 JSON。

### 心情驱动动画

| 状态 | 触发条件 | 表现 |
|---|---|---|
| 活泼 | 四项均值 ≥ 70 | 眯眼笑、随机摇尾 / 抬爪 / 摇头，呼吸幅度更大 |
| 平常 | 默认 | 睁眼坐姿，缓慢呼吸，随机眨眼 |
| 饥饿 / 疲惫 | 饱食度 < 30 或体力 < 25 | 低头、半闭眼、失落气泡，几乎不动 |
| 脏脏 | 清洁度 < 35 | 害羞帧、身上灰点、点击时躲一下 |

### 抚摸、玩耍、洗澡、赚金币

左键抚摸、拖动移动、右键打开全部菜单。每日签到得 15~30 金币；小卖部卖食物和 6 件衣服；专注模式 25 分钟，完成奖励金币和好感；日程提醒在自定义 `HH:MM` 弹气泡，每天一次。场景有纯净桌面、温暖小屋、午后花园。

---

## 鼠标操作与右键菜单

| 操作 | 效果 |
|---|---|
| 左键单击宠物 | 抚摸：好感度 +2，眨眼 / 摇头 / 抬爪，冒出可爱气泡 |
| 按住左键拖动 | 移到桌面任意位置，位置自动记住，且不会被误判为点击 |
| 右键宠物 | 完整菜单：切换小猫/小狗/造型、换装、喂食、玩耍、清洁、查看状态、切换场景、天气、自动散步、签到、商店、专注模式、提醒、重置、退出 |

系统托盘图标可显示 / 隐藏宠物、看状态、签到、开商店、退出。窗口是工具窗口，不会出现在任务栏。

---

## 常见问题

**DesktopPet 能离线用吗？进度存在哪里？**

可以，完全离线。设置与进度保存在 `%APPDATA%\DesktopPet\pet_save.json`，复制该文件即可备份或迁移。位置和数值每 30 秒及退出时保存。

**我工作或打游戏时它会抢焦点吗？**

不会。Qt 侧使用 `FramelessWindowHint | WindowStaysOnTopHint | Tool | WindowDoesNotAcceptFocus` 加 `WA_ShowWithoutActivating`，Windows 侧再用 ctypes 追加 `WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`。你可以一边打字一边拖它。用托盘图标或右键退出即可关闭。

**能换成我自己的图片吗？**

能。图片路径集中在 `pet_app/config.py`，用同名同尺寸的 PNG 覆盖即可，无需改代码。打包后 exe 同级会放一份可热替换的 `resources/`，启动时优先读取，详见 `resources/README.txt`。

**为什么窗口透明、没有白边？**

使用 `WA_TranslucentBackground`，`QLabel` 显示带 alpha 的 `QPixmap`，边缘自然融合。

**绿色版会被杀软误报吗？**

PyInstaller 打包已关闭 UPX。若被启发式扫描标记，把目录加入白名单即可。

**它是游戏或屏保吗？**

不是。DesktopPet 是轻量桌面伴侣：33 毫秒定时器驱动精灵动画，天气层另用一个 33 毫秒定时器画粒子，不用 GIF、视频或额外线程。

**天气层会挡住我的点击或窗口吗？**

不会。它是透明置顶层，鼠标完全穿透（`WA_TransparentForMouseEvents` + Windows `WS_EX_TRANSPARENT`），点击会直达桌面和宠物。选 **晴天** 即可完全隐藏它。

---

## 从源码构建

使用 Windows 10/11 x64 与 Python 3.10 或更新版本，首次运行需联网安装依赖。

```bat
git clone https://github.com/<your-account>/DesktopPet.git
cd DesktopPet
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools\generate_placeholder_assets.py
.venv\Scripts\python.exe tools\smoke_test.py
.venv\Scripts\python.exe main.py
```

`tools\smoke_test.py` 会以 offscreen 模式自检资源、图层合成、状态、菜单与全部交互。打包命令：`python -m PyInstaller --noconfirm build/DesktopPet.spec`。

关键模块：
- [`main.py`](main.py) — 入口、单实例保护、托盘、启动。
- [`pet_app/config.py`](pet_app/config.py) — 路径、数值表、食物/服装/场景数据。
- `pet_app/state.py` — 状态模型、心情、衰减、JSON 存档。
- `pet_app/resources.py` — QPixmap 缓存与图层合成。
- `pet_app/animation.py` — 轻量 30FPS 动画控制器。
- `pet_app/pet_window.py` — 无边框透明窗口、拖拽与全部交互。
- `pet_app/widgets.py` — 气泡、状态面板、商店、不抢焦点处理。

---

## 许可证与致谢

DesktopPet 使用 [MIT License](LICENSE)。依赖 PySide6（Qt for Python）与 Pillow。10 款 3D 风格小猫图片由用户提供，经 PIL 脚本抠成透明 PNG；默认的小猫小狗占位图由 `tools/generate_placeholder_assets.py` 生成。欢迎通过 [GitHub Issues](../../issues) 反馈问题，并附上 Windows 版本与复现步骤。
