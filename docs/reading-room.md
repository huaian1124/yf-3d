# 午后书房验收

## 场景与路线

[阅读室输入](../examples/reading-room.json) 为 6.6 × 6.4 × 3.3 米单间。Bob 1.0.2 生成 391 个网格和 23,712 个三角形。GLB 经 Khronos glTF Validator 检查，0 错误、0 警告。由入口走到茶几左侧，眼高 1.55 米。自动路线预留 0.26 米水平碰撞半径，按矩形占地复核五组家具。已验证最小和最大支持尺寸，冲突的固定位置会被拒绝。

## 性能对照

在 Windows、RTX 4060 Laptop GPU、ANGLE D3D11、Playwright 无头 Chromium、离线 1920×1080 下运行。加载后按同一条自动路线行走，预热 0.7 秒，测量随后 5 秒的 requestAnimationFrame 回调间隔。每组独立打开页面。绘制调用为采样结束时的 Three.js renderer.info.render.calls 快照，含当帧阴影绘制，随可见范围变化。

| 模式 | 绘制调用快照 | 5 秒回调数 | 平均回调频率 | 95 分位间隔 | 超过 17 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| #baseline，独立网格和每帧阴影 | 621 | 1200 | 239.8 Hz | 4.4 ms | 0 |
| 默认，同材质合批和静态阴影复用 | 35 | 1200 | 240.0 Hz | 4.4 ms | 0 |

两组都接近本机回调上限。绘制调用减少约 94%，本轮平均回调频率接近。回调间隔不等于 GPU 耗时，不能证明实体显示器、其他设备或手机上的帧率。网页停在静止画面时不重绘。移动端仅在 390×844 触控模拟中检查前进与回到入口。

解压样例后在源码根目录复测，最后一个参数替换为实际路径。

~~~powershell
py -3 -X utf8 tests/check_room.py --page gallery/reading-room/viewer.html
~~~

## 视频与图像

- motion.mp4 是 WebGL 画面，使用 NVENC 编码。解码 480 帧，H.264、1920×1080、60 FPS、8 秒。逐帧时间戳符合 1/60 秒间隔，解码帧校验值均不同。未标记突跳、闪光或重复帧。
- render.png 是 Bob 原生 56 采样，rtx.png 是 Vulkan RTX 128 采样与 OptiX 降噪。两次导出 GLB 的 SHA-256 一致。网页采用实时光照，木纹和织物纹理由程序生成，室外山脊是简化的多层几何背景。
- 已测 WASD 移动、靠近茶几、入口墙面阻挡、拖动、暂停、返回入口和布局拒绝。碰撞范围是室内边界和家具组的平面包围盒。未测试建筑规范、家具内部装配或 UE 导入。

## 制作参考

借鉴 [Insomniac 的程序化城市制作分享](https://www.gdcvault.com/play/1025765/Procedurally-Crafting-Manhattan-for-Marvel) 中关于自动生成与人工调整的讨论，优先保留手动固定的家具位置。结合 [夜之城照明分享](https://www.gdcvault.com/play/1027959/Advanced-Graphics-Summit-Cyberpunk-2077) 的灯光成本问题，将灯罩发光、局部照明与太阳投影分开处理。参考 [Epic 静态网格实例说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-static-mesh-component-in-unreal-engine) 对重复绘制成本的分析。本例在 Three.js 中按材质合并静态几何，交付的 GLB 保留独立网格。
