---
name: yf-3d
description: 用 Bob 制作产品模型，交付 GLB、RTX 棚拍图、多视角渲染、离线 Three.js 交互页、拆装与联动动画、MP4 或 GIF。适用于工业零件、电子产品、产品图和已有 .pipe 场景的材质、布光、取景与模型检查。
---

# YF 3D 1.2.1

使用 Bob 建模。先读已安装的 bob 技能并运行 `bob version` 与 `bob spec`，再按需查看 `bob spec materials` 或 `bob spec anim`。本版以 Bob 1.0.1 验收。下文命令相对技能根目录，路径有空格时加引号。

1. 复用已有 .pipe。以米为单位，Z 向上。已有 OBJ、STL 可在源目录写 `part = load("mesh.obj")`。已有独立 GLB 可用 vk_gltf_renderer 查看，不支持把任意 GLB 当作 .pipe 输入。
2. 使用原生 Bob 材质，或写 `mat("yf/gold")`。可选名称和实际参数在 [材质库](assets/materials.json)。后者由 render.py 展开，单独运行 Bob 时要用交付目录内展开后的 source.pipe。外部贴图、导入网格需另附，保留相对路径。
3. 小图试渲染，例如 `py -3 -X utf8 scripts/render.py product.pipe draft --size 480 360 --spp 8`。读 report.json 并看实图。检查封闭性、体积、孔数、组件数、包围盒、接触关系与 warnings。Bob 简版 JSON 可能省略默认值 components=1 和 genus=0。封闭检查不能排除穿插或验证制造公差。错误回到对应脚本或灯光，携带证据修正，连续三次不通过时说明限制。
4. RTX 静帧示例为 `py -3 -X utf8 scripts/render.py product.pipe final --rtx --studio industrial --proof --size 1600 1200 --spp 128 --web`。每次使用新输出目录。可复用同源自包含模型，加 `--reuse draft`。只复用可信的本项目交付目录，改动脚本、升级引擎或引用外部资源时重新建模。
5. 交付前检查最终图、模型与报告。多视角要核实画面确实不同。网页打开后实测旋转和复位，GIF 检查帧变化与首尾衔接。GLB 可能损失程序纹理、面积光和镜头特效，网页独立布光。只记录验收通过的场景与参数。

## 棚拍选择

[八套摄影棚](assets/studios.json) 包括 white 白棚、dark 暗棚、soft 柔光、tech 科技、industrial 工业、daylight 日光、cinema 电影和 paper 论文浅底。已有相机时默认沿用其构图，尽量匹配脚本宽高比。

| 需求 | 参数 |
| --- | --- |
| 自动取景 | 无相机时自动启用，也可 `--angle 30` 覆盖镜头。角度单位为度 |
| 多视角 | `--views 3 --angle 25` 从 25° 起环拍，最多 8 张。低显存或大图自动串行 |
| 换光 | `--hdr studio.hdr --exposure 1.3`。已建地面、透明物、低机位可加 `--no-floor` |
| 小样测光 | `--proof` 需要 Pillow。先检查第一机位，最多三轮，重点检查反光、暗部和裁切 |
| 离线展示 | `--web` 生成单文件 viewer.html，需 WebGL 2 |
| 时间轴预览 | `--gif` 由 Bob 渲染 400×300、50 FPS，共 100 帧。Bob 的 GIF 最短帧间隔是 20 毫秒。需要 60 FPS 时交付 MP4。脚本需要 frame 或 t 驱动，例如 `a = radians(360*frame/frames)` |

用户配置在 `%LOCALAPPDATA%\yf-3d\runtime.txt`。经授权可用 `py -3 -X utf8 scripts/setup_rtx.py D:\Tools\yf-3d` 安装渲染器、CUDA 12 运行库与八张 Poly Haven HDR。基础模式仅需 Python 和 [Bob](https://github.com/Bndrwe/bob)。RTX 输出需报告有效 optix_gpu_ms。失败时说明原因，不把 CPU 结果标成 RTX。

## 视频和交互

- 加 `--web` 后，网页可以点选零件、改色、透明、剖切、读包围盒尺寸和播放拆装。剖切不封口，尺寸按原始 XYZ 轴计。移动端检查布局与触控。自动爆炸方向只供演示，有装配要求时按零件指定路径。
- 默认 `--mp4` 为 1920×1080、60 FPS、4 秒，无音轨。优先按 60 FPS 原生渲染，保持原时长，避免重复帧补足。明确要求或有平台限制时可选 `--fps 30`。从第一次运行就加 `--resume 帧缓存目录`，中断后复用相同参数和可信缓存。旧交付目录不能覆盖。视频与静帧的尺寸、采样、引擎相互独立。
- WebGL 镜头用 Bob 导出的第零帧模型。可选 `--shot orbit` 环绕，push 推近，pull 拉远，dive 俯冲，explode 拆开，assemble 装回，showcase 拆开变色复位，mechanism 刚体联动。最后一种需提供非零 turns。WebGL 视频需要 Python playwright 与 Chromium 或 Chrome。
- `--rig rig.json` 使用导出零件名作为键，例如 `{"rotor":{"move":[0,0,0.05],"pivot":[0,0,0],"axis":[0,0,1],"turns":2,"color":"#138a82"}}`。坐标为 Bob 的 Z 向上、单位米。move 为相对位移，pivot 为世界旋转中心，turns 为总圈数，color 为 showcase 中间色。遗漏位移则自动分散。需固定时用 [0,0,0]。名称核对 report.json。按真实齿数比与旋向安排联动，检查拆装方向、悬空、碰撞和循环衔接。
- 原生脚本动画、可变几何、灯光与景深用 `--shot timeline`，先用 `--video-size 640 360 --video-spp 4` 检查。frame、frames 和 t 保留为内置变量，不要重定义。外部资源的原生时间轴不能用帧缓存。含外部资源时交付其副本。
- 视频使用 FFmpeg 和 ffprobe。可用 PATH 上的二进制，或经授权运行 `py -3 -X utf8 scripts/setup_rtx.py D:\Tools\yf-3d --video-only`。该命令只装编码工具。默认先探测 NVENC，再试 libx264。确认 report.json 中 video 的实际引擎、编码器、尺寸、帧数、帧率，并抽看开头、动作峰值、结尾。不要把 NVENC 编码称为 RTX 光追渲染。
