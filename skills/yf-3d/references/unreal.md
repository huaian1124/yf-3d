# 用 Unreal Editor 导入产品、沙盘与湖岸场景

适用于已由 YF 3D 生成的静态物件和湖岸场景，使用本机 UE 5.9 的 Python、Interchange、Editor Scripting Utilities 和 HDRI Backdrop。不会安装或分发引擎。网页中的交互、碰撞、雾和风场是 Three.js 逻辑，不会随 GLB 自动迁移。

完成本页的导入和拍摄后，可按 [原生漫游与电影](realtime.md) 继续生成 UE 运行关卡。

## 产品与沙盘

输入为 YF 3D 生成的 model.glb 和 report.json 所在目录。用独立新目录建项并加 --studio，不能和房间或 --hdr 混用。脚本沿用 Shore 关卡名，导入和重开时检查标尺及实例数，按实际导入的静态网格世界边界布置地面与相机。此模式用于外观复核，不包含游戏逻辑、骨骼或可漫游碰撞。

~~~powershell
$ed = "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
py -3 -X utf8 scripts/ue_stage.py trek D:/Projects/Trek --studio --editor $ed
~~~

核对 Renders 的 front、angle、back、top 四个机位。front 取世界 +Y 侧观察，物体建模方向不同时视角含义可能变化。capture.json 记录 size_cm。极小零件还要检查近裁剪和地面遮挡。下方 HDR 示例仅用于标准湖岸。

## 全精度贴图坐标

生成 GLB 后，先检查 report.json 中的 uv_precision。ue_stage.py 将 risk 指向的网格写入 manifest.json。UE 导入时对这些网格的 LOD0 开启全精度 UV，保存后重新启动编辑器，核对 import.json 和 verify.json 的 full_precision_uv 与清单相同。网格名称不匹配或设置丢失时中止。旧报告没有该字段时沿用原流程。此步骤提高目标网格坐标存储精度，无法修复错误展开、缺纹理或原始图片分辨率不足。

## 准备与运行

4.8 开始，脚本关闭岸坡的 Nanite 简化并记录原始与恢复后的三角形数量。建议通过 [湖岸高清素材](shore.md) 准备属都湖 8K HDR。显存紧张可改用 shudu_lake_4k.hdr。新项目将天光贴图上限设置为每面 4096，关闭此背景的多级缩小，以保留山脊纹理。检查编辑器 ListTextures 中 /Game/Sky/YFLake 的实际尺寸。

1. 按 [湖岸栈桥](shore.md) 生成场景，或将完整样例解压。输入目录需包含 model.glb 与 report.json。只处理本人信任的本地资产，保持原文件不变。引擎执行脚本前先确认来源。
2. 在技能目录运行下列命令，按实际安装位置替换路径。选择全新项目目录。仅生成工程骨架时省略 --editor。没有 --hdr 或 --studio 时只做导入和重开，适用于核查尺度和数量。

~~~powershell
py -3 -X utf8 scripts/ue_stage.py gallery/shore D:/Projects/Lakeside --editor "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe" --hdr D:/Tools/yf-3d/lodge/shudu_lake_8k.hdr
~~~

3. 先校验 GLB 与报告的一致性，再生成一件 1 × 0.5 × 0.25 米的 Bob 标尺。导入阶段测量 UE 中的尺寸，按升序与 25、50、100 厘米比较，容差 0.1 厘米。之后以 Interchange 场景模式导入关卡、保存、关闭编辑器、再启动并比对实例数。尺寸排序无法检查轴向，另看实拍结果。
4. 传入 HDR 时另启一次编辑器，为湖岸配置可移动光源、环境图和十个摄像机。单独对针叶网格关闭 Nanite，保留遮罩覆盖率，复核细叶。使用编辑器高分辨率截图，在 Renders 中输出 room、inside、threshold、dock、edge、opposite、column、reverse、tea、mooring 十张 PNG。检查门内移到栈桥的亮度、地面和岸线，反向检查反射、窗框和屋檐遮挡。曝光和相机参数为此示例设计。首次运行需等待着色器编译。
5. 依次检查 import.json、verify.json 和拍摄时的 capture.json，以及 Content/Scale.umap、Content/Shore.umap 和十张实际图像。在 Unreal Editor 中打开 YFShore.uproject，选择 Shore 关卡。导入异常时检查 Saved/Logs，保留失败工程，用新目录重试。脚本不覆盖既有项目。

项目旁的 YFDerivedDataCache 用于本次进程的派生数据。系统组件和启动器仍可能在用户配置目录写入日志。发布时只分享有权分发的素材、脚本与输出，避免上传本机的自动生成配置、缓存或凭据。静帧验收不代表 UE 实时性能、物理碰撞、交互或 MRQ 视频验收。

工作流依据 [Epic 的 Interchange 场景导入说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine) 和 [UE 编辑器 Python 自动化截图](https://dev.epicgames.com/documentation/unreal-engine/write-editor-tests-with-python-in-unreal-engine?application_version=5.9)。
