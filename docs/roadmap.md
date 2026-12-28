# YF 3D 的 4.x 路线

从用户要做的东西出发，交付可改、可重建、可验收的 3D 成品。旧湖屋保留为复杂环境样例。每次从旧项目提炼能力时，保留原问题、复现条件、修复前后证据，再用不同题材复测。版本推进以实际交付和验收为准。

| 版本 | 方向 | 验收依据 |
| --- | --- | --- |
| v4.10.0 | 组件排布、贴图精度、视频帧率 | [三类新作品与湖屋复测](layout410.md) |
| v4.11.0 | 路径和扫掠 | [扶手](../examples/rail.json) 与 [线缆](../examples/amp.json) 的截面和接头检查 |
| v4.12.0 | 局部坐标和关节 | [钢笔盒](../examples/case.json) 与 [柜门](../examples/cabinet.json) 各逐帧验收 480 帧 |
| v4.13.0 | 多视图标定 | [正侧面标定与输出尺寸回读](../skills/yf-3d/references/profiles.md)，缺失视角单列 |
| v4.14.0 | 材质尺度与方向 | [阅读椅](../examples/lounge.pipe) 四视角与湖屋复测，检查实尺、方向、法线 |
| v4.15.0 | 场景衔接和光照 | [实测路线及八机位复拍](../skills/yf-3d/references/realtime.md)，核对接缝、曝光与遮挡 |
| v4.16.0 | 大规模重复件与细节层级 | [实例分区与固定件合批](../skills/yf-3d/references/shore.md)，比较提交量和帧耗时，保留原始网格精度 |
| v4.17.0 | 外部人物与植被资产 | [静态资产清单](../skills/yf-3d/references/offline.md#交换网格)、落点和跨项目重建 |
| v4.18.0 | 动态画面稳定性 | [局部亮度反转定位](../skills/yf-3d/references/flicker.md) 和路线对照，拖影需逐帧复核 |
| v4.19.0 | UE 多场景交付 | [湖屋与独立产品](../skills/yf-3d/references/unreal.md) 分别导入、重开与实拍 |
| v4.20.0 | 兼容与重建验收 | [独立安装自检与跨版本结果](accept420.md)，保留源稿并核验缓存清理 |

v4.20.0 是 4.x 的综合验收节点。旧计划保留原有入口。

## v5 系列

- v5.0.0 支持 [组合工程](../skills/yf-3d/references/project.md)。用桌面设备与展台复核实例修改、父子变换、接触和无外部计划重建。
- v5.1.0 支持 [贴图随工程迁移](../skills/yf-3d/references/project.md#将贴图一起交付)，用旋转板件和胡桃木茶盘复核方向与脱机重建。
- v5.2.0 支持 [离线布局编辑](../skills/yf-3d/references/project.md#在离线网页里调整布局)，调整整件物品并导出修改后的工程文件。
- v5.3.0 将 [侧岸接缝排查](../skills/yf-3d/references/shore.md#排查侧向背景接缝) 加入 UE 和网页流程。
- v5.4.0 支持 [组合场景特写](../skills/yf-3d/references/project.md#在同一场景中拍摄特写)，用整件及单键复核取景、可见性和机位记录。
- v5.5.0 支持 [特写导览](../skills/yf-3d/references/project.md#特写导览)。在两个场景复核 120 FPS 转场与循环，用 RTX 短片复算机位。
- v5.6.0 将 [UE 近景复拍](../skills/yf-3d/references/realtime.md#近景闪动) 纳入技能，分别检查靠近中及停下后的亮度反转。
- v5.7.0 [装帧图集](../skills/yf-3d/references/project.md#书脊装帧) 同时用于独立书柜和湖屋书架，保留移动和静止两组结果。
- v5.8.0 增加 [双片复核页](../skills/yf-3d/references/flicker.md#同机位对照)，分别实测玻璃与书架材质改动，保留原方案。
- v5.9.0 支持 [从已验收路线直接出片](../skills/yf-3d/references/realtime.md#从已验收的路线直接出片)，以 1620p 渲染源帧并输出 1080p120。
- v5.10.0 统一 UE 近景和导览拍摄的运动设置，保留原抗锯齿对照。见 [同机位验收](motion510.md)。
- v5.11.0 提供双帧遮挡查询与连续慢帧统计，见 [同路线测试](pacing511.md)。
- v5.12.0 [移门搭接修复](../skills/yf-3d/references/shore.md#近距离移门搭接)，用四段同机位视频与三组几何行程复核。
- v5.13.0 自动导览可先静止半秒，分开核算预热和完整运动段，见 [起步复测](start513.md)。
- v5.14.0 在独立的 Walk 副本中反复穿门、回望和贴近书架转身，按同帧画面与帧耗时评估 [近处遮挡查询](turn514.md)。
- v5.15.0 [正常窗口复测](profile515.md) 分开记录实际窗口、固定步长窗口及离屏结果，可打开 HTML 定位长帧。
