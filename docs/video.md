# YF 3D 2.2.0 · 视频与交互

![相机拆装、变色与复位](showcase.gif)

## 运行环境

基础图片和离线网页仍只依赖 Bob 与 Python。MP4 还需要 FFmpeg 和 ffprobe。Windows x64 用户可在仓库根目录运行下面的命令安装 [Gyan FFmpeg 9.1](https://github.com/GyanD/codexffmpeg/releases/tag/9.1)，只下载编码工具，按 SHA-256 校验，目录记录在当前用户的 `%LOCALAPPDATA%\yf-3d\video.txt`。也可以直接使用 PATH 中已有的 FFmpeg。

~~~powershell
py -3 -X utf8 skills/yf-3d/scripts/setup_rtx.py D:\Tools\yf-3d --video-only
~~~

WebGL 视频使用 Python Playwright 的离线 Chromium 渲染。只在需要这些镜头时安装。没有 Playwright 自带浏览器时也可使用本机 Chrome。Bob 原生时间轴与直接打开已生成的网页都不依赖 Playwright。

~~~powershell
py -3 -m pip install playwright
py -3 -m playwright install chromium
~~~

## 三档视频

| --quality | 默认尺寸 | 视频渲染 |
| --- | --- | --- |
| preview | 1280×720 | WebGL，指定 timeline 则为 Bob |
| standard | 1920×1080 | WebGL 或 Bob，兼容原命令 |
| cinematic | 1920×1080 | Windows Vulkan RTX 路径追踪，逐帧 OptiX 降噪 |

三档均默认 60 FPS。可显式指定尺寸或 30、90、120 FPS。cinematic 自动启用 RTX 静帧，依赖已配置的 RTX 环境、numpy、pywin32 和 FFmpeg，不需要 Playwright。默认每像素 32 次采样，范围 8–1024。使用固定曝光和 HDR，GLB 网格及贴图只由前端读取一次。无界面渲染器仍按帧重启并重新上传场景，不能常驻 GPU。每帧生成需要数秒，60 FPS 指成片播放速率。公开视频没有音轨。

~~~powershell
py -3 -m pip install numpy Pillow pywin32
py -3 -X utf8 skills/yf-3d/scripts/render.py examples/camera.pipe clip --mp4 --quality cinematic --seconds 2 --shot push --resume rtx-cache
~~~

cinematic 根据模型外包盒自动取景，可用 --angle 设起始角。支持下表除 timeline 外的九种镜头。展示与拆装不加临时地面。源模型接近画幅边缘或位移较大时先检查试片。--assembly report 或 strict 对常规刚体联动、拆装、展示自动加做最多 17 个运动帧交叠检查，分离时不报告装配间隙。仅检测采样点，不能保证连续无碰撞。

缓存键包含模型、HDR 内容、摄影棚、镜头、运动、分辨率、曝光、帧率和采样配置。改变驱动、机器、引擎版本或外部条件时换用新缓存。损坏或缺帧可补渲。4.5 版在成功交付且验收通过后自动清除本次帧和对应校验值，多次编码可加 --keep-frames。报告中的 traced 为本次真实光追帧数，resumed 为校验复用帧数，optix_gpu_ms 为本次新帧降噪计时之和，不含旧缓存。若显卡报错先停，确认资源恢复后再以相同参数续渲。

所有 MP4 均检查解码后的每帧时间戳、尺寸、帧数和 H.264 编码。video.audit 用 96×54 灰度画面标出可能重复、突变、闪光及循环接缝。候选从第 0 帧计数。相邻变化低于缩略图分辨率、刻意停顿和快速切镜都可能被标记，短暂细节闪烁也可能漏检。提示供回看，不自动改写视频速度。

## 三种交付示例

以下命令的静帧默认用 Bob，可按需加 `--rtx`。单独使用 --rtx 只影响静帧。以下视频选用 Three.js 或 Bob，NVENC 负责 H.264 编码。视频没有音轨。

~~~powershell
$entry = "skills/yf-3d/scripts/render.py"
py -3 -X utf8 $entry examples/camera.pipe camera-out --web --rig examples/camera.json --mp4 --shot showcase --seconds 6 --fps 60 --resume frame-cache
py -3 -X utf8 $entry examples/gears.pipe gears-out --web --rig examples/gears.json --mp4 --shot mechanism --seconds 6 --fps 60
py -3 -X utf8 $entry examples/focus.pipe focus-out --web --size 960 540 --mp4 --shot timeline --video-size 640 360 --video-spp 16 --seconds 2
~~~

- `--mp4` 默认 1920 × 1080、60 FPS、4 秒。用 `--video-size 宽 高` 指定两个 128 到 3840 之间的偶数，`--fps` 支持 30、60、90 和 120，`--seconds` 为 0.2 到 60 秒。总帧数按帧率和时长的乘积取整。用 `--size` 单独控制静帧。
- 优先交付 60 FPS 的 MP4。需要降低成本时可显式选择 30 FPS。不同帧率使用独立帧缓存，切换后按新时间点重新渲染。同样时长下，60 FPS 的帧数是 30 FPS 的两倍。
- Bob 的 [GIF 写入器](https://github.com/Bndrwe/bob/blob/v1.0.1/src/export.rt#L1024) 把帧间隔限制在至少 20 毫秒。本工具的 GIF 预览用 100 帧表示 2 秒，标称 50 FPS。网页跟随浏览器刷新，实际流畅度由设备决定。
- `--encoder auto` 对本机执行短编码测试，优先 h264_nvenc，其次 libx264。显式指定某个编码器后，测试失败即停。交付前使用 ffprobe 检查实际编码、尺寸、帧率和可解码帧数。
- **从首次执行开始**加 `--resume 缓存目录`。中断后使用相同参数重新运行。如果交付目录已存在，换一个新输出目录。缓存必须在输出目录以外。每帧由 SHA-256 校验，损坏或缺失时补渲。Bob 每八帧一批，恢复时会重算缺帧所在批次，保留已验证帧。视频仍会重新编码。仅使用自己的缓存目录。长视频会占用较大磁盘空间。
- `--reuse 旧交付目录` 复用 RTX 的几何，与视频缓存分开。改变脚本或运动配置后应生成新版本。压缩包中的 source.pipe 已展开材质，可配合原目录里的 rig.json 复现动作。

## 镜头

| --shot | 行为 |
| --- | --- |
| orbit | 360° 环绕，默认镜头 |
| push、pull、dive | 推近、拉远、从俯视降至低机位 |
| explode、assemble | 分离零件或装回原位置 |
| showcase | 拆开、改变配色与环境光、重组并回到初始机位 |
| tour | [特写导览](../skills/yf-3d/references/project.md#特写导览)，全景依次移到各个特写再返回，须配合 --project 和 --closeup |
| mechanism | 用 turns 连续转动，或用 swing_deg 往返开合 |
| timeline | 直接按 Bob 脚本求值，支持几何、灯光、焦点和光圈随时间变化 |

前八种镜头基于 Bob 导出的零帧 GLB，在真实三维空间移动相机和网格。需要时间变化的原生 Bob 材质、网格或物理景深时使用 timeline。其默认每像素采样 4 次，用 `--video-spp` 调整。保持 frame、frames 和 t 作为内置时间变量，避免同名局部变量。引用外部网格或 HDR 的原生时间轴不支持续渲。

## 指定拆装与旋转

`--rig` 是以 Bob 导出的零件名为键的 JSON。多个几何体如果在 Bob 中共用一个网格，将作为一个整体移动。坐标与 Bob 一致，Z 向上，长度为米。

~~~json
{
  "drive": {"move":[0,0,0.062],"pivot":[0,0,0],"turns":3},
  "idler": {"move":[0,0,0.062],"pivot":[0.096,0,0],"turns":-5}
}
~~~

- move 为完全展开时的相对位移，省略时从中心向外分散。需固定的零件显式填 [0,0,0]。
- [开合示例](../examples/case.json) 配合 [钢笔盒源稿](../examples/case.pipe) 使用。支点可改为 pivot_local_mm，按初始包围盒中心加毫米偏移，方向沿世界轴。跟随件仅写 `{"follow":"lid"}`。主件必须指定支点。swing_deg 是有符号开合角，绝对值大于 0 且不超过 180，不与 turns 混用。
- 开合机位用 numpy 估算整个周期的范围。WebGL 与 cinematic 中的 mechanism 镜头在含 swing_deg 并启用 --assembly 时逐帧检查交叠。以 4 秒 120 FPS 为例，共 480 次，复杂装配可能耗时较长。相邻两帧之间没有连续碰撞保证。
- pivot 是世界坐标下的旋转中心，默认取零件包围盒中心。axis 默认为 [0,0,1]，turns 是一段动画内的有符号圈数。示例齿数为 30 和 18，齿轮分别转 3 圈和 −5 圈。自行编排时需核对啮合、碰撞和首尾状态。
- color 为 showcase 的中间色，采用 #RRGGBB。查看器还可实时调整零件颜色，修改只保留在当前页面。

## 离线查看器

打开 viewer.html，点击模型或从下拉框选择网格。支持改色、局部透明、轴对齐包围盒尺寸、三轴剖切、爆炸视图、自动旋转、拆装、环境光和长边 2560 像素的画布 PNG 导出。提供含旋转参数的 rig 时显示机械联动按钮。全屏受浏览器限制时退回铺满窗口。尺寸以原始模型为准，剖切显示被裁剪的网格，不生成截面实体。上述效果用于展示，不验证机械公差。

## 2.2 实测与限制

在 Windows 11、RTX 4060 Laptop 8 GB、Bob 1.0.2、CUDA Runtime 12.9.79、vk_gltf_renderer 2026.12 与 FFmpeg 9.1 上验证。

- 木纹音箱推镜使用工业棚、每像素 32 次采样、逐帧 OptiX 和 NVENC。两秒 1080p60 共 120 帧，实际解码帧哈希均不同，时间间隔均为 1/60 秒。中断后 44 帧通过缓存校验，串行补算 76 帧。本次恢复运行耗时约 251 秒，包含静帧、编码和检查，未计入首次中断的时间。另测齿轮动画，12 帧中抽掉 1 帧后只重算 1 帧。
- 720p60 预览用 Three.js 和 libx264，实解 30 帧、0.5 秒。标准档仍使用原来的 WebGL 或 Bob 原生时间轴。
- 早期双进程测试遇到 Vulkan 设备丢失和驱动更新子进程滞留，不能确定二者的因果关系。当前视频使用串行提交。Windows 的 RTX 静帧与视频均使用 pywin32 作业对象管理渲染进程及子进程。未修改系统驱动或全局配置。长片建议先试短片并保留缓存。
- 测试包含 8 种 GLB 镜头的变换计算、两件在轨迹中途交叠、重复帧、亮度闪光、突然跳变和循环接缝。仅推镜和机械联动做了实际 RTX 视频输出。没有逐个实测其他镜头的 RTX 视频。代表性运动检查结果位于样例包 rig-check/report.json，齿轮轴与齿轮之间存在体积交叠，不能当作可制造组件。
- 缩略图检测只提供风险提示，不能证明没有闪烁。极低对比度、透明和大幅拆装需要目检。产品图与视频复用模型、摄影棚和曝光，视频相机按自己的轨迹取景。

## 1.2 系列历史实测

Windows 11、RTX 4060 Laptop 8 GB、Bob 1.0.1、FFmpeg 9.1。相机 1080p60 共 360 帧，齿轮 1080p60 共 360 帧，微距焦点 640×360、60 FPS 共 120 帧。三段均使用 NVENC，完整解码检查通过。另测了 CPU 编码、九种镜头、损坏缓存补帧、源模型验证和非法参数拒绝。

桌面浏览器实测离线交互、高清 PNG 导出及窗口铺满。390×844 是浏览器模拟视口，未验证实体手机触摸手感和独占全屏。

## 局部闪动

对原片选定区域和帧区间进行双向跟踪，参照 [局部复核](../skills/yf-3d/references/flicker.md)。命令与整片验收相互独立。

带露台的房间支持 [bank 侧岸横移](../skills/yf-3d/references/shore.md#排查侧向背景接缝)，用于检查朝向相关的远景问题。
