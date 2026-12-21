# YF 3D

把一份 [Bob](https://github.com/Bndrwe/bob) 脚本交付为可编辑模型、产品图、离线网页和转台动画。可以从命令行直接运行，也可以装成 Codex 技能。

[下载 v1.0.0](https://github.com/huaian1124/yf-3d/releases/tag/v1.0.0) · [相机脚本](examples/camera.pipe) · [离线预览和模型样例](https://github.com/huaian1124/yf-3d/releases/download/v1.0.0/YF-03-demo.zip)

![橘色随身相机，使用 Vulkan RTX、OptiX 和 Poly Haven 摄影棚灯光渲染](docs/camera.png)

上图使用 1600 × 1200 分辨率，每像素 128 次采样。脚本生成 19 组零件。桌面仅用于渲染副本，导出的 GLB 不包含摄影棚地面。

## 先试一遍

1. 安装 Python 3.10+ 与 [Bob CLI](https://github.com/Bndrwe/bob#how-to-use-it)。先在终端确认 `bob version` 和 `bob spec` 正常。上游 Windows 安装方案使用 WSL。任何支持标准输入、JSON 和整场景 GLB 的兼容 Bob 命令都可以尝试。
2. 下载并解压 [源码](https://github.com/huaian1124/yf-3d/archive/refs/tags/v1.0.0.zip)，在仓库根目录运行以下 PowerShell 命令。基础模式只需 Python 标准库和 Bob。

~~~powershell
py -3 -X utf8 skills/yf-3d/scripts/render.py examples/camera.pipe output --web --gif
~~~

输出目录必须是新路径。直接双击 `output/viewer.html` 即可离线旋转和缩放，不依赖本地服务器。若只想看效果，也可以直接解压上方样例。

| 文件 | 用途 |
| --- | --- |
| source.pipe | 可编辑脚本。使用外部贴图时，另行保留相对路径和素材 |
| model.glb | 全场景模型，包含材质和脚本导出的相机、灯光 |
| render.png | Bob 或 NVIDIA 渲染的静帧 |
| report.json | 实体封闭性、体积、包围盒、警告与渲染记录 |
| viewer.html | 加 `--web` 后生成，内嵌完整 GLB 和 Three.js，需要 WebGL 2 |
| motion.gif | 加 `--gif` 后生成，Bob 按脚本时间轴输出 400 × 300、24 帧预览 |

## 在 Windows x64 上启用 RTX

需要 NVIDIA RTX 显卡、兼容 Vulkan 和 CUDA 12 的驱动及约 1 GB 可用空间。安装目录可自行指定。先查看 [NVIDIA 许可](https://docs.nvidia.com/cuda/eula/index.html) 和 [渲染器许可](https://github.com/nvpro-samples/vk_gltf_renderer/blob/v2026.12/LICENSE)。

~~~powershell
py -3 -X utf8 skills/yf-3d/scripts/setup_rtx.py D:\Tools\yf-3d
py -3 -X utf8 skills/yf-3d/scripts/render.py examples/camera.pipe studio --rtx --size 1600 1200 --spp 128 --web --gif
~~~

安装脚本从官方来源下载并核对三个固定文件的 SHA-256。仓库未打包 NVIDIA 运行库或 HDR 原图。

- [vk_gltf_renderer v2026.12](https://github.com/nvpro-samples/vk_gltf_renderer/releases/tag/v2026.12) 负责 Vulkan 路径追踪。
- [CUDA Runtime 12.9.79](https://developer.download.nvidia.com/compute/cuda/redist/redistrib_12.9.1.json) 供 OptiX 降噪使用，只加入渲染子进程的 PATH。系统驱动和全局 PATH 保持原状。
- [Poly Haven Studio Small 09](https://polyhaven.com/a/studio_small_09) 提供 1K 环境光，按 [CC0](https://polyhaven.com/license) 使用。

安装成功后，当前用户的 `%LOCALAPPDATA%\yf-3d\runtime.txt` 会记录运行目录。已有不同内容的安装文件会阻止合并。换设备或移动目录后需要重新配置。

RTX 模式校验有效采样数、HDR 加载记录和 OptiX GPU 计时。失败会退出，不自动改用 CPU。可用 `--hdr studio.hdr` 换光照、`--exposure 1.3` 调亮度。脚本有相机时默认在模型下方放置地面。自带背景、需要悬浮或相机在下方时加 `--no-floor`。无相机时使用渲染器的自动取景。

## 安装技能

从 Release 下载 `yf-3d-v1.0.0.zip`，将其中的 `yf-3d` 目录放到 `~/.codex/skills/`，确保路径为 `~/.codex/skills/yf-3d/SKILL.md`。该包包含已构建的网页预览器。也可直接复制仓库里的 `skills/yf-3d` 目录。

> 使用 $yf-3d 制作一台橘色复古相机。用 Bob 检查零件并导出 GLB，再交付一张 RTX 产品图、离线交互页和转台 GIF。

## 动画与渲染差异

![Bob 相机转台预览](docs/orbit.gif)

动画需要脚本使用 frame、frames 或 t 驱动运动。示例采用绕相机机身旋转的视点。静态脚本不会自动产生运动。GIF 使用 Bob，网页使用 Three.js 的独立室内布光，RTX 静帧使用导出后的 glTF 材质。程序纹理、面积光、地面和镜头特效在不同引擎中可能不同。封闭实体检查不保证没有零件干涉或符合制造公差。

## 验证与开发

在 Windows 11、RTX 4060 Laptop 8 GB、Bob 0.1.9 和 Python 3.14 上验证。没有实测其他硬件平台。下列验收脚本另外需要 Pillow，在临时目录检查输出、中文路径、错误返回和防覆盖。

~~~powershell
py -3 -X utf8 tests/smoke.py
py -3 -X utf8 tests/smoke.py --rtx
~~~

只有修改网页代码时才需要 Node.js。运行 `npm ci --ignore-scripts` 和 `npm run build` 即可从 viewer.js 重新打包。Three.js 许可随包与生成网页保留，见 [THREE-LICENSE.txt](skills/yf-3d/assets/THREE-LICENSE.txt)。

本项目原创代码与示例采用 [MIT 许可](LICENSE)。第三方工具和素材分别遵循各自许可。
