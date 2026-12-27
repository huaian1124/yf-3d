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
4. 默认严格检查实体穿插、父子间隙和支撑面接触。用 --assembly report 可先查看问题。支撑件与底部零件最近距离不能证明重心稳定。检查 report.json 中 project 的最终变换、edits、repairs 和 assembly。保留 project.json、source.pipe、模型、贴图和最终成片。外部贴图与运动配置须单独保存。
