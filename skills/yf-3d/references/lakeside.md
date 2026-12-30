# 湖畔书房与玄关

适合在 [基础阅读室](room.md) 上精修。使用相同尺寸与家具布局文件，--room-kit 选择增强版。主室外接 2.65 m 深的玄关，入口方向为负 Y。窗外为立体树群和远景环境图。不能从任意户型生成整栋建筑。

需要走出露台时，见 [湖岸栈桥](shore.md)。下文描述未启用 --terrace 的版本。

## 首次安装

在技能目录执行。已安装任一 OpenCV 发行版时不重复安装。材质缓存与交付文件分开保存。首次需联网，校验通过后可离线运行。

~~~powershell
py -3 -m pip install numpy Pillow opencv-python-headless
py -3 -X utf8 scripts/room_kit.py D:/Tools/yf-3d/lodge
~~~

准备 16 个文件，按 assets/room-kit.json 的 SHA-256 逐个核对。已有同名文件损坏时停止，换用空目录或先备份损坏文件。三幅公版画在技能包内。使用前检查 bob version 和 bob spec。

## 拍摄和体验

room.json 示例为 `{"size_mm":[6600,6400,3300]}`。使用 --room-kit 时不能再加 --pbr 或 --hdr。下列第二条命令需要已安装 RTX、Playwright、Chromium 与 FFmpeg。

~~~powershell
py -3 -X utf8 scripts/render.py room.json check --room --room-kit D:/Tools/yf-3d/lodge --size 640 360 --spp 8
py -3 -X utf8 scripts/render.py room.json final --room --room-kit D:/Tools/yf-3d/lodge --rtx --exposure 2.2 --size 2560 1440 --spp 192 --mp4 --seconds 10 --fps 60
~~~

1. 基础静帧由 Bob 输出，使用代表色和程序材质。GLB 内嵌扫描贴图与版画，RTX 使用湖景 HDR 环境光，--env-rotation 默认 195 度。可改光向核对反射。网页使用压缩后的全景背景、环境遮蔽、阴影与实时灯光。
2. 打开 viewer.html，按 WASD 或单击画面进入连续环视，Esc 释放鼠标，WASD 或方向键移动。入口在初始视角身后。点击开门后按 S 后退可进入玄关，门口有人时禁止关门。开窗滑动窗扇，收帘叠起百叶。窗台不可跨越。时间滑块控制光向和昼夜亮度，循环约 48 秒一昼夜。夜景是同一张日景的调光近似。
3. 网页自动漫游从室内入口出发。增强版 MP4 从玄关开始，滑门打开后推进至沙发区。MP4 使用 Three.js 与 FFmpeg。RTX 和 Bob 静帧与实时画面的材质和照明会有差异。
4. 核对室内近景、窗外反射、书架、昼夜交替和通行范围。report.json 记录 room、pbr 和 video.audit。运动部件、开关和时间循环仅在网页中生效。模型文件保留静态几何。碰撞采用平面范围估计，不能证明家具内部无穿插或满足建筑标准。

## 素材来源

- Poly Haven [CC0](https://polyhaven.com/license) 的 [橡木](https://polyhaven.com/a/oak_wood_planks)、[胡桃木](https://polyhaven.com/a/american_walnut_veneer)、[圈绒](https://polyhaven.com/a/wool_boucle)、[亚麻](https://polyhaven.com/a/rough_linen)、[灰泥](https://polyhaven.com/a/white_plaster_02) 和 [属都湖](https://polyhaven.com/a/shudu_lake)。每套使用 1K 颜色、法线与 ARM 贴图，ARM 分别存环境遮蔽、粗糙度和金属度。全景 HDR 为 4K。
- 大都会艺术博物馆公开的歌川广重《名所江户百景》三幅公版木刻，[蒲田梅园](https://www.metmuseum.org/art/collection/search/53681)、[大桥安宅骤雨](https://www.metmuseum.org/art/collection/search/55433) 和 [浅草田圃酉之町诣](https://www.metmuseum.org/art/collection/search/36539)。
