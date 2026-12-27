# 装配、实拍贴图与候选图

默认仍可只用 Bob。装配检查单独安装 numpy、manifold3d==4.0.0。贴图需 numpy 和 Pillow，RTX 审图需 Pillow。

## 装配

`--assembly report` 报告所有跨零件交叠和计划声明的父子间隙，`--assembly strict` 在发现这些问题时停止。使用毫米，`--tolerance 0.05` 默认为 0.05 mm。先按外包盒排除不相交的非父子对，再用 Manifold 求网格交集和父子最近距离。交集体积超过 max(0.000001 mm³, tolerance³) 时记录 overlap。这是体积过滤，不能当作穿入深度。带间隙的配合和有意嵌件需逐对复核。

只能检查单个静态时刻，.pipe 无父子关系时不判定悬空。同一网格的多个组件、切点是否牢固、实际加工和运动路径不在静态结论内。无法构成封闭实体时检查失败，不标为通过。

## 材质

`--rtx --pbr wood.json` 按零件名指定相对于清单目录的 PNG/JPEG，长宽各 2–4096 像素。

~~~json
{"body":{"base":"albedo.jpg","normal":"normal_gl.jpg","arm":"arm.jpg","tile_mm":460}}
~~~

base 为 sRGB 颜色，normal 为 OpenGL 切线法线。也可改用灰度 height 生成法线，不能与 normal 同时提供。高度不改变网格。arm 为红通道环境遮蔽、绿通道粗糙度、蓝通道金属度。可改用独立的 ao、roughness、metallic。tile_mm 为纹理重复间距，支持单值或 [U,V] 两个毫米数。投影按主法向分轴，强曲率表面可能有接缝。

- 例如 `{"post":{"base":"wood.jpg","normal":"wood_gl.jpg","u_axis":"z","tile_mm":[860,490],"tint":true}}`。u_axis 选 Bob 世界坐标的 x、y、z，让纹理横向沿对应轴排列，端面保留默认投影。木料按实际顺纹方向选择。回转包裹不指定 u_axis。
- rotation_deg 可在 -360 到 360 度内旋转，经纬沿毫米空间旋转后再按间距归一化。90 度让 U 指向原 V，切线同步调整。tint 默认 false，设为 true 时用 Bob 原色调制 base 贴图，适合一张布纹多种染色。相同的编码图像只嵌入一次。
- 从正面和侧面观察，确认纹理跨面走向。查看 report.json 的 pbr、uv_precision 和 GLB 实际切线。方向约束不消除分轴交界处的所有缝隙。

贴图随 GLB、RTX 和 Three.js 交付。Bob 自身的 GIF 和原生时间轴只读取源脚本材质。改贴图应从无贴图源重建。重做时另存贴图清单及授权素材。

## 选择小样

`--rtx --candidates 4 --focus-part cap0` 生成 4–8 个摄影棚候选并选择单张成片。--angle 固定时仅换环境，不与 --views 多图输出同时使用。--focus-part 以三像素步长估计指定网格投影的可见比例，忽略透明折射。小于 55% 或几何、曝光规则失败的候选不参与排名。

report.json 的 candidates、winner、images[].subject 可回溯弱轮廓、细节与遮挡提示。weak_outline 是轮廓邻域灰度差低于 14 的边界比例，高于 36% 时预警。detail 为轻微模糊前后主体平均灰度差。评分只用于相同产品间排序，不能代替审美判断。成片仍须确认标签、透明边缘和颜色。
