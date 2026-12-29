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
spots = {
    "Read": (-32,-74,175,"近看书和眼镜"),
    "Gate": (-344,0,175,"开关玻璃门"),
    "ReadLamp": (196,-215,167,"开关落地灯"),
    "DeckLamp": (-480,-256,205,"开关栈桥灯"),
    "WestLamp": (-2220,0,155,"开关观景台灯"),
    "SeatA": (-2670,-245,165,"坐下赏湖"),
    "SeatB": (-2670,245,165,"坐下赏湖"),
    "Scope": (-3090,172,153,"使用望远镜"),
}
keys = {}
for name in ("E","LeftShift","H"):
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
    options = [(math.hypot(p.x-x,p.y-y),name) for name,(x,y,r,_) in spots.items()
               if (p.x-x)**2 + (p.y-y)**2 < r*r]
    return min(options)[1] if options else None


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
        hint("灯已打开" if light.is_visible() else "灯已关闭", .8)
    elif name:
        move.stop_movement_immediately()
        pc.set_ignore_move_input(True)
        pc.set_ignore_look_input(True)
        pawn.set_actor_hidden_in_game(True)
        pc.set_view_target_with_blend(actors["View_"+name],.35)
        focus = name
    else:
        hint("请靠近茶几、玻璃门、落地灯、平台长椅或望远镜")


def pressed(name):
    if not pc.is_input_key_down(keys[name]):
        held.discard(name)
        return False
    if name in held:
        return False
    held.add(name)
    return True


# 导览使用实际 Walk 碰撞球和同一套互动逻辑。手动输入随时接管。
guided = os.environ.get("YF_WALK_GUIDE") == "1"
if guided:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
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
    if elapsed >= SECONDS:
        guided = False
        u.log("YF guide complete")
        hint("已到观景台    WASD 继续探索",3.)


def tick(dt):
    global hint_time, running, slide, target, guided
    hint_time -= dt
    if pressed("E"):
        guided = False
        use()
    elif guided:
        guide(dt)
    if pressed("H"):
        hint("WASD 移动    Shift 快走    E 互动或返回    沿木桥前往观景台",4.)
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
        spot = nearby()
        if focus or spot:
            hint("E  返回漫游" if focus else "E  "+spots[spot][3],.65)
        else:
            hint_time = .18


hint("全程导览    WASD 接管漫游" if guided else "WASD 移动    Shift 快走    E 互动    H 帮助",3.)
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
