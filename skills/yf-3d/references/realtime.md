# UE 5.9 湖岸漫游与电影输出

适用于 Windows 上的标准湖岸样例。先按 [UE 导入与拍摄](unreal.md) 用 Bob 的场景模型和属都湖 HDR 创建 YFShore 工程。需要标尺、重开与静帧验收记录。关闭旧编辑器，在技能目录运行下列命令。原工程保持不变，目的文件夹必须尚未创建，建议放在有足够空间的 D 盘。

~~~powershell
$ed = "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
$old = "D:/Projects/Lakeside"
$new = "D:/Projects/Inlet49"
py -3 -X utf8 scripts/ue_realtime.py $old $new --editor $ed --rain --views --movie-fps 120
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode walk --hz 120
# 关闭漫游窗口后，分别运行两档，比较同一条 14 秒路线。
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode benchmark --hz 120 --previous
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode benchmark --hz 120
~~~

使用 4.8 或 4.9 样例里的湖岸 GLB 和报告或按 [湖岸步骤](shore.md) 重建，才能获得下陷坐垫、立体书脊、分层纸芯、70 片盆栽叶和新版器物。--rain 在派生关卡里增加桌沿磨损、杯印、纸页分层、布面封皮、陶盆、叶色和透光灯罩。默认茶几和灯的位置用于材质坐标，移动家具需同步修改 ue_rain.py。对旧版输入使用新脚本不会改变原模型。去掉 --rain 可保留原场景天气。阵雨模式需要标准湖岸原始组件名、材质及尺度。脚本为两处种植槽加上湿土、木边框和 24 丛草和 12 簇蕨类及花草，按离屋檐的距离和板缝计算 52 块露台木板的干湿。检查固定玻璃上的水珠、杯口蒸汽和雨丝在推镜时是否跳变。远处湖面通过时序抖动渐隐到实拍背景，关闭抗锯齿时可能出现颗粒。雨丝采用 12 层半透明平面，侧看会变稀，水珠与木面波纹由材质模拟，未做逐滴碰撞或流体仿真。迁移到其他建筑需要重新布置这些平面和遮雨区域。

## 晴天静态合批

雨天沿用既有合批。v4.16 起，晴天可显式传 --batch-details 在派生关卡合并标准湖屋的书脊、螺栓、灯笼防护笼和地毯流苏。只合并贴图及材质可以共用的静态装饰，原始 Shore 关卡保留独立物件。自定义工程须先核对每个前缀下的材质与交互用途。晴天默认保留独立件，合批对平均帧率和慢帧的影响需在目标机器验证。合并件共享材质，书脊保留投影，其他三类小件省略单独阴影。

核对 route.json 的 batches 和 Content/Weather 的 SM_Batch 资产。比较两份同源项目时，先做同机位复拍，再按 新、旧、旧、新 的顺序跑 --mode benchmark --hz 120。取各次 CSV 的同一段 FrameTime、RHI/DrawCalls、RHI/PrimitivesDrawn，分别记录首秒峰值、后续峰值、P99 和超预算帧数。合批可能减少调用，也可能让视野外物体随可见物体一起提交。

## 晴雨水面与室内外复拍

### 实体灯控与阻挡

做交互时先找使用者的手可以操作的部位，把触发点放在实体按钮正面。根据玩家视点检查距离、朝向、面板朝向和视线阻挡。物体可透光时也要判断手能否穿过。保留灯关、灯开和复位的同机位记录，同时验证灯罩发光、实际光源、指示灯和按钮的状态。应从模型测量支撑面与行程，再测压入时的交集，不用亮度数值代替渲染验收。

本版只对固定的林岸样例提供增装。使用 [v5.26.0 体验包](https://github.com/huaian1124/yf-3d/releases/tag/v5.26.0) 的 gallery/shore。代码校验 GLB 哈希，并要求新建输出目录。若要生成网页，传入原场景的属都湖 HDR。UE 用已有、未经灯控增装的标准 Walk 副本作为源，控制件作为独立 GLB 加入新工程的 Walk 地图，不能覆盖原工程。三个 UE 参数可整体省略，只生成模型与可选网页。

~~~powershell
$ed="D:\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
$hdr="D:\Assets\shudu_lake_8k.hdr"
py -3 -X utf8 scripts/switches.py gallery/shore PanelModel --hdr $hdr --walk LakeWalk --project LampWalk --editor $ed
py -3 -X utf8 scripts/ue_play.py LampWalk --editor $ed --mode walk --adaptive --buffered --hz 90
~~~

查看灯杆、靠水的露台门柱和新平台入口的桩头，靠近并正对按钮按 E。网页可在顶部菜单选择灯控位置。旧工程继续使用旧锚点，新增灯控的场景才使用面板正向判断和按键位移。原先 14 秒电影路径、静态 GLB 和单独编辑器视图不会执行游戏交互。

assets/observe.json 保存厘米制锚点、面板轴向、灯罩、光源位置和 10 个阻挡盒。用线段与模型轴对齐包围盒相交测试，滑门按实际开度平移，对门本身放行。该检查覆盖四面墙段、两块固定玻璃、活动玻璃、两根门柱和桌面。未做全场景逐三角形遮挡。环境、模型尺寸或光照改变时重新测量与校准。UE 的亮度按本机晴天场景验证，网页单独设定强度。

UE 导入要避免将实体网格命名为 SOCKET_ 开头，检查导入日志并重开读回组件。使用仓库 tests/check_switches.py 验证 GLB、行程、安装面和遮挡。

### 双层远山

使用 v5.29.0 成果包中的 gallery/shore 和与原屋一致的属都湖 HDR。要更新 UE，先有上一节实体灯控装好的 LampWalk。下列命令写入新目录，旧的模型与原关卡保持不变。

~~~powershell
py -3 -X utf8 scripts/ridges.py gallery/shore RangeModel --hdr $hdr --walk LampWalk --project RangeWalk --editor $ed
py -3 -X utf8 scripts/ue_play.py RangeWalk --editor $ed --mode walk --hz 90 --buffered --adaptive
~~~

只要 GLB 和离线网页就省略最后三项工程参数。无需网页可省略 --hdr。安装器核对原模型与灯控哈希，拒绝对已有远山重复安装。ridges.pipe 单位为米，Bob 的 Z 轴向上。ridges.glb 保存山体及 UV，整屋模型与 UE Walk 复用原岬角表面。大范围平铺要逐项核验 UV，重开 UE 后回读 LOD0 的全精度设置。

1. 网页按住左键拖动。顶部菜单切换「桥头 · 远山」和「桥尾 · 远山」，保持眼高 1.55 米、朝向和视场角不变，查看近岸、树冠、峰顶的相对位移。水平角用同一峰顶与两处眼位的坐标计算。不要把换焦或转头造成的轮廓移动当成视差。
2. 检查中央水道、两翼入水点与望远镜视野。只替换可见的近中远实体，天空与外围方向仍用环境贴图。检查材质、掠射光、夜雾和天气开关。雾的散射颜色要随昼夜调整，避免夜间树冠比天空更亮。
3. 在仓库用 `py -3 -X utf8 tests/check_lookout.py RangeModel` 验收几何。用相同画质和导览比较修改前后整帧 P99、GPU P99 和后段峰值。保留异常帧，网页回调与 UE 采样分开解释。

### 近距离观察和交互

自由漫游的验收要覆盖接近、背对、对准、操作、复位、退出六步。先找对象在场景里的实际位置，再确定角色可以走到哪里。优先用实际交互相机观察结果，查构图、穿模、视角跳变和操作后的恢复。导览通过不能替代手动交互检查。

- 标准观景台 Walk 在原有 8 个交互点上增加朝向判断。UE 通过 ue_play.py 启动。网页需重新生成，先选“茶几 · 眼镜”“平台 · 长椅”或“平台 · 望远镜”可直达观察点。
- 面向对象按 E。近看眼镜时围绕鼻梁转动，长椅和望远镜从固定位置转头。鼠标或方向键调整，滚轮或加减键改变眼镜与望远镜的相对倍率，R 复位，E 返回。网页也可拖动和点击按钮。倍率相对各自的初始视角，不能当作真实镜片光学参数。
- assets/observe.json 存放交互锚点、水平操作半径、角度范围、倍率和导览动作，坐标使用 UE 厘米制。物体必须在操作半径内且视线与目标方向的夹角不超过 60°，在候选中优先视线更接近者。门和旧版虚拟灯控在锚点中心 24 cm 内放宽方向判断。该方法未做逐三角形视线遮挡，其他布局需要复核墙体和遮挡。
- 修改锚点后要测试导览经过时能否进入正确的相机。用 tests/check_observe.py 检查角度边界、错误方向拒绝、特写停留及复位。对照帧率时固定路线、画质、分辨率和采样区间，拍图与计时分开运行。

### 网页拖动转向

网页按住鼠标左键拖动转向，松开即停止。WASD 或方向键行走，E 互动，触屏滑动观察。网页不再锁定指针。旧的独立网页需要换成新版文件。

UE 观景台 Walk 仍沿用独立的鼠标控制。按 Esc 释放鼠标并停止当前移动或导览，单击画面恢复手动控制。

### 鼠标跟随视角

v5.30.1 至 v5.30.3 的历史网页使用跟随模式。较新的网页已恢复拖动转向。

### 定位偶发慢帧

先区分首载、第一次操作、持续运动。相同机位、相同上限，按同一路线复跑。保留原始 CSV 在本地，分享前去掉命令行、机器和目录信息。报告里的慢帧按钮会展开前后各半秒，提供首秒后最慢一帧及其他超过 33.33 ms 的帧，最多五个。核对整帧、GPU、资源流送等待、渲染线程等待与本地显存，缺列或无读数不计为零。线程计时可能交叠，避免相加或凭相关性归因。

~~~powershell
py -3 -X utf8 scripts/ue_play.py LakeWalk --editor $ed --mode walk --guide --hz 90 --buffered --adaptive --profile
py -3 -X utf8 scripts/ue_play.py LakeWalk --editor $ed --mode walk --guide --hz 90 --buffered --adaptive --profile --resident
~~~

第二行仅用于小场景显存充足时的对照。它给本次进程加 `-NoTextureStreaming`，可能增加首载时间和显存占用。两组都要重复采样，比较全程 P99、首秒峰值、后段峰值与显存，未复现时保留默认。网页灯光响应另测，固定光源数量并以强度开关。对比首载时间及首次操作的 WebGL 程序链接次数，复查低性能机器持续渲染的开销。

### 自适应画质与连续通行

同一条路线上，室内玻璃、阴影和水面可能使 GPU 忙碌，远岸观察时又可能有余量。先检查各段的 GPU 时间和整帧间隔。若有余量且需要清晰度，再比较自适应档。该选项面向 UE 的 Walk，不会改变网页画质。

~~~powershell
py -3 -X utf8 scripts/ue_play.py LakeWalk --editor $ed --mode walk --guide --steady --hz 90 --buffered --profile
py -3 -X utf8 scripts/ue_play.py LakeWalk --editor $ed --mode walk --guide --adaptive --hz 90 --buffered --profile
~~~

两条命令串行执行，每轮等上一个游戏进程退出。两档保留相同的稳帧光照、阴影、TAA 和帧间等待。--steady 固定 80% 内部线性渲染比例，--adaptive 请求 UE 按 GPU 历史耗时在 80% 至 100% 间调整，目标预算为 1000 除以目标帧率，单位为毫秒。100% 只表示内部尺寸恢复到输出尺寸，反射等设置仍与稳帧档一致。--adaptive 不是原生画质档。

沿着时间轴查看整帧、GPU 和实际内部比例。缺少 DynamicResolutionPercentage 读数时标记未验证，不能用设置值代替实测。若显卡持续满载，画质可能一直在下限。要获得可复现的固定画面，继续使用原生或固定比例档。

导览的速度按相邻路线段的同向斜率计算。过门和沿桥时连续移动，在眼镜、座位及望远镜处保留停留。修改 trail.json 后复查碰撞球余量、速度上限和视点顺序。已导出的网页必须重新生成才能更新路线。

### 从入口走到平台的实测

优化漫游时先定可观察条件。物体要在最近的可达机位看，动作要有开始和退出，性能要区分 GPU 忙和整帧等待。只做静态构图时不必加载漫游工具。仅靠平均 FPS 不能定位卡顿，低 GPU 耗时也可能伴随较长的整帧间隔。

标准观景台 Walk 支持 32 秒全程导览。使用已有 Walk 时须带 v5.25 起的 lookout 标记及交互机位。更新旧场景的树形要用新版模型重新生成 UE 工程。原来的 14 秒电影导览与基准仍保留，不能和新路线混作一组。

~~~powershell
py -3 -X utf8 scripts/ue_play.py LakeWalk --editor $ed --mode walk --guide --steady --hz 90 --buffered
py -3 -X utf8 scripts/ue_play.py LakeWalk --editor $ed --mode walk --guide --steady --hz 90 --buffered --profile
~~~

- 浏览器点“自动漫游”，UE 用第一条命令。两端读取同一份 assets/trail.json。导览会依次近看眼镜、出门、沿桥到达平台、入座、使用望远镜并回望湖屋。WASD 可中途接管。计时期间不要手动接管。
- 第二条命令在窗口采样，按实际经过时间统计前 32 秒，录满帧数后退出。计时 HTML、JSON 和 CSV 位于工程 Saved/Profiling/CSV。查看 complete，只有相机依次通过入口、眼镜、门、栈桥、平台入口、座位、望远镜及回望点才计作完整路线。特写相机会离开角色位置，轨迹长度不等于步行距离。
- 先检查帧耗时图中最慢帧的位置和对应 GPUTime。GPU 长时间忙时检查阴影、植被投影与内部渲染比例。若 GPU 已完成且整帧仍有规律地等待，核对限帧策略及窗口状态。帧时间与 GPU 时间在流水线中可能错位，避免用单帧相减断言 CPU 瓶颈。
- Windows 的 90、120 Hz 稳帧 Walk 在当前进程请求高精度等待计时器。系统不支持时保留 UE 限帧，等待失败或超时会退回 UE。没有后台常驻进程，不更改系统定时器分辨率、驱动或电源计划。原生档、60 Hz 和传统导览仍由 UE 控制。
- 对远树先核查轮廓与通透度。此版本使用 Bob 分叉枝簇和四组实例，移除旧树冠的逐像素裁剪与大幅顶点偏移。代价是三角面增多，经过望远镜放大后仍会看到简化枝簇。远山全景不具备几何视差。

### 观景台与互动漫游

用户反馈物体悬空时，先定位承托面，测量支点间隙与相交体积，再检查近景遮蔽和侧面轮廓。不要把物体降进承托面来掩盖阴影缺失。扩展可走区域时，先把实际地面、边栏、碰撞和返程路线一起画出。交互要有可发现的提示、作用范围和退出方法。立体远景至少用两个分离的相机位置验证视差。

在 [v5.21.0 样例包](https://github.com/huaian1124/yf-3d/releases/tag/v5.21.0) 解压后的 gallery/shore 上执行。增建脚本固定校验样例 GLB 的 SHA-256，使用其他布局时须重测封面、码头、树木原型和碰撞位置。Bob 生成眼镜、桥面结构、座椅、望远镜、双岬与树木原型，旧木板和扫描资产保留纹理并实例化。使用已有合法来源的属都湖 HDR，输出目录用新路径。

~~~powershell
$ed="D:\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
$hdr="D:\Assets\shudu_lake_8k.hdr"
py -3 -X utf8 scripts/lookout.py gallery/shore LakeModel --hdr $hdr
py -3 -X utf8 scripts/ue_stage.py LakeModel LakeStatic --hdr $hdr --editor $ed
py -3 -X utf8 scripts/ue_realtime.py LakeStatic LakeWalk --lit-glass --editor $ed
py -3 -X utf8 scripts/ue_play.py LakeWalk --editor $ed --mode walk --hz 90 --steady
py -3 -X utf8 scripts/ue_realtime.py LakeWalk CloseViews --editor $ed --lookout-views
~~~

- 使用 ue_play.py 进入自由漫游，WASD 移动，Shift 快走，靠近后按 E，查看状态再按 E 返回，H 显示帮助。可操作茶几眼镜、玻璃门、阅读灯、露台灯、平台灯、两侧长椅和望远镜。关闭推拉门时若有人挡在门轨上则自动退回。交互依赖 UE 5.9 编辑器 -game 模式的 Python 插件与 Walk 关卡。仅直接打开工程或导入 GLB 无法加载交互，未构建独立游戏安装包。
- 网页入口为 LakeModel/viewer.html。拖动环视并用“开露台门”控件打开露台门，或通过顶部下拉菜单直达茶几、栈桥、座椅、望远镜。附近可按 E 或点提示。新版网页自动漫游覆盖扩建区。
- 默认 100% 内部渲染。--steady 为可选固定预算档，输出 1920 × 1080，稳帧档均使用 80% 线性内部比例，关闭 Lumen 反射，改用屏幕空间反射，降低阴影、短程环境遮蔽、体积雾和间接光预算。时间抗锯齿负责放大，细线与远树可能变软。默认不改驱动或系统电源设置。
- 实测优先对照相同路线的 GPUTime 中位数、P99、P99 减中位数和超过 33.33 ms 的帧数。--mode benchmark --hz 120 --buffered --preroll 使用固定仿真步长和离屏不限帧，不能直接承诺用户窗口的帧率。两种画质档请交错复测。

### 水岸细节与同机位复拍

v5.24 的标准湖屋先从门廊、低位和两侧复拍。先定位露出接缝的面，再区分几何边界、纹理坐标、光照和背景视差。只有镜头所见表面出现异常时才按诊断结果重展 UV。湖屋水体盒的 8 个塌缩三角面位于侧壁，顶面的坐标正常。

光照与倒影使用同一幅属都湖环境全景。倒影方向按天光 245° 方位反向旋转，若更换全景或方位，需同步修改 ue_capture、ue_fx 与材质采样方向。水位为 -82 cm。视点高于水面 230 cm 时，正面在 34 至 74 m、侧面在 98 至 138 m 渐隐。实际距离随视线与高度调整。靠岸时用距离场减弱远景反射，保留两层流动法线。将不同水深的色差和浪边亮度分开处理。它是实时环境反射近似，不能替代有视差的远岸模型或对动态物体的精确反射。

两岸保留原有 2,092 个近岸地被实例。另用原有扫描资产增加两组岩石、两组灌木，按 Bob 岸坡放样截线插值落地。四组为 NoCollision。岩石按离水高度、表面法线和世界位置形成渐变湿痕。标准布局之外先重新标定岸线、水位与相机位置。

使用已完成导入、灯光和验收的静态 Shore 工程生成新关卡。若已有 Walk 可直接执行第二条做只读复拍，旧版材质不会随复拍更新。命令在技能目录运行，输出目录必须全新。

~~~powershell
py -3 -X utf8 scripts/ue_realtime.py StaticShore LakeWalk --editor "D:\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" --lit-glass
py -3 -X utf8 scripts/ue_realtime.py LakeWalk LakeViews --editor "D:\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" --water-views
~~~

在 WalkViews 中比较 column、edge、opposite、dock、side、low 六个机位。检查 views.json 的 water、wet_rocks 以及 route.json、walk.json 中的 waterline。全景拍摄的旧物、天气和亮度可能与新几何冲突，需同时走动复核。区分 UE 固定步长离屏基准和正常窗口帧率。

加 `--views` 时，生成 Walk 后重开关卡，在原八个机位外增加木柱旁 column 和反侧 opposite，保存 WalkViews 和 views.json。相机只用于本次截图，不会写回关卡。对照原工程 Renders，重点看门框附近、侧岸和反向。原场景门关闭、Walk 门打开，静态对照含灯光和材质差异。连续变化另用 MRQ 视频核对。audit.json 的 max_luma_step 是短边缩至 54 像素后的相邻帧平均灰度最大变化，max_luma_frame 为后一帧的零起始序号。它包含镜头移动造成的亮度变化，不足以判断局部闪动。

## 4.9 的近岸植物与水纹

可复用通过验收的 4.8 标准湖岸静态工程，选择新目录生成 Walk 与 Route。新内容由 UE 脚本生成，原始 GLB、网页和旧地图不随技能更新改变。此版本的草丛沿 4.8 岸线剖面定位，其他布局需重新确定种植范围。两岸各四个实例组件，每岸 760 丛草、92 株长春花、96 丛蕨、98 株灌木。分组复用扫描网格，草丛不单独投影。八组均使用 NoCollision，保持原有行走边界。

水面着色读取 UE 距离场。水面自身与新增地被排除在距离场之外，靠近石块和岸坡时叠加细波与断续浅色浪边。雨景还在岸上叠加同周期湿痕与苔色。它们只改变材质显示，不改变碰撞和真实水位，未模拟刚体排水和玩家涉水。排查浪边异常时，检查项目是否启用网格距离场，确认水面未参与最近表面查询。远处淡出以保护运动稳定性。

## 侧向水岸

需要使用新模型重建静态工程及 Walk、Route。旧工程仅改播放器不会补上缺失的岸坡。UE 导入时检查 capture.json 的 bank_after 是否等于 GLB 岸坡三角形数。靠近两侧壁灯检查木纹，横向转动镜头检查湖面与岸坡相交处，再回房间复核地板。林地材质请先运行 room_kit.py --terrace --detail 获取。

## 近景闪动

从 v5.10 起，标准 UE 近景与路线拍摄在单次 MRQ 作业中指定 r.AntiAliasingMethod 2、r.TemporalAA.Quality 2、r.MotionBlurQuality 0、r.DepthOfFieldQuality 0、r.ScreenPercentage 100。作业结束恢复引擎设置。与实时入口对齐的是抗锯齿、运动模糊、景深和画面比例，光照、阴影及其它画质参数仍按各自的渲染流程处理。movie.json 的 motion 字段记录覆盖项。

- 近景或电影命令追加 --engine-aa 可复测之前的引擎设置。需要恰好复现某次旧结果时核对 UE 版本、项目、引擎日志和采样尺寸。已生成的电影文件不会自动改变。
- 先固定场景、镜头、输入分辨率与输出编码，比较 --inspect native 有无 --engine-aa 的同一路线。再对比 --inspect high。先看门框细线和小字是否出现拖影、柔化，再比较局部统计。深度变化、树叶摆动、反射和运动遮挡也可能产生亮度反转。

使用 v5.6 及以后的 ue_realtime.py 和已有标准 Walk 工程，在新的独立副本复拍四段 1080p120 近景。先确认工程可信，Walk 已生成且 walk.json 验收通过。仅适用于保持标准布局与尺度的工程。检查依赖 OpenCV、numpy、FFmpeg 和 UE 5.9，预留足够磁盘空间给两套副本及图像序列。

~~~powershell
$ed = "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
py -3 -X utf8 scripts/ue_realtime.py D:/Projects/LakeWalk D:/Projects/Native --editor $ed --inspect native
py -3 -X utf8 scripts/ue_realtime.py D:/Projects/LakeWalk D:/Projects/High --editor $ed --inspect high
~~~

- native 原生拍摄 1920×1080。high 拍摄 2880×1620，逐帧用 Lanczos 缩至 1920×1080 后编码。两次相机路线、帧率与输入场景一致。high 增加显存和渲染开销，不能据此推断实际漫游帧率。
- 原 Walk 工程保持不变。副本生成 Approach 序列、Lakeside.mp4、movie.json、audit.json 和 regions.json。只在核验时长、解码时间戳和画面唯一性且通过清理条件后删除对应的原始帧。只从突变列表排除预设切点 150、300、450，其他异常保留。
- 按玻璃、门框、书本、书架顺序，每段 150 帧。每段第 7–135 帧作移动窗口、第 136–149 帧作停止窗口，两个端点只提供跟踪参考。查看 moving 和 still 的峰值位置，前后各复看约五帧。上升或下降都可能受可跟踪点变化、物体运动、反射和遮挡影响。缩采样也可能损失纹理，不以降噪数字作为唯一标准。

4.7 用景深前合成和屏幕像素宽度过滤玻璃、流痕和雨丝。实时推荐时域抗锯齿质量 2。玻璃为简化透射，细雨亮度低于旧版。检查快速转身时的拖影和薄几何边缘。参考 [双平台开源方案](open-source.md)。

复测使用 tests/check_motion.py 读取完整 1080p120 的四段特写，每段 150 帧，顺序为玻璃、门框、茶几和书架。依赖 OpenCV 和 NumPy。测试代码自动忽略切镜后的预热帧，只在移动期间统计角点，不适用于缩放、拼接或慢放过的视频。

4.6 使用 102 本书共用的书脊贴图，替换细金属片。雨景派生关卡合批书本，保留投影，避免多层极薄几何在运动时交叠。旧 GLB 仍沿用旧书脊。要更新书架及立面，必须导入新版 GLB。按 [高清素材](shore.md) 准备环境，导入时明确选 8K 文件。观察近处书架和栈桥远景时同时检查运动段和停稳后的画面。

4.5 在 UE 派生关卡中把窗面水珠与玻璃合成单一材质。透明层只渲染朝向观察者的表面，使用视角相关的近似透射，未模拟厚玻璃多次折射。横档避开两根立柱，动画保持校正后的比例，门槛抬高 1.5 毫米。雨景书封用网格中心定位册次，纸纤维和织纹依照像素覆盖范围淡出。书脊金线前移 1 毫米。修改只作用于重建后的 UE 关卡。

## 天光和启动卡顿

4.6 替换了源模型。需要按上面的命令生成新的目标工程，旧 Walk 和 Route 地图不会被自动改写。两个新关卡保留 HDRI 背景，将蓝图自带的现场捕获天光停用，用独立天光直接读取 /Game/Sky/YFLake。脚本重开关卡后检查唯一可见天光和贴图路径。雨天增加树皮湿度渐变和短距离接触阴影。

适合固定天气和背景。更换全景图时同步校准方位、曝光和天光强度，昼夜实时变化需要另外更新光照。跨版本比较应使用同一组启动参数、两个工程副本。--previous 对比的是实时参数，不会还原蓝图的天光捕获。

## 操作

- walk 和 tour 默认限帧 120，可用 --hz 90 或 --hz 60 降低上限。实际帧率取决于显卡、负载和显示器。建议在正常窗口体验，离屏运行并限帧可能出现额外等待。
- walk 在 Walk 关卡启动默认 Pawn，用鼠标环视、WASD 移动，速度 165 cm/s。门预先打开。以 35 cm 碰撞球和隐藏阻挡体限制视点，沿室内、露台、栈桥移动。无真实角色骨骼或行走动画。关闭窗口退出。
- tour 进入 Route 关卡，Sequencer 控制相机、六件移门组件和雾密度。相机沿 14 秒的预设路线前进。自动导览和路线复测时自动开门。水波和四类岸边草本及灌木由材质动画驱动。UE 不提供网页版时钟、百叶和开关界面。
- benchmark 在同一条 Route 上运行 UE CSV Profiler，原生 1920×1080、关闭动态分辨率，基准模式不限帧。--hz 指定每秒仿真步数，默认 60，可选 90、120。每次记录 15 秒的仿真，默认统计前 14 秒的真实帧耗时，保留开头。120 Hz 时统计 1,680 帧，over_budget 统计耗时超过 8.33 毫秒的帧数。90 Hz 和 60 Hz 分别使用 11.11 和 16.67 毫秒。加 --previous 使用 v4.1 实时参数，加 --legacy 使用 v4.0 实时参数，或加 --stock 选 Epic 级别和 TSR。比较参数时保持工程相同，按旧、新、新、旧顺序分别运行，切勿混用晴天与阵雨。每次单独运行，避免后台录屏或别的渲染影响。CSV 在 Saved/Profiling/CSV，含本机元数据，发布前只保留必要字段。
- 实时优化使用 TAA、High 级别的阴影和间接光、降低反射采样与定向阴影射线数。保留 Lumen，关闭运动模糊，减少雾和间接光的采样。4.2 进一步降低屏幕探针密度、粗糙表面反射上限、级联阴影分辨率和泛光品质。雨景生成时会合并书脊和三组同材质装饰，并关闭部分细小装饰的投影。--legacy 只切换渲染参数，合批结果不会改变。细枝边缘、细阴影和反射可能比 Epic 档柔和。
- --movie-fps 可选 60、90、120，分别在 Frames 中生成 840、1,260、1,680 张 PNG，再编码为 Lakeside.mp4。单独加 --movie 沿用 60 FPS，两个参数都省略时只生成关卡。Movie Render Queue 按指定时间间隔重新采样 60 Hz 关键帧序列，使用独立离线渲染设置。需要 FFmpeg 和 ffprobe。验收完成后自动清理该条原始帧序列，检查结果在 audit.json。成片未通过、序列缺失或文件较新时保留帧。发布预览可从视频解码抽取，电影帧率和实时帧率分开报告。参见[清理规则](cleanup.md)。

## 帧耗时

可选 --buffered 仅将遮挡查询的缓冲帧数从引擎默认值 1 增至 2，保持渲染比例、灯光和抗锯齿设置。该参数适用于 ue_play.py 的 walk、tour、benchmark，或 ue_realtime.py 的近景复拍与路线成片。拍摄时不能与 --engine-aa 同用。关闭应用后重启不加该参数即可恢复。脚本不会修改电源计划或全局调度策略。

~~~powershell
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode benchmark --hz 120
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode benchmark --hz 120 --buffered
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode walk --hz 90 --buffered
~~~

相同场景交替运行两次以上。longest_over_budget 表示全段最久连续超过目标帧耗时的帧数，route_over_33ms 表示去掉第一秒后超过 33.33 毫秒的帧数。原有平均值和 P99 仍含首秒。缓冲越深，快速转头或离开遮挡时越有可能让物体迟显。先检查门框、栈桥和近景转角，不能靠平均 FPS 决定默认设置。参考 [Epic 遮挡查询说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-console-variables-reference) 的 r.NumBufferedOcclusionQueries。

基准结果 first_second_peak_ms 对应首个仿真秒的最长帧，route_peak_ms 统计其余 13 秒。worst_frame 从 1 开始计数，p99_ms 是整段第 99 百分位，over_33ms 统计耗时超过 1/30 秒的帧数。默认各项都保留启动样本。进程启动到出现画面的加载时间不在此统计内。核对卡顿时同时看峰值、连续慢帧及正常窗口结果。

## 正常窗口记录

要知道自己走动时哪里卡，在 walk 上加 --profile。启动后立即按平常习惯移动、转身。也可以在 tour 上记录自动路线，配合 --turns 或 --preroll 二选一。每次只运行一份，等待游戏自动退出。需要持续漫游时去掉 --profile。

~~~powershell
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode walk --hz 120 --near --buffered --profile
# $turn 为下节建立的急转工程
py -3 -X utf8 scripts/ue_play.py $turn --editor $ed --mode tour --turns --hz 120 --near --buffered --profile
py -3 -X utf8 scripts/ue_play.py $turn --editor $ed --mode benchmark --turns --hz 120 --near --buffered --windowed
py -3 -X utf8 scripts/ue_play.py $turn --editor $ed --mode benchmark --turns --hz 120 --near --buffered
~~~

前两条保留游戏窗口、音频和帧率上限。UE 采集目标帧率乘 15 个样本，达到上限时大约运行 15 秒，掉帧时会更久。项目 Saved/Profiling/CSV 内会生成同名 CSV、JSON 和 HTML。打开 HTML，点击图表、拖动滑块或定位最慢帧。图表只含统计值和帧间隔。CSV 是 UE 原始记录，可能含本机路径，不直接发布。

以 CSV 累计耗时为时间轴，从开始算 14 秒，开启预热则先记 500 毫秒，合计 14.5 秒。以每帧开始时刻归组，跨界帧完整计入起始段，实际时长可多出一个帧间隔。预热汇总单列，worst_at_ms 从运动段第一帧起算。没有操控时只能报告为静止基线。记录不包括程序冷启动，不测量鼠标输入到显示器呈现的延迟。

后两条用于相同固定步长的对照，均不限帧、关闭声音。--windowed 仅在 benchmark 上使用，显示真实窗口，默认 benchmark 仍离屏运行。两种基准都不与 --profile 混用。固定步长的 --hz 决定仿真频率，游戏窗口的 --hz 决定上限。对比时保留帧数、P99、首秒及后续峰值，不能用两类测试的平均 FPS 直接计算提升比例。

## 模拟行走

需要复现移动时的卡顿，使用标准湖屋 Walk。三项 --walk-test 均运行带碰撞的漫游角色，自动开启 --profile，录满后退出。不要在测试过程中手动输入。不会向其他窗口模拟按键。UE 的游戏窗口会短时出现，系统焦点和实际输入也可能影响结果。

~~~powershell
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --walk-test room --hz 120 --near --buffered
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --walk-test passage --hz 120 --near --buffered
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --walk-test shelf --hz 120 --near --buffered
~~~

- room 用 W 和模拟右摇杆水平轴持续转弯，检查沿墙滑动及绕过家具。passage 用 W 和 A 斜向穿过玻璃门，走向露台边界。shelf 用 D 横移，沿墙到达书架侧面。
- 在 Saved/Profiling/CSV 打开同名 HTML，移动滑块核对当前帧、平面位置和朝向。地图从导入清单还原五组家具的平面范围和房间开口。它不显示全部阻挡体。工程手动修改后需同步更新清单。普通 walk --profile 也可查看轨迹，缺少有效视点时仅保留时间统计。
- 行走距离为相邻视点在水平面的距离之和，转向累计按相邻朝向的最短角度计算。相邻位移至少 0.05 厘米或转向至少 0.05 度的帧计入 motion_frames。motion_peak_ms 仅统计这些帧。到达边界后持续原地停留的样本仍计入全段统计。
- 自动验收使用标准湖屋的起点、终点、里程和累计转角。允许起终点误差 10 厘米、里程误差 0.5 米、转向误差 10 度。穿门必须采到开口内的点。半径 35 厘米的角色与家具平面范围之间按中心距至少 34 厘米验收，预留 1 厘米数值容差。偏离时保留报告并以非零状态退出。只检查采样点，不能排除帧间穿透。换场景请用普通 walk --profile，不套用湖屋阈值。

## 快速转身与迟显

若门框、玻璃或书架隔板只在快速转身时缺失一两帧，先在同一地图、同一角速度下复现。固定视角仍有缝隙时先检查几何搭接。用已经验收的 Walk 工程作为 $new，另选不存在的目录。--turns 与 --preroll 不能同时使用。

~~~powershell
$turn = "D:/Projects/Turn514"
py -3 -X utf8 scripts/ue_realtime.py $new $turn --editor $ed --turns
py -3 -X utf8 scripts/ue_play.py $turn --editor $ed --mode tour --turns --hz 120 --buffered --near
# 关闭导览窗口后复测
py -3 -X utf8 scripts/ue_play.py $turn --editor $ed --mode benchmark --turns --hz 120
py -3 -X utf8 scripts/ue_play.py $turn --editor $ed --mode benchmark --turns --hz 120 --buffered
py -3 -X utf8 scripts/ue_play.py $turn --editor $ed --mode benchmark --turns --hz 120 --buffered --near
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode walk --hz 120 --buffered --near
~~~

--near 只改变本次启动的 r.NeverOcclusionTestDistance。包围球中心距视点小于 650 厘米时跳过硬件遮挡查询。数值按标准湖屋室内跨度选择，适用于 walk、tour 和 benchmark。原 Walk 也可以直接使用，无需重建。较大的物体可能只有表面靠近视点，中心仍在范围外。受保护的对象增加时绘制调用可能上升，检查 P99、连续超预算帧数和画面后再选档。去掉 --near 即恢复原入口。该设置不修改电影队列。

--turns 从 Walk 另存 Turn 关卡并构建 TurnTour。路线固定为 14 秒，使用半径 35 厘米的碰撞球复核通道，镜头沿走廊往返。3.5、11.1、12.2 秒分别起转，每次 0.5 秒转过 180 度。检查门外转身、书架前回看和转回书架时画面边缘的物体。原地旋转期间画面变化很大，单纯的帧间亮度差不能证明迟显。以相同频率的固定步长重放，在同一帧对照，另跑不写截图的性能测试。测试镜头不会模拟真实鼠标输入。

## 静止预热

若慢帧集中在自动导览开始的几帧，先在原地让引擎绘制同一个起始视角，再沿原路线运动。在新的目录用 ue_realtime.py 从原始 Shore 生成一次工程。旧版工程仍可使用原入口。新工程多出 Ready 关卡和 ReadyTour 序列，预热只在显式指定 --preroll 时播放。自由漫游、原始 Route 和电影队列都不切换到该序列。

~~~powershell
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode tour --hz 90 --preroll
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode benchmark --hz 90
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode benchmark --hz 90 --preroll
~~~

ReadyTour 从第 -30 帧开始，按 60 FPS 计，增加 0.5 秒。相机、移门和雾在 0 帧前保持初始值，水面、植物等材质动画仍会随时间变化。0 至 840 帧的关键帧不变。镜头启动延后，资源初始化本身仍需耗时，也可能遇到超过半秒的卡顿。

固定步长复测把最初 30、45 或 60 个样本列为 preroll_frames，对应 60、90 或 120 Hz。preroll_total_ms 是这些帧的实测总耗时，preroll_peak_ms 是其中最慢一帧。随后完整统计 14 秒的运动段，first_second_peak_ms 从运动段开始算。overall_peak_ms 和 overall_over_33ms 覆盖预热及运动段。两组按相同频率和缓冲方式交替运行。不要将离屏复测的均值当成实际窗口帧率。

## 验收

检查 route.json、walk.json、movie.json 和 audit.json。比较版本画质时，固定分辨率、镜头和曝光，检查坐垫边缘是否穿出毛毯、装订是否留有空隙、灯罩能否看见暗部和纹理。打开正常窗口复测帧率。检查首帧、移门经过、室内外曝光过渡、树叶、水面和尾帧。碰撞测试使用引擎球扫掠，覆盖门洞、栈桥中央与侧边、末端、茶几和上方边界。非标准房间、家具布局、起点或角色尺寸需重新设计碰撞体与镜头路径。仅在可信工作副本内运行脚本，勿将项目配置、日志、缓存、账号信息随包外发。

## 湖岸交付复核

阵雨用 --rain，重点检查窗面、屋檐干湿过渡、植物和茶杯。优先改轮廓、物体接触和光照。布料贴合承重面，磨损随接触位置和材料变化，湖岸外观和远景用 room_kit.py --terrace --detail 取得 2K 立面材质与 8K HDR，在 UE 导入时显式选 8K 环境。重开检查实际贴图尺寸。UE 加密岸边植物时沿岸坡剖面定位，重开核对两关卡的实例数与碰撞。检查石边水纹时同时观察近岸、远水和栈桥。背景接缝要从用户机位、侧面和反向同时检查，核对岸坡回退网格三角形数、水面边界和半精度 UV。优化画面和实时性能时用 [双平台开源参考](open-source.md) 查阅材质、时域、植被、测量与清理的可复用方案，检查许可与新旧引擎差异。近距离闪动用固定路径对比玻璃、门框、茶几书封和书架。分别检查移动中和停下后的小区域亮度跳变，不能仅凭全画面均值判断。近景用同机位对照，单独核对正常窗口下的帧率。实时默认上限 120，按需用 --hz 90。电影用 --movie-fps 120 或 90。诊断卡顿时分别报告启动峰值、后续峰值、P99 和连续慢帧。跨版本用两个工程交替跑相同参数。只对比渲染参数时用 --previous 和新版参数在相同场景、相同仿真步长交替测试，保持原生输出分辨率，报告两个档位的真实帧耗时、慢帧、采样差异和 MRQ 逐帧检查。

## 从已验收的路线直接出片

适用于已经具有 Walk、Route、LakesideTour，且 walk.json、route.json 都成功的标准湖岸工程。原工程保留，输入和输出使用独立目录。沿用原有场景、天气、材质、相机路线和交互状态。先确认编辑器已关闭并检查磁盘余量。

~~~powershell
$ed = "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
py -3 -X utf8 scripts/ue_realtime.py D:/Projects/LakeWalk D:/Projects/Film --editor $ed --film high --movie-fps 120
~~~

- --film native 以 1920×1080 拍摄。--film high 使用 2880×1620 的 UE MRQ 帧，通过 FFmpeg Lanczos 缩回 1920×1080。默认 60 FPS，可显式设为 90 或 120。不要和 --rain、--views、--inspect、--batch-details 或 --movie 同时使用。需要改动关卡时先重建并验收。
- 标准路线长 14 秒。120 FPS 共 1680 帧。本机高采样实测原始帧约 12.35 GB，还需预留工程副本和缓存空间。保留 film.json、movie.json、audit.json 与 Lakeside.mp4。movie.json 的 size 是渲染尺寸，成片尺寸须看解码验收。
- 全画面检验不保证局部稳定。重点看门框遮挡、透射反光、书脊小字和岸边交界，再按近景流程复拍疑点。离线成片播放速率不是实时性能测量。

## 受光薄玻璃

当晴天湖屋的固定窗和移门出现一层均匀灰蓝色时，用已验收的 Shore 原工程生成一个独立副本。保留原有轻量材质作为对照。脚本只在创建新关卡时接受 --lit-glass，--rain 不与它同用。已建好的 Walk、Route 或电影拍摄副本沿用各自源工程的材质。

~~~powershell
py -3 -X utf8 scripts/ue_realtime.py $old D:/Projects/ClearLake --editor $ed --lit-glass
py -3 -X utf8 scripts/ue_play.py D:/Projects/ClearLake --editor $ed --walk-test passage --hz 120 --near --buffered
~~~

在一块滑门与两块固定玻璃上使用 UE 的 Thin Translucent 和 Surface ForwardShading。保留单面着色、关闭窗片投影和原有合成阶段。透射色、粗糙度和高光参数是本案例的设计取值，没有按实际玻璃测量。它不模拟多层玻璃厚度、色散或物理光线追踪。

保存重开后核对 route.json 和 walk.json 中的 lit_panes，检查项目日志是否出现 YF_Glass 编译失败或回退。先从屋外看室内，再斜看侧窗，从室内透过玻璃看湖，最后从栈桥回望。核对反光、透明物排序、窗框和玻璃边缘，记录同路线窗口帧耗时。不同显卡或照明下若效果不佳，从相同原工程去掉 --lit-glass 重建即可恢复。
