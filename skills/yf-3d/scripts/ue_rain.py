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


def material(name, source=None, lit=False):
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
    if name == "Cedar":
        # 远树共用世界空间的枝叶疏密变化，按像素足迹收敛镂空，避免细枝闪烁。
        mat.set_editor_property("blend_mode",u.BlendMode.BLEND_MASKED)
        mat.set_editor_property("two_sided",True)
        pos=node("WorldPosition",world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        out(field(mat, """
float3 offset=sin(Pos.yzx*.146+Pos.zxy*.097)*cos(Pos.xyz*.173);
return offset*float3(11.,11.,16.);
""",{"Pos":pos},u.CustomMaterialOutputType.CMOT_FLOAT3),"WORLD_POSITION_OFFSET")
        detail=field(mat,"""
float3 p=Pos*.01;
float mass=sin(4.4*p.x+3.3*p.y-8.*p.z)*cos(7.2*p.y-5.4*p.z);
float fine=cos(17.3*p.y+23.*p.x)*sin(26.*p.z-8.*p.y);
float aa=1.-smoothstep(.045,.21,length(fwidth(p)));
return saturate(.59+.205*mass+.29*fine*aa);
""",{"Pos":pos})
        out(detail,"OPACITY_MASK")
        out(field(mat,"""
float tint=.5+.5*sin(Pos.x*.003+Pos.y*.006);
return lerp(float3(.022,.054,.033),float3(.083,.12,.049),tint)*(.46+.76*Cover);
""",{"Pos":pos,"Cover":detail},u.CustomMaterialOutputType.CMOT_FLOAT3),"BASE_COLOR")
        out(node("Constant",r=.91),"ROUGHNESS")
    elif name == "ReadingCover":
        # 仅用于静态样例的 12° 封面。以厘米计，用四个实际支点补足亚像素接触遮蔽。
        color = field(mat, """
float2 p=Pos.xy-float2(-32.,-74.);
float2 book=abs(float2(.978148*p.x-.207912*p.y,.207912*p.x+.978148*p.y));
float edge=min(19.-book.x,14.-book.y);
float2 rim=float2(abs(p.x)-3.4,p.y-5.6);
float2 tip=float2(abs(p.x)-5.4,p.y+7.8);
float ao=.47*exp(-dot(rim*float2(1.25,3.6),rim*float2(1.25,3.6)));
ao+=.45*exp(-dot(tip*float2(2.5,1.6),tip*float2(2.5,1.6)));
ao+=.16*exp(-dot(rim,rim)*.19);
float weave=(sin(book.x*65.)+sin(book.y*72.))*(1.-smoothstep(.018,.08,length(fwidth(book))));
float imprint=1.-smoothstep(.018,.046+fwidth(edge),min(abs(edge-.84),abs(edge-1.06)));
float3 base=lerp(float3(.28,.079,.034)*(1.+weave*.05),float3(.5,.26,.094),imprint);
return base*(1.-ao);
""",{"Pos":inputs["Pos"]},u.CustomMaterialOutputType.CMOT_FLOAT3)
        out(color,"BASE_COLOR")
        out(node("Constant",r=.72),"ROUGHNESS")
    elif name in ("Pages", "Shade", "Planter", "Binding", "Leaf"):
        # 纸张、灯罩和陶胎共享毫米级斑点，纹路沿各自加工方向分布。
        pos = {"Pos": inputs["Pos"]}
        code = """
float fine=frac(sin(dot(floor(Pos*9.),float3(16.43,5.87,7.73)))*27153.);
float band=sin(Pos.z*17.+.6*sin(Pos.x*.49)+.39*sin(Pos.y*.57));
"""
        if name in ("Pages", "Binding"):
            # 细纹频率超过像素覆盖范围时回到均值，避免移动时逐像素跳色。
            code += """
float footprint=max(length(ddx(Pos)),length(ddy(Pos)));
fine=lerp(fine,.5,smoothstep(.025,.10,footprint));
band*=1.-smoothstep(.06,.18,fwidth(Pos.z));
"""
        if name == "Pages":
            color = "float3(.60,.46,.294)*(.89+.09*fine+.055*band+.04*sin(Pos.z*52.)*(1.-smoothstep(.02,.065,fwidth(Pos.z))))"
        elif name == "Planter":
            color = "float3(.254,.094,.047)*(.75+.17*fine+.078*band+.1*sin(Pos.y*.53+Pos.z*.4))*(.66+.34*smoothstep(0.,14.,Pos.z))"
        elif name == "Shade":
            color = "float3(.36,.19,.085)*(.73+.21*fine+.06*band)"
            out(
                field(
                    mat,
                    code
                    + """
float glow=1.-.82*smoothstep(4.,23.,abs(Pos.z-168.));
return float3(1.,.55,.22)*(.13+.63*glow)*(.86+.2*fine+.06*band);
""",
                    pos,
                    u.CustomMaterialOutputType.CMOT_FLOAT3,
                ),
                "EMISSIVE_COLOR",
            )
        elif name == "Leaf":
            color = "lerp(float3(.018,.051,.013),float3(.095,.171,.024),saturate(.39+.002*(Pos.z-112.)+.29*sin(.42*Pos.x+.33*Pos.y)+.08*fine))"
        else:
            pos["Centre"] = node("ObjectPositionWS")
            code += """
float book=clamp(floor((Centre.z-46.)/3.8),0.,2.);
float a=.10472*book;
float2 p=Pos.xy-float2(-32.,-74.);
float2 localUV=float2(p.x*cos(a)-p.y*sin(a),p.y*cos(a)+p.x*sin(a));
float wear=smoothstep(.915,1.,max(abs(localUV.x)/19.,abs(localUV.y)/14.));
float weave=sin(localUV.x*29.)*cos(localUV.y*28.)*(1.-smoothstep(.025,.1,footprint));
"""
            color = "lerp(book < 1.0 ? float3(.027,.043,.05):(book < 2.0 ? float3(.35,.241,.125):float3(.172,.044,.023)),float3(.43,.27,.12),wear*(.15+.43*fine))*(.88+.12*fine+.065*weave)"
        out(
            field(mat, code + "return " + color + ";", pos, u.CustomMaterialOutputType.CMOT_FLOAT3),
            "BASE_COLOR",
        )
        out(node("Constant", r=0.48 if name == "Leaf" else 0.74), "ROUGHNESS")
    elif name in ("Celadon", "Porcelain", "Infusion", "Citrus"):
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
    elif name in ("WetOak", "Worktop", "Bark", "Bank", "LakeRock", "Ridge"):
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
        if name == "Ridge":
            # 同一套扫描地表在水边露出浅砾，坡顶按海拔与斑块密度混合林地颜色。
            out(field(mat, """
float2 p=Pos.xy*.01;
float h=Pos.z*.01;
float patch=sin(.59*p.x+.25*p.y)*cos(.36*p.y-.75*p.x)+.52*sin(2.*p.y+1.6*p.x);
float cover=smoothstep(-.68,.46,h+.21*patch);
float3 canopy=lerp(float3(.036,.072,.045),float3(.18,.217,.069),saturate(.5+.32*patch+Nrm.y*.8));
return Albedo.rgb*lerp(float3(.35,.29,.18),canopy,cover)*(.85+.34*saturate(Nrm.x+.4));
""", {"Albedo":color,"Pos":inputs["Pos"],"Nrm":normal},u.CustomMaterialOutputType.CMOT_FLOAT3), "BASE_COLOR")
            out(node("Constant", r=.93), "ROUGHNESS")
            out(normal, "NORMAL")
        elif name == "LakeRock":
            # 湖面标高 -82 cm。石缝毛细吸水高于常水位，越过湿痕后保留原扫描颜色。
            mat.set_editor_property("two_sided", True)
            wet = field(mat, """
float2 p=Pos.xy;
float h=Pos.z+82.+2.4*sin(.094*p.x+.057*p.y)+1.2*cos(.28*p.y-.13*p.x);
return 1.-smoothstep(1.5,23.,h+4.*(Nrm.x+Nrm.y));
""", {"Pos": inputs["Pos"], "Nrm": normal})
            out(field(mat, """
float3 stain=lerp(float3(1.,1.,1.),float3(.27,.32,.26),Wet);
return Albedo.rgb*stain;
""", {"Albedo":color,"Wet":wet},u.CustomMaterialOutputType.CMOT_FLOAT3), "BASE_COLOR")
            out(field(mat, "return lerp(.87,.34,Wet);", {"Wet":wet}), "ROUGHNESS")
            out(normal, "NORMAL")
        elif name == "Bank":
            # 水线标高为 -82 厘米。按真实高程沿坡面形成不等宽的潮湿带。
            wet = field(
                mat,
                """
float trail=3.*sin(Pos.y*.066+sin(.05*Pos.x))+2.*cos(Pos.x*.23);
return 1.-smoothstep(-80.,-39.,Pos.z+trail+3.4*sin(Clock*2.25));
""",
                inputs,
            )
            out(
                field(
                    mat,
                    """
float shade=sin(.022*Pos.y+sin(Pos.x*.046))*cos(.039*Pos.x-.015*Pos.y);
float moss=smoothstep(-.46,.6,shade)*smoothstep(-60.,-15.,Pos.z);
float3 tint=lerp(float3(.54,.56,.36),float3(.25,.50,.17),moss);
return Albedo.rgb*lerp(tint,float3(.18,.24,.17),Wet);
""",
                    {"Albedo": color, "Wet": wet, "Pos": inputs["Pos"]},
                    u.CustomMaterialOutputType.CMOT_FLOAT3,
                ),
                "BASE_COLOR",
            )
            out(field(mat, "return .81-.45*Wet;", {"Wet": wet}), "ROUGHNESS")
            out(normal, "NORMAL")
        elif name == "Bark":
            # 保留扫描法线，靠近岸边的树根较湿，树皮反射随高度变化。
            damp = field(
                mat,
                """
float grain=sin(.39*Pos.x+sin(.11*Pos.z))*sin(.37*Pos.y+.04*Pos.z);
return saturate(.23+.66*(1.-smoothstep(-15.,88.,Pos.z))+.13*grain);
""",
                {"Pos": inputs["Pos"]},
            )
            out(
                field(
                    mat,
                    "return Albedo.rgb*lerp(float3(.89,.88,.81),float3(.48,.56,.52),Wet);",
                    {"Albedo": color, "Wet": damp},
                    u.CustomMaterialOutputType.CMOT_FLOAT3,
                ),
                "BASE_COLOR",
            )
            out(field(mat, "return .76-.41*Wet;", {"Wet": damp}), "ROUGHNESS")
            out(normal, "NORMAL")
        elif name == "Worktop":
            # 主要磨损落在常接触的桌边，杯底留下不完整的浅色水圈。
            patina = field(
                mat,
                """
float2 p=Pos.xy-float2(0.,-74.);
float fiber=sin(p.y*4.6+2.*sin(p.x*.15))+sin(p.x*.63+p.y*.9);
float edge=smoothstep(.91,1.,max(abs(p.x)/77.,abs(p.y)/42.));
float ring=abs(length(p-float2(-12.,22.))-4.5);
float stain=(1.-smoothstep(.12,.34,ring))*saturate(.53+.38*fiber);
float mark=exp(-19.*abs(p.y-9.+p.x*.23))*smoothstep(0.,1.,1.-abs(p.x-37.)/9.);
return saturate(.12+.05*fiber+edge*(.61+.14*fiber)+.59*stain+mark*.31);
""",
                {"Pos": inputs["Pos"]},
            )
            out(
                field(
                    mat,
                    "return Albedo.rgb*lerp(float3(.46,.22,.105),float3(.84,.55,.33),Wear);",
                    {"Albedo": color, "Wear": patina},
                    u.CustomMaterialOutputType.CMOT_FLOAT3,
                ),
                "BASE_COLOR",
            )
            out(field(mat, "return .41+.29*Wear;", {"Wear": patina}), "ROUGHNESS")
            out(normal, "NORMAL")
        else:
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
            # 湿板斜视时按法线在屏幕上变化的幅度放宽反射高光。
            out(
                field(
                    mat,
                    """
float3 du=ddx(Nrm);
float3 dv=ddy(Nrm);
float rough=lerp(.59,.09,Wet);
float spread=min(.038,.32*(dot(du,du)+dot(dv,dv)));
return sqrt(rough*rough+spread*Wet);
""",
                    {"Wet": wet, "Nrm": normal},
                ),
                "ROUGHNESS",
            )
            out(
                field(
                    mat,
                    """
float2 tile=Pos.xy*.043;
float seed=frac(sin(dot(floor(tile),float2(45.59,18.33)))*13741.);
float age=frac(Clock*1.55+seed*9.);
float2 delta=frac(tile)-.28-.44*float2(seed,frac(seed*7.));
float r=length(delta);
float pixel=max(length(ddx(tile)),length(ddy(tile)));
float ripple=sin(80.*(r-age*.27))*exp(-28.*abs(r-age*.27))*(1.-age)*(1.-smoothstep(.016,.05,pixel));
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
        mat.set_editor_property("two_sided", name not in ("Glass", "Beads"))
        # 固定窗和雨丝在景深前合成，进入时域采样。避免透明薄片在抗锯齿后跳变。
        if name in ("Glass", "Beads", "Rain"):
            mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
        inputs["Eye"] = node("CameraPositionWS")
        if name == "Rain":
            # 各层按风向错位，相机经过时淡出，避免雨片切屏。
            code = """
float shear=.067+.022*sin(Clock*.96+Pos.x*.003);
float column=(Pos.y+shear*Pos.z)*.138+Pos.x*.239;
float widthPx=max(fwidth(column),.001);
float velocity=frac(sin(floor(column)*9.43)*1773.);
float2 q=float2(column,Pos.z*.019+Clock*(10.+velocity*5.)+Pos.x*.039);
float2 cell=floor(q);
float h=frac(sin(dot(cell,float2(93.25,18.32)))*1331.);
float2 f=frac(q);
float radius=.017+.014*velocity;
float halfSpan=max(radius,.65*widthPx);
float streak=(1.-smoothstep(0.,halfSpan,abs(f.x-.15-.7*h)))*(radius/halfSpan);
streak*=1.-smoothstep(.0,.12+.14*velocity,abs(f.y-.5));
float dist=abs(Pos.x-Eye.x);
return streak*smoothstep(.48,.66,h)*.106*smoothstep(45.,135.,dist)*(1.-smoothstep(630.,1250.,dist))*smoothstep(0.,25.,Pos.z);
"""
        elif name == "Steam":
            code = """
float rise=saturate((Pos.z-54.6)/21.);
float shift=sin(rise*8.-Clock*1.7)*rise*2.;
float body=exp(-pow(abs(Pos.x-1.3-shift)/(2.+rise*4.),2.));
return .041*body*(1.-rise)*smoothstep(.0,.13,rise)*(.64+.36*sin(Clock*3.-rise*14.));
"""
        else:
            # 每块闭合玻璃只绘制朝向视点的一面。水珠和透射共用材质，消除叠片排序跳变。
            code = """
float3 view=normalize(Eye-Pos);
float opacity=.092+.28*pow(1.-saturate(abs(view.x)),3.5);
"""
            if name == "Beads":
                code += """
float2 p=Pos.yz*float2(.36,.255);
float pix=max(length(ddx(p)),length(ddy(p)));
p.x+=sin(floor(p.y)*.637)*3.12;
float h=frac(sin(dot(floor(p),float2(53.7,47.3)))*4137.);
float2 f=frac(p)-.5;
f.x+=.35*sin(23.*h);
f.y+=.25*sin(13.*h+Clock*.86);
float radius=.045+.025*h;
float size=max(.018,.95*pix);
float2 drop=f*float2(1.,1.4);
float bead=1.-smoothstep(radius-size,radius+size,length(drop));
bead*=pow(radius/max(radius,size),2.)*saturate(.76-.29*drop.y/radius);
float run=exp(-abs(f.x)/max(.011,pix))*(.011/max(.011,pix))*(.5+.5*sin(Pos.z*.19+Clock*3.));
opacity+=(.29*bead+.042*run)*smoothstep(.36,.56,h)*(1.-smoothstep(.045,.16,pix));
"""
            code += "return saturate(opacity);"
        if name == "Glass" and lit:
            mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
            transmit = node("ThinTranslucentMaterialOutput")
            tint = node("Constant3Vector", constant=u.LinearColor(0.90, 0.959, 0.974, 1))
            ports = lib.get_material_expression_input_names(transmit)
            if not ports or not lib.connect_material_expressions(tint, "", transmit, ports[0]):
                raise RuntimeError("无法连接薄玻璃透射颜色")
            out(node("Constant3Vector", constant=u.LinearColor(0.035, 0.046, 0.05, 1)), "BASE_COLOR")
            out(node("Constant", r=0.5), "SPECULAR")
            out(node("Constant", r=0.105), "ROUGHNESS")
            out(node("Constant", r=0.027), "OPACITY")
            # 薄玻璃需要先建好透射输出和正向光照，再切换着色模型。
            mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_THIN_TRANSLUCENT)
        else:
            out(field(mat, code, inputs), "OPACITY")
            tint = (u.LinearColor(0.205, 0.266, 0.306, 1) if name in ("Glass", "Beads")
                    else u.LinearColor(1.18, 1.36, 1.52, 1))
            out(node("Constant3Vector", constant=tint), "EMISSIVE_COLOR")
    lib.layout_material_expressions(mat)
    lib.recompile_material(mat)
    return mat


def verify_glass(actors):
    panes = []
    for actor in actors.get_all_level_actors():
        if isinstance(actor, u.StaticMeshActor) and actor.get_actor_label().startswith(("pane_", "slider_")):
            mat = actor.static_mesh_component.get_material(0)
            if (not mat or mat.get_name() != "YF_Glass"
                    or mat.get_editor_property("shading_model") != u.MaterialShadingModel.MSM_THIN_TRANSLUCENT
                    or mat.get_editor_property("translucency_lighting_mode") != u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING
                    or mat.get_editor_property("two_sided")):
                raise RuntimeError("重开后未保留受光薄玻璃")
            panes.append(actor.get_actor_label())
    if len(panes) != 3:
        raise RuntimeError("未找到三块受光玻璃")
    return sorted(panes)


def stabilize_door(actors, rain, lit=False):
    glass = material("Glass", lit=lit)
    wet = material("Beads") if rain else glass
    rails = 0
    panes = 0
    for a in actors.get_all_level_actors():
        if not isinstance(a, u.StaticMeshActor):
            continue
        label = a.get_actor_label()
        c = a.static_mesh_component
        if label.startswith(("pane_", "slider_")):
            c.set_material(0, wet if label.startswith("pane_") else glass)
            c.set_cast_shadow(False)
            panes += 1
        elif label.startswith("sash_"):
            center, extent = a.get_actor_bounds(False)
            if extent.y > 50 and extent.z < 4:
                # 横档止于两侧立柱内缘，修正烘焙进顶点的偏心原点。
                c.set_mobility(u.ComponentMobility.MOVABLE)
                a.set_actor_scale3d(u.Vector(1, (extent.y - 2.1) / extent.y, 1))
                a.set_actor_location(
                    a.get_actor_location() + center - a.get_actor_bounds(False)[0], False, True
                )
                rails += 1
        elif label.startswith("threshold_"):
            c.set_mobility(u.ComponentMobility.MOVABLE)
            a.set_actor_location(a.get_actor_location() + u.Vector(0, 0, 0.15), False, True)
    if panes != 3 or rails != 2:
        raise RuntimeError("标准湖岸玻璃门结构不匹配")
    u.log("YF stable glazing 3 panes 2 rails")


def merge_details(actors):
    groups = {k: [] for k in ("foil", "spine", "bolt", "cage", "fringe")}
    for a in actors.get_all_level_actors():
        if isinstance(a, u.StaticMeshActor):
            kind = a.get_actor_label().split("_")[0]
            if kind in groups:
                groups[kind].append(a)
    # 只在新工程的派生关卡合并同款装饰，主工程及可动门窗不变。
    merger = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    for key, batch in groups.items():
        if not batch:
            continue
        # 书脊已使用同一张带多级纹理的图集，保留投影并按网格统一选择细节级别。
        shared = batch[0].static_mesh_component.get_material(0)
        for obj in batch:
            obj.static_mesh_component.set_material(0, shared)
        opt = u.MergeStaticMeshActorsOptions()
        opt.base_package_name = "/Game/Weather/Batch_" + key
        opt.new_actor_label = "YF_" + key
        combined = merger.merge_static_mesh_actors(batch, opt)
        if not combined:
            raise RuntimeError("静态合批失败 " + key)
        combined.static_mesh_component.set_cast_shadow(key == "spine")
        u.log("YF merged " + key + " " + str(len(batch)))
    return {k: len(v) for k, v in groups.items() if v}


def apply_rain(actors):
    oak = None
    bark = None
    loam = material("Loam")
    wood = None
    blanket = None
    pottery = {}
    details = {}
    beds = []
    sprouts = []
    herbs = []
    porch = []
    count = 0
    for a in actors.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.light_component.set_intensity(0.43)
            a.light_component.set_editor_property("contact_shadow_length", 0.018)
            a.light_component.set_editor_property("light_source_angle", 7.0)
            a.light_component.set_light_color(u.LinearColor(0.79, 0.88, 1.0, 1))
        if isinstance(a, u.ExponentialHeightFog):
            a.get_component_by_class(u.ExponentialHeightFogComponent).set_fog_density(0.024)
        if not isinstance(a, u.StaticMeshActor):
            continue
        c = a.static_mesh_component
        label = a.get_actor_label()
        kind = label.split("_")[0]
        if (
            label.startswith("shore_pine_sapling_small_")
            and c.get_material(0).get_name() == "pine_sapling_small_bark"
        ):
            if bark is None:
                bark = material("Bark", c.get_material(0))
            c.set_material(0, bark)
        if kind == "bank":
            c.set_material(0, material("Bank", c.get_material(0)))
        if kind == "porch":
            porch.append(a.get_actor_bounds(False)[0])
        if kind == "foil":
            # 将 2 毫米的金线完整放到书脊表面，避免与书皮共面。
            c.set_mobility(u.ComponentMobility.MOVABLE)
            a.set_actor_location(a.get_actor_location() + u.Vector(-0.10, 0, 0), False, True)
        # 远礁及远岸省去针叶逐片投影，保留树干和岩石投影。
        if (
            label.startswith("shore_pine_sapling_small_")
            and (a.get_actor_location().x < -2000 or abs(a.get_actor_location().y) > 1100)
            and c.get_material(0).get_name() == "pine_sapling_small_twig"
        ):
            c.set_cast_shadow(False)
        if kind == "throw":
            blanket = a
        if kind in ("celadon", "porcelain", "infusion", "citrus"):
            if kind not in pottery:
                pottery[kind] = material(kind.title())
            c.set_material(0, pottery[kind])
        if kind in ("worktop", "shade", "planter", "pages", "leaf", "binding"):
            if kind not in details:
                details[kind] = material(kind.title(), c.get_material(0))
            c.set_material(0, details[kind])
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
        if label.startswith(("shore_periwinkle_plant_", "shore_fern_02_")):
            herbs.append(a)
        if label.startswith(("foil_", "bolt_", "rivet_", "fringe_", "cord_", "cage_")):
            c.set_cast_shadow(False)
    if len(beds) != 2 or wood is None or len(sprouts) < 12:
        raise RuntimeError("缺少标准湖岸的种植槽或草丛")
    # 使用现有的木材和草丛网格，在两个种植槽的边缘形成错落的小簇。
    cube = u.load_asset("/Engine/BasicShapes/Cube")
    herbs.sort(key=lambda a: a.get_actor_label())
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
        # 按同类成簇布置，错开花坛两侧的位置与高度。
        for i in range(18 if herbs else 12):
            sample = (sprouts[i] if i < 12 else herbs[(i - 12) * 7 % len(herbs)]).static_mesh_component
            side = 1 if center.y > 0 else -1
            px = (
                (-1 if i % 2 else 1) * (0.38 + 0.13 * ((i * 7) % 4))
                if i < 12
                else (0.56, -0.39, 0.27, -0.54, 0.52, -0.28)[i - 12]
            )
            v = (i - 5.5) / 6 if i < 12 else (-0.76, -0.65, -0.49, 0.21, 0.32, 0.68)[i - 12]
            pos = u.Vector(
                center.x + side * px * extent.x,
                center.y + side * v * extent.y,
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
            grass.set_actor_scale3d(
                u.Vector(1.24, 1.16, 1.0 + 0.23 * (i % 5)) if i < 12 else u.Vector(0.77, 0.77, 0.88)
            )
            grass.set_actor_label("RainGrass")
    if details.keys() - {"leaf"} and len(details) != 6:
        raise RuntimeError("缺少书房细节材质")
    if "worktop" in details and blanket:
        # 新坐垫边角比中心高，留出一厘米避免绒面穿出毯子。
        blanket.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        blanket.set_actor_location(blanket.get_actor_location() + u.Vector(0, 0.4, 1.0), False, True)
        u.log("YF blanket adjusted")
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
    lights = [(196, -215, 168, 1.35, 235), (0, 460, 215, 1.2, 225)]
    lights.extend((loc.x - 14, loc.y, loc.z, 1.28, 164) for loc in porch)
    for x, y, z, intensity, radius in lights:
        a = actors.spawn_actor_from_class(u.PointLight, u.Vector(x, y, z))
        c = a.light_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_cast_shadows(False)
        c.set_light_color(u.LinearColor(1, 0.58, 0.25, 1))
        c.set_intensity(intensity)
        c.set_attenuation_radius(radius)
    u.log("YF wet bark " + str(bark is not None))
    u.log("YF interior " + str(sorted(details)) + " herbs " + str(len(herbs)))
    u.log(f"YF rain: 52 deck boards, 12 rain layers, 2 glass sheets, {len(pottery)} still life materials")
