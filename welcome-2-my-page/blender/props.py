"""The clip art: six mismatched toys, each stuck in its own choppy little loop."""
import math

from mathutils import Matrix, Vector

import kit
from kit import LOOP, TAU, beat, held, wave
from parts import blob

COLL = "Props"


def morph(obj, verts_at, hold=True):
    """Drive a mesh through verts_at(frame), as absolute shape keys, one per frame."""
    for frame in range(0, LOOP + 2):
        key = obj.shape_key_add(name=f"f{frame:03d}", from_mix=False)
        key.interpolation = "KEY_LINEAR"
        key.data.foreach_set("co", [c for v in verts_at(held(frame) if hold else frame) for c in v])
    keys = obj.data.shape_keys
    keys.use_relative = False
    for frame, block in enumerate(keys.key_blocks):
        keys.eval_time = block.frame
        keys.keyframe_insert("eval_time", frame=frame)


def clip(obj, func):
    """Animate in held drawings."""
    kit.animate(obj, lambda frame: func(held(frame)))


def ball(name, radii, mat, loc=(0, 0, 0), parent=None, turn=(0, 0, 0)):
    prof = [(max(math.sin(math.pi * i / 16), .002), -math.cos(math.pi * i / 16)) for i in range(17)]
    obj = kit.lathe(name, prof, mat, COLL, parent, steps=32)
    obj.scale = radii if hasattr(radii, "__len__") else (radii,) * 3
    obj.location, obj.rotation_euler = loc, turn
    return obj


# -------------------------------------------------------------------- torch

def torch(loc):
    gold = kit.material("TorchGold", "#D79A2B", rough=.28, metal=1)
    root = kit.empty("Torch", COLL, loc)
    kit.lathe("TorchFoot", [(.001, 0), (.17, 0), (.18, .02), (.16, .05), (.10, .07), (.085, .11)], gold, COLL, root)
    rings = []
    for i in range(14):
        u = i / 13
        r = .070 + .030 * u
        rings.append([(r * (1 + .07 * math.cos(12 * a)) * math.cos(a), r * (1 + .07 * math.cos(12 * a)) * math.sin(a),
                       .10 + .52 * u) for a in [TAU * k / 96 for k in range(96)]])
    kit.loft("TorchColumn", rings, gold, COLL, root)
    kit.lathe("TorchBowl", [(.10, .60), (.13, .62), (.12, .65), (.17, .70), (.215, .78), (.225, .82), (.20, .82),
                            (.16, .77), (.001, .74)], gold, COLL, root)
    layers = (("Outer", "#FF4A00", .75, .185, .56, 0, 1.0), ("Mid", "#FF9500", .85, .125, .40, -.095, 1.3),
              ("Core", "#FFE45C", 1.0, .070, .25, -.150, 1.6))
    for name, color, power, wide, tall, front, speed in layers:
        mat = kit.material("Flame" + name, color, rough=.6, emit=power)
        # It only glows: lit from outside as well, it would wash out to pink.
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (0, 0, 0, 1)
        bsdf.inputs["Specular IOR Level"].default_value = 0

        def verts(frame, wide=wide, tall=tall, front=front):
            out, t = [], beat(frame)
            for i in range(18):
                u = i / 17
                r = wide * (math.sin(math.pi * min(u * .92 + .10, 1) ** .72) ** .9 + .02)
                lick = u ** 1.5
                dx = .11 * lick * math.sin(TAU * (t - 1.1 * u)) + .03 * lick * math.sin(TAU * (2 * t - 2 * u))
                dy = .05 * lick * math.cos(TAU * (t - .9 * u))
                high = tall * (1 + .10 * math.sin(TAU * 2 * t + front * 30)) * u
                for k in range(20):
                    a = TAU * k / 20
                    curl = 1 + .20 * u * math.cos(3 * a + TAU * t)
                    out.append((r * curl * math.cos(a) + dx + front * .4, r * curl * math.sin(a) + dy + front, .77 + high))
            return out
        first = verts(1)
        flame = kit.loft("Flame" + name, [first[i * 20:(i + 1) * 20] for i in range(18)], mat, COLL, root)
        flame.visible_shadow = False
        morph(flame, verts)


# -------------------------------------------------------------------- globe

def globe(loc):
    bronze = kit.material("GlobeBronze", "#8A5A35", rough=.3, metal=1)
    sea = kit.material("GlobeSea", "#1E86EE", rough=.22, coat=.5)
    if not sea.get("ready"):
        nodes, links = sea.node_tree.nodes, sea.node_tree.links
        bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        coord, noise = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 1.55, 3
        ramp = nodes.new("ShaderNodeValToRGB")
        for element, (at, color) in zip(ramp.color_ramp.elements, ((.525, "#1E86EE"), (.537, "#7ADB2E"))):
            element.position, element.color = at, kit.srgb(color)
        links.new(coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs[0])
        links.new(ramp.outputs[0], bsdf.inputs["Base Color"])
        sea["ready"] = True
    root = kit.empty("Globe", COLL, loc)
    kit.lathe("GlobeFoot", [(.001, 0), (.25, 0), (.26, .025), (.22, .055), (.09, .08), (.05, .13), (.045, .22)],
              bronze, COLL, root)
    tilt = kit.empty("GlobeTilt", COLL, (0, 0, .64), root)
    tilt.rotation_euler = (0, math.radians(23), 0)
    arc = [Vector((-.435 * math.cos(a), 0, .435 * math.sin(a))) for a in
           [math.radians(-92 + 184 * i / 30) for i in range(31)]]
    kit.tube("GlobeArm", arc, .024, bronze, COLL, tilt)
    for s in (1, -1):
        kit.tube("GlobePin", [(0, 0, .36 * s), (0, 0, .45 * s)], .020, bronze, COLL, tilt)
    world = ball("GlobeBall", .375, sea, parent=tilt)
    clip(world, lambda f: {"rotation_euler": (0, 0, TAU * 2 * ((f - 1) % LOOP) / LOOP)})


# --------------------------------------------------------------------- dice

PIPS = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (-1, 1), (1, -1), (1, 1)],
        5: [(-1, -1), (-1, 1), (1, -1), (1, 1), (0, 0)], 6: [(-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1)]}


def die(loc, size, yaw, phase, axis):
    white = kit.material("DieWhite", "#FAF6EC", rough=.25, coat=.5)
    black = kit.material("DiePip", "#17131C", rough=.3)
    root = kit.empty("Die", COLL, loc)
    root.rotation_euler.z = yaw
    cube = kit.box("DieCube", (size,) * 3, white, COLL, parent=root, bevel=size * .16, segments=6)
    half = size / 2
    sides = {1: ("Z", 1), 6: ("Z", -1), 2: ("Y", -1), 5: ("Y", 1), 3: ("X", 1), 4: ("X", -1)}
    for number, (face, sign) in sides.items():
        for a, b in PIPS[number]:
            a, b = a * size * .24, b * size * .24
            at = {"Z": (a, b, sign * half), "Y": (a, sign * half, b), "X": (sign * half, a, b)}[face]
            flat = [size * .085] * 3
            flat["XYZ".index(face)] = size * .022
            ball("Pip", flat, black, at, cube)

    def bounce(frame):
        t = (beat(frame) + phase) % kit.BEATS
        n, u = int(t), t - int(t)
        spin = (n + u * u * (3 - 2 * u)) * TAU / 4
        # Turning on an edge needs more room under it than lying flat.
        clear = half * (abs(math.cos(spin)) + abs(math.sin(spin)))
        return {"location": (0, 0, clear + .36 * 4 * u * (1 - u)),
                "rotation_euler": (spin, 0, 0) if axis == "X" else (0, spin, 0)}
    clip(cube, bounce)


# --------------------------------------------------------------------- lamp

def lamp(loc):
    steel = kit.material("LampSteel", "#C6C9D2", rough=.22, metal=1)
    root = kit.empty("Lamp", COLL, loc)
    kit.lathe("LampBase", [(.001, 0), (.235, 0), (.24, .02), (.11, .24), (.105, .27), (.195, .46), (.19, .48), (.001, .48)],
              steel, COLL, root)
    kit.lathe("LampCap", [(.112, 1.11), (.115, 1.13), (.085, 1.29), (.075, 1.31), (.001, 1.315)], steel, COLL, root)
    glass = kit.material("LampLiquid", "#8A22E8", rough=.06, coat=1, emit=.55, emit_color="#8A1CF0")
    bsdf = next(n for n in glass.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Alpha"].default_value = .42
    shell = kit.lathe("LampGlass", [(.18, .475), (.198, .52), (.190, .66), (.150, .92), (.112, 1.12)], glass, COLL, root)
    shell.visible_shadow = False
    wax = kit.material("LampWax", "#FF3FB4", rough=.35, emit=1.7, emit_color="#FF2FA8")
    ball("LampPool", (.155, .155, .065), wax, (0, 0, .53), root)
    for size, side, phase, cycles in ((.082, .035, 0, 1), (.062, -.045, .42, 1), (.048, .02, .7, 2)):
        bubble = ball("LampBlob", size, wax, parent=root)

        def drift(frame, size=size, side=side, phase=phase, cycles=cycles):
            t = beat(frame) / kit.BEATS * cycles + phase
            up, speed = .5 - .5 * math.cos(TAU * t), abs(math.sin(TAU * t))
            stretch = 1 + .45 * speed
            return {"location": (side * math.sin(TAU * t + 1), .03 * math.cos(TAU * t), .57 + .44 * up),
                    "scale": (size / math.sqrt(stretch), size / math.sqrt(stretch), size * stretch)}
        clip(bubble, drift)


# --------------------------------------------------------------------- duck

def duck(loc):
    yellow = kit.material("DuckYellow", "#FFD000", rough=.3, coat=.45)
    orange = kit.material("DuckOrange", "#E84E00", rough=.45, coat=.15)
    black = kit.material("DuckShades", "#101014", rough=.08, coat=1)
    root = kit.empty("Duck", COLL, loc)
    root.rotation_euler.z = math.radians(-6)
    body = kit.empty("DuckBody", COLL, (0, 0, .42), root)
    trunk = kit.fuse([blob((0, .02, 0), (.285, .265, .255), yellow), blob((0, -.07, .08), (.215, .20, .20), yellow),
                      blob((0, .27, .11), (.10, .17, .085), yellow, Matrix.Rotation(.75, 4, "X"))], "DuckTrunk", voxel=.014, smooth=12)
    for home in list(trunk.users_collection):
        home.objects.unlink(trunk)
    kit.collection(COLL).objects.link(trunk)
    trunk.parent = body
    head = kit.empty("DuckHead", COLL, (0, -.06, .36), body)
    ball("DuckSkull", (.205, .20, .20), yellow, (0, 0, 0), head)
    ball("DuckTuft", (.035, .075, .05), yellow, (0, .04, .20), head, (.6, 0, 0))
    ball("DuckBillTop", (.105, .130, .038), orange, (0, -.215, -.045), head, (-.10, 0, 0))
    ball("DuckBillLow", (.085, .100, .028), orange, (0, -.195, -.085), head, (.12, 0, 0))
    for s in (1, -1):
        lens = kit.box("DuckLens", (.150, .035, .105), black, COLL, (.085 * s, -.185, .035), head, bevel=.030,
                       segments=6, taper=1.10)
        lens.rotation_euler = (-.10, 0, .30 * s)
        kit.tube("DuckTemple", [(.155 * s, -.165, .06), (.205 * s, -.06, .055), (.198 * s, .06, .045)], .011, black,
                 COLL, head)
        wing = kit.empty("DuckWing", COLL, (.235 * s, .0, .08), body)
        ball("DuckWingPad", (.060, .125, .175), yellow, (.065 * s, .01, -.11), wing, (0, -.42 * s, 0))

        def flap(frame, s=s):
            return {"rotation_euler": (0, -s * (.95 + .60 * wave(frame, 1, .25 * s)), 0)}
        clip(wing, flap)
        foot = kit.empty("DuckFoot", COLL, (.115 * s, -.03, 0), root)
        kit.tube("DuckLeg", [(0, .02, .03), (0, .02, .24)], .030, orange, COLL, foot)
        ball("DuckSole", (.085, .125, .030), orange, (0, -.045, .030), foot)
        for k in (-1, 0, 1):
            ball("DuckToe", (.030, .055, .025), orange, (.050 * k, -.140, .028), foot, (0, 0, -.35 * k))

        def stomp(frame, s=s):
            up = max(math.sin(math.pi * beat(frame)) * s, 0)
            return {"location": (.115 * s + .05 * s * up, -.03 - .03 * up, .13 * up), "rotation_euler": (-.45 * up, .25 * s * up, 0)}
        clip(foot, stomp)
    kit.tube("DuckBridge", [(-.04, -.205, .05), (0, -.212, .055), (.04, -.205, .05)], .014, black, COLL, head)
    clip(body, lambda f: {"location": (.045 * math.sin(math.pi * beat(f)), 0, .42 + .035 * kit.bounce(f)),
                          "rotation_euler": (0, .16 * math.sin(math.pi * beat(f)), .12 * math.sin(math.pi * beat(f)))})
    clip(head, lambda f: {"rotation_euler": (.10 * math.cos(TAU * beat(f)), -.20 * math.sin(math.pi * beat(f)), 0)})


# -------------------------------------------------------------------- jelly

def jelly(loc):
    red = kit.material("Jelly", "#E8103A", rough=.10, coat=.8, sss=.65)
    bsdf = next(n for n in red.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Transmission Weight"].default_value = .35
    bsdf.inputs["Subsurface Scale"].default_value = .12
    plate = kit.material("Plate", "#F3EEF0", rough=.18, coat=.6)
    root = kit.empty("Jelly", COLL, loc)
    kit.lathe("JellyPlate", [(.001, .012), (.26, .012), (.28, 0), (.32, .012), (.50, .055), (.505, .068), (.49, .070),
                             (.32, .034), (.001, .030)], plate, COLL, root, steps=64)
    profile = [(.425, .035), (.435, .07), (.415, .16), (.375, .28), (.335, .38), (.295, .445), (.235, .485),
               (.175, .490), (.130, .465), (.100, .42), (.060, .405), (.002, .402)]

    def verts(frame):
        t, out = beat(frame), []
        sway = math.sin(TAU * t)
        for r, z in profile:
            h = max(z - .035, 0) / .45
            squash = 1 - .07 * math.cos(2 * TAU * t) * h
            for k in range(80):
                a = TAU * k / 80
                lobe = 1 + .085 * (abs(math.cos(5 * a)) - .5) * min(r / .2, 1)
                jig = 1 + .035 * h * math.sin(2 * TAU * t + 2 * a)
                rr = r * lobe * jig / math.sqrt(squash)
                out.append((rr * math.cos(a) + .115 * h ** 1.3 * sway, rr * math.sin(a) + .05 * h ** 1.3 * math.cos(TAU * t),
                            .035 + (z - .035) * squash))
        return out
    first = verts(1)
    body = kit.loft("JellyBody", [first[i * 80:(i + 1) * 80] for i in range(len(profile))], red, COLL, root)
    morph(body, verts)


def build():
    torch((-2.62, -.35, 0))
    globe((-1.55, .62, 0))
    duck((-1.95, -1.80, 0))
    die((1.42, -2.30, 0), .34, .35, 0, "X")
    die((2.28, -2.32, 0), .34, -.30, .5, "Y")
    lamp((2.62, .45, 0))
    jelly((2.32, -.80, 0))
    for obj in kit.collection(COLL).objects:
        if not obj.parent:
            obj.scale = (1.22,) * 3
