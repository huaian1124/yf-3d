# GitHub 和 Gitee 的实时场景优化参考

以 UE 5.9 湖岸雨景为验证场景。按问题对照仓库、源码位置、许可证和实际接入结果。没有把外部项目的着色器、模型或二进制打入技能。不同引擎的渲染顺序和输入不同，移植前先查当前版本的材质接口。文件指纹为本次读取的源文件 Git blob 前缀。

## 透明、时域抗锯齿与反光

| 来源与核查点 | 采用与取舍 |
| --- | --- |
| Gitee [Kuen/TAA_Unity_URP 的 TAAPass.cs](https://gitee.com/lilblack/TAA_Unity_URP/blob/master/Runtime/TAAPass.cs) 和 [TAA.shader](https://gitee.com/lilblack/TAA_Unity_URP/blob/master/Shader/TAA.shader)，MIT，5ded3a5893、6983e571c3 | 查看合成时机、历史帧重投影和邻域限幅。UE 玻璃、水珠和雨丝改到景深前合成，使用引擎原生 TAA。保留原生分辨率。 |
| GitHub [Playdead temporal](https://github.com/playdeadgames/temporal/blob/master/Assets/Shaders/TemporalReprojection.shader)，MIT，533a05d81d | 参考速度缓冲和遮挡处理的思路。雨滴在材质内部移动，不能直接拿玻璃网格速度代表每一滴雨。未替换 UE 的时域算法。 |
| GitHub [RainyGlassShader](https://github.com/toadstorm/RainyGlassShader)，LGPL-2.1 | 参考雨滴与流痕分层、昂贵屏幕抓取的取舍。仍用程序材质，对亚像素水滴和雨丝按像素覆盖率衰减，不使用额外全屏拷贝。 |
| GitHub [Filament 材质说明](https://github.com/google/filament/blob/main/docs/Materials.md.html)，Apache-2.0，3d2fc63645 | 借鉴镜面抗锯齿与方差上限。在湿板像素中用法线的两个屏幕导数调整粗糙度，限制高光扩展，缩小远处涟漪振幅。 |
| Gitee [3d-game-shaders-for-beginners](https://gitee.com/fxgamelzq/3d-game-shaders-for-beginners)，BSD-3-Clause | 对照屏幕空间反射、粗糙度和反射模糊。继续用 UE 的反射管线，避免叠加第二套屏幕空间反射。 |

## 岸线过渡

[GitHub Crest 浅水与岸线说明](https://github.com/wave-harmonic/crest/blob/master/docs/user/shallows-and-shorelines.rst) 讨论水深与近岸波浪。4.9 采用 UE 自带的最近表面距离做局部过渡，避免引入另一套水体引擎。最近表面距离包含侧向距离，不应解释为实测水深。参考 [Gitee 着色器优化资料](https://gitee.com/movie0312/reshade-shaders/wikis) 的过渡函数和取样讨论，按像素宽度与距离衰减远处高频纹路。未复制第三方脚本或着色器。

## 中景、植被与运行成本

| 来源与核查点 | 采用与取舍 |
| --- | --- |
| GitHub [Terrain3D 实例管理](https://github.com/TokisanGames/Terrain3D/blob/main/src/terrain_3d_instancer.cpp)，MIT，b26b622174 | 同类实例引用同一网格，分组处理阴影。本场景增加两个岩礁群，仅增加 30 个节点，独立网格数量保持不变。没有引入地形插件。 |
| Gitee [ColinLeung 植被剔除示例镜像](https://gitee.com/mirrors_ColinLeung-NiloCat/UnityURP-MobileDrawMeshInstancedIndirectExample/blob/master/Assets/URPMobileGrassInstancedIndirectDemo/InstancedIndirectGrass/Core/CullingCompute.compute)，MIT，5add8b8929 | 参考视锥和可见距离预算。固定路线只简化远礁两株松树的针叶投影，保留岩石与树干投影。不引入自定义计算剔除，也不让礁石在主视野距离内突然消失。 |
| GitHub [PresentMon](https://github.com/GameTechDev/PresentMon)，MIT | 区分游戏帧间隔与屏幕实际呈现。本轮采集 UE CSV Profiler。未进行显示器呈现或输入延迟测量。 |

## 验收、复现与保留

| 来源与核查点 | 采用与取舍 |
| --- | --- |
| GitHub [OpenCV 双向光流示例](https://github.com/opencv/opencv/blob/4.x/samples/python/lk_track.py)，Apache-2.0，97a8c40241 | 新增 tests/check_motion.py，用双向 Lucas–Kanade 跟踪角点，排除回程误差较大的样本。避免仅凭固定像素的变化判断闪烁。 |
| GitHub [Netflix VMAF 时域特征](https://github.com/Netflix/vmaf/blob/master/resource/doc/features.md)，[项目许可证](https://github.com/Netflix/vmaf/blob/master/LICENSE)，4f12f8d7e4 | 参考相邻帧差的局限，结合三帧极值和局部运动。这里的数值是诊断指标，不是 VMAF 分数。 |
| GitHub [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator)，Apache-2.0 | 运行仓库已有的 tests/validate.mjs 检查 GLB，另测植物支撑、UE 关卡重开、碰撞与帧率。 |
| GitHub [upload-artifact](https://github.com/actions/upload-artifact/blob/main/action.yml)，MIT，7cb4d1e81d | 对照按天保留的思路，本机沿用按成功发布版本保留最近两版的规则和哈希核对，不增加定时删除任务。 |

## 后续使用

1. 定位异常发生的位置和速度，固定机位与路径。先测试单项改动，再验证完整组合。
2. 在 Gitee 和 GitHub 上核对实际代码与授权，镜像和上游按同一技术来源看待。记录没有接入的项目和原因。
3. 同时报告局部波动、跟踪点变化、原生分辨率下的实际帧时，以及成片的解码结果。凡是尚未测量的性能推断都要单列。
