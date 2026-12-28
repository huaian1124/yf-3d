# Bob 与 Blender 局部精修

## 工具选择

1. Bob 保留毫米尺寸、结构约束、装配、活动件和源稿。门框尺寸、开合路径、批量生成或可由规则表达的细节直接在 Bob 源稿中修改。
2. 对需要软装褶皱、雕刻或局部 UV 调整的静态件，选定名称后进入 Blender。当前版本内置标准湖屋的两只靠枕和一条毯子。其他资产需要在 .blend 中编辑，脚本不会自动完成角色雕刻或物理模拟。
3. UE 接收合并后的完整 GLB，用于实时材质、灯光、交互和性能测试。玻璃反射或瞬时迟显先在 UE 定位。

## 操作

安装 Python、numpy 和 Blender。已在 Windows、Bob 1.0.2 和 Blender 5.3.1 中验证。下列命令在技能目录执行，输入目录必须包含 model.glb 与匹配的 report.json。所有目标使用新的目录。请只打开自己信任的 Blender 工程。

~~~powershell
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
# 从标准湖岸样例自动提取软装并调整静态褶皱
py -3 -X utf8 scripts/blender_bridge.py D:/Projects/Lake D:/Projects/Fabric --blender $bl
# 对另一件产品提取指定零件
py -3 -X utf8 scripts/blender_bridge.py D:/Projects/Camera D:/Projects/Body --blender $bl --parts body
# 在 Blender 打开 Body/detail.blend，精修后另存 Body-edited.blend，再执行
py -3 -X utf8 scripts/blender_bridge.py D:/Projects/Camera D:/Projects/Body-v2 --blender $bl --parts body --blend D:/Projects/Body-edited.blend
~~~

输入始终为同一版 Bob 工程。改过基础布局、材料或尺寸后先重新提取。临时进程只加载选中对象与必要的包边参照，保存后重新打开，按名称导出。detail.blend 是本地工作副本。detail.glb 只含局部几何，model.glb 是保留原场景和材质的合并模型。report.json 记录原模型及成品哈希、所选物件、面数和最大包围盒变化。保留最初的 source.pipe 与原报告，合并结果不替代 Bob 参数源。后续按 [UE 导入](unreal.md) 在新目录制作关卡。

## 边界与检查

只接受独立、无父级、无变换、单材质且无顶点色的 Bob 静态网格。保留原点、名称、米制尺度和主 UV，变换需应用到网格。每个轴的包围盒边界变化限制为 5 厘米。不要用这个入口回传新贴图、额外材质槽、变形动画、蒙皮或多个对象合并。原始材质槽优先，细化后的切线由 UV 重算。自动布面只调整标准湖屋已有网格，不运行布料动力学。可平铺材质允许 UV 重叠，独立光照图或烘焙贴图要另行展开。

在仓库根目录运行以下检查。模型交换后仍需检查局部自交、接触和最终引擎画面，只有格式校验不足以判断穿插。手工改动时若范围过大，回到 Bob 修正布局。

~~~powershell
py -3 -X utf8 tests/check_bridge.py D:/Projects/Lake D:/Projects/Fabric
& $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/check_fabric.py -- D:/Projects/Lake/model.glb D:/Projects/Fabric/model.glb
~~~
