# 从正视图与侧视图建模

用于直立、外轮廓近乎左右对称、各高度截面近似椭圆的单体，如瓶身、花器、灯罩外形和车削件。生成封闭实心物体。开口、内壁、把手、任意相机位姿或装配结构需另外建模。

## 输入

1. 使用同一物体完整正视图和可选的右侧视图，两者保持竖直且视线水平，优先正交拍摄或长焦远拍。允许不同分辨率，按主体总高度配准。程序无法证明两张图属于同一物体。
2. 优先透明背景 PNG。非透明 PNG 或 JPEG 使用本地 U²-Net，需要先按 [视觉安装](design.md) 运行 setup_vision.py。每张图限 2400 万像素，分析时最长边缩至最多 2048 像素，主体每边至少 48 像素。发现明显的断层、偏心或孔洞会停止。遇到透明玻璃、强阴影和遮挡，先核查分割。
3. 给出实物正视最大宽度（毫米），包含最宽处的装饰。无侧视时假设各层为圆形，厚度等于宽度，必须向用户说明。

## 运行

从技能目录执行。透明 PNG 仅需 Bob、numpy 和 Pillow。输出使用新目录。

~~~powershell
py -3 -m pip install numpy Pillow
py -3 -X utf8 scripts/render.py front.png single --profile --width-mm 140 --web
py -3 -X utf8 scripts/render.py front.png pair --profile --side right.png --width-mm 140 --rtx --web --mp4 --seconds 4
~~~

- 每个高度用正面宽度和侧面厚度构造一圈 96 个点，以最多 128 层自适应截面在 Bob 中放样。修改 source.pipe 中的 ring(高度, 左右半径, 前后半径)，单位毫米，保持半径为正、高度从小到大。用原来的 surface.json 重新附着纹理。
- 默认将正面和侧面的可见色彩混合到 surface.png，镜像填充背面。颜色含原有光照，高光和文字可能重复。表面图可能含可识别信息，分享前检查 GLB、网页与贴图。Bob 原生静帧和时间轴只用代表色，贴图在 GLB、网页和 RTX 静帧可见。
- 需要真实材质贴图时，用 [免费材质](offline.md) 获取 body 对应的 PBR 清单并传给 --rtx --pbr，替代参考色。侧面按最宽处估算纹理比例并环绕镜像，两端平面投影。窄处会压缩，两侧可能有镜像纹理。照片不能直接测得金属度或粗糙度。

~~~powershell
py -3 -X utf8 scripts/render.py pair/source.pipe revised --rtx --pbr pair/surface.json --web
py -3 -X utf8 scripts/surfaces.py textures rough_wood body --tile-mm 400
py -3 -X utf8 scripts/render.py front.png timber --profile --width-mm 140 --rtx --pbr textures/body-rough_wood-400.json
~~~

## 验收

检查 report.json 中 profile.size_mm（宽、厚、高）、rings、depth_assumed 和 silhouette_iou。导出时检查 GLB 实际尺寸、封闭性、连通性、Bob 警告及截面正交投影与参考轮廓的重合度，每个输入方向至少 0.90。重合度反映对输入图的拟合，不能验证背面、透视误差或内部结构。检查实际成片，转动查看纹理接缝和比例。
