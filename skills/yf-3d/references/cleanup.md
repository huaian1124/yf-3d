# 清理与两版保留

## 视频

- UE 在成片写入后校验解码、分辨率、帧率、时间戳、画面唯一性和异常候选。只有验收通过，才移除本次 Frames 中编号匹配的 lake_*.png。出现重复、突跳、闪帧、缺帧或链接时，保留原始序列。无法仅靠全画面统计排除局部闪动。
- render.py 的 --resume 缓存保留至视频和交付文件落盘。通过验收后只删除当前镜头中 SHA-256 一致的帧和对应校验文件。需要再次编码时用 --resume 配合 --keep-frames。未指定 --resume 的临时工作目录仍随渲染进程退出而清理。
- 不改写源工程、模型、材质和最终视频。旧工程不凭文件名补删原帧，历史迁移应先逐帧比对已验收视频。

## 发布

正式包在 工作目录/vX.Y.Z/release，验证镜像在同级的 verified。GitHub 发布完成后在仓库根目录运行下列验收入口。它只读取远端附件。所有文件比对通过后触发本地轮换。--unreal 可省略，使用时请先关闭对应 UE 工程。

~~~powershell
py -3 -X utf8 tests/verify_release.py D:/Builds/v4.5.0 --unreal D:/Projects
~~~

按数字版本号保留最近两个有有效技能 ZIP 的版本的完整测试环境。每一版的 verified 文件只有和本地 release 同名同哈希才删除。其余版本只清理可从正式 ZIP 完整还原的 unpacked 文件，以及已识别的 UE 测试日志、性能 CSV、本地资产注册表缓存和虚拟纹理缓存。只处理带 .yf-test-version 标记和 YFShore.uproject 的 UE 项目，不扫描全盘。保留项目内容、配置、源模型、备份、测试截图、最终视频、正式包与共享缓存。旧版有自定义文件时目录可能留存。

在技能目录单独预览下一次清理。加 --apply 才会实际执行。

~~~powershell
py -3 -X utf8 scripts/cleanup.py D:/Builds --unreal D:/Projects
~~~
