# 实拍静物组合

适用于桌面陈列、展台和多件产品静置组合。每张照片只放一个完整、直立且近似回转对称的器物。桌面和底座直接用 [毫米制零件计划](plan.md)。需要偏心、双视图或把手时单独用 [放样](profiles.md)。整座建筑或关卡按 [漫游世界](world.md) 处理。

## 输入与运行

1. 使用 Bob、Pillow、numpy 与 manifold3d 4.0.0。非透明照片按 [视觉准备](design.md) 安装本地分割模型。修补高光另需 OpenCV，已安装时不重复安装。
2. 先查照片来源和使用许可。尽量平视、长焦、背景简单、无强投影。图片放在计划所在目录或其子目录，使用相对路径。原图不会自动放入交付目录，模型、网页和表面纹理仍可能展示拍摄内容。
3. 在技能目录运行。命令中的 gallery.json 采用下列结构，尺寸单位为毫米。

~~~json
{
  "studio": "soft",
  "parts": {
    "plinth": {"shape":"box","size":[250,180,20],"material":"wood","bevel":4},
    "porcelain": {"shape":"photo","image":"vase.jpg","size":[102],"wall_mm":3,"parent":"plinth","offset":[0,0],"deglare":true}
  }
}
~~~

~~~powershell
py -3 -X utf8 scripts/render.py gallery.json study --scene --web
py -3 -X utf8 scripts/render.py gallery.json final --scene --rtx --angle 12 --env-rotation 48 --web --mp4 --seconds 5
~~~

- 最多 16 件 photo。size 给出最大直径，按轮廓比例估高。已知高度时用 [直径,高度] 锁定，原始估高仍记在 captures 中。wall_mm 是水平径向壁厚和底厚，省略为实心。照片无法测出壁厚。
- deglare 默认关闭。对单色亮釉可开启，用同一高度附近的颜色和颗粒估补亮斑。检查 surface-零件名.png，反光、白色花纹、色彩渐变可能被误判，无法恢复被遮蔽的真实纹理。背面为镜像补全。摄影图的透视会引入口沿和底足误差。
- 交付 plan.json 中 photo 转换为 vessel。profile 各行为 [相对高度,相对直径]，高度从 0 递增至 1，直径大于 0 且最大值为 1。可直接修改这些数字和尺寸、摆放，再用 --scene --rtx --pbr study/surfaces.json 重建。无需原图。原生 Bob 静帧使用材质色，贴图在 GLB、网页和 RTX 中显示。
- --env-rotation 独立控制 RTX 环境光绕竖轴的绝对角度，保持相机角度不变时可比较光向。也适用于 cinematic 视频。标准视频由 Three.js 渲染，布光与 RTX 静帧有差异。额外的木材等贴图通过原始场景命令加 --rtx --pbr 清单传入，不能重复覆盖自动生成的照片贴图。surfaces.json 只含照片贴图，重做展台时保留原始材质清单。

## 接触检查

只支持沿 Z 轴向上承托，子件用 parent 指向唯一的下层零件，根件在地面。--scene 默认执行严格检查。若需要保留问题现场，加 --assembly report，检查 report.json 的 assembly.issues 后再调整布局。

- gap 与 overlap 分别表示间隙和相交。unsupported 表示承托接触面积不足，tipping 表示载荷重心投影贴边或越过支撑范围。
- supports 的 contact_mm2 是在接触两侧各内移最多 0.001 mm 后取切片交集估算的面积。center_mm 是计入所有上层零件后的平面重心。margin_mm 是该点到支撑凸包边界的有符号距离，正值为内部。
- 模型假设各零件同密度、水平承托、静止且无外力。曲面点接触、非均匀材质、胶合与悬挂需要额外判断。此检查不用于评估真实承载能力、摩擦、冲击或抗震。
