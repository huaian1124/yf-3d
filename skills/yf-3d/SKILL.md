---
name: yf-3d
description: 用 Bob 脚本建模并交付可编辑的产品可视化，支持 Windows NVIDIA RTX 棚拍渲染、Poly Haven 环境光、Three.js 离线交互模型和 Bob GIF 转台动画。适用于产品图、工业零件展示、模型检查和 3D 网页交付。已有 .pipe 时复用。
---

# YF 3D

用 Bob 生成几何。先读已安装的 bob 技能（如有）并运行 `bob version` 和 `bob spec`。下文路径相对本技能目录，示例使用 Windows PowerShell。已有独立 GLB 无需重建几何，可直接用已安装的 vk_gltf_renderer 查看。脚本入口接收 .pipe。

1. 在工程目录编写 UTF-8 脚本。以米为单位，Z 向上。对准产品中心设置相机，脚本和交付使用同一宽高比。需要转台时让相机方位随 `360*frame/frames` 改变，避免重复末帧。贴图相对源文件放置，交付时另附引用的文件。
2. 在源文件目录运行 `bob eval --json product.pipe`。检查每个实体的 watertight、体积、孔数、组件数、包围盒与接触关系，处理 warnings。多颗按键可以是多个组件。预览用 `bob eval --preview --render draft.png product.pipe`。检查裁切、阴影、反光和文字方向。
3. 根据实际需求选参数，在全新输出目录运行。最小命令为 `py -3 -X utf8 scripts/render.py product.pipe delivery`。脚本调用 Bob 导出整场景 GLB 和 PNG，保留脚本与报告。

| 需求 | 增加的参数 |
| --- | --- |
| RTX 产品静帧 | `--rtx --size 1600 1200 --spp 128`。依赖已配置的 NVIDIA 渲染器与 CUDA，检查报告中的 optix_gpu_ms |
| 自选棚拍 | `--rtx --hdr studio.hdr --exposure 1.3`。自带地面、透明物或室内场景可加 `--no-floor` |
| 旋转查看结构 | `--web`，浏览器直接打开 viewer.html。使用 Three.js 独立布光 |
| 脚本动画预览 | `--gif`，Bob 渲染 24 帧 400×300。先确认脚本具有时间变化 |

4. 检查最终 PNG、GLB 和 report.json。网页实际打开并拖动，GIF 核对帧变化与循环衔接。GLB 材质和灯光可能有损转换，按各自交付物验收。几何检查不能代替工程公差与安全验证。

缺 Bob 时按 [上游安装说明](https://github.com/Bndrwe/bob) 配置。RTX 配置文件位于 `%LOCALAPPDATA%\yf-3d\runtime.txt`。需要安装时使用 `py -3 -X utf8 scripts/setup_rtx.py D:\Tools\yf-3d`，下载 NVIDIA 官方渲染器、CUDA 12 运行库和一张 Poly Haven HDR。遵守环境授权和第三方许可。RTX 模式失败时说明原因，不把 CPU 输出标为 GPU 渲染。
