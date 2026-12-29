# 本地单图重建与免费材质

## 选择路径

产品有尺寸、公差、装配关系或清晰几何时，优先用 Bob 和零件计划。单图重建适合场景道具的粗略外形与比例参考。先核实输入授权，缺失背面、遮挡、反射和透明物体时保留不确定性。不要把单图估计的形体直接作为加工尺寸、角色绑定结果或碰撞体。

## TripoSR 与前景分割

同一原图、相同毫米宽度再次出图时，可显式复用 v5.23.0 起生成的可信交付目录。例子中的路径相对技能目录。

~~~powershell
py -3 -X utf8 scripts/render.py object.png first --width-mm 180 --size 480 360 --spp 6
py -3 -X utf8 scripts/render.py object.png second --width-mm 180 --size 1280 960 --spp 32 --reuse-proxy first
~~~

核对原图 SHA-256、宽度、引擎、分辨率和上次交付的 mesh.obj、colored.glb 摘要。通过后跳过推理，仍交给 Bob 重新出图。查看 report.json 的 proxy.reused。缺文件、旧版无摘要、内容被改动时拒绝复用。改图、改尺寸标定或要用新权重重建时去掉该参数。只用自己信任的目录，哈希无法保证外来报告的真实性。与脚本模型 --reuse 分开使用。

已安装时直接用 `yf-3d object.png result --width-mm 180 --web`。未安装时在技能目录执行以下命令。安装使用 Git、uv、Python 3.12 和独立环境，需联网下载公开模型和依赖，建议预留 5 GB。只使用新的专用目录，勿将运行时指向不可信代码。首次安装不上传图片，不需要 API 密钥。未获授权不得转到云服务。

~~~powershell
py -3 -X utf8 scripts/setup_tripo.py D:\Tools\yf-3d\triposr
py -3 -X utf8 scripts/render.py object.png result --width-mm 180 --web
~~~

- Windows x64 验证。当前用户配置在 %LOCALAPPDATA%\yf-3d\triposr.txt。推理用 CPU，输入为单物体 PNG 或 JPEG，最多 2400 万像素。优先透明背景，非透明图用 ONNX Runtime 的 U²-Net 摘取前景。深色阴影可能一并进入掩膜。
- --width-mm 为重建坐标 X 轴目标宽度，范围 1–100000 mm，仅提供一个定标条件。形状其余维度、轴向、孔洞和不可见面都需要核对。重建网格以 128³ 采样，离线运行。
- colored.glb 保留推理顶点颜色供查看。mesh.obj 为 Bob 入口，使用几何数据。source.pipe 和 model.glb 为 Bob 再加工版本，默认使用中性材质。viewer.html 展示后者。核对 report.json 的 proxy、封闭性、面数和组件数，保留失败证据。模型不封闭时尝试更干净的透明图或回到手工参数化，不能绕过几何检查。
- 模型和服务不同。这里接入的是 [TripoSR 开源项目](https://github.com/VAST-AI-Research/TripoSR) 与 [官方权重](https://huggingface.co/stabilityai/TripoSR)，不依赖 Tripo 商业账户。分割使用 [U²-Net](https://github.com/xuebinqin/U-2-Net) 的 [rembg 模型文件](https://github.com/danielgatis/rembg/releases/tag/v0.0.0)。安装脚本对固定版本源码的本地副本做适配，使用 scikit-image 提取等值面，离线加载 DINO 配置。原始仓库保留。

## Poly Haven 按需取材

在技能目录运行下列命令。材质名可选 metal_plate、rough_wood、rusty_metal_02。最后一个位置参数是模型里实际导出的零件名。示例中 foot 是机械支架底座。--tile-mm 为贴图重复间距，需结合现场尺寸设置。

~~~powershell
py -3 -X utf8 scripts/surfaces.py D:\Tools\yf-3d\textures metal_plate foot --tile-mm 400
py -3 -X utf8 scripts/render.py bracket.txt result --rtx --pbr D:\Tools\yf-3d\textures\foot-metal_plate-400.json --web
~~~

首次下载所选 2K 材质的颜色、OpenGL 法线和 ARM 贴图，核对 SHA-256，再次使用复查缓存。纹理保留在本地，不覆盖冲突文件。GLB、RTX 和 WebGL 使用嵌入的材质，Bob 原生路径不读取 GLB 贴图。来源为 [金属板](https://polyhaven.com/a/metal_plate)、[粗木](https://polyhaven.com/a/rough_wood)、[锈蚀金属](https://polyhaven.com/a/rusty_metal_02)，遵循 [CC0 许可](https://polyhaven.com/license)。

## 交换网格

只导入可信的本地封闭正体积 OBJ 或 STL。适合扫描道具、静态人物、植物实体和 TripoSR 粗模。每份网格使用一组材质，可外接 --rtx --pbr。未导入骨骼、动画、OBJ 原始贴图和 MTL。薄片树叶、通孔破面和多材质人物需另行处理。

在模型相邻目录创建 scene.json，键名使用 Bob 可用的简短英文标识符。

~~~json
{
  "figure":{"file":"walker.obj","height_mm":1740,"at_mm":[0,0,0],"up":"y","material":"ceramic"},
  "pine":{"file":"pine.stl","height_mm":2300,"at_mm":[1600,400,0],"yaw":20,"material":"#286347"}
}
~~~

执行 `py -3 -X utf8 scripts/render.py scene.json first --assets --assembly strict --web`。file 必须为清单目录内的相对路径。up 取 y 或 z，默认 z。按 Z 轴旋转 yaw 度后等比缩放至 height_mm，at_mm 为包围盒底面的中心坐标，并非骨骼原点。每件可列出 contacts 名称，需开启 --assembly strict 或 report。接触检测不代表动态平衡。

使用 source 和 license 两个文本字段记录来源与授权，工具不会验证授权。交付的 assets.json 和原网格可用于重建。替换任一 file 后复查支撑关系和 report.json 的 assets。导出前检查模型注释、授权范围和清单中的个人信息。原始 OBJ/STL 会随包保留。
