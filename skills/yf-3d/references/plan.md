# 毫米制装配计划

用 JSON 表达产品的形状、尺寸、材料和父子关系。文件只含 parts 和可选的 studio，最多 256 组。下面是一个带金属表圈的桌面仪表。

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
- 例如 `--edit "body.size=[112,55,86]" --edit "button.offset=[30,0]"`。支持修改 size、offset、material 和 bevel。尺寸修改会重建并移动依赖件。仅纯色改纯色的 RTX 修改可加 --reuse 指向生成该计划的原交付目录，要求宽高比不变。
- 检查包围盒只保证名义尺寸与轴对齐面的位置。圆面、斜面和镂空面可能悬空，兄弟件可能互穿。工程用途需另做公差与干涉审查。冲突字段、非法尺寸、未知形状、越界偏移和依赖环会拒绝构建。

## 读取审图记录

report.json 的 repairs 和 edits 分别记录倒角修正和用户修改。proof 逐轮记录小样文件、主体投影框、留白、占比和投影区亮度。images 中的 subject 是成片复检。edge、offscreen、near_plane、small 触发重新取景，dark、bright 触发调整曝光。相机修正只作用于 RTX 图片，原 GLB 和脚本保持原镜头。允许创意裁切时可改用已导出的 source.pipe 并省略 --proof。
