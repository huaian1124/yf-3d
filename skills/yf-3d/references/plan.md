# 毫米制装配计划

用 JSON 表达产品的形状、尺寸、材料和父子关系。文件只含 parts 和可选的 studio，使用 [repeat 排布](layout.md) 时展开后最多 256 件。下面是一个带金属表圈的桌面仪表。

~~~json
{
  "studio": "industrial",
  "parts": {
    "body": {"shape":"box","size":[100,55,86],"bevel":6,"material":"#275E73"},
    "rim_a": {"shape":"ring","size":[72,60,5],"parent":"body","face":"front","material":"gold"},
    "face_a": {"shape":"cylinder","size":[60,4],"parent":"body","face":"front","material":"abs"},
    "button": {"shape":"cylinder","size":[15,6],"parent":"body","offset":[28,0],"material":"matte"}
  }
}
~~~

- 零件名为小写英文开头的字母、数字或下划线，最长 48 字符。避开 Bob 关键字、内置函数和倒角选择器。material 从 [预设](../assets/materials.json) 选择或用 #RRGGBB。
- size 单位为毫米。box 取 XYZ 三边，cylinder 取直径、高，sphere 取直径，ring 取外径、内径、高，cone 取底径、顶径、高。正尺寸至少 0.05 毫米。盒子与圆柱的 bevel 上限设为最小尺寸的 45%，超出则收小并写入报告。
- Z 朝上，正面朝负 Y。无 parent 的根件底部位于 Z=0。子件按父件包围盒的面放置。face 默认为 top。top、bottom 的 offset 是 [X,Y]，front、back 是 [X,Z]，left、right 是 [Y,Z]。偏移相对父件中心，正负按世界轴。圆柱、环、圆台沿安装面的外法线延伸，盒子保持世界轴方向。
- 例如 `--edit "body.size=[112,55,86]" --edit "button.offset=[30,0]"`。支持修改 size、offset、material、bevel、holes、teeth、angle 和 repeat。尺寸修改会重建并移动依赖件。仅纯色改纯色的 RTX 修改可加 --reuse 指向生成该计划的原交付目录，要求宽高比不变。
- 检查包围盒只保证名义尺寸与轴对齐面的位置。圆面、斜面和镂空面可能悬空，兄弟件可能互穿。工程用途需另做公差与干涉审查。冲突字段、非法尺寸、未知形状、越界偏移和依赖环会拒绝构建。

实拍器物、多件静置与承托关系检查见 [实拍静物组合](scene.md)。

## 电子与机械外观

- ellipsoid 的 size 为 XYZ 三轴直径。box 支持 holes，每项为 [第一坐标, 第二坐标, 直径]，单位毫米，相对零件中心。hole_axis 默认为 z，对应 XY 平面。选 x 时用 YZ，选 y 时用 XZ。孔不得重叠或越过倒角。程序用 Bob 完整精度报告核对实际通孔数量。
- gear 的 size 为 [齿顶圆直径, 厚度, 轴孔直径]，teeth 为 12 到 160 的 4 的倍数，angle 为初始角度。固定 Z 轴。模数等于齿顶圆直径除以（齿数 + 2）。附加圆孔须避开齿根和轴孔。角度改变后复核中心距、相位与相邻构件。
- 摄影机和静态装配检查基于实际包围盒。改宽度会整体缩放，包括接插件、孔径和引脚间距。具体型号必须用数据手册复核。PCB、电源模块和开发板只作三维外观，不包含真实原理图、布线规则或电气安全验证。
- 预设关键词取默认外形。颜色、宽度、摄影棚可组合，例如“深蓝开发板，宽94毫米，科技棚”。不认识的属性要转 JSON 或 Bob 脚本，不能直接忽略。

## 读取审图记录

report.json 的 repairs 和 edits 分别记录倒角修正和用户修改。proof 逐轮记录小样文件、主体投影框、留白、占比和投影区亮度。images 中的 subject 是成片复检。edge、offscreen、near_plane、small 触发重新取景，dark、bright 触发调整曝光。相机修正只作用于 RTX 图片，原 GLB 和脚本保持原镜头。允许创意裁切时可改用已导出的 source.pipe 并省略 --proof。

## 路径扫掠

将以下内容存为 handle.json，运行 `py -3 -X utf8 scripts/render.py handle.json out --assembly strict --web`。按实物直径、接头中心和弯曲半径修改，换路径可用 `--edit` 修改 path、bend。

~~~json
{"parts":{
  "base":{"shape":"box","size":[160,50,10],"material":"wood"},
  "handle":{"shape":"sweep","size":[12],"material":"steel","path":[[-60,0,10],[-60,0,65],[60,0,65],[60,0,10]],"bend":25,"contacts":["base"]}
}}
~~~

- path 为世界坐标的开放中心线，2–64 个 XYZ 毫米点。起止点是端面中心。可加 XY offset 和 repeat，不依附 parent，也不能作为其他零件的安装面。
- size 用 [直径] 表示圆管实心外形，用 [宽,高] 扫掠矩形。起始朝向由 Bob 决定，沿线平行传输。两点为直段。折线必须指定统一的 bend，半径大于截面外接半径，邻接弯头间留出直段。程序以不超过 5 度的步长逼近相切圆弧。
- contacts 使用实际展开后的零件名，启用 --assembly strict 或 report。检测对象之间最近距离和相交体积，不区分同一对象上的不同接点。还要检查端面方向、接触面积及路径自交。report.json 的 sweeps 给出离散中心线长度和截面。静置重心只适用于独立站立的零件，悬挂线缆用装配检查。
