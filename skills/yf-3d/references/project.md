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
