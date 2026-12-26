# 参考图设计和本地复核

## 选入口

- 直立对称单体按图直接放样，见 [从正视图与侧视图建模](profiles.md)。
- 需要可编辑参数，使用单件产品透明 PNG 或背景简洁的 JPEG，给出实物宽度（毫米），加 `--design`。尽量接近样例的三分之四视角，主体完整。支持范围为技能首页列出的 12 类及各模板默认宽度的 0.2–5 倍。超出范围不要猜。
- 已知种类时优先写中文短句，在短句中给出宽度、颜色等硬约束，以 `--reference` 指向参考图。没有图片也可只用短句做三案比较。
- 已有 .pipe、计划或短句，想保留当前设计时，只加 `--reference`。需要不受模板限制的粗网格，图片加 `--width-mm` 并省略 `--design`，见 [TripoSR](offline.md)。
- 这些命令只在本机处理图片。报告会记录颜色、尺寸和相似度，预览与模型可能体现参考内容，外发前确认范围。

## 安装一次

在技能目录运行，先确认 Bob 已在 PATH。使用专用空目录，重复安装会重建该目录下的 templates.npz 并更新当前用户的视觉配置。

~~~powershell
py -3 -m pip install numpy Pillow onnxruntime
py -3 -X utf8 scripts/setup_vision.py D:/Tools/yf-3d/vision
~~~

首次安装联网下载 [量化 CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32)、U²-Net 小模型和 tokenizers。脚本校验权重与配置，用 Bob 生成 12 类各两个视角的索引，之后用 CPU 离线推理。修改模板后重建索引。权重未放入发布包。装配检测另需 manifold3d。

## 运行与验收

~~~powershell
py -3 -X utf8 scripts/render.py lamp.png result --design --width-mm 240 --web
py -3 -X utf8 scripts/render.py brief.txt variants --design --reference lamp.png
py -3 -X utf8 scripts/render.py result/plan.json audit --reference lamp.png
~~~

1. 图像分类结合两个视角中较高的图像余弦（70%）与品类英文描述余弦（30%）。样图相似度低于 0.84、前两名相差不足 0.02 或外类明显占优时，单图入口停止并列出候选。按实物确定品类后再用短句。图文明确冲突时自动设计停止，仅对照时保留文字并提示。开放世界仍可能误判。
2. 比较 design-1 到 design-3 的 PNG 与 JSON。保留基线，第二版调整主色和允许变化的高度，第三版按轮廓比例与色差修正，并尝试辅材。台灯改变灯杆，香水瓶、相机和音箱改变主体高度，其他品类只调外观材质。无图时按预设产生变体。中文品类、宽度、主色与单元数由参数规则处理，CLIP 只评价预设的品类描述。
3. 排除 Bob 警告、未封闭或体积非正的方案。启用 `--assembly report` 或 `--assembly strict` 时，候选还需通过静态干涉检查。图像余弦、对齐轮廓交并比、1 减归一化颜色误差、品类文本余弦分别占 45%、35%、15%、5%。无图只用品类文本余弦。分数只在同一任务内比较。
4. 打开 review.md、成片和 report.json 的 vision 字段。外部参考用透明通道或前景分割，成片优先按相机投影取主体。轮廓交并比低于 0.60 或颜色误差高于 0.20 时复查视角和光照。颜色来自受光后的像素，不代表实物反射率。只对静帧做此复核。
5. 逐项核实尺度、背面、结构和材质。交付选中方案 plan.json、source.pipe 和 model.glb，手动修订时直接输入选中的 JSON 并加 `--edit`。单图不能证明隐藏结构、公差或可制造性。
