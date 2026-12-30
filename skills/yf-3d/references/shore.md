# 从书房走到湖岸

保留 [湖畔书房](lakeside.md) 的室内布局与玄关。--terrace 将窗前的中间一扇改为通高玻璃移门，外侧接 3.8 米木台和 6.6 米栈桥。沿用原房间范围的宽、深、高约束。入口通道或出湖路线被家具挡住时停止生成。

## 安装和生成

先按技能主页配置 Bob，按需配置 NVIDIA RTX、Python Playwright、浏览器和 FFmpeg。使用 numpy、Pillow 与 OpenCV。在技能目录执行，素材目录可复用上一版缓存，已有文件先校验。首次下载合计约 69 MB。已安装任一 OpenCV 发行版时跳过重复安装。

~~~powershell
py -3 -m pip install numpy Pillow opencv-python-headless
py -3 -X utf8 scripts/room_kit.py D:/Tools/yf-3d/lodge --terrace
py -3 -X utf8 scripts/render.py room.json preview --room --room-kit D:/Tools/yf-3d/lodge --terrace --size 640 360 --spp 8
py -3 -X utf8 scripts/render.py room.json delivery --room --room-kit D:/Tools/yf-3d/lodge --terrace --rtx --exposure 2.2 --size 2560 1440 --spp 160 --mp4 --seconds 14 --fps 60
~~~

room.json 可用 `{"size_mm":[6600,6400,3300]}`。位置微调见 [基础阅读室](room.md)。不启用 --terrace 时保留上一版路线。--terrace 不支持机械零件的 --assembly 检查。

1. source.pipe 是 Bob 建筑、木台、缆绳、灯具与水面源稿。生成器在导出后把校验过的植物、苔石和贴图加入 GLB。只运行 .pipe 不会装配外部植物。开启 RTX 时生成书房 render.png 和露台 shore.png。基础 CPU 静帧仅显示 Bob 阶段内容。
2. 用支持 WebGL 2 的桌面浏览器离线打开 viewer.html，点击自动漫游可穿过移门走向栈桥。手动操作时先按开露台门，拖动转向，使用 WASD 或方向键。人站在门口时关闭移门会被拦截。水域不可进入。回到入口会重置移门。
3. 风雾按钮控制植被风场和湖面体积雾，水波单独运行。时间滑块调整日夜。实时版用镜面相机绘制玻璃反射，利用场景深度沿视线采样 16 次估算地表雾。RTX 静帧与实时版的玻璃、波纹、雾和灯光有差别。远山和天空是 4K 全景环境，不可通行。
4. report.room.shore.instances 按对象计数，松树的树皮和针叶使用两个网格节点。triangles 记录湖岸模型按实例展开后的三角形数，Bob 部分另计。使用渲染时间和 GPU 同步测试核对实际帧率，视频编码帧率独立验收。
5. 导航碰撞覆盖墙面、门洞、家具矩形、花坛、主通道与栈桥边界。不会逐片检测枝叶或模拟缆绳与水体的真实受力。近景查叶缘闪烁、门窗穿插、水面远端接缝和木板重复。实际交付须说明设备和引擎限制。

## 4.8 的岸线衔接

湖面扩大到 164 米见方，延伸到岸坡下方。坡面和种植点使用相同的剖面函数，标准水线为 -0.82 米。室内范围留出地板净空。UE 侧视角用相机到水面的距离控制远处过渡。横移、转身和俯视都要检查。背景仍采用固定机位的全景，岸坡用于衔接房屋与水面，未开放上岸行走。

立柱、挂板等木材使用重复 UV 时，先对整个零件消去整数周期偏移。不要逐顶点取模，否则跨周期三角形会产生新的折线。用半精度回读检查横向坐标数量和最大误差。

## 4.7 的岩礁与视差

两组中景岩礁复用现有苔石、灌木和松树。树干和针叶分为两个网格，共用位姿。水面标高为 -0.82 米，植被根部按指定苔石中心的实测高度定位。换用其他扫描资产需重测。岩礁能呈现视差，不开放上岛。山脊和天空仍来自固定全景。

## 4.6 的房屋立面与高清湖景

~~~powershell
py -3 -X utf8 scripts/room_kit.py D:/Tools/yf-3d/lodge --terrace --detail
~~~

首次执行会额外下载 8K 全景和三套 2K 材质。新增 [林地土壤](https://polyhaven.com/a/forest_ground_04) 的文件与 SHA-256 见 assets/bank.json。采用 [属都湖](https://polyhaven.com/a/shudu_lake)、[粗木材](https://polyhaven.com/a/rough_wood) 和 [叠石墙](https://polyhaven.com/a/stacked_stone_wall)，适用 [CC0](https://polyhaven.com/license)。文件与 SHA-256 见 assets/lake-detail.json。使用同一个素材目录按上文生成模型。已有基础包仍支持 4K 流程。网页和传统预览继续使用 4K，UE 导入时传入 shudu_lake_8k.hdr。

新版屋檐、木挂板、灯座、石基与书架都在 Bob 几何中生成。打印或导出原始 .pipe 不会携带 GLB 阶段加入的木石贴图和书脊图集。

## 湖岸素材

新增 [蕨类](https://polyhaven.com/a/fern_02)、[草丛](https://polyhaven.com/a/grass_medium_02)、[苔石](https://polyhaven.com/a/rock_moss_set_01)、[灌木](https://polyhaven.com/a/shrub_03)、[长春花](https://polyhaven.com/a/periwinkle_plant)、[松树](https://polyhaven.com/a/pine_sapling_small)，均来自 Poly Haven，适用 [CC0](https://polyhaven.com/license)。下载地址和 SHA-256 见 assets/shore.json 与 assets/room-kit.json。室内版画、扫描贴图与属都湖全景来源见 [湖畔书房](lakeside.md)。

## 网页端实例分区

相同几何和材质共用绘制批次。当一组索引网格合计达到 15 万个三角形时，按水平面 8 米网格分区，允许相机剔除不可见区域。可见实例保留原网格细节。风动时为枝梢预留包围球范围。此优化只改变 Three.js 漫游页，不改变 GLB、UE 或 RTX 几何。

从仓库执行 `py -3 -X utf8 tests/check_cells.py 路径/viewer.html`，对照九个机位的三角形、绘制调用和画面变化。统计含阴影、反射和后处理等渲染阶段。再用 `tests/check_shore.py --page 路径/viewer.html` 测整条路线，加 --whole 可测未分区的对照组。手动对照在页面地址后加 #whole 并重新加载。低面数或自定义场景未必受益，结合实际帧耗时选取。

## 排查侧向背景接缝

先查看全景原片，找出已经拍入的近景物体。属都湖全景左右有木平台，正对湖心看不出来，沿岸转头时会露出来。v5.3 的网页与 UE 派生关卡扩大了水平水面并同步提高 UV 重复次数。依据视线在水平面上的世界方向调整远景渐隐，面向湖心为 26.5–59 米，向两岸逐步延伸到 110–144 米。换 HDR 或舞台范围时重测岸线、地面遮挡、掠射角和近景波长。此参数针对当前场景。

WebGL 横移复测用 `py -3 -X utf8 scripts/render.py room.json bank-out --room --room-kit D:/Tools/yf-3d/lodge --terrace --web --mp4 --shot bank --seconds 6 --fps 120`。横移只用于露台，默认时长 8 秒。常规导览仍使用 14 秒路线。UE 重建派生关卡时加 --views，比较 WalkViews 中 edge、column、opposite 和 dock。原始 GLB 和静态 Shore 不含这些运行时材质改动。

## 近距离移门搭接

从 v5.12 起，露台移门在两个竖框上增加一体成型的搭接边。保留原来的六个活动件和开门行程，横梁处开槽避让。更新脚本后要重新生成 GLB，再导入新 UE 工程。只更换播放参数不会更新旧模型。

- 先复现原机位，检查亮景是否从实体缝隙直接露出。若标准档与缓冲档都能看到，优先处理实际间隙，再复查遮挡查询带来的局部差异。不要用额外共面透明片遮盖。
- 运行仓库的 tests/check_jamb.py 对三个尺寸复核门框、上下槛、玻璃和把手。运行 tests/check_seam.py 时依次传入旧标准、旧双帧、新标准和新双帧的四份未经缩放的近景原片。该脚本固定为湖岸原始机位和帧号，不适用于任意视频。
- 复拍时保持相同画质、分辨率与相机，检查第 245–258 帧，特别是第 250 帧。再检查完整门框、靠近、停下与快速回身。这里只验证图形模型，尺寸不作为门窗施工依据。

## 建筑板件展开

遇到木柱侧面出现长条、横档木纹横断或石基纹理倾斜，先检查同一物件正面、侧面及斜视图。提高纹理分辨率不能恢复被投影压扁的方向。启用房间材质包后，room_kit.py 按三角面的主方向展开木柱、挂板、门框、木质移门件、梁、屋檐、露台、墙面和石基。在倒角和大面切换投影方向处拆分纹理顶点，保留每个三角形的顶点位置、绕序及平滑法线。

- 木纹顺着长轴，端面采用次长方向。粗木材的长纹沿 V，胡桃木和橡木沿 U。相邻木件采用不同的取样偏移和不超过一度的纹理旋转。法线、颜色和粗糙度使用同一套 UV，并按新的方向重算切线。
- 细节素材包沿用已校验的 Poly Haven 粗木 2K 扫描贴图，52 块户外板单独取样。没有细节包时沿用基础橡木。室内地板不随露台换材质。需要新建模型并重新导入，旧 UE 工程不会自动变化。
- 在仓库根目录运行 `py -3 -X utf8 tests/check_board_uv.py 新模型.glb --previous 对应旧模型.glb`。此检查面向标准湖屋，按三角形面内两个主方向的纹理缩放比统计，不以照片锐度代替 UV 测量。对照时必须保持同一份场景布局和 Bob 几何。几何逐面相同仍可能在倒角或端部出现纹理接缝，需目测。
- 对已验收的标准湖屋 Walk 运行 `py -3 -X utf8 scripts/ue_realtime.py 原工程 新目录 --editor 下载引擎目录/Engine/Binaries/Win64/UnrealEditor.exe --surface-views`。此命令从技能目录执行，路径有空格时加引号。只在副本中拍摄八个固定机位，结果在 WalkViews 和 views.json。拍摄期间隐藏默认玩家的球体，避免遮住玄关镜头。标准机位针对 6.6 × 6.4 × 3.3 米的湖屋，不适用于任意建筑。
- 复拍后按 [模拟行走](realtime.md#模拟行走) 在原、新工程用同档、同一路线对照。若转向或终点偏离标准范围，保留失败报告并重新测量，不把失败样本并入有效结果。

## 风中枝叶的重影

在水面或薄雾前观察树枝。固定视点和同一风场时刻，分别比较开关风雾时的针叶孔隙、枝条边缘与树干。主画面、阴影与环境遮蔽的深度必须使用同样的风场位移和叶片透明度裁切。仅有阴影深度材质还不够，湖雾读取的是 GTAO 法线绘制阶段的深度。检查拖动视角、切换天气及松开鼠标后的表现。

在仓库运行 `py -3 -X utf8 tests/check_foliage_depth.py 路径/viewer.html`。测试使用标准灯控湖屋、离线 Chromium 和 1210 × 1344 视口。在固定机位首帧，检查树干右侧 x=[823,849)、y=[399,424) 的水面空隙，统计灰度小于 145 的像素。重设场景或曝光后需重新标定区域。随后恢复风场，确认松针仍有位移。
