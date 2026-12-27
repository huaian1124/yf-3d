# 从正视图与侧视图建模

用于直立、各高度截面近似椭圆的单体，如瓶身、花器和车削件。默认生成对称实心物体。偏口、开口、壁厚和把手按下文显式指定。平面板件使用独立挤出入口。

## 输入

1. 使用同一物体完整正视图和可选的右侧视图，两者保持竖直且视线水平，优先正交拍摄或长焦远拍。允许不同分辨率，按主体总高度配准。程序无法证明两张图属于同一物体。
2. 优先透明背景 PNG。非透明 PNG 或 JPEG 使用本地 U²-Net，需要先按 [视觉安装](design.md) 运行 setup_vision.py。每张图限 2400 万像素，分析时最长边缩至最多 2048 像素，主体每边至少 48 像素。默认遇到明显的断层、偏心或孔洞会停止。遇到透明玻璃、强阴影和遮挡，先核查分割。
3. 给出实物正视最大宽度（毫米），包含最宽处的装饰。无侧视且未指定深度时假设各层为圆形，前后中心不随高度移动。偏口时整体宽度可能超过厚度，必须向用户说明。

## 多视图尺寸标定

- 已知高度、前后最大深度时输入 `--height-mm` 与 `--depth-mm`，也可仅给其中之一。范围均为 1–100000 毫米，尺寸不含新增把手。保持正侧图上下端点完整，先核对视角和主体再指定尺寸。
- 未给高度时按正面高宽比推算。侧图按主体高度配准，未给深度时按侧面宽高比推算。缺侧图时，即使给了深度，也只能按正面半径比例推测每层深度。
- 查看 report.json 的 profile。calibration 记录尺寸来源、比例推算值和缩放系数。height_factor 或 depth_factor 明显偏离 1 时，复核输入比例和摄影视角。glb_size_mm 为导出模型的宽、深、高，包含新增把手。silhouette_iou 为标定后投影重合度。edge_p95_mm 是按行计算的左右边界绝对偏差第 95 百分位。无侧图无侧面评分。
- 这些量用于核查模型是否按输入重建。透视畸变、不可见凹陷、底厚和真实表面形状仍需实物测量或更多视图。

## 运行

从技能目录执行。透明 PNG 仅需 Bob、numpy 和 Pillow。输出使用新目录。

~~~powershell
py -3 -m pip install numpy Pillow
py -3 -X utf8 scripts/render.py front.png single --profile --width-mm 140 --web
py -3 -X utf8 scripts/render.py front.png pair --profile --side right.png --width-mm 140 --height-mm 245 --depth-mm 65 --rtx --web --mp4 --seconds 4
~~~

- 每个高度用正面宽度和侧面厚度构造一圈 96 个点，以最多 128 层自适应截面在 Bob 中放样。修改 source.pipe 中的 ring(高度, 左右半径, 前后半径, 左右中心, 前后中心)，单位毫米，保持半径为正、高度从小到大。用原来的 surface.json 重新附着纹理。
- 默认将正面和侧面的可见色彩混合到 surface.png，镜像填充背面。颜色含原有光照，高光和文字可能重复。表面图可能含可识别信息，分享前检查 GLB、网页与贴图。Bob 原生静帧和时间轴只用代表色，贴图在 GLB、网页和 RTX 静帧可见。
- 需要真实材质贴图时，用 [免费材质](offline.md) 获取 body 对应的 PBR 清单并传给 --rtx --pbr，替代参考色。侧面按最宽处估算纹理比例并环绕镜像，两端平面投影。窄处会压缩，两侧可能有镜像纹理。照片不能直接测得金属度或粗糙度。

~~~powershell
py -3 -X utf8 scripts/render.py pair/source.pipe revised --rtx --pbr pair/surface.json --web
py -3 -X utf8 scripts/surfaces.py textures rough_wood body --tile-mm 400
py -3 -X utf8 scripts/render.py front.png timber --profile --width-mm 140 --rtx --pbr textures/body-rough_wood-400.json
~~~

## 偏心、空心和把手

~~~powershell
py -3 -X utf8 scripts/render.py offset.png vase --profile --width-mm 125 --asymmetric --wall-mm 3 --delight --rtx
py -3 -X utf8 scripts/render.py cup.png mug --profile --width-mm 84 --wall-mm 4 --handle right --rtx --candidates 4 --angle 22 --web
~~~

- --asymmetric 根据各水平行的轮廓中点移动椭圆中心。右侧图决定前后方向的偏移。截面仍为椭圆，不能处理分叉和多连通轮廓。
- --wall-mm 将顶部打开，水平截面的两个半径各缩小指定毫米数，底厚取相同值。斜壁法向厚度会变化。输出的内外环分别列在 source.pipe，手动修改形状时需同步调整。实际厚度应有测量依据。
- --handle left 或 right 给无把手的对称杯身附加弧形柄，要求同时指定壁厚。输入宽度不含柄。把手由程序按杯身尺寸设计，修改 grip 函数可改变形状。报告 profile.overall_mm 含柄，正面拟合只验无柄侧的杯身。默认使用主体代表色，可另选 --rtx --pbr 的平面投影材质。
- --delight 按纹理各列亮度中位数估计横向侧光并限幅校正，保留纵向色带。不支持和把手或外部 PBR 同用。对原有左右渐变、镜面或明显投影应先对照原图，不能据此推断真实反射率。
- --rtx --candidates 4 为四组棚灯分别试拍。未手动指定 --exposure 时，主体过暗或过亮会追加一次限幅测光试拍，复查通过且评分不降低才采用。用 --angle 固定方位角。检查 report.json 的 candidates、initial_exposure、exposure 与 winner，并目检成片。

## 带孔板件

~~~powershell
py -3 -m pip install opencv-python-headless
py -3 -X utf8 scripts/render.py plate.png bracket --width-mm 160 --extrude-mm 12 --web
~~~

已装 OpenCV 时跳过安装。输入为单块板的正视剪影，通孔区域应透明。程序用 OpenCV 提取轮廓和孔边，Bob 沿厚度方向挤出。最多 128 个孔。半径至少 8 像素且整圈径向误差小于 0.9 像素时细分为 64 边圆孔，其他孔按轮廓简化。像素边界会影响孔径。只处理等厚板与贯穿孔，不能恢复盲孔、螺纹或倒角。检查 report.json 的 extrusion.holes、size_mm 与实际投影，制造前用原图纸复核。

## 验收

检查 report.json 中 profile.size_mm（宽、厚、高）、rings、depth_assumed 和 silhouette_iou。导出时检查 GLB 实际尺寸、封闭性、连通性、Bob 警告及截面正交投影与参考轮廓的重合度，每个输入方向至少 0.90。重合度反映对输入图的拟合，不能验证背面、透视误差或内部结构。检查实际成片，转动查看纹理接缝和比例。
