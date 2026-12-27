"""UE 湖岸阵雨材质和灯光。距离以厘米计，降雨区域从屋檐外开始。"""

import unreal as u

lib = u.MaterialEditingLibrary
prop = u.MaterialProperty


def field(mat, code, inputs, kind=u.CustomMaterialOutputType.CMOT_FLOAT1):
    shader = lib.create_material_expression(mat, u.MaterialExpressionCustom)
    ports = []
    for name in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        ports.append(pin)
    shader.set_editor_property("inputs", ports)
    shader.set_editor_property("output_type", kind)
    shader.set_editor_property("code", code)
    for name, node in inputs.items():
        if not lib.connect_material_expressions(node, "", shader, name):
            raise RuntimeError("无法连接天气材质 " + name)
    return shader


def material(name, source=None):
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
        "YF_" + name, "/Game/Weather", u.Material, u.MaterialFactoryNew()
    )
    if not mat:
        raise RuntimeError("无法新建材质 " + name)

    def node(kind, **props):
        obj = lib.create_material_expression(mat, getattr(u, "MaterialExpression" + kind))
        for key, value in props.items():
            obj.set_editor_property(key, value)
        return obj

    def out(expr, key):
        if not lib.connect_material_property(expr, "", getattr(prop, "MP_" + key)):
            raise RuntimeError("天气材质输出错误 " + key)

    inputs = {"Pos": node("WorldPosition"), "Clock": node("Time")}
    if name in ("Celadon", "Porcelain", "Infusion", "Citrus"):
        # 世界坐标以厘米计。釉层用拉坯细纹，果皮用分散的凹点和色差。
        base, rough = {
            "Celadon": ("float3(.026,.113,.095)", 0.21),
            "Porcelain": ("float3(.72,.599,.42)", 0.26),
            "Infusion": ("float3(.085,.026,.006)", 0.085),
            "Citrus": ("float3(.82,.185+.07*sin(Pos.x*.49),.009)", 0.48),
        }[name]
        pos = {"Pos": inputs["Pos"]}
        if name == "Infusion":
            color = base
        elif name == "Citrus":
            color = base + "*(.83+.08*sin(Pos.x*2.+Pos.z)*cos(Pos.y*3.)+.16*speckle)"
        else:
            color = (
                base
                + "*(.92+.055*sin(Pos.z*21.+.43*sin(Pos.y*2.))+.09*speckle)*(1.-.64*step(.974,speckle))"
            )
        noise = """
float3 p=floor(Pos*11.);
float speckle=frac(sin(dot(p,float3(9.23,17.71,39.91)))*10983.);
"""
        out(
            field(mat, noise + "return " + color + ";", pos, u.CustomMaterialOutputType.CMOT_FLOAT3),
            "BASE_COLOR",
        )
        out(field(mat, noise + f"return {rough}+.065*speckle;", pos), "ROUGHNESS")
        if name == "Citrus":
            out(
                field(
                    mat,
                    noise + "return normalize(float3(.19*(speckle-.5),.14*(frac(speckle*9.)-.5),1.));",
                    pos,
                    u.CustomMaterialOutputType.CMOT_FLOAT3,
                ),
                "NORMAL",
            )
    elif name == "Loam":
        out(
            field(
                mat,
                """
float2 p=Pos.xy;
float soilPatch=.5+.25*sin(.4*p.x+sin(.33*p.y))+.25*cos(.8*p.y+.23*p.x);
float grain=frac(sin(dot(floor(p*2.8),float2(18.71,37.3)))*7231.);
return float3(.074,.042,.018)*(.4+soilPatch*.64+grain*.52);
""",
                {"Pos": inputs["Pos"]},
                u.CustomMaterialOutputType.CMOT_FLOAT3,
            ),
            "BASE_COLOR",
        )
        out(node("Constant", r=0.67), "ROUGHNESS")
    elif name == "WetOak":
        textures = {
            str(t.parameter_info.name): t.parameter_value
            for t in source.get_editor_property("texture_parameter_values")
        }
        color = node("TextureSample", texture=textures["BaseColorTexture"])
        normal = node(
            "TextureSample",
            texture=textures["NormalTexture"],
            sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
        )
        # 板缝和斑驳吸水区保留木纹，高处的干区反射更粗糙。
        wet = field(
            mat,
            """
float2 p=Pos.xy;
float grain=sin(p.x*.17+sin(p.y*.035))*sin(p.y*.048)+.55*sin(p.x*.29+p.y*.022);
float seam=smoothstep(.0,.075,abs(frac((p.x+330.)/20.+.5)-.5));
return saturate(.64+.26*grain+.18*sin(.08*p.x-.041*p.y))*seam*smoothstep(370.,475.,-Pos.x);
""",
            {"Pos": inputs["Pos"]},
        )
        out(
            field(
                mat,
                "return Albedo.rgb*lerp(float3(.63,.71,.78),float3(.22,.32,.39),Wet);",
                {"Albedo": color, "Wet": wet},
                u.CustomMaterialOutputType.CMOT_FLOAT3,
            ),
            "BASE_COLOR",
        )
        out(field(mat, "return lerp(.59,.09,Wet);", {"Wet": wet}), "ROUGHNESS")
        out(
            field(
                mat,
                """
float2 tile=Pos.xy*.043;
float seed=frac(sin(dot(floor(tile),float2(45.59,18.33)))*13741.);
float age=frac(Clock*1.55+seed*9.);
float2 delta=frac(tile)-.28-.44*float2(seed,frac(seed*7.));
float r=length(delta);
float ripple=sin(80.*(r-age*.27))*exp(-28.*abs(r-age*.27))*(1.-age);
return normalize(float3(Nrm.xy*(.75-.52*Wet)+delta/(r+.0001)*ripple*.18*Wet,1.));
""",
                {**inputs, "Wet": wet, "Nrm": normal},
                u.CustomMaterialOutputType.CMOT_FLOAT3,
            ),
            "NORMAL",
        )
    else:
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        mat.set_editor_property("two_sided", True)
        inputs["Eye"] = node("CameraPositionWS")
        if name == "Rain":
            # 各层按风向错位，相机经过时淡出，避免雨片切屏。
            code = """
float shear=.067+.022*sin(Clock*.96+Pos.x*.003);
float column=(Pos.y+shear*Pos.z)*.138+Pos.x*.239;
float velocity=frac(sin(floor(column)*9.43)*1773.);
float2 q=float2(column,Pos.z*.019+Clock*(10.+velocity*5.)+Pos.x*.039);
float2 cell=floor(q);
float h=frac(sin(dot(cell,float2(93.25,18.32)))*1331.);
float2 f=frac(q);
float streak=saturate(1.-abs(f.x-.15-.7*h)/(.016+.014*velocity))*(1.-smoothstep(.0,.08+.13*velocity,abs(f.y-.5)));
float dist=abs(Pos.x-Eye.x);
return streak*step(.55,h)*.135*smoothstep(45.,135.,dist)*(1.-smoothstep(630.,1250.,dist))*smoothstep(0.,25.,Pos.z);
"""
        elif name == "Steam":
            code = """
float rise=saturate((Pos.z-54.6)/21.);
float shift=sin(rise*8.-Clock*1.7)*rise*2.;
float body=exp(-pow(abs(Pos.x-1.3-shift)/(2.+rise*4.),2.));
return .041*body*(1.-rise)*smoothstep(.0,.13,rise)*(.64+.36*sin(Clock*3.-rise*14.));
"""
        else:
            # 窗外水珠与滑落水痕，仅附在固定玻璃上。
            code = """
float2 p=Pos.yz*float2(.36,.255);
p.x+=sin(floor(p.y)*.637)*3.12;
float h=frac(sin(dot(floor(p),float2(53.7,47.3)))*4137.);
float2 f=frac(p)-.5;
f.x+=.35*sin(23.*h);
f.y+=.25*sin(13.*h+Clock*.86);
float bead=1.-smoothstep(.022,.075,length(f*float2(1.,1.4)));
float run=exp(-125.*abs(f.x))*(.5+.5*sin(Pos.z*.19+Clock*3.));
return (.38*bead+.12*run)*step(.44,h)*(1.-smoothstep(100.,650.,distance(Eye,Pos)));
"""
        out(field(mat, code, inputs), "OPACITY")
        out(node("Constant3Vector", constant=u.LinearColor(1.18, 1.36, 1.52, 1)), "EMISSIVE_COLOR")
    lib.layout_material_expressions(mat)
    lib.recompile_material(mat)
    return mat


def apply_rain(actors):
    oak = None
    loam = material("Loam")
    wood = None
    pottery = {}
    beds = []
    sprouts = []
    groups = {k: [] for k in ("foil", "bolt", "cage", "fringe")}
    count = 0
    for a in actors.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.light_component.set_intensity(0.43)
            a.light_component.set_editor_property("light_source_angle", 7.0)
            a.light_component.set_light_color(u.LinearColor(0.79, 0.88, 1.0, 1))
        if isinstance(a, u.ExponentialHeightFog):
            a.get_component_by_class(u.ExponentialHeightFogComponent).set_fog_density(0.045)
        if not isinstance(a, u.StaticMeshActor):
            continue
        c = a.static_mesh_component
        label = a.get_actor_label()
        kind = label.split("_")[0]
        if kind in ("celadon", "porcelain", "infusion", "citrus"):
            if kind not in pottery:
                pottery[kind] = material(kind.title())
            c.set_material(0, pottery[kind])
        if label.startswith("deck_"):
            if oak is None:
                oak = material("WetOak", c.get_material(0))
            c.set_material(0, oak)
            count += 1
        if label.startswith("earth_"):
            c.set_material(0, loam)
            center, extent = a.get_actor_bounds(False)
            if center.z > 0:
                beds.append((center, extent))
        if label.startswith("rail_") and wood is None:
            wood = c.get_material(0)
        if label.startswith("shore_grass_medium_02_"):
            sprouts.append(a)
        group = groups.get(label.split("_")[0])
        if group is not None:
            group.append(a)
        if label.startswith(("foil_", "bolt_", "rivet_", "fringe_", "cord_", "cage_")):
            c.set_cast_shadow(False)
    # 只在新工程的派生关卡合并同款装饰，主工程及可动门窗不变。
    merger = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    for key, batch in groups.items():
        shared = batch[0].static_mesh_component.get_material(0)
        for obj in batch:
            obj.static_mesh_component.set_material(0, shared)
        opt = u.MergeStaticMeshActorsOptions()
        opt.base_package_name = "/Game/Weather/Batch_" + key
        opt.new_actor_label = "YF_" + key
        combined = merger.merge_static_mesh_actors(batch, opt)
        if not combined:
            raise RuntimeError("静态合批失败 " + key)
        combined.static_mesh_component.set_cast_shadow(False)
        u.log("YF merged " + key + " " + str(len(batch)))
    if len(beds) != 2 or wood is None or len(sprouts) < 12:
        raise RuntimeError("缺少标准湖岸的种植槽或草丛")
    # 使用现有的木材和草丛网格，在两个种植槽的边缘形成错落的小簇。
    cube = u.load_asset("/Engine/BasicShapes/Cube")
    for center, extent in beds:
        for sign in (-1, 1):
            for axis in (0, 1):
                sx, sy = (4.0, 2 * extent.y + 8) if axis == 0 else (2 * extent.x, 4.0)
                x = center.x + sign * (extent.x + 2) if axis == 0 else center.x
                y = center.y + sign * (extent.y + 2) if axis == 1 else center.y
                rim = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(x, y, center.z + 2))
                c = rim.static_mesh_component
                c.set_mobility(u.ComponentMobility.MOVABLE)
                c.set_static_mesh(cube)
                rim.set_actor_scale3d(u.Vector(sx / 100, sy / 100, (2 * extent.z + 4) / 100))
                c.set_material(0, wood)
                rim.set_actor_label("RainPlanter")
        for i in range(12):
            sample = sprouts[i].static_mesh_component
            pos = u.Vector(
                center.x + (-1 if i % 2 else 1) * (0.38 + 0.13 * ((i * 7) % 4)) * extent.x,
                center.y + extent.y * (i - 5.5) / 6,
                center.z + extent.z - 2,
            )
            grass = actors.spawn_actor_from_class(
                u.StaticMeshActor, pos, u.Rotator(pitch=0, yaw=i * 137.5, roll=0)
            )
            c = grass.static_mesh_component
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_static_mesh(sample.static_mesh)
            c.set_material(0, sample.get_material(0))
            c.set_cast_shadow(False)
            grass.set_actor_scale3d(u.Vector(1.24, 1.16, 1.0 + 0.23 * (i % 5)))
            grass.set_actor_label("RainGrass")
    if pottery and len(pottery) != 4:
        raise RuntimeError("茶具或果盘不完整")
    if count != 52:
        raise RuntimeError("露台板数量不符")
    plane = u.load_asset("/Engine/BasicShapes/Plane")

    def card(mat, loc, width, height):
        a = actors.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(*loc), u.Rotator(pitch=90, yaw=0, roll=0)
        )
        a.set_actor_label(mat.get_name())
        c = a.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(plane)
        c.set_material(0, mat)
        c.set_cast_shadow(False)
        a.set_actor_scale3d(u.Vector(height / 100, width / 100, 1))
        a.set_actor_enable_collision(False)

    rain = material("Rain")
    for i in range(12):
        card(rain, (-450 - i * 117, 0, 265), 1680, 530)
    beads = material("Beads")
    for side in (-1, 1):
        card(beads, (-334, 199.375 * side, 165), 241, 266)
    steam = material("Steam")
    a = actors.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(1.3, -52.5, 65.1), u.Rotator(pitch=0, yaw=0, roll=90)
    )
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(plane)
    c.set_material(0, steam)
    c.set_cast_shadow(False)
    a.set_actor_scale3d(u.Vector(0.28, 0.21, 1))
    a.set_actor_enable_collision(False)
    a.set_actor_label("YF_Steam")
    # 不投动态阴影的小范围暖光，保留雨天冷暖层次。
    for x, y, z, intensity, radius in [(196, -215, 168, 0.45, 210), (0, 460, 215, 1.2, 225)]:
        a = actors.spawn_actor_from_class(u.PointLight, u.Vector(x, y, z))
        c = a.light_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_cast_shadows(False)
        c.set_light_color(u.LinearColor(1, 0.58, 0.25, 1))
        c.set_intensity(intensity)
        c.set_attenuation_radius(radius)
    u.log(f"YF rain: 52 deck boards, 12 rain layers, 2 glass sheets, {len(pottery)} still life materials")
