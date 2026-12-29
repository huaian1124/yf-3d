# NVIDIA SimReady 资产库实测

[下载茶席和离线检索页](https://github.com/huaian1124/yf-3d/releases/download/v5.20.0/yf-3d-gallery-v5.20.0.zip)。将样例包完整解压，先打开 gallery/tea/viewer.html 查看模型。gallery/index.html 是纯目录检索页，未内嵌整库数据。采集和转换方法见 [SimReady 操作说明](https://github.com/huaian1124/yf-3d/blob/v5.20.0/skills/yf-3d/references/simready.md)。

## 来源与覆盖

使用 [NVIDIA 官方仓库](https://huggingface.co/datasets/nvidia/simready-assets/tree/c87614185fef57102b9c9dc1d44b5fa7a2a5d844) 的固定提交。读取根目录的 4 页 tree 结果，以唯一目录名去重，合计 3,285 项。常规 siblings 文件清单在本次请求中止于 100,000 条，仅能取到 1,808 个顶层目录。

本轮按需取 11 个包。物料清单合计 375 个文件，按路径累计 1,053,612,236 字节，各包内合并相同内容后为 570,700,394 字节。该值不含元数据、重试和转换副本。11 个包逐文件校验，11 个 GLB 经 Blender 重新打开并比对米制尺寸、可见网格数量，均通过 glTF Validator，离线预览均在 Chromium 打开。其他条目只做名称索引。

| 资产 | 可见网格 | 三角面 | 宽 × 深 × 高（毫米） |
| --- | ---: | ---: | --- |
| decor_plant_dried_vase_a01 | 2 | 157,639 | 551.373 × 538.731 × 684.105 |
| decor_plant_pottedOrchid_a01 | 1 | 294,448 | 486.345 × 512.504 × 694.549 |
| decor_vase_a01 | 1 | 17,152 | 125.0 × 125.0 × 250.0 |
| dishware_fairnessCup_taiwaneseTeaSet_a01 | 1 | 7,936 | 92.323 × 92.323 × 43.587 |
| dishware_teaContainer_taiwaneseTeaSet_a01 | 1 | 16,922 | 136.21 × 131.087 × 84.026 |
| dishware_teaCup_taiwaneseTeaSet_a01 | 1 | 6,112 | 59.944 × 59.944 × 66.798 |
| dishware_teaPot_taiwaneseTeaSet_a01 | 2 | 75,408 | 151.796 × 116.834 × 75.646 |
| dishware_teaTray_taiwaneseTeaSet_a01 | 1 | 33,704 | 448.906 × 315.487 × 13.664 |
| food_produce_apple_b01 | 1 | 1,996 | 69.999 × 66.767 × 68.269 |
| furniture_sideTable_woodenVintage_a01 | 1 | 35,186 | 525.733 × 525.546 × 600.753 |
| lighting_tableLamp_old_a01 | 3 | 255,214 | 357.201 × 357.419 × 526.015 |

## 茶席验收

Bob 1.0.2 生成木桌、桌旗、果碟、茶水和瓶中枝叶。Blender 5.3.1 导入 USD，静态模型上限 1K，保留了 7 种 NVIDIA 素材的主 UV 和材质。三只茶杯共享网格。UE 5.9 在单独的 Tea520 项目中导入并重开，标尺正常，28 个实例、26 个独立网格，整体尺寸约 1,024.28 × 520 × 783.76 毫米。共拍摄四张 1920 × 1080 静帧。

按茶盘内部高度放置器物。Blender 用 BVH 检查组合模型的支撑接触，九处底面采样间距均小于 0.05 毫米。托盘、花瓶、苹果和茶荷与承托面有共面接触。核对最低点均未低于承托高度。茶汤为静态薄片。未运行物理仿真、碰撞求解或帧率测试。茶盘一个退化切线已修复。台灯透明玻璃沿用透射和折射率，无法保证 MDL 和每个引擎中的画面完全一致。

## 许可

目录和模型来自 NVIDIA SimReady Assets，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。每个派生模型的来源与转换说明记录在 CREDITS.txt 和 GLB 的 copyright 字段中。木纹和亚麻使用 Poly Haven 的 [American Walnut Veneer](https://polyhaven.com/a/american_walnut_veneer) 和 [Rough Linen](https://polyhaven.com/a/rough_linen)。第三方素材遵守各自许可，项目代码的许可不覆盖这些素材。
