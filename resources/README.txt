==========================================================
 默认占位资源说明（可直接替换成自己的美术 / 3D 渲染图）
==========================================================

这些 PNG 由 tools/generate_placeholder_assets.py 用 Pillow 生成：
用「径向渐变球体 + 柔和白色高光 + 地面软投影」模拟预渲染的软 3D 风格，
圆润柔软、明亮治愈。它们是**可用的默认占位资源**，不是空白文件，
所以项目 clone 下来 / 安装完就能直接跑，不需要先准备素材。

想换成真正的 3D 预渲染图、AI 生成图或手绘图时，按下面的文件名同名覆盖即可，
应用代码一行都不用改。

----------------------------------------------------------
 目录结构与命名约定
----------------------------------------------------------
resources/
  pets/
    cat/  idle.png  blink.png  happy.png  hungry.png  shy.png  play.png   (经典款)
    cat/styles/<造型key>/idle.png   (10 款用户 3D 建模造型，透明背景 320×320)
    dog/  idle.png  blink.png  happy.png  hungry.png  shy.png  play.png

造型 key（对应右键菜单「选择小猫造型」）：
    siamese 暹罗 / orange_ball 橘白球球 / gray_bow 灰蓝蝴蝶结 /
    gray_wave 灰白招财 / black_star 黑煤球抱星 / orange_smile 橘座微笑 /
    tabby 棕虎斑 / cow_bell 奶牛铃铛 / cream_hat 奶油毛线帽 /
    calico_stretch 三花伸懒腰；另有 classic 经典款（cat/ 根目录）。

造型图只有 idle 一张静态图，表情动画由 animation.py 的旋转/缩放/
纵向形变(sy)/位移表达；想给某造型加专属表情帧，直接在该造型目录
放 blink/happy/hungry/shy/play.png 即可被自动读取。
  outfits/
    scarf.png        小围巾
    hoodie.png       卫衣
    graduation.png   学士帽
    overalls.png     小背带
    birthday_hat.png 生日帽
    jacket.png       休闲外套
  scenes/
    hut.png          温暖小屋
    garden.png       午后花园
  icons/
    app.ico          应用 / 托盘 / 安装包图标（多尺寸）
    app.png          同源 PNG，备用

帧含义：
  idle    平常（睁眼微笑、坐姿）
  blink   眨眼（闭眼弯线）
  happy   开心 / 吃饱 / 活泼（眯眼笑、张嘴）
  hungry  饥饿 / 疲惫（半闭眼、低头失落、小气泡）
  shy     清洁度低（脸红、躲避、汗滴）
  play    玩耍（抬前爪、小星星）

----------------------------------------------------------
 图片规格（替换时请遵守）
----------------------------------------------------------
1. 尺寸 320×320（与 config.ASSET_SIZE 一致），RGBA 透明背景。
2. 宠物主体居中、四周留透明边距；窗口显示时会缩放到 300×300。
3. 服装层 / 场景层与宠物帧使用**同一坐标系**，直接叠上去就能对齐。
   服装层只画衣服本身，其余区域全透明。
4. 帧名、服装 key、场景 key 必须与 config.py 中的 FOODS/OUTFITS/SCENES
   及 resources.py 的 FRAMES、OUTFIT_DRAW_ORDER 一致；缺失时程序会自动
   回退到 idle 帧，极端情况下用程序化团子兜底，不会崩。
5. 叠加顺序：hoodie → overalls → jacket → scarf → graduation → birthday_hat
   （先身上、再脖子、最后头顶）。可在 resources.py 里调整。

小猫 / 小狗的造型差异（默认资源已体现）：
  小猫：圆眼、短毛、蓬松上卷长尾、坐姿、胡须、粉嫩耳内。
  小狗：圆脸、短腿、垂垂蓬松耳与颊毛、短团子尾、亲近表情。

----------------------------------------------------------
 重新生成占位资源
----------------------------------------------------------
  python tools/generate_placeholder_assets.py
（只依赖 Pillow；会覆盖现有同名 PNG）

----------------------------------------------------------
 打包 / 安装后的资源位置与优先级
----------------------------------------------------------
* 绿色版：dist/DesktopPet/resources/           ← 可直接替换
* 安装版：%LOCALAPPDATA%\Programs\DesktopPet\resources\  ← 可直接替换
* 程序内置备份：dist/DesktopPet/_internal/resources/

启动时会优先读取 exe 同级的 resources/ 目录（config.py 的 _app_base_dir），
找不到才用内置备份。所以替换安装目录里的 resources/ 即可生效，
不必重新打包。养成存档在 %APPDATA%\DesktopPet\pet_save.json，与资源无关。
