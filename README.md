# DesktopPet · 桌面悬浮小宠物

**DesktopPet is a free, open-source desktop pet for Windows 10 and 11.** It lives on your screen as a borderless, transparent, always-on-top window that never steals keyboard focus. Choose from 10 beautiful 3D-style cats or a playful dog, watch it **walk around your desktop on its own**, and switch the **weather** — snowflakes, rain, cherry blossoms or falling leaves drift across your whole screen and react when you play with your pet. Mix and match six outfits, feed six kinds of food, and let four stats drive lively animations. Built with Python and PySide6 — no login, no setup, no config. The pet appears the moment you start it.

**桌面小宠物（DesktopPet）**是一款开源 Windows 桌宠：无边框、透明背景、始终置顶、拖拽时不抢系统焦点。10 款 3D 小猫与小狗任选，会**自己在桌面上跑来跑去**，还能切换下雪、下雨、樱花、落叶等**天气**（全屏粒子、可互动），换装、喂食、养成一应俱全，启动即用。[阅读中文指南](README.zh-CN.md)

[10 款小猫造型预览](docs/styles-preview.png) · [快速开始](#how-do-i-get-a-desktop-pet-on-windows) · [功能介绍](#what-can-my-desktop-pet-do) · [常见问题](#frequently-asked-questions) · [源码构建](#build-from-source) · [报告问题](../../issues)

![10 款可选 3D 小猫造型](docs/styles-preview.png)

---

## How do I get a desktop pet on Windows?

You can run DesktopPet in three ways, from quickest to most permanent:

1. **Source code (Python 3.10+).** Double-click `build\安装依赖.bat` once to create a virtual environment, install dependencies, generate the default art and run the self-check. Then double-click `build\运行宠物.bat` to start without a console window.
2. **Portable build (no install, USB-friendly).** Run `build\build_exe.bat`, then copy the whole `dist\DesktopPet\` folder anywhere. It uses PyInstaller (`onedir`), with no UPX packing.
3. **Windows installer (x64).** Run `build\build_exe.bat`, open `build\installer.iss` in Inno Setup 6 and press Ctrl+F9. The installer places the app in `%LOCALAPPDATA%\Programs\DesktopPet` for the current user — no administrator rights, no UAC prompt.

The desktop pet starts directly. There is no account, sign-in or wizard.

Equivalent command line for source:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools\generate_placeholder_assets.py
.venv\Scripts\python.exe main.py
```

---

## What can my desktop pet do?

### Choose from 10 hand-crafted cats, or a dog

Right-click the pet → **切换宠物 → 选择小猫造型**. The ten cat styles are Siamese, orange ball, grey bow, grey wave, black star, orange smile, tabby, cow bell, cream hat and calico stretch. Each image is a transparent PNG cut out from a 3D-style render — round eyes, short fluffy fur, an upturned tail and a sitting pose. The dog has a round face, short legs, floppy fluffy ears and a friendly expression. The choice is remembered in your save file.

### It walks around your desktop

By default the pet **strolls around the screen on its own**: it picks random spots in the lower desktop area, trots over with a bouncy gait, turns to face its direction of travel (the sprite flips horizontally), pauses for a moment, then wanders off again. Dragging it pauses the walk for a few seconds so you stay in control. Hungry, tired or dirty pets stop wandering and rest — take care of them and they'll roam again. Toggle it any time via right-click → **自动散步（在桌面跑来跑去）**.

### Change the weather: snow, rain, blossoms, leaves

Right-click → **天气** to switch the whole-screen atmosphere. Particles are drawn with `QPainter` on a transparent, click-through, always-on-top layer — they never block your mouse or steal focus:

- ❄ **Snow** — soft drifting flakes
- 🌧 **Rain** — slanted raindrops
- 🌸 **Cherry blossoms** — pink petals
- 🍂 **Falling leaves** — autumn leaves
- ☀ **Clear** — no particles

The weather is **interactive**: petting, feeding or playing with your companion blows the nearby flakes and petals away. The chosen weather is saved and restored on next launch.

### Dress it up: six outfits, any combination

**小围巾 (scarf) · 卫衣 (hoodie) · 学士帽 (graduation cap) · 小背带 (overalls) · 生日帽 (birthday hat) · 休闲外套 (jacket)**. Every item is an independent checkbox — wear one or all six. Outfits are transparent PNG layers composited onto the base frame with `QPainter`, so no per-combination artwork is needed. The pet spins when you change clothes.

### Feed it and raise four stats

Foods: **cat food, dog food, dried fish, bone, milk, biscuit**. Each raises energy, satiety and affection. When full, the pet wags its tail, squints or makes a happy bubble; when neglected for a long time it lowers its head and looks listless. Stats decay by real elapsed time (including offline), and the save file is JSON.

### Mood drives the animation

| State | Trigger | Behaviour |
|---|---|---|
| Lively | average of four stats ≥ 70 | squinting smile, random tail wag / paw raise / head shake, deeper breathing |
| Normal | default | open-eyed sitting pose, slow breathing, random blinks |
| Hungry / tired | satiety < 30 or energy < 25 | head down, half-closed eyes, sad bubbles, barely moves |
| Dirty | cleanliness < 35 | shy frame, grey smudges, small dodge when clicked |

### Play, groom, and collect coins

Left-click to pet, drag to move, right-click for the full menu. Daily sign-in gives 15–30 coins; the shop sells food and the six outfits; focus mode runs for 25 minutes and rewards coins and affection; reminders pop a bubble at a custom `HH:MM` once per day. Scenes include a clean desktop, a warm cabin and an afternoon garden.

---

## Mouse controls and right-click menu

| Action | Result |
|---|---|
| Left-click the pet | Pet it: +2 affection, blink / head shake / paw raise, cute speech bubble |
| Hold left button and drag | Move it anywhere; position is remembered, and dragging is never mistaken for a click |
| Right-click the pet | Full menu: switch cat/dog and style, outfits, feeding, play, wash, stats, scene, weather, auto-walk, sign-in, shop, focus mode, reminders, reset, exit |

The system-tray icon shows or hides the pet, opens stats, sign-in, shop and exit. The window is a tool window and does not appear in the taskbar.

---

## Frequently asked questions

**Does DesktopPet work offline? Where is my progress saved?**

Yes. It works fully offline. Settings and progress are saved in `%APPDATA%\DesktopPet\pet_save.json`. Copy that file to back up or migrate your pet. Positions and stats are saved every 30 seconds and on exit.

**Does it steal focus while I work or play games?**

No. The Qt window uses `FramelessWindowHint | WindowStaysOnTopHint | Tool | WindowDoesNotAcceptFocus` plus `WA_ShowWithoutActivating`, and on Windows it adds `WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW` via ctypes. You can type and drag the pet at the same time. Use the tray icon or right-click → exit to close it.

**Can I use my own art instead of the default one?**

Yes. Image paths are centralised in `pet_app/config.py`. Replace the PNGs with files of the same name and size; no code change is needed. After packaging, a hot-swappable `resources/` folder is placed next to the EXE and is read first at startup. See `resources/README.txt`.

**Why is the window transparent with no white border?**

It uses `WA_TranslucentBackground` and a `QLabel` showing a `QPixmap` with alpha, so edges blend naturally.

**Will antivirus flag the portable build?**

PyInstaller packing disables UPX. Add the folder to your whitelist if a heuristic scan flags it.

**Is this a game or a screensaver?**

No. DesktopPet is a lightweight desktop companion: a 33 ms timer drives sine-based sprite animation, and the weather uses one more 33 ms timer for particles. No GIF, video or extra threads.

**Does the weather layer block my clicks or cover my windows?**

No. It is a transparent always-on-top layer with full mouse pass-through (`WA_TransparentForMouseEvents` plus Windows `WS_EX_TRANSPARENT`), so clicks go straight through to your desktop and to the pet. Choose **晴天 / Clear** to hide it entirely.

---

## Build from source

Use Windows 10/11 x64 with Python 3.10 or newer. The first run needs internet access to install dependencies.

```bat
git clone https://github.com/<your-account>/DesktopPet.git
cd DesktopPet
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools\generate_placeholder_assets.py
.venv\Scripts\python.exe tools\smoke_test.py
.venv\Scripts\python.exe main.py
```

`tools\smoke_test.py` runs an offscreen check of resources, compositing, state, menus and every interaction. To package, run `python -m PyInstaller --noconfirm build/DesktopPet.spec`.

Key modules:
- [`main.py`](main.py) — entry point, single-instance guard, tray icon, startup.
- [`pet_app/config.py`](pet_app/config.py) — paths, stat tables, food/outfit/scene data.
- `pet_app/state.py` — state model, mood, decay and JSON save.
- `pet_app/resources.py` — QPixmap cache and layer compositing.
- `pet_app/animation.py` — lightweight 30 FPS animation controller.
- `pet_app/pet_window.py` — borderless transparent window, dragging and all interactions.
- `pet_app/widgets.py` — bubbles, status panel, shop, Windows focus handling.

---

## License and credits

DesktopPet is released under the [MIT License](LICENSE). It uses PySide6 (Qt for Python) and Pillow. The ten 3D-style cat images were provided by the user and cut out to transparent PNGs with a PIL-based script. The default classic cat and dog art is generated by `tools/generate_placeholder_assets.py`. Report bugs via [GitHub Issues](../../issues) with your Windows version and steps to reproduce.
