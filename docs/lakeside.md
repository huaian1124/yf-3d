# 湖畔书房验收

## 对照与范围

复用 3.4 的 6.6 × 6.4 × 3.3 m 主室、入口相机和五组家具占地，增加深 2.65 m 的玄关。新旧两版的环境光和几何同时变化，画面对照用于整体判断。性能对照单独使用同一个 3.5 页面，#baseline 保留逐件绘制和逐帧阴影，默认模式合并同材质静态几何并在光源或遮挡物变化时更新阴影。

- 几何由 Bob 1.0.2 构建。增强场景 2,718 个网格，104,124 个三角形，Khronos GLB 校验 0 错误、0 警告。共享 15 张材质贴图和 3 幅版画，环境图独立供网页与光追渲染使用。
- RTX 静帧为 2560 × 1440、192 采样、OptiX 降噪。网页使用 WebGL 2、GTAO 屏幕空间环境遮蔽、多重采样和 SMAA。窗外枝叶是几何体，远处山水为环境图，不能走出窗外。
- WebGL 漫游视频用 NVENC 编码为 H.264，1920 × 1080、10 秒、60 FPS。实解 600 帧，逐帧时间戳符合 1/60 秒间隔，解码帧校验值均不同。未检出重复、突跳或闪烁候选。
- 离线页面实测开门进入玄关、关门阻挡、推拉窗、百叶帘、时间滑块、昼夜循环、暂停和复位。增强模式未做实体手机验证。相机和家具采用平面范围碰撞，未做通用物理模拟或 UE 导入。

## 性能测量

Windows，RTX 4060 Laptop GPU，ANGLE D3D11，离线无头 Chromium，1920 × 1080。每次采样 5 秒。以下为测试脚本最后一轮浏览器回调统计，绘制次数为终点附近的单帧快照，随视野变化。

| 模式 | 平均回调频率 | 95 分位间隔 | 绘制调用 |
| --- | ---: | ---: | ---: |
| #baseline | 22.4 Hz | 54.3 ms | 5,686 |
| 默认 | 232.0 Hz | 4.4 ms | 132 |

额外用同步 readPixels 每帧读回一个像素，在运动过程中以完成读回的时间计数。两轮的固定日光测试分别为 161.7 和 136.1 帧/秒，超过 17 ms 的帧间隔分别为 1 和 2 个。昼夜循环分别为 150.7 和 129.1 帧/秒，均未记录超过 17 ms 的间隔。每轮约覆盖循环中的 2.5 个模拟小时。结果只代表本机短时采样，不等于显示器刷新率或其他设备的稳定帧率。

复测命令在仓库根目录执行，路径替换为本地缓存和对应的交付网页。

~~~powershell
py -3 -X utf8 tests/check_room.py --kit D:/Tools/yf-3d/lodge --page lakeside/viewer.html
~~~

## 制作参考

[Guerrilla 的环境布置分享](https://www.guerrilla-games.com/read/gpu-based-procedural-placement-in-horizon-zero-dawn) 启发了窗外植物按固定种子分层布置。[夜之城照明分享](https://www.gdcvault.com/play/1027959/Advanced-Graphics-Summit-Cyberpunk-2077) 提供光源成本的设计参考，本例区分可见灯罩、补光与太阳阴影。[Epic 物理材质文档](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine) 用于核对表面参数。没有提取或复刻游戏资产。
