# v4.10.0 跨项目验收

三个原创示例都是概念模型，尺寸、颜色和材质为设计假设。按 [组件排布](https://github.com/huaian1124/yf-3d/blob/v4.10.0/skills/yf-3d/references/layout.md) 修改计划。把控制器相邻按键的底座、键帽和刻线挂在一起，就能只改一次间距，同时移动三层。

| 示例 | 排布 | 定义 → 零件 | 实体候选对 |
| --- | --- | ---: | ---: |
| rhythm 节奏控制器 | 24 键、旋钮和角螺钉 | 31 → 127 | 126 |
| pavilion 圆形展亭 | 14 根立柱与 16 盏灯 | 16 → 113 | 150 |
| headland 灯塔沙盘 | 树林、码头与浮标 | 19 → 74 | 91 |

在源码根目录配置好 Bob 1.0.2、静物依赖、RTX、Playwright 和 FFmpeg 后运行。使用样例包时把输入换成相应子目录的 layout.json。

~~~powershell
$entry = "skills/yf-3d/scripts/render.py"
foreach ($n in "rhythm","pavilion","headland") {
    py -3 -X utf8 $entry "examples/$n.json" "output/$n" --scene --rtx --web --size 1600 1200 --spp 128 --mp4 --seconds 4 --fps 120 --resume frames
}
py -3 -X utf8 tests/check_layout.py
~~~

- 初稿中旋钮与相邻按键干涉，调整布局后，三个示例均通过 0.05 毫米容差的严格检查和等密度静置重心检查。控制器屏幕倒角自动从 1.4 收至 1.35 毫米。结果不覆盖真实材料密度、活动部件行程或工程结构安全。
- 三个 GLB 经 [Khronos Validator](https://github.com/KhronosGroup/glTF-Validator) 验证均为 0 错误、0 警告。离线 Chromium 实测旋转、尺寸、剖切、拆装和复位。装配使用 [Manifold](https://github.com/elalish/manifold) 做实体运算。
- 静帧使用 Vulkan RTX。视频由 Three.js 逐帧采样，NVENC 编码，每段 480 帧，未检出重复、突变或闪帧候选。合辑直接拼接，两个切点为有意换景，12 秒共 1,440 帧，逐帧解码哈希各异。播放帧率不能推算设备实时帧率。

## 旧湖屋的木纹拉丝

以 v4.8.0 的 cove 输入和本地授权材质包重建，沿用 v4.9.0 的几何基线。1,092 组网格的名称、位置和三角形索引逐组一致。只对平铺材质消除整件公共的整数周期，避免破坏图集和实拍投影。半精度主 UV 误差达到 0.001 个周期就提示复查。

| 输入 | 受检图元 | 告警网格 | 告警木柱 |
| --- | ---: | ---: | ---: |
| v4.7.0 历史参考 | 552 | 239 | 2 |
| v4.8.0 基线 | 554 | 97 | 0 |
| v4.10.0 重建 | 554 | 8 | 0 |

湖面、岸坡、两段栏杆、两块地表、沙发和地毯仍有告警，见样例包 lake-uv.json。仅复核 GLB 和 UE 工程准备，未在 UE 重新拍摄或测帧。旧湖屋仍用于用户机位、反向机位和靠近停下的后续对照。
