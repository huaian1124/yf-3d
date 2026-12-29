"""为 UE 湖岸生成有方向的波纹和按世界位置变化的植被材质。"""

import unreal as u

lib = u.MaterialEditingLibrary
prop = u.MaterialProperty


def animated_material(source, water, rain=False, lookout=False):
    name = ("YF_Water_" if water else "YF_") + source.get_name()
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
        # 近处保留完整法线，远处在湖面网格边缘之前渐隐到环境实拍水域。
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        mat.set_editor_property("dither_opacity_mask", True)
        from ue_rain import field

        # 以相机到水面的掠射角驱动远近过渡。水面上的距离单位为厘米。
        pos = node("WorldPosition")
        eye = node("CameraPositionWS")
        dist = node("DistanceToNearestSurface")
        fade_code = """
float3 ray=Pos-Eye;
float forward=smoothstep(.36,.85,-ray.x/max(length(ray.xy),1.));
float r=length(ray.xy)*230./clamp(abs(ray.z),140.,310.);
return 1.-smoothstep(lerp(9800.,3400.,forward),lerp(13800.,7400.,forward),r);
"""
        if lookout:
            # 双岬之间水面需延伸到真实地形，避免在地形前露出背景。
            fade_code = """
float3 ray=Pos-Eye;
return 1.-smoothstep(9900.,14100.,length(ray.xy));
"""
        fade = field(mat,fade_code,{"Pos":pos,"Eye":eye})
        output(fade, "OPACITY_MASK")
        uv = op("Multiply", node("TextureCoordinate"), scalar(2))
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

        # 用 UE 距离场定位浅水、石边和木桩。离岸渐隐，抑制远处细波闪动。
        surf = field(
            mat,
            """
float2 p=Pos.xy;
float d=abs(Dist);
float noise=sin(.064*p.x+.14*p.y+Clock)+.65*sin(.18*p.x-.076*p.y-Clock*.86);
float crest=d+noise*2.2+3.4*sin(Clock*2.25);
float wave=pow(saturate(.5+.5*cos(.38*crest+Clock*1.7)),5.);
float foam=(1.-smoothstep(2.,11.,abs(crest)))+wave*(1.-smoothstep(5.,42.,d))*.52;
float aa=1.-smoothstep(1.,5.,fwidth(d));
return saturate(foam*(.56+.23*noise))*aa*(1.-smoothstep(1400.,3000.,distance(Pos,Eye)));
""",
            {
                "Pos": pos,
                "Dist": dist,
                "Eye": eye,
                "Clock": node("Time"),
            },
        )
        # 拉开近岸的水深色差，保留波峰在逆光下的亮度。
        tone = field(mat, """
float2 p=Pos.xy;
float d=distance(Pos,Eye);
float ripple=sin(.014*p.x+.018*p.y)+.6*sin(.027*p.y-.021*p.x);
float shoal=(1.-smoothstep(20.,230.,abs(Dist)+ripple*12.))*(1.-smoothstep(1200.,2300.,d));
float3 water=lerp(float3(.010,.032,.034),float3(.047,.058,.034),shoal);
return water*(1.+.065*ripple)+Foam*float3(.12,.135,.125);
""", {"Pos":pos,"Eye":eye,"Dist":dist,"Foam":surf},
                     u.CustomMaterialOutputType.CMOT_FLOAT3)
        output(tone, "BASE_COLOR")
        # 远岸使用同一张环境贴图，随水波和视角改变倒影。
        cube = u.load_asset("/Game/Sky/YFLake")
        direction = field(mat, """
float3 v=normalize(Pos-Eye);
// 抵消湖景天光的 245 度旋转。
float s=.90630779, c=-.42261826;
float a=1.-smoothstep(1500.,7600.,distance(Pos,Eye));
float3 n=normalize(float3(Wave.xy*(.42*a+.028),1.));
float3 r=reflect(v,n);
r.z=max(.003,r.z);
return float3(c*r.x-s*r.y,s*r.x+c*r.y,r.z);
""", {"Pos":pos,"Eye":eye,"Wave":unit},u.CustomMaterialOutputType.CMOT_FLOAT3)
        reflected = node("TextureSample",texture=cube,
                         sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        link(direction, reflected, "UVs")
        strength = field(mat, """
float3 v=normalize(Eye-Pos);
float grazing=pow(1.-saturate(v.z),5.);
float clear=smoothstep(8.,120.,abs(Dist));
return (.012+.173*grazing)*lerp(.12,1.,clear);
""", {"Pos":pos,"Eye":eye,"Dist":dist})
        output(op("Multiply", reflected, strength), "EMISSIVE_COLOR")
        output(scalar(0.), "METALLIC")
        output(scalar(.33), "SPECULAR")
        output(op("Add", scalar(0.29 if rain else 0.225), op("Multiply", surf, scalar(0.24))), "ROUGHNESS")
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


def verify_water(actors):
    """在保存并重开后核对实际湖面材质，而非仅检查生成参数。"""
    water = [a.static_mesh_component.get_material(0) for a in actors.get_all_level_actors()
             if isinstance(a, u.StaticMeshActor) and a.get_actor_label().startswith("lake_")]
    if (len(water) != 1 or not water[0] or
            water[0].get_editor_property("blend_mode") != u.BlendMode.BLEND_MASKED or
            not water[0].get_editor_property("dither_opacity_mask")):
        raise RuntimeError("湖面远景渐隐未生效")
    return water[0].get_path_name()


def undergrowth(actors):
    """复用已导入的植被资源，分岸、分种类建立原生实例组件。"""
    from shore import bank_plants, waterline

    samples = {
        a.get_actor_label().split("_0_")[0]: a.static_mesh_component
        for a in actors.get_all_level_actors()
        if isinstance(a, u.StaticMeshActor)
        and a.get_actor_label().startswith("shore_")
        and "_0_" in a.get_actor_label()
    }
    batches = [("Understory", *group) for group in bank_plants()]
    batches.extend(("Waterline", *group) for group in waterline())
    for band, kind, side, plants in batches:
        src = samples["shore_" + kind]
        shadow=kind in ("shrub_03", "fern_02", "periwinkle_plant", "rock_moss_set_01")
        instances(actors, f"YF_{band}_{kind}_{side}", src, shadow, [
            u.Transform(location=pos, rotation=u.Rotator(pitch=0, yaw=yaw, roll=0), scale=[size] * 3)
            for pos, yaw, size in plants
        ])


def instances(actors, label, src, shadow, transforms):
    system = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    library = u.SubobjectDataBlueprintFunctionLibrary
    group = actors.spawn_actor_from_class(u.Actor, u.Vector())
    group.set_actor_label(label)
    parent = system.k2_gather_subobject_data_for_instance(group)[0]
    handle, error = system.add_new_subobject(
        u.AddNewSubobjectParams(parent_handle=parent, new_class=u.InstancedStaticMeshComponent)
    )
    c = library.get_object(library.get_data(handle))
    if not c:
        raise RuntimeError(str(error))
    c.set_static_mesh(src.static_mesh)
    c.set_material(0, src.get_material(0))
    c.set_collision_profile_name("NoCollision")
    c.set_cast_shadow(shadow)
    c.set_editor_property("affect_distance_field_lighting", False)
    c.add_instances(transforms,False,True)
    if c.get_instance_count() != len(transforms):
        raise RuntimeError("实例数量不符 " + label)


def grove(actors):
    """远岸原型按网格合批，保留世界变换，禁用远树逐株动态投影。"""
    groups = {}
    for actor in actors.get_all_level_actors():
        if isinstance(actor,u.StaticMeshActor) and actor.get_actor_label().startswith("headland_fir_"):
            mesh = actor.static_mesh_component.static_mesh
            groups.setdefault(mesh.get_path_name(), []).append(actor)
    from ue_rain import material
    cedar = material("Cedar") if groups else None
    for i, group in enumerate(groups.values()):
        group[0].static_mesh_component.set_material(0,cedar)
        instances(actors, f"YF_Grove_{i}", group[0].static_mesh_component, False,
                  [a.get_actor_transform() for a in group])
        for actor in group:
            actors.destroy_actor(actor)
    u.log("YF grove groups " + str([len(g) for g in groups.values()]))


def verify_plants(actors, band="Understory"):
    counts = []
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith(f"YF_{band}_"):
            c = a.get_component_by_class(u.InstancedStaticMeshComponent)
            if (
                not c
                or not c.static_mesh
                or not c.get_material(0)
                or str(c.get_collision_profile_name()) != "NoCollision"
            ):
                raise RuntimeError("岸坡植被组件未正确重开")
            counts.append(c.get_instance_count())
    return sorted(counts)


def wet_rocks(actors):
    """共用一个材质，保留原有岩石实例和碰撞。"""
    from ue_rain import material

    rock = None
    count = 0
    for actor in actors.get_all_level_actors():
        if not isinstance(actor, u.StaticMeshActor) or not actor.get_actor_label().startswith("shore_rock_moss_set_01_"):
            continue
        c = actor.static_mesh_component
        source = c.get_material(0)
        if not source or source.get_name() != "rock_moss_set_01":
            continue
        if rock is None:
            rock = material("LakeRock", source)
        c.set_material(0, rock)
        count += 1
    return count


def apply(actors, rain=False, lookout=False):
    fixed_sky(actors)
    cache = {}
    for actor in actors.get_all_level_actors():
        if not isinstance(actor, u.StaticMeshActor):
            continue
        label = actor.get_actor_label()
        c = actor.static_mesh_component
        if lookout and label == "binding_822":
            from ue_rain import material
            c.set_material(0,material("ReadingCover"))
            continue
        if lookout and label.startswith("cape_"):
            from ue_rain import material
            if "ridge" not in cache:
                cache["ridge"] = material("Ridge", c.get_material(0))
            c.set_material(0,cache["ridge"])
            continue
        water = label.startswith("lake_")
        if water:
            # 延长水平覆盖，同时以两倍 UV 密度保留近处波长。高度及碰撞不变。
            scale = actor.get_actor_scale3d()
            actor.set_actor_scale3d(u.Vector(2*scale.x, 2*scale.y, scale.z))
            # 水面自身不能成为最近的障碍物。
            c.set_editor_property("affect_distance_field_lighting", False)
            c.set_cast_shadow(False)
        if not water and not label.startswith(
            ("shore_fern", "shore_grass", "shore_periwinkle", "shore_shrub")
        ):
            continue
        old = c.get_material(0)
        if old.get_name() not in cache:
            cache[old.get_name()] = animated_material(old, water, rain, lookout)
            if not water:
                for param in old.get_editor_property("texture_parameter_values"):
                    if str(param.parameter_info.name) == "BaseColorTexture":
                        leaf = param.parameter_value
                        leaf.set_editor_property("alpha_coverage_thresholds", u.Vector4(0, 0, 0, 0.42))
                        leaf.set_editor_property("do_scale_mips_for_alpha_coverage", True)
                        if not u.EditorAssetLibrary.save_loaded_asset(leaf):
                            raise RuntimeError("无法保存植被透明度设置")
        c.set_material(0, cache[old.get_name()])
    if any(a.get_actor_label().startswith("bank_") for a in actors.get_all_level_actors()):
        wet_rocks(actors)
        undergrowth(actors)
    if lookout:
        grove(actors)
    fog = actors.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(0, 0, -50))
    fc = fog.get_component_by_class(u.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.018)
    fc.set_editor_property("fog_height_falloff", 0.65)
    fc.set_volumetric_fog(True)
    fc.set_editor_property("volumetric_fog_distance", 3200.0)
    fc.set_editor_property("start_distance", 180.0)
    u.log("YF weather " + str(len(cache)))
