"""生成徒步者沙盘使用的原创低多边形交换网格。"""

from pathlib import Path
import json
import subprocess
import shutil
import sys

dest = Path(sys.argv[1])
dest.mkdir(parents=True)
items = {}
models = {
    "base": "cyl(1,.12,segs=72) | bevel(rim,.018,segs=3)",
    "snow": "cyl(1,.055,segs=72) | bevel(rim,.015,segs=3)",
    "pine": "add([cone(.32-.06*i,.012,.65-.05*i,z0=.31*i,segs=12) | rot(0,0,i*15) for i in range(4)])",
    "pole": "cyl(.225,1,segs=16)",
    "leg": "cone(.074,.09,.50,segs=20)",
    "shoe": "box(.17,.265,.133) | bevel(all,.044,segs=5)",
    "jacket": "cone(.27,.195,.56,segs=28) | bevel(rim,.025,segs=3) | scale(1,.78,1)",
    "sleeve": "tube([(.15,0,.92),(.28,.03,.75),(.325,-.115,.57)],r=[.085,.083,.074],segs=20)",
    "mitten": "sphere(.075,segs=24,rings=14) | scale(.9,1,1.25)",
    "hood": "sphere(.225,segs=32,rings=22) | scale(1,.97,1.1)",
    "cap": "cyl(.211,.107,segs=32) | bevel(rim,.04,segs=5)",
    "strap": "box(.408,.15,.078) | bevel(all,.031,segs=4)",
    "bag": "box(.375,.148,.447) | bevel(all,.052,segs=4)",
    "rock": "sphere(.11,segs=7,rings=4) | scale(1.4,.94,.73) | rot(18,22,18)",
}
models["other"] = (
    models["sleeve"].replace("(.15", "(-.15").replace("(.28", "(-.28").replace("(.325", "(-.325")
)
for name, expr in models.items():
    args = [
        shutil.which("bob"),
        "eval",
        "--out",
        name + (".stl" if name in ("base", "pole") else ".obj"),
        "-",
    ]
    subprocess.run(
        args, cwd=dest, input=("part = " + expr + "\n").encode(), check=True, stdout=subprocess.DEVNULL
    )


def place(name, key, h, x, y, z, color, angle=0):
    items[name] = dict(
        file=key + (".stl" if key in ("base", "pole") else ".obj"),
        height_mm=h,
        at_mm=[x, y, z],
        material=color,
        yaw=angle,
        source="YF 3D 雪径沙盘（原创）",
        license="MIT",
    )


place("base", "base", 205, 0, 0, 0, "#49372a")
place("snow", "snow", 93, 0, 0, 205, "#e8f4ff")
for i, (x, y, h) in enumerate(
    [(-1020, 200, 2190), (-1150, -592, 1220), (70, 995, 2530), (1110, 425, 1640), (1250, -255, 1020)]
):
    place(f"trunk{i}", "pole", 213, x, y, 298, "#5a432c")
    place(
        f"pine{i}", "pine", h, x, y, 511, ["#245756", "#256b66", "#12413a", "#295957", "#48857d"][i], i * 27
    )
for i, (x, y, h) in enumerate(
    [
        (-1050, -960, 240),
        (-790, -900, 150),
        (685, 150, 320),
        (980, 50, 170),
        (1130, -665, 204),
        (-500, 600, 132),
    ]
):
    place(f"stone{i}", "rock", h, x, y, 298, "#737c81", i * 42)
for i, sign in enumerate((-1, 1)):
    place(f"shoe{i}", "shoe", 139, sign * 114, -404, 298, "#3c261a")
    place(f"leg{i}", "leg", 510, sign * 114, -366, 437, "#202e3e")
    place(f"arm{i}", "other" if sign < 0 else "sleeve", 486, sign * 386.5551, -379, 952, "#ff9819")
    place(f"glove{i}", "mitten", 146, sign * 487.5551, -478, 848.8987, "#202e3e")
place("coat", "jacket", 560, 0, -365, 947, "#ed8314")
place("pack", "bag", 447, 0, -91.3616, 1000, "#713d29")
place("scarf", "cap", 102, 0, -365, 1507, "#b52e19")
place("head", "hood", 477, 0, -365, 1609, "#e0a578")
place("mask", "strap", 78, 0, -648.6498, 1843, "#193042")
place("hat", "cap", 115, 0, -365, 2086.0075, "#b52e19")
place("pompom", "mitten", 112, 0, -365, 2201.0075, "#fce1ba")
for i in range(5):
    items[f"trunk{i}"]["contacts"] = ["snow", f"pine{i}"]
for i in range(2):
    items[f"shoe{i}"]["contacts"] = ["snow", f"leg{i}"]
    items[f"glove{i}"]["contacts"] = [f"arm{i}"]
items["coat"]["contacts"] = ["pack", "arm0", "arm1", "leg0", "leg1", "scarf"]
items["head"]["contacts"] = ["hat", "mask", "scarf"]
(dest / "trek.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf8")
