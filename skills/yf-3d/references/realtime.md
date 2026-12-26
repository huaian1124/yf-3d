# UE 5.9 湖岸漫游与电影输出

适用于 Windows 上的标准湖岸样例。先按 [UE 导入与拍摄](unreal.md) 用 Bob 的场景模型和属都湖 HDR 创建 YFShore 工程。需要标尺、重开与静帧验收记录。关闭旧编辑器，在技能目录运行下列命令。原工程保持不变，目的文件夹必须尚未创建，建议放在有足够空间的 D 盘。

~~~powershell
$ed = "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
$old = "D:/Projects/Lakeside"
$new = "D:/Projects/Lake40"
py -3 -X utf8 scripts/ue_realtime.py $old $new --editor $ed --movie
py -3 -X utf8 scripts/ue_play.py $new --editor $ed --mode walk
~~~

## 操作

- walk 在 Walk 关卡启动默认 Pawn，用鼠标环视、WASD 移动，速度 165 cm/s。门预先打开。以 35 cm 碰撞球和隐藏阻挡体限制视点，沿室内、露台、栈桥移动。无真实角色骨骼或行走动画。关闭窗口退出。
- tour 进入 Route 关卡，Sequencer 控制相机、六件移门组件和雾密度。相机沿 14 秒的预设路线前进。只在此关卡自动开门。水波和四类岸边草本及灌木由材质动画驱动。UE 不提供网页版时钟、百叶和开关界面。
- benchmark 在同一条 Route 上运行 UE CSV Profiler，原生 1920×1080、关闭动态分辨率，按 1/60 秒推进仿真。每次录 900 帧，统计前 840 个真实帧耗时，包含开头。加 --stock 显式恢复 Epic 级别和 TSR。每次单独运行，避免后台录屏或别的渲染影响。CSV 在 Saved/Profiling/CSV，含本机元数据，发布前只保留必要字段。
- 实时优化使用 TAA、High 级别的阴影和间接光、降低反射采样与定向阴影射线数。保留 Lumen、全部几何和纹理。细枝边缘、细阴影与反射可能比 Epic 档柔和。关闭运动模糊或修改参数后需要重新测试。
- --movie 可省略。启用时需 FFmpeg 和 ffprobe。Movie Render Queue 使用独立离线渲染设置，在 Frames 中生成 840 张 PNG，编码为 Lakeside.mp4。保留原始帧用于逐帧复核，电影帧率和实时帧率分开报告。

## 验收

检查 route.json、walk.json、movie.json 和 audit.json。检查首帧、移门经过、室内外曝光过渡、树叶、水面和尾帧。碰撞测试使用引擎球扫掠，覆盖门洞、栈桥中央与侧边、末端、茶几和上方边界。非标准房间、家具布局、起点或角色尺寸需重新设计碰撞体与镜头路径。仅在可信工作副本内运行脚本，勿将项目配置、日志、缓存、账号信息随包外发。
