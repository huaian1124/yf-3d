"""为 UE 湖岸生成有方向的波纹和按世界位置变化的植被材质。"""

import unreal as u

lib = u.MaterialEditingLibrary
prop = u.MaterialProperty


def animated_material(source, water):
    name = "YF_" + source.get_name()
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
        name, "/Game/Weather", u.Material, u.MaterialFactoryNew()
    )
    if not mat:
        raise RuntimeError("创建材质失败 " + name)

    def node(kind, **params):
        obj = lib.create_material_expression(mat, getattr(u, "MaterialExpression" + kind))
        for key, value in params.items():
            obj.set_editor_property(key, value)
        return obj

    def link(src, dst, port, output=""):
        if not lib.connect_material_expressions(src, output, dst, port):
            raise RuntimeError(f"材质输入错误 {src.get_name()} {dst.get_name()} {port}")

    def output(src, slot, channel=""):
        if not lib.connect_material_property(src, channel, getattr(prop, "MP_" + slot)):
            raise RuntimeError("材质输出错误 " + slot)

    def scalar(v):
        return node("Constant", r=v)

    def color(r, g, b):
        return node("Constant3Vector", constant=u.LinearColor(r, g, b, 1))

    def op(kind, a, b):
        expr = node(kind)
        link(a, expr, "A")
        link(b, expr, "B")
        return expr

    textures = {
        str(p.parameter_info.name): p.parameter_value
        for p in source.get_editor_property("texture_parameter_values")
    }
    u.log("YF material " + name + " " + str(list(textures)))
    normal = textures.get("NormalTexture")
    if water:
        if normal is None:
            raise RuntimeError("缺少水面法线")
        uv = node("TextureCoordinate")
        waves = []
        for scale, sx, sy in [(1, 0.014, 0.006), (2.7, -0.008, 0.017)]:
            pan = node("Panner", speed_x=sx, speed_y=sy)
            link(op("Multiply", uv, scalar(scale)), pan, "Coordinate")
            tex = node(
                "TextureSample", texture=normal, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL
            )
            link(pan, tex, "UVs")
            waves.append(tex)
        mix = op("Add", waves[0], op("Multiply", waves[1], scalar(0.43)))
        unit = node("Normalize")
        link(mix, unit, "")
        output(unit, "NORMAL")
        output(color(0.016, 0.072, 0.085), "BASE_COLOR")
        output(scalar(0.06), "METALLIC")
        output(scalar(0.235), "ROUGHNESS")
    else:
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("opacity_mask_clip_value", 0.42)
        tex = node("TextureSample", texture=textures["BaseColorTexture"])
        output(tex, "BASE_COLOR", "RGB")
        output(tex, "OPACITY_MASK", "A")
        if normal:
            output(
                node(
                    "TextureSample", texture=normal, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL
                ),
                "NORMAL",
            )
        output(scalar(0.76), "ROUGHNESS")
        # 同一阵风从湖边向书房移动，离地越高偏移越明显。
        pos = node(
            "WorldPosition",
            world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
        )
        phase = op("DotProduct", pos, color(-0.0019, 0.0012, 0))
        wave = node("Sine", period=1.0)
        link(op("Add", phase, op("Multiply", node("Time"), scalar(0.37))), wave, "")
        relative = op("Subtract", pos, node("ObjectPositionWS"))
        height = op("DotProduct", relative, color(0, 0, 1))
        weight = node("Saturate")
        link(
            op(
                "Add", op("Divide", height, op("Multiply", node("ObjectRadius"), scalar(1.5))), scalar(0.44)
            ),
            weight,
            "",
        )
        output(op("Multiply", op("Multiply", weight, wave), color(2.8, 0.83, 0)), "WORLD_POSITION_OFFSET")
    lib.layout_material_expressions(mat)
    lib.recompile_material(mat)
    return mat


def apply(actors):
    cache = {}
    for actor in actors.get_all_level_actors():
        if not isinstance(actor, u.StaticMeshActor):
            continue
        label = actor.get_actor_label()
        c = actor.static_mesh_component
        water = label.startswith("lake_")
        if not water and not label.startswith(
            ("shore_fern", "shore_grass", "shore_periwinkle", "shore_shrub")
        ):
            continue
        old = c.get_material(0)
        if old.get_name() not in cache:
            cache[old.get_name()] = animated_material(old, water)
        c.set_material(0, cache[old.get_name()])
    fog = actors.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(0, 0, -50))
    fc = fog.get_component_by_class(u.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.018)
    fc.set_editor_property("fog_height_falloff", 0.65)
    fc.set_volumetric_fog(True)
    fc.set_editor_property("volumetric_fog_distance", 3200.0)
    fc.set_editor_property("start_distance", 180.0)
    u.log("YF weather " + str(len(cache)))
