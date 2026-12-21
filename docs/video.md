# YF 3D 1.2.1 · 视频与交互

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

## 三种交付示例

以下命令的静帧默认用 Bob，可按需加 `--rtx`。RTX 参数只影响静帧。视频选用 Three.js 或 Bob，NVENC 负责 H.264 编码。视频没有音轨。

~~~powershell
$entry = "skills/yf-3d/scripts/render.py"
py -3 -X utf8 $entry examples/camera.pipe camera-out --web --rig examples/camera.json --mp4 --shot showcase --seconds 6 --fps 60 --resume frame-cache
py -3 -X utf8 $entry examples/gears.pipe gears-out --web --rig examples/gears.json --mp4 --shot mechanism --seconds 6 --fps 60
py -3 -X utf8 $entry examples/focus.pipe focus-out --web --size 960 540 --mp4 --shot timeline --video-size 640 360 --video-spp 16 --seconds 2
~~~

- `--mp4` 默认 1920 × 1080、60 FPS、4 秒。用 `--video-size 宽 高` 指定两个 128 到 3840 之间的偶数，`--fps` 支持 60 和 30，`--seconds` 为 0.2 到 60 秒。总帧数按帧率和时长的乘积取整。用 `--size` 单独控制静帧。
- 优先交付 60 FPS 的 MP4。需要降低成本时可显式选择 30 FPS。两档使用不同帧缓存，切换后按新时间点重新渲染。同样时长下，60 FPS 的帧数是 30 FPS 的两倍。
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
| mechanism | 读取 rig 中的 turns 实现刚性联动，至少一个零件有非零圈数 |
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
- pivot 是世界坐标下的旋转中心，默认取零件包围盒中心。axis 默认为 [0,0,1]，turns 是一段动画内的有符号圈数。示例齿数为 30 和 18，齿轮分别转 3 圈和 −5 圈。自行编排时需核对啮合、碰撞和首尾状态。
- color 为 showcase 的中间色，采用 #RRGGBB。查看器还可实时调整零件颜色，修改只保留在当前页面。

## 离线查看器

打开 viewer.html，点击模型或从下拉框选择网格。支持改色、局部透明、轴对齐包围盒尺寸、三轴剖切、爆炸视图、自动旋转、拆装、环境光和长边 2560 像素的画布 PNG 导出。提供含旋转参数的 rig 时显示机械联动按钮。全屏受浏览器限制时退回铺满窗口。尺寸以原始模型为准，剖切显示被裁剪的网格，不生成截面实体。上述效果用于展示，不验证机械公差。

## 实测结果

Windows 11、RTX 4060 Laptop 8 GB、Bob 1.0.1、FFmpeg 9.1。相机 1080p60 共 360 帧，齿轮 1080p60 共 360 帧，微距焦点 640×360、60 FPS 共 120 帧。三段均使用 NVENC，完整解码检查通过。另测了 CPU 编码、九种镜头、损坏缓存补帧、源模型验证和非法参数拒绝。

桌面浏览器实测离线交互、高清 PNG 导出及窗口铺满。390×844 是浏览器模拟视口，未验证实体手机触摸手感和独占全屏。
