"""为 UE 湖岸生成有方向的波纹和按世界位置变化的植被材质。"""

import unreal as u

lib = u.MaterialEditingLibrary
prop = u.MaterialProperty


def animated_material(source, water, rain=False):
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
        if rain:
            # 近处保留完整法线，远处在湖面网格边缘之前渐隐到环境实拍水域。
            mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
            mat.set_editor_property("dither_opacity_mask", True)
            fade = node("Saturate")
            # 视深会随转头改变，改用相机至水面点的实际距离。
            distance = op("Distance", node("CameraPositionWS"), node("WorldPosition"))
            link(op("Divide", op("Subtract", scalar(5900), distance), scalar(3250)), fade, "")
            output(fade, "OPACITY_MASK")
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
        output(scalar(0.31 if rain else 0.235), "ROUGHNESS")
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
        if rain:
            # 叶面起伏和叶脉在掠射角下产生不同强度的湿润反射。
            edge = node("Fresnel", exponent=3.0, base_reflect_fraction=0.06)
            output(op("Add", scalar(0.32), op("Multiply", edge, scalar(0.24))), "ROUGHNESS")
        else:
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


def fixed_sky(actors):
    # 湖景来自固定 HDR。蓝图重开时会清空内置天光的贴图，单独存储光源。
    backdrop = next(
        a for a in actors.get_all_level_actors() if a.get_class().get_name() == "HDRIBackdrop_C"
    )
    cube = u.load_asset("/Game/Sky/YFLake")
    if not isinstance(cube, u.TextureCube):
        raise RuntimeError("缺少湖岸环境贴图")
    original = backdrop.get_component_by_class(u.SkyLightComponent)
    original.set_visibility(False)
    original.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 250))
    sky.set_actor_label("YF_Sky")
    light = sky.get_component_by_class(u.SkyLightComponent)
    light.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    light.set_editor_property("cubemap", cube)
    light.set_editor_property("source_cubemap_angle", 245.0)
    light.set_editor_property("lower_hemisphere_is_black", True)
    light.set_intensity(0.16)


def verify_sky(actors):
    lights = [
        c
        for a in actors.get_all_level_actors()
        for c in a.get_components_by_class(u.SkyLightComponent)
        if c.get_editor_property("visible")
    ]
    if (
        len(lights) != 1
        or lights[0].get_editor_property("source_type") != u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP
        or lights[0].get_editor_property("cubemap") != u.load_asset("/Game/Sky/YFLake")
    ):
        raise RuntimeError("重开后天光或环境贴图不匹配")
    return lights[0].get_editor_property("cubemap").get_path_name()


def apply(actors, rain=False):
    fixed_sky(actors)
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
            cache[old.get_name()] = animated_material(old, water, rain)
        c.set_material(0, cache[old.get_name()])
    fog = actors.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(0, 0, -50))
    fc = fog.get_component_by_class(u.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.018)
    fc.set_editor_property("fog_height_falloff", 0.65)
    fc.set_volumetric_fog(True)
    fc.set_editor_property("volumetric_fog_distance", 3200.0)
    fc.set_editor_property("start_distance", 180.0)
    u.log("YF weather " + str(len(cache)))
