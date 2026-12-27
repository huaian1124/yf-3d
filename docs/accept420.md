# v4.20.0 安装验收与作品索引

[技能包](https://github.com/huaian1124/yf-3d/releases/download/v4.20.0/yf-3d-v4.20.0.zip) 解压后，在 yf-3d 文件夹用 PowerShell 执行。需要 Bob 和 Python。完整测试还需装配和视频依赖。

~~~powershell
bob version
bob spec
py -3 -X utf8 scripts/selftest.py
py -3 -X utf8 scripts/selftest.py --full
~~~

自检会新建临时工作区。基础模式构建 4 个零件，检查 GLB 与离线页，使用 layout.json 重建并核对模型哈希。完整模式追加严格装配及 320 × 240、120 FPS、0.5 秒短片，核对解码的 60 帧和原始帧清理。运行结束后不保留自检项目。样例包内附验收说明，正式作品使用下方链接。

| 需要完成的工作 | 示例或验收 |
| --- | --- |
| 从零建模、修改组件 | [排布](layout410.md) · [路径与接头](../skills/yf-3d/references/plan.md) |
| 盖板和柜门运动 | [全行程视频](https://github.com/huaian1124/yf-3d/releases/download/v4.12.0/Hinges-1080p120.mp4) |
| 参考图标定与材质 | [尺寸复测](../skills/yf-3d/references/profiles.md) · [阅读椅](https://github.com/huaian1124/yf-3d/releases/tag/v4.14.0) |
| UE 湖屋与大场景 | [晴天漫游](https://github.com/huaian1124/yf-3d/releases/download/v4.15.0/Lake-1080p120.mp4) · [分区实测](instances416.md) |
| 人物与植物静态组合 | [沙盘资产包](https://github.com/huaian1124/yf-3d/releases/tag/v4.17.0) |
| 局部闪动 | [帧号与测量方法](../skills/yf-3d/references/flicker.md) |
| UE 独立项目 | [产品棚拍与源稿](https://github.com/huaian1124/yf-3d/releases/tag/v4.19.0) |

上述作品沿用各阶段验收结果。独立安装复测在同一台 Windows 机器上用新解压目录执行，沿用已有 Python、Bob、浏览器和渲染依赖。UE 项目通过读取已完成的真实导入、重开与拍摄记录复核。没有在全新操作系统上重新安装依赖。晴天 UE 小件合批为可选实验，侧岸远景色差和局部闪动仍须按场景复测。
