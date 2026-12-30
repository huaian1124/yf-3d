"""UE 编辑器 -game 模式的湖屋交互，仅由本机漫游启动器载入。"""
import math
import os
import sys
from pathlib import Path
import unreal as u

world = u.find_object(None, "/Game/Walk.Walk")
pc = u.GameplayStatics.get_player_controller(world, 0)
pawn = u.GameplayStatics.get_player_pawn(world, 0)
move = pawn.get_movement_component()
actors = {a.get_actor_label(): a for a in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)}
doors = [(a, a.get_actor_location()) for name, a in actors.items()
         if name.startswith(("slider_", "sash_")) or name == "Guard_gate"]
sys.path.insert(0,str(Path(__file__).resolve().parent))
from observe import CONFIG, anchors, constrain, fov, pick, demonstration

switches = CONFIG["switches"]
equipped = all("key_"+k in actors and "pilot_"+k in actors for k in switches)
spots = anchors(equipped)
buttons = {}
diffusers = {}
if equipped:
    for label, spec in switches.items():
        button=actors["key_"+label]
        pilot=actors["pilot_"+label]
        rod=actors["spring_"+label]
        buttons[label]=(button,button.get_actor_location(),pilot,rod,rod.get_actor_location())
        pilot.set_actor_hidden_in_game(True)
        diffusers[label]=[actors[key].static_mesh_component.create_dynamic_material_instance(0)
                          for key in CONFIG["lamps"][label]["fixtures"]]

keys = {}
for name in ("Escape","LeftMouseButton","E","LeftShift","H","R","Up","Down","Left","Right","Equals","Hyphen","MouseScrollUp","MouseScrollDown"):
    key = u.Key()
    key.import_text(name)
    keys[name] = key
focus = None
target = slide = 1.
hint_time = 0.
running = False
held = set()


def hint(message, seconds=1.5):
    global hint_time
    hint_time = seconds
    u.SystemLibrary.print_string(world, message, True, False, u.LinearColor(.95,.86,.55,1), seconds)


def nearby():
    p = pawn.get_actor_location()
    rot = pc.get_control_rotation()
    yaw, pitch = math.radians(rot.yaw), math.radians(rot.pitch)
    return pick((p.x,p.y,p.z),(math.cos(yaw)*math.cos(pitch),math.sin(yaw)*math.cos(pitch),math.sin(pitch)),spots,slide)


# 每次从原始相机摆位出发，避免反复进入特写时积累漂移。
cameras = {}
for name in ("Read","SeatA","SeatB","Scope"):
    camera=actors["View_"+name]
    cameras[name]=(camera,camera.get_actor_location(),camera.get_actor_rotation(),camera.camera_component.get_editor_property("field_of_view"))
angles = (0.,0.,1.)


def inspect_view(yaw, pitch, zoom):
    global angles
    angles = constrain(focus,yaw,pitch,zoom)
    pan,tilt,power = angles
    cam,start,rotation,base = cameras[focus]
    if focus=="Read":
        # 环绕鼻梁，保持相机在书面以上。
        center = u.Vector(*spots["Read"][:3])
        delta = start-center
        distance = math.hypot(delta.x,delta.y,delta.z)
        a = math.atan2(delta.y,delta.x)+math.radians(pan)
        b = math.asin(delta.z/distance)-math.radians(tilt)
        arm = distance*math.cos(b)
        cam.set_actor_location(center+u.Vector(arm*math.cos(a),arm*math.sin(a),distance*math.sin(b)),False,True)
    cam.set_actor_rotation(u.Rotator(pitch=rotation.pitch+tilt,yaw=rotation.yaw+pan,roll=0),False)
    cam.camera_component.set_field_of_view(fov(base,power))


def adjust(dt):
    global guided
    pan,tilt,power = angles
    dx,dy = pc.get_input_mouse_delta()
    def axis(a,b):
        return int(pc.is_input_key_down(keys[a]))-int(pc.is_input_key_down(keys[b]))
    dx = dx*.105 + axis("Right","Left")*dt*48
    dy = dy*.105 + axis("Up","Down")*dt*34
    dz = axis("Equals","Hyphen")*dt + .14*(int(pc.was_input_key_just_pressed(keys["MouseScrollUp"]))-int(pc.was_input_key_just_pressed(keys["MouseScrollDown"])))
    reset = pressed("R")
    if reset or dx or dy or dz:
        guided = False
        if reset:
            inspect_view(0.,0.,1.)
        else:
            speed = (.45 if focus=="Scope" else 1.)/power
            inspect_view(pan+dx*speed,tilt+dy*speed,power*math.exp(dz))


def use():
    global target,focus
    name = nearby()
    if focus:
        pc.set_view_target_with_blend(pawn,.28)
        pc.set_ignore_move_input(False)
        pc.set_ignore_look_input(False)
        pawn.set_actor_hidden_in_game(False)
        focus = None
    elif name == "Gate":
        if target and abs(pawn.get_actor_location().x+344) < 54:
            hint("请先离开门轨")
            return
        target = 1.-target
    elif name and name.endswith("Lamp"):
        light = actors[name].get_component_by_class(u.PointLightComponent)
        light.set_visibility(not light.is_visible())
        if name in buttons:
            key,origin,pilot,rod,start=buttons[name]
            on=light.is_visible()
            pilot.set_actor_hidden_in_game(not on)
            if name+"_Pair" in actors:
                actors[name+"_Pair"].get_component_by_class(u.PointLightComponent).set_visibility(on)
            for mat in diffusers[name]:
                mat.set_vector_parameter_value("LampGlow",u.LinearColor(.92,.53,.2,1) if on else u.LinearColor(0,0,0,1))
            spec=switches[name]
            depth=.38*spec["scale"] if light.is_visible() else 0.
            shift=u.Vector(*spec["axis"])*depth
            key.set_actor_location(origin-shift,False,True)
            rod.set_actor_location(start-shift,False,True)
        hint("灯已打开" if light.is_visible() else "灯已关闭", .8)
    elif name:
        move.stop_movement_immediately()
        pc.set_ignore_move_input(True)
        pc.set_ignore_look_input(True)
        pawn.set_actor_hidden_in_game(True)
        focus = name
        inspect_view(0.,0.,1.)
        pc.set_view_target_with_blend(actors["View_"+name],.35)
    else:
        hint("请靠近并面向茶几、玻璃门、灯、长椅或望远镜")


def pressed(name):
    if not pc.is_input_key_down(keys[name]):
        # UE 切换输入模式时可能同时报告已松开和新按下，等状态一致再解锁。
        if not pc.was_input_key_just_pressed(keys[name]):
            held.discard(name)
        return False
    if name in held:
        return False
    held.add(name)
    return True


# 导览使用实际 Walk 碰撞球和同一套互动逻辑。手动输入随时接管。
guided = os.environ.get("YF_WALK_GUIDE") == "1"
if guided:
    from trail import SECONDS, pose, view
    elapsed = 0.
    for name in "WASD":
        keys[name] = u.Key()
        keys[name].import_text(name)


def guide(dt):
    global guided, elapsed
    if any(pc.is_input_key_down(keys[k]) for k in "WASD"):
        guided = False
        if focus:
            use()
        return
    elapsed = min(SECONDS,elapsed+dt)
    x,y,yaw,pitch = pose(elapsed)
    pawn.set_actor_location(u.Vector(x,y,155),True,False)
    actual = pawn.get_actor_location()
    if math.hypot(actual.x-x,actual.y-y) > 3:
        guided = False
        u.log_error("YF guide blocked "+str(elapsed))
        return
    pc.set_control_rotation(u.Rotator(pitch=pitch,yaw=yaw,roll=0))
    camera = view(elapsed)
    if camera != focus:
        if camera and nearby() != camera:
            guided = False
            u.log_error("YF guide missed "+camera)
            return
        use()
        u.log("YF guide focus "+str(focus))
    if focus:
        inspect_view(*demonstration(focus,elapsed))
    if elapsed >= SECONDS:
        guided = False
        u.log("YF guide complete")
        hint("已到观景台    WASD 继续探索",3.)


paused = False


def pause_look(on):
    global paused, guided
    guided = False
    if on:
        move.stop_movement_immediately()
        u.WidgetLibrary.set_input_mode_game_and_ui_ex(pc, None, u.MouseLockMode.DO_NOT_LOCK, False)
    else:
        u.WidgetLibrary.set_input_mode_game_only(pc)
    pc.set_editor_property("show_mouse_cursor", on)
    # 近看时已有一层输入锁，暂停和恢复必须成对增减。
    pc.set_ignore_look_input(on)
    pc.set_ignore_move_input(on)
    paused = on
    hint("视角已固定    单击画面继续" if on else "鼠标转头    Esc 固定视角")


def tick(dt):
    global hint_time, running, slide, target, guided
    hint_time -= dt
    if paused:
        if pressed("LeftMouseButton"):
            pause_look(False)
        return
    if pressed("Escape"):
        pressed("LeftMouseButton")  # 已按住的鼠标要先松开，再单击恢复。
        pause_look(True)
        return
    if pressed("E"):
        guided = False
        use()
    elif guided:
        guide(dt)
    if focus:
        adjust(dt)
    if pressed("H"):
        hint("E 互动    灯控在落地灯杆、露台门柱、观景台入口的桥桩上" if equipped else "WASD 移动    Shift 快走    E 互动或返回    沿木桥前往观景台",4.)
    fast = pc.is_input_key_down(keys["LeftShift"])
    if fast != running:
        running = fast
        move.set_editor_property("max_speed", 365. if fast else 165.)
    if target != slide:
        p = pawn.get_actor_location()
        if target == 0 and abs(p.x+344)<54 and abs(p.y)<122:
            target = 1.
        slide = max(0.,min(1.,slide+dt*(1.45 if target else -1.45)))
        for a,pos in doors:
            a.set_actor_location(pos+u.Vector(0,(slide-1.)*157.5,0),False,True)
    if hint_time <= 0:
        spot = None if focus else nearby()
        if focus:
            extra = "" if focus.startswith("Seat") else f"   滚轮或 ± 变焦 {angles[2]:.1f}×"
            hint("鼠标或方向键观察"+extra+"   R 复位   E 返回",.65)
        elif spot:
            action=spots[spot][4]
            if spot.endswith("Lamp"):
                on=actors[spot].get_component_by_class(u.PointLightComponent).is_visible()
                action=action.replace("开关","关闭" if on else "打开")
            hint("E  "+action,.65)
        else:
            hint_time = .18


hint("全程导览    WASD 接管漫游" if guided else "鼠标转头    Esc 固定视角    WASD 移动    Shift 快走    E 互动    H 帮助",3.)
handle = u.register_slate_post_tick_callback(tick)
u.log("YF Walk interactions ready")


def pace_frames(rate):
    """仅在稳帧漫游中替代粗粒度休眠，不改系统定时器分辨率。"""
    import atexit
    import ctypes
    import time

    api = ctypes.WinDLL("kernel32", use_last_error=True)
    create = api.CreateWaitableTimerExW
    create.argtypes = [ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_ulong,ctypes.c_ulong]
    create.restype = ctypes.c_void_p
    # 高精度标志，只申请设置定时器和等待所需的权限。
    timer = create(None,None,2,0x100002)
    if not timer:
        u.log_warning("YF pace unavailable, retaining engine cap")
        return
    handle = ctypes.c_void_p(timer)
    atexit.register(api.CloseHandle,handle)
    interval = 1./rate
    end = time.perf_counter()

    def pace(dt):
        nonlocal end
        wait = end-time.perf_counter()
        if wait > 0:
            # Windows 相对到期时间以负的 100 ns 为单位。失败或超时交回引擎限帧。
            due = ctypes.c_longlong(-max(1,int(wait*1e7)))
            if (not api.SetWaitableTimer(handle,ctypes.byref(due),0,None,None,0)
                    or api.WaitForSingleObject(handle,25) != 0):
                u.SystemLibrary.execute_console_command(world,"t.MaxFPS "+str(rate))
                u.unregister_slate_post_tick_callback(token)
                u.log_warning("YF pace fallback")
                return
        end = max(end+interval,time.perf_counter()+interval*.9)

    token = u.register_slate_post_tick_callback(pace)
    u.SystemLibrary.execute_console_command(world,"t.MaxFPS 0")
    u.log("YF pace ready "+str(rate))
    return token


rate = os.environ.get("YF_WALK_PACE")
if sys.platform == "win32" and rate in ("90","120"):
    limiter = pace_frames(int(rate))
