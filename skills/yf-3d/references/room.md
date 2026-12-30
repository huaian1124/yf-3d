# 单间阅读室与漫游相机

使用 Bob 建模、Three.js 漫游。适用于一个矩形室内空间，家具和窗景采用内置阅读室设计。用户提供了其他户型、楼层或 UE 工程时，按 [漫游世界](world.md) 处理，保留原有建筑和路线。

需要材质包、玄关或昼夜交互时，按 [湖畔书房](lakeside.md) 运行。下文边界描述基础模式。

## 输入

把以下内容存为 room.json。size_mm 依次是房间内部宽、深、高，单位毫米。宽 6000–9000，深 5600–9000，高 3000–4200。除 size_mm 外仅支持可选的 positions_mm。

~~~json
{
  "size_mm": [6600, 6400, 3300],
  "positions_mm": {"lamp": [-2500, 2150]}
}
~~~

房间中心为平面原点，向右为正 X，朝沙发墙为正 Y。positions_mm 为家具中心的 [X,Y]，仍用毫米。可固定 sofa、table、tree、shelf、lamp。省略 positions_mm 可全部自动布置。固定坐标先放，其他家具在预设位置附近以 100 mm 为间隔找最近空位。无法避开墙面、其他家具或路线时停止，尝试调小偏移或扩大空间。

## 生成和操作

先检查 bob version 和 bob spec。在技能目录运行，输出均为新目录。只做基础交互需要 Bob 1.0.2、Python 和支持 WebGL 2 的浏览器。MP4 另需 Python Playwright、Chromium 或 Chrome、FFmpeg 和 ffprobe。RTX 依赖沿用技能主页说明。

~~~powershell
py -3 -X utf8 scripts/render.py room.json draft --room --size 800 450 --spp 8
py -3 -X utf8 scripts/render.py room.json delivery --room --rtx --size 1920 1080 --spp 128 --mp4 --seconds 8 --fps 60
~~~

1. 打开 viewer.html。按 WASD 或单击画面进入连续环视，Esc 释放鼠标，WASD 或方向键移动。自动漫游从入口横向推进至沙发区，可暂停、继续或回到入口。触控界面长按方向键。点击“性能”查看活动时的帧率、绘制次数与地面坐标。静止时停止重绘。
2. --room 默认交付网页。视频使用 8 秒 1080p60 的室内路线，--seconds 改变视频时长。--rtx 仅控制静帧，视频使用网页 WebGL。同一场景在不同引擎的光照与纹理可能不同。不要附加产品镜头、--scene、--rig、--proof 或 cinematic。
3. room.json 可改布局，source.pipe 可改几何，model.glb 包含分件网格。网页的碰撞参数由生成器计算，单独改 GLB 或脚本后需重新核对碰撞。report.json 的 room 字段记录米制占地、眼高、路径和场景统计。
4. 相机眼高 1.55 m，水平碰撞半径 0.26 m。入口门、窗和墙面为封闭边界，家具按轴对齐矩形避让，地毯可通行。只检查家具组占地与导航空间，不计算软垫接缝、散件受力、人体姿态或通用室内物理。无楼梯、跨房移动或自由户型导入。
5. 检查模型、入口、近景、触墙和回程。发布视频前核实 report.video.audit 与实际画面。浏览器渲染性能须单独测量，不能用编码帧率推断设备表现。
