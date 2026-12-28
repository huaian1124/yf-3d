# 组合工程

把一份设计放到多个位置，或把旧产品组合进新场景。需要 Bob、Python、numpy 和 manifold3d。CLI 只识别内置品类短句。助手要把其他需求拆成毫米制计划。下例保存为 set.json。

~~~json
{
  "studio":"soft",
  "models":{
    "base":{"parts":{"top":{"shape":"box","size":[520,180,18],"material":"wood","bevel":5}}},
    "speaker":{"brief":"墨绿双单元音箱 宽190毫米"}
  },
  "objects":{
    "table":{"model":"base"},
    "left":{"model":"speaker","on":"table.top","xy_mm":[-130,0],"yaw":-10},
    "right":{"model":"speaker","on":"table.top","xy_mm":[130,0],"yaw":10}
  }
}
~~~

在技能根目录执行，输出必须使用新目录。

~~~powershell
py -3 -X utf8 scripts/render.py set.json first --project --web
py -3 -X utf8 scripts/render.py first/project.json second --project --edit "right.body.material=#b54c28" --edit "table.yaw=15" --web
~~~

1. models 中每项是 [零件计划](plan.md)、`{"file":"rhythm.json"}` 形式的工程内 JSON/TXT 相对路径，或内置 brief。支持 [组件排布](layout.md) 和扫掠。交付时将原型写入 project.json，外部计划后续修改不会回写到快照。独立的 .pipe、OBJ/STL、实拍照片和漫游地图继续使用各自入口。
2. objects 每项 model 指向一个原型。无 on 时按物件最低点落地，xy_mm 相对世界原点。on 指向另一物件的水平盒体顶面，用其中心、方向和缩放为局部坐标系。xy_mm 平移原型局部原点，yaw 为绕 Z 轴旋转的度数，scale 为正比例。移动、旋转、缩放底座时子物件自动跟随。
3. edits 使用原型中的零件名，如 `["body.material=#b54c28"]`。命令行 --edit 以物件名开头。编辑共享原型会影响所有引用，单物件调整只影响该实例。展开后总数最多 512 件。导出名为 物件名__零件名，例如 right__body，供贴图、镜头和关节配置引用。
4. 默认严格检查实体穿插、父子间隙和支撑面接触。用 --assembly report 可先查看问题。支撑件与底部零件最近距离不能证明重心稳定。检查 report.json 中 project 的最终变换、edits、repairs 和 assembly。保留 project.json、source.pipe、模型、贴图和最终成片。交付 project.json 时保留同级 maps 目录和 rig.json（如有）。

## 将贴图一起交付

工程内可以增加顶层 pbr 字段，也可以首次构建时传入 --pbr 文件。两者只用一个。下例为单独的贴图配置，搭配上面的 table 物件。

~~~json
{"table__top":{"base":"wood.jpg","normal":"wood_gl.jpg","arm":"wood_arm.jpg","tile_mm":[840,460],"u_axis":"x","space":"object"}}
~~~

图片位置相对于配置所在目录，须使用其下的 PNG/JPEG 文件。space 默认 world，保持原来的世界坐标投影。设为 object 时，以实例原点和最终朝向计算纹理，父物件旋转时材质方向跟随，缩放仍按实物毫米间距铺贴。多面曲线的投影交界处仍可能出现接缝。参数见 [贴图通道](quality.md)。

交付时将实际使用的 RGB 或灰度通道转为 PNG，按内容哈希命名，写入 maps/，并将引用放进 project.json。可见图案仍可能含有私人内容。保留原始图片和许可文件，发布前另查授权。只复用 source.pipe 不含贴图设置。Bob 原生静帧只使用基础材质，带贴图静帧加 --rtx，网页、GLB 和 Three.js 视频直接显示贴图。

## 在离线网页里调整布局

1. 组合工程加 --web，打开 viewer.html。页面内包含模型和工程清单。点击一个零件或选择物件名，查看它的支撑件。X、Y 为相对支撑件的毫米坐标，旋转为角度。移动支撑台时其上物件跟随。原始轴对齐尺寸供参考。
2. 用“还原此物件”撤销当前项，用“复位”清空所有预览改动。修改超出相机范围时先缩小查看。页面不做碰撞检查。改色、剖切、拆装和灯光仍是预览功能。
3. “导出布局”下载 layout-edit.json，仅保存位置和朝向。放到原 project.json 同级以便继续使用 maps 文件夹。用 `py -3 -X utf8 scripts/render.py layout-edit.json revised --project --web` 重新验收。外部 rig 的世界支点和世界空间纹理在重建后需按新位置复核。保留原工程，避免覆盖已有文件。

## 在同一场景中拍摄特写

使用 --project 和 --rtx。每个 --closeup 指定物件名或完整零件名。以下命令配合 v5.4 样例包，在技能目录执行，路径改成实际解压位置。

~~~powershell
py -3 -X utf8 scripts/render.py session/project.json near --project --rtx --angle 10 --closeup keys --closeup west --closeup keys__coralpad_003
py -3 -X utf8 scripts/render.py tea/project.json tabletop --project --rtx --closeup dish --closeup first --closeup journal
~~~

- 输出 render.png 和按指定顺序排列的 detail-01.png 等特写。使用主图的方向、曝光和场景，依据实际网格顶点重新计算机位和视角。保留遮挡、地面和反射，主模型文件不变。除 tour 导览外，额外图片只影响静帧。
- report.json 的 images 保存 closeup、camera 和 subject。相机使用 GLB 坐标，yfov 单位为弧度。fill 是投影包围盒宽高占画幅比例的较大值，visible 是稀疏深度采样下的可见比例。过暗、过亮、裁切、主体过小或可见比例低于 55% 时停止交付，换 --angle 或调整摆放再试。
- 可见性按不透明三角面估算。透过玻璃观察、反射、极细结构及内部几何需人工看图。自动检测不能证明外观真实。

## 特写导览

从全景依次移到各个目标，再回到全景。适用于静态产品、陈列和小场景。需要已配置的 RTX 静帧环境。先看特写确认可见性，再用短片检查转场途中是否有遮挡。以桌面组合为例，在技能目录执行下列命令，替换输入路径。

~~~powershell
py -3 -X utf8 scripts/render.py session/project.json tour-out --project --web --mp4 --shot tour --angle 10 --closeup west --closeup keys --closeup keys__coralpad_003 --seconds 8 --fps 120 --resume frames
~~~

- 自动启用 RTX 主图和特写。默认视频用 Three.js，改用 --quality cinematic 可离线逐帧追踪。两者使用相同相机轨迹，光照材质表现会有差别。镜头按输入顺序去重，每段默认两秒，总时长最多 60 秒。
- 相机平移和变焦同时进行。取景宽度按比例变化，微距时降低平移速度。主图与特写均以实际通过验收的机位为准，较窄的输出画幅会自动扩大垂直视场。tour.json 按帧记录 GLB 空间的相机 XYZ（米）和垂直视场角（弧度），rotation 为共同的四元数。stops 的 frame 从 0 开始。
- 打开 viewer.html 点击“特写导览”可循环播放。改动布局后导览暂停，复位可再次播放。保存新布局后重新生成，防止拍到原位置。导览的运行帧率受设备性能限制。

## 书脊装帧

卧室、书房、展柜等静态场景可在组合工程的顶层 pbr 中使用 `"book1__volume":{"binding":1}`。数字 1–24 对应一张图集中的不同书脊，编号与虚构标题仅作场景装饰。输入零件应为立放的薄书脊，X 为宽度、Y 为厚度、Z 朝上，文字在负 Y 面。用背面的纸芯与封皮遮住书脊背面。模板见源码 examples/library.json。

程序使用 Pillow 和 numpy 生成 2048×1920 的 8 列 3 行图集。系统有微软雅黑粗体时渲染中文，无相应字体时使用卷号。快照将图集保存到 maps/，另一台机器重建时无需原始字体。保留项目附带的 base，或移除后按本机字体重新生成。书脊共用漫反射贴图，无单独悬浮金属文字。

~~~powershell
py -3 -X utf8 scripts/render.py library/project.json result --project --rtx --web --angle 14 --closeup book20 --closeup lamp --mp4 --shot tour --fps 120
~~~

近处复核字向与装帧边缘，远处检查缩小过滤。细字会增加局部高对比度特征，静帧与移动画面须分开验收。旧版房间重新生成 GLB 才会使用新书脊，既有 UE 项目不会被自动改写。
