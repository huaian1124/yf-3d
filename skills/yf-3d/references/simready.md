# 按需使用 NVIDIA SimReady Assets

固定索引来自 [NVIDIA 的 Hugging Face 数据集](https://huggingface.co/datasets/nvidia/simready-assets/tree/c87614185fef57102b9c9dc1d44b5fa7a2a5d844)。共 3,285 个目录。目录内的名字按原样保留，中文仅支持常用词映射。检索和目录页可离线使用，plan、首次 fetch 需要访问 Hugging Face。目录存在不代表任意模型都能无损转换。

## 在技能目录操作

若配置过 yf-3d 渲染运行库，默认在其目录下使用 simready/packages，否则使用用户主目录下的 yf-3d/simready/packages。下列路径为示例，可用 --library 指定实际的 D 盘路径。

~~~powershell
$lib = "D:/Tools/yf-3d/simready/packages"
$models = "D:/Tools/yf-3d/simready/library"
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$id = "dishware_teaPot_taiwaneseTeaSet_a01"
py -3 -X utf8 scripts/simready.py find 茶具
py -3 -X utf8 scripts/simready.py find "teaPot taiwanese"
py -3 -X utf8 scripts/simready.py plan $id
py -3 -X utf8 scripts/simready.py fetch $id --library $lib
py -3 -X utf8 scripts/simready.py check $id --library $lib
py -3 -X utf8 scripts/simready.py convert $id --library $lib --blender $bl --out "$models/$id" --size 1024
py -3 -X utf8 scripts/simready.py catalog D:/Tools/yf-3d/simready/browse.html --library $lib
~~~

- find 支持英文片段和空格分隔的组合条件，如“花瓶”“兰花”“家具”“food produce”。多个词必须同时命中。catalog 在原包目录的同级 library 中查找已转换的模型，显示缩略图时使用模型目录中的可选 preview.jpg。新增资产后用新的 HTML 文件名重建目录，原页是生成时的快照。获取命令按钮提供 Windows 默认安装路径示例。
- plan 只取清单与许可，bytes 是物料清单内所有文件的逻辑字节数，unique_bytes 为包内按内容去重后的字节数，不含传输协议和包元数据。fetch 默认单包上限 300 MiB，按逻辑大小检查，可用 --max-mib 显式设置。重复文件优先硬链接，原包只读使用。已存在的包重新验收，不静默覆盖损坏文件。保留成套 USD、MDL、纹理、物理变体及清单所需元数据。不要仅取单独的 USD 文件。
- convert 在新目录输出 asset.blend、model.glb、viewer.html、geometry.json、report.json、CREDITS.txt 和 LICENSE.txt。已验证 Blender 5.3.1 内置 USD 和 glTF 插件。运行贴图最长边可选 512、1024、2048、4096，默认 1024，不放大小图。母版在 packages 内。保持真实尺度，核对 USD 和 GLB 的轴对齐尺寸、可见网格数、主 UV 和材质连接。原有物理质量仅作来源记录。
- 面向静态可见网格和 USD Preview Surface。排除 guide、proxy、动画与仿真。多入口、纯 MDL、无 UV 或未支持的材质结构请转人工检查，物理验证必须回原始 USD 在对应仿真环境进行。贴图尺寸下降不会减少三角面。高面数室内物件先做性能测试。整合到建筑前检查摆放和碰撞，别将原始仿真代理当作可见壳体。

## 与 Bob 场景合并

从仓库根目录运行。先用 room_kit.py 获取已校验的基础贴图，并将 examples/simready-tea-maps.json 放到同一素材目录。在该示例上使用已配置的 Vulkan RTX 流程，已有 Bob 模型可从第三步开始。

~~~powershell
$s = "skills/yf-3d/scripts"
$kit = "D:/Tools/yf-3d/lodge"
py -3 -X utf8 "$s/room_kit.py" $kit
Copy-Item examples/simready-tea-maps.json $kit
py -3 -X utf8 "$s/render.py" examples/simready-tea.pipe D:/Projects/TeaBase --rtx --pbr "$kit/simready-tea-maps.json" --size 640 360 --spp 5
$items = Get-Content examples/simready-tea.json -Raw | ConvertFrom-Json
foreach ($id in ($items.asset | Sort-Object -Unique)) {
    py -3 -X utf8 "$s/simready.py" fetch $id --library $lib
    if ($LASTEXITCODE) { throw $id }
    if (!(Test-Path "$models/$id")) {
        py -3 -X utf8 "$s/simready.py" convert $id --library $lib --out "$models/$id" --blender $bl
        if ($LASTEXITCODE) { throw $id }
    }
}
py -3 -X utf8 "$s/simready_scene.py" D:/Projects/TeaBase examples/simready-tea.json $models D:/Projects/TeaScene
py -3 -X utf8 "$s/ue_stage.py" D:/Projects/TeaScene D:/Projects/TeaStudio --studio --editor "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
~~~

清单的 name 为唯一短标识，asset 使用完整目录名。at_mm 是整件底面中心的 Bob 坐标，毫米制，Z 向上。yaw 是绕竖轴的角度。保留原件大小，重复的资产只增加实例。合并工程独立输出。普通静态模型可用 viewer.html 查看，湖屋在提供 HDR 时也生成网页漫游。仅对指定的落地物件添加平面阻挡。

## 授权与来源

资产和目录名称来自 NVIDIA，原始许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，许可原文在 assets/SIMREADY-LICENSE.txt。分发时随作品保留作者、来源链接、许可链接、修改说明和随包原有声明。品牌、人物等其他权利另行核实。代码许可不改变外部素材的许可。公开版本不包含本机 Blender 工作文件。

## 湖屋摆放与减面

使用 [v5.18.0 软装场景](https://github.com/huaian1124/yf-3d/releases/tag/v5.18.0) 中的 gallery/shore 作为底稿，保留原始 USD、GLB 和 Blender 原网格。以下命令在仓库根目录运行，沿用上文的 $lib 和 $bl，目标为新目录。

~~~powershell
$s = "skills/yf-3d/scripts"
$ed = "D:/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"
$hdr = "D:/Tools/yf-3d/lodge/shudu_lake_8k.hdr"
$models = "D:/Projects/Plants"
$items = Get-Content examples/simready-lake.json -Encoding utf8 -Raw | ConvertFrom-Json
foreach ($item in $items) {
    $id = $item.asset
    $ratio = if ($item.name -eq 'reeds') { '0.50' } else { '0.30' }
    py -3 -X utf8 "$s/simready.py" fetch $id --library $lib
    if ($LASTEXITCODE) { throw $id }
    py -3 -X utf8 "$s/simready.py" convert $id --library $lib --blender $bl --out "$models/$id" --keep-ratio $ratio
    if ($LASTEXITCODE) { throw $id }
}
py -3 -X utf8 "$s/simready_scene.py" D:/Projects/gallery/shore examples/simready-lake.json $models D:/Projects/Garden --hdr $hdr
py -3 -X utf8 "$s/ue_stage.py" D:/Projects/Garden D:/Projects/GardenSource --editor $ed --hdr $hdr
py -3 -X utf8 "$s/ue_realtime.py" D:/Projects/GardenSource D:/Projects/GardenWalk --editor $ed --lit-glass
py -3 -X utf8 "$s/ue_realtime.py" D:/Projects/GardenWalk D:/Projects/GardenViews --editor $ed --plant-views
~~~

- --keep-ratio 是目标保留比例，范围为大于 0 且不超过 1，默认 1 不减面。Blender 中保留可调整的 Decimate 修改器，导出静态模型时应用。实际三角面数看 report.json。这是独立的减面模型，不会在游戏运行时切换精度。
- 先检查正面、侧面和俯视的轮廓，再检查枝叶和透明贴图。不要把相同保留比例套到所有资产。若三轴尺寸、主 UV、材质或近景不可接受，提高比例后重新转换。
- block_walk 为 true 时，将室内落地物件旋转后的保守平面包围框加入 UE 和网页的漫游阻挡及行走报告。只用于底面高度为 0 的家具，不代替精细物理碰撞。桌上、凳上摆件使用原有支撑物的阻挡。
- view 中 label 为菜单名称，from_mm 是观察位置的平面坐标，height_mm 是目标高度。视点高度沿用房间设置。不可通行的观察位不会加入网页菜单。提供本地 --hdr 时生成独立 viewer.html。拍摄前从 [湖岸栈桥](shore.md) 准备所需 HDR。
- --plant-views 从标准 Walk 创建独立副本，在阅读区、边桌、兰花和玄关复拍六个机位。对照时保持光照和视点相同。大型场景先复查自动路线、门窗与阻挡，再比较行走性能。
