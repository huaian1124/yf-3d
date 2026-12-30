---
name: yf-3d
description: 用 Bob 将中文需求、参考图、毫米制参数或 .pipe 源稿做成可编辑 3D 模型、产品图、静物、建筑、沙盘或可漫游世界。适用于从零建模、多模型组合工程、共享原型与独立改稿、修改已有工程、三维路径扫掠、弯管、扶手、网格与圆周阵列、定距散布、装配和重心检查、OBJ/STL 静态资产导入、多视图尺寸标定、实拍轮廓、TripoSR、PBR 贴图、写实精修、RTX、GLB、交互网页、铰链开合、拆装动画、30 至 120 FPS 视频、UE5 导入、漫游和性能验收。
---

# YF 3D

## 安装自检

迁移、升级或怀疑环境异常时，先在技能根目录执行 `py -3 -X utf8 scripts/selftest.py`。在临时目录生成组件排布、扫掠模型、GLB 和离线页，再从 layout.json 重建并核对模型哈希。加 --full 同时使用 numpy、manifold3d、Playwright、Chromium 和 FFmpeg 实测严格装配及 120 FPS 短片。通过只代表对应工作流可用，RTX、UE、外部素材和实际成品仍须分别验收。

## 从用户要做的东西出发

1. 先确定主体轮廓、尺度依据、可见面、材质和要交付的画面或交互。保留原工程和用户指定的布局。缺尺寸时标出估值，先做可修改的初稿。
2. 把需求拆成主体、连接件、重复组件和表面细节。先做一组，确认安装面和接触，再按 [组件排布](references/layout.md) 展开。任意中文由助手转成计划或 Bob 源稿。只在需求匹配时选现成样例。
3. 用实物尺度、轮廓、近景和最终交付物复核。遇到贴图拉丝、背景接缝、近景闪动或卡顿，按 [跨项目验收](references/layout.md#跨项目验收) 定位。旧项目保留做对照，同类问题至少再用一个不同题材验证后才推广。

## 多物件工程

已有多个产品或新组合场景，优先读 [组合工程](references/project.md)。用 --project 将共享原型和摆放实例分开，明确支撑件与相对坐标。书本近景先区分书脊、封面和纸芯，按 [书脊装帧](references/project.md#书脊装帧) 复用图集，复测靠近时的小字。组合工程需要局部精修时，用 --rtx --closeup 指定物件或完整零件名，同场景近拍并复核遮挡。导出后从 project.json 独立重建，检查装配、交互页和关键机位。木纹和织物可用 pbr 的 space=object 让方向随物件转动。重建时连同 maps 目录一起保留。需要手动摆放时加 --web，从 viewer.html 导出修改后的 JSON，再用 --project 重建验证。旧版零件计划、原生 .pipe、实拍放样和漫游入口仍可独立使用。

## 先选工作流

- 需要常见道具、茶具、家具、盆栽、食品或工业物件时，先读 [NVIDIA SimReady 素材库](references/simready.md)，用 simready.py find 在本地目录查中英文关键词。核对具体名称、体积与许可后按单包下载，优先复用已校验缓存。用原 USD 保留仿真信息。做静态画面时转 GLB，验收尺度和贴图，保留署名和修改说明。按图定制或尺寸约束严格的结构仍由 Bob 生成。

- 默认由 Bob 完成尺寸、结构、布置与可重复生成的几何。需要软装褶皱、有机造型、逐面改稿或 UV 调整时，按 [Blender 局部精修](references/blender.md) 选择少量静态零件，精修后合回。规则零件或无需美术加工的工程跳过 Blender。人物骨骼、模拟与动画不能走此静态交接。大型实时交互、玻璃、灯光和性能验收由 UE 负责。用户明确指定工具时服从本次指定。

- 同一原图和宽度只改出图参数时，按[单图粗模复用](references/offline.md#triposr-与前景分割)用 --reuse-proxy 指定可信的上一份交付，省去重复推理。
- 检查现有静态 GLB 细节时，按[静态资产诊断](references/world.md#静态资产诊断)运行 scripts/audit.py，保留前后报告。用 --contact 指定承托关系，未核验项单列。
- 漫游世界、建筑漫游、游戏关卡、自然环境、整场景写实提升或 UE 交付，先读 [漫游世界精修与 UE 交付](references/world.md)。盘点全部资产，按观察距离精修，结合制作案例诊断差距并复用有许可的材质，补模与物理走查，重做光照、体积雾和年代质感，最后在 UE 中导入和验收。已有世界优先保留原有布局、尺度和交互。只做用户要求的环节。
- 单件产品、装配、棚拍和离线网页沿用下文。场景中的单件也可以单独走产品流程。不要把整张地图套进单件棚拍、主体占比或封闭实体规则。
- Bob 是建模主工具。涉及 Bob 时先读已安装的 bob 技能并运行 `bob version` 和 `bob spec`，按需读 materials、scene、anim。外部补模与 UE 交付先核实可用工具和授权。下文 CLI 基线为 YF 3D 5.31.1、Bob 1.0.2，命令相对技能根目录，路径有空格时加引号。
- 用户要求 Unreal Engine 实际渲染时，读 [UE 导入与拍摄](references/unreal.md)。产品或沙盘用 ue_stage.py --studio 按导入边界棚拍，湖岸场景按 --hdr 路径执行。用已安装的 UE 5.9 在新项目中导入，验证标尺、场景实例与重开记录，目检 UE 截图。独立 Vulkan 或网页成片不能替代 UE 验收。
- 室内植物和高面数 SimReady 道具按 [湖屋摆放与减面](references/simready.md#湖屋摆放与减面) 设置各自保留比例。核对材质、轮廓和承托高度，为落地家具设置阻挡，重开 UE 后按相同路线复拍和复测。
- 木柱、门框、挂板或露台有条带或纹理拉伸时，按 [建筑板件展开](references/shore.md#建筑板件展开) 分开检查各面缩放、木纹方向与切线。复核几何不变、同机位和帧耗时。
- 晴天窗面发灰时，在独立工程对照 [受光薄玻璃](references/realtime.md#受光薄玻璃)，必须检查透射、斜视、材质编译和门口帧耗时。
- 开关误触、隔窗触发、灯罩与光源不同步或灯光过曝时，按[实体灯控与阻挡](references/realtime.md#实体灯控与阻挡)核对实体朝向、行程、遮挡和开关前后实拍。
- 可交互物件按[近距离观察和交互](references/realtime.md#近距离观察和交互)验证接近、背对、对准、操作、复位和退出，实拍复核相机和物体接触。
- 同一条路线上出现远景糊、门口卡顿或经过路标时突然停步，按[自适应画质与连续通行](references/realtime.md#自适应画质与连续通行)对照实际内部比例和帧时间。
- 先从最近可达视点和完整路线验证问题。判断卡顿时分开读整帧和 GPU 时间，按[全程实测](references/realtime.md#从入口走到平台的实测)检查导览是否走完，不能以局部峰值代替全程结果。
- 道具悬空、探索范围、附近互动、远景视差和慢帧按[观景台与互动漫游](references/realtime.md#观景台与互动漫游)检查。用 --lookout-views 复拍，--steady 与原生档分别测量。
- 湖岸割裂、水色突变或石边发白时，按[水岸细节与同机位复拍](references/realtime.md#水岸细节与同机位复拍)用 --water-views 拍六个机位。核对可见面、全景方位、湿痕和距离场。
- 湖岸样例的 Walk、Route、雨景、性能对照和电影输出按 [原生漫游与电影](references/realtime.md) 执行。首次导入和重开时核对 full_precision_uv。用 --views 复拍 Walk 的门内、门槛、栈桥、左右岸、木柱旁和反向机位。检查全景背景是否自带栈桥或地面，沿两侧观察方向检查遮挡。网页用 --shot bank 导出侧岸横移，结合路线成片和帧耗时排查。大场景按 [湖岸栈桥](references/shore.md) 比较分区和整组实例提交量，再核对实际帧耗时。UE 静态合并仅限同材质固定件，保留可交互物体。其他场景沿用测量方法，单独定义机位与碰撞。优化前核对 [双平台开源参考](references/open-source.md) 的许可和适用版本。
- 调整湖岸远景时按[双层远山](references/realtime.md#双层远山)核对桥头与桥尾的视差、水线、望远镜近景和昼夜雾色。保留拖动转向，分别验证网页和 UE。
- 处理卡顿时先把首载、首次操作和持续移动分开测。按[定位偶发慢帧](references/realtime.md#定位偶发慢帧)查 GPU、资源流送和线程等待，网页复测着色器链接，保留不利结果。
- 参数化阅读室按 [室内漫游](references/room.md) 运行 --room。要求增强写实感、门窗互动、玄关或昼夜切换时，优先按 [湖畔书房](references/lakeside.md) 加 --room-kit。要求从室内走到室外、增强植被、湖面、玻璃或风雾时，按 [湖岸栈桥](references/shore.md) 加 --terrace。保留五组家具布局并核对通行。单独测量实时帧率与离线视频。
- 多物体陈列、实拍回转器物与底座组合，先读 [实拍静物组合](references/scene.md)。使用 --scene 和 JSON 计划，复查接触面、重心和估高，说明密度假设、镜像背面与高光修补。RTX 用 --env-rotation 调整光向。
- 瓶身、花器、车削件等直立单体有正面或正侧参考图时，先读 [轮廓放样](references/profiles.md)。用 --profile 按轮廓建模，可加 --side 右侧视图，已知高度、深度加 --height-mm、--depth-mm，检查 profile.calibration 与 glb_size_mm。无侧视时说明侧面轮廓沿用正面比例，即使指定深度也要披露该假设。偏口加 --asymmetric，开口用 --wall-mm 指定壁厚，给无柄杯身加 --handle left 或 right。参考图侧光可用 --delight 减弱。平面带孔剪影单独用 --extrude-mm 指定厚度。核对尺寸、孔数、连通性和材质。输出可编辑的 source.pipe。
- 需要从参考图得到可编辑产品、自动出三案或图文对照时，先读 [参考图设计和本地复核](references/design.md)。用 --design 生成候选，已有模型只对照时用 --reference，检查 review.md 和真实成片。
- 已获许可的封闭 OBJ/STL 资产按 [本地导入](references/offline.md#交换网格) 用 --assets 标定落点和高度，保留来源清单。单图粗模与材质检索见 [离线工具](references/offline.md)。单物体 PNG/JPEG 可用 --width-mm 运行本地 TripoSR，先检查粗模再决定如何重建。工程外观用参数化，电子板没有电气连接信息。世界制作按 [八款游戏的制作对照表](references/production.md) 选择可验证的优化试验。

## 从需求开始

- 先明确产品主体、尺寸、材质、用途和交付物，复用已有 .pipe 或 plan.json。任意自然语言由使用技能的助手理解，离线命令只识别约定词汇。
- 快速建模。将“橙色桌面音箱，宽20厘米，双单元，工业棚”等短句保存为 UTF-8 的 .txt，再执行 `py -3 -X utf8 scripts/render.py brief.txt first --rtx --web`。支持音箱（单单元、双单元）、相机、无线耳机、智能手表、PCB、电源模块、开发板、齿轮箱、电机、机械支架、台灯和香水瓶。宽度用 mm 或 cm。配色可用橙色、墨绿、深蓝、米白、红色、黑色、白色、黄色。未指定的尺寸和色彩来自示例设计，须向用户披露。
- 其他可拆解产品按 [零件计划](references/plan.md) 编写 JSON。木构、织物或金属按 [材质说明](references/quality.md) 设置 u_axis、rotation_deg 和双轴 tile_mm，复查顺纹方向、贴图尺度与法线。线缆、把手、扶手用计划中的 sweep 按路径扫掠，列出接触对象并加 `--assembly strict`。复杂曲面、布尔运算和运动按需编写 Bob 源稿。禁止强行匹配无关模板。
- 增量改色示例为 `py -3 -X utf8 scripts/render.py first/plan.json second --edit body.material=#146057 --rtx --reuse first`。尺寸、倒角或偏移改变后去掉 --reuse，由父子关系重新求位。每次使用新输出目录。
- 计划输出附 plan.json、source.pipe、report.json。RTX 模式自动对所有机位执行小样审图，依赖 Pillow。原始 .pipe 加 --rtx --proof 可启用同样流程。CPU 模式只做几何和基础图像检查。
- 查看报告和最终实际图像，核对主体与需求、零件关系、色彩、材质、背景和可见性。自动规则能测量投影、裁切与曝光，不能判断产品是否符合语义。保留问题证据，仅在安全范围内修正，连续三次不通过时停下并说明原因。

## 材质、装配与择优

按需读 [参数和边界](references/quality.md)。精细装配用 --assembly report，确认禁止任何跨件交叠才使用 strict。检查 assembly.issues 的零件名、间距和交集体积，不擅自删除交叠。贴图用 --rtx --pbr 清单。需要比较不同布光时用 --rtx --candidates 4，可指定 --focus-part 关键零件。检查 winner 及其余小样，弱轮廓、透明和遮挡需目检。

## 制作与验收

1. 复用已有 .pipe。以米为单位，Z 向上。已有 OBJ、STL 可在源目录写 `part = load("mesh.obj")`。已有独立 GLB 可用 vk_gltf_renderer 查看，不支持把任意 GLB 当作 .pipe 输入。
2. 使用原生 Bob 材质，或写 `mat("yf/gold")`。可选名称和实际参数在 [材质库](assets/materials.json)。后者由 render.py 展开，单独运行 Bob 时要用交付目录内展开后的 source.pipe。外部贴图、导入网格需另附，保留相对路径。
3. 小图试渲染，例如 `py -3 -X utf8 scripts/render.py product.pipe draft --size 480 360 --spp 8`。读 report.json 并看实图。检查封闭性、体积、孔数、组件数、包围盒、接触关系与 warnings。Bob 简版 JSON 可能把极小体积舍入为零。遇到微小零件用 bob eval --full，当前脚本已采用完整精度。封闭检查不能排除穿插或验证制造公差。错误回到对应脚本或灯光，携带证据修正，连续三次不通过时说明限制。
4. RTX 静帧示例为 `py -3 -X utf8 scripts/render.py product.pipe final --rtx --studio industrial --proof --size 1600 1200 --spp 128 --web`。每次使用新输出目录。可复用同源自包含模型，加 `--reuse draft`。只复用可信的本项目交付目录，改动脚本、升级引擎或引用外部资源时重新建模。
5. 交付前检查最终图、模型与报告。多视角要核实画面确实不同。网页打开后实测旋转和复位，GIF 检查帧变化与首尾衔接。GLB 可能损失程序纹理、面积光和镜头特效，网页独立布光。只记录验收通过的场景与参数。

## 棚拍选择

[八套摄影棚](assets/studios.json) 包括 white 白棚、dark 暗棚、soft 柔光、tech 科技、industrial 工业、daylight 日光、cinema 电影和 paper 论文浅底。已有相机时默认沿用其构图，尽量匹配脚本宽高比。

| 需求 | 参数 |
| --- | --- |
| 自动取景 | 无相机时自动启用，也可 `--angle 30` 覆盖镜头。角度单位为度 |
| 多视角 | `--views 3 --angle 25` 从 25° 起环拍，最多 8 张。低显存或大图自动串行 |
| 换光 | `--hdr studio.hdr --exposure 1.3`。已建地面、透明物、低机位可加 `--no-floor` |
| 小样审图 | `--proof` 需要 Pillow。逐机位检查主体、取景和曝光，每个机位最多三轮，重点检查反光、暗部和裁切 |
| 离线展示 | `--web` 生成单文件 viewer.html，需 WebGL 2 |
| 时间轴预览 | `--gif` 由 Bob 渲染 400×300、50 FPS，共 100 帧。Bob 的 GIF 最短帧间隔是 20 毫秒。需要 60 FPS 时交付 MP4。脚本需要 frame 或 t 驱动，例如 `a = radians(360*frame/frames)` |

用户配置在 `%LOCALAPPDATA%\yf-3d\runtime.txt`。经授权可用 `py -3 -X utf8 scripts/setup_rtx.py D:\Tools\yf-3d` 安装渲染器、CUDA 12 运行库与八张 Poly Haven HDR。基础模式仅需 Python 和 [Bob](https://github.com/Bndrwe/bob)。RTX 输出需报告有效 optix_gpu_ms。失败时说明原因，不把 CPU 结果标成 RTX。

## 视频和交互

- 多目标近拍展示用 [特写导览](references/project.md#特写导览)。组合工程加 --mp4 --shot tour，按 --closeup 顺序移镜，检查首尾、途中遮挡与焦距变化。
- 使用 --mp4 --quality preview 先检查 720p 运镜。standard 默认 1080p，保留旧版 WebGL 或 Bob 时间轴。最终需要路径追踪时用 --mp4 --quality cinematic --shot push --seconds 2 --video-spp 32 --resume frame-cache。默认 1080p60，支持除 timeline 外的九种 GLB 镜头。--rtx 单独使用只决定静帧引擎。
- Windows RTX 需要 pywin32 管理本次渲染的子进程。cinematic 还需 numpy。采用单进程逐帧提交，每帧需启动一次渲染器，估算耗时后再跑长片。保留缓存，换版本或机器用新目录。若报告设备丢失先停止，排查系统资源后恢复。
- cinematic 叠加 --assembly report 可采样检查拆装、展示和联动轨迹中的交叠。常规轨迹最多 17 个时间点。mechanism 含 swing_deg 并加装配检查时，WebGL 和 RTX 视频均逐帧检查，帧与帧之间仍可能碰撞。已有验收通过的标准 UE 路线可用 --film high --movie-fps 120 在副本中重拍，先估算磁盘和耗时。遇到漫游卡顿，先用 [正常窗口记录](references/realtime.md#正常窗口记录) 的 --profile 实测，区分自由漫游、自动导览和静止样本。用 [模拟行走](references/realtime.md#模拟行走) 的 --walk-test 核对实际路径、碰撞间距及运动帧峰值。排除偏离路线的样本并披露原因，模拟输入不能算人工操作。离屏有长帧时加 --windowed 对照固定步长，保留两种结果。按 [帧耗时](references/realtime.md#帧耗时) 对照默认与 --buffered，单列首秒峰值、后续峰值及连续超预算帧数。自动导览起步卡顿可对照 [静止预热](references/realtime.md#静止预热)，单列预热耗时和全程峰值，不可删去运动段首帧。掠过门框、快速转向时另查迟显。固定亮带先核对模型的真实缝隙和搭接关系，按 [移门复测](references/shore.md#近距离移门搭接) 检查两档同帧。急转时物体短暂消失，按 [急转复测](references/realtime.md#快速转身与迟显) 对照标准、--buffered 和 --buffered --near。只在同帧缺失减少且帧耗时可接受时启用 --near。大场景重新实测。近景检查与成片默认采用漫游的 TAA 和运动设置。用 --engine-aa 对照引擎原设置，比较移动反转与停稳字形，不能只用亮度变化判定修复。标准 UE 湖岸用 [近景走查](references/realtime.md#近景闪动) 重拍原机位，分开记录移动与静止阶段。两份记录按 [同机位对照](references/flicker.md#同机位对照) 导出离线双片复核页。局部闪动按 [视频区域复核](references/flicker.md) 用 flicker.py 跟踪玻璃、书脊等细节。检查 report.json 中 video.audit 的重复、突变、闪光和循环候选，回放可疑帧，保留意图明确的停顿。

- 加 `--web` 后，网页可以点选零件、改色、透明、剖切、读包围盒尺寸和播放拆装。剖切不封口，尺寸按原始 XYZ 轴计。移动端检查布局与触控。自动爆炸方向只供演示，有装配要求时按零件指定路径。
- 默认 `--mp4` 为 1920×1080、60 FPS、4 秒，无音轨。优先按 60 FPS 原生渲染，保持原时长，避免重复帧补足。高帧率可选 `--fps 90` 或 `--fps 120`，低成本预览可选 `--fps 30`。从第一次运行就加 `--resume 帧缓存目录`，中断后复用相同参数和可信缓存。默认在成片通过验收且交付落盘后清理该镜头缓存。多次编码需加 --keep-frames。升级时用旧计划和新工程各跑一次重建。发布验收时在仓库执行 tests/verify_release.py，校验成功后自动清理同哈希验证副本，仅保留最近两个正式版本的完整测试环境。参见 [清理规则](references/cleanup.md)。旧交付目录不能覆盖。视频与静帧的尺寸、采样、引擎相互独立。
- WebGL 镜头用 Bob 导出的第零帧模型。可选 `--shot orbit` 环绕，push 推近，pull 拉远，dive 俯冲，explode 拆开，assemble 装回，showcase 拆开变色复位，mechanism 刚体联动。最后一种需提供非零 turns 或 swing_deg。WebGL 视频需要 Python playwright 与 Chromium 或 Chrome。
- `--rig rig.json` 使用导出零件名作为键，例如 `{"rotor":{"move":[0,0,0.05],"pivot":[0,0,0],"axis":[0,0,1],"turns":2,"color":"#138a82"}}`。坐标为 Bob 的 Z 向上、单位米。move 为相对位移，pivot 为世界旋转中心，turns 为总圈数，color 为 showcase 中间色。独立件遗漏位移则自动分散。需固定时用 [0,0,0]。名称核对 report.json。按真实齿数比与旋向安排联动，检查拆装方向、悬空、碰撞和循环衔接。
- 原生脚本动画、可变几何、灯光与景深用 `--shot timeline`，先用 `--video-size 640 360 --video-spp 4` 检查。frame、frames 和 t 保留为内置变量，不要重定义。外部资源的原生时间轴不能用帧缓存。含外部资源时交付其副本。
- 视频使用 FFmpeg 和 ffprobe。可用 PATH 上的二进制，或经授权运行 `py -3 -X utf8 scripts/setup_rtx.py D:\Tools\yf-3d --video-only`。该命令只装编码工具。默认先探测 NVENC，再试 libx264。确认 report.json 中 video 的实际引擎、编码器、尺寸、帧数、帧率，并抽看开头、动作峰值、结尾。不要把 NVENC 编码称为 RTX 光追渲染。

### 关节开合

- 盒盖、柜门等往返运动可用 `{"lid":{"pivot_local_mm":[0,94,-9.5],"axis":[1,0,0],"swing_deg":-102},"lock":{"follow":"lid"}}`。局部支点从初始包围盒中心沿 Bob 世界轴偏移，单位毫米，与世界支点 pivot 二选一。swing_deg 绝对值在 (0,180]，与 turns 互斥。follow 只引用具有明确支点的旋转主件，不支持多级引用。跟随件共用主件运动，组内默认拆装位移为零。
- 需要 numpy。示例命令 `py -3 -X utf8 scripts/render.py source.pipe out --web --rig rig.json --mp4 --shot mechanism --assembly strict --fps 120`。按全行程取景，检查初始、半开、全开、反向与闭合。运动检测以实际导出帧为准，查看 report.json 的 assembly.motion。单独交互页没有视频帧检查。
