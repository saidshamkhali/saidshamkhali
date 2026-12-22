"""The awful web page itself: a flat yellow sheet, its title, the lights and the corner camera."""
import math
import random

import bpy
from mathutils import Vector

import kit
from kit import TAU, srgb

WIDE, DEEP, THICK = 6.4, 5.9, .05       # the page's top is z = 0
CORNER, HEIGHT, AWAY = -21, 41, 12.9    # camera: degrees round, degrees up, distance
TITLE = "WELCOME 2 MY PAGE"
INKS = ("#F0287E", "#19C5CF", "#4FCF1E", "#FF7A1A", "#8A36D6", "#2E5BEA")


def star(cx, cy, size, turn):
    return [(cx + size * (1 if i % 2 == 0 else .42) * math.cos(TAU * i / 10 + turn),
             cy + size * (1 if i % 2 == 0 else .42) * math.sin(TAU * i / 10 + turn), .0012) for i in range(10)]


def build_page():
    paper = kit.material("PageYellow", "#FFE600", rough=.8)
    ink = kit.material("PageStar", "#A052C8", rough=.6)
    kit.box("Sheet", (WIDE, DEEP, THICK), paper, "Page", (0, 0, -THICK / 2), bevel=.012)
    verts, faces = [], []
    rows, cols = 19, 20
    for r in range(rows):
        for c in range(cols):
            x = (c - (cols - 1) / 2 + (.25 if r % 2 else -.25)) * WIDE / (cols + .2)
            y = (r - (rows - 1) / 2) * DEEP / (rows + .2)
            base = len(verts)
            verts += star(x, y, .044, TAU / 4 + .15 * (-1) ** (r + c))
            faces.append(tuple(range(base, base + 10)))
    kit.mesh("Stars", verts, faces, ink, "Page", smooth=False)
    kit.box("Desk", (60, 60, .1), kit.material("Desk", "#A99BB0", rough=.75), "Page", (0, 10, -.1 - THICK), bevel=0)


def build_title():
    """Chunky letters lying at the top of the page, hopping along it one after another."""
    rng, x, letters = random.Random(4), 0.0, []
    for i, c in enumerate(TITLE):
        if c == " ":
            x += .88 if i == TITLE.rindex(" ") else .18     # his crown stands in the last gap
            continue
        curve = bpy.data.curves.new(f"Letter{i}", "FONT")
        curve.body, curve.size = c, .525
        curve.extrude, curve.offset = .040, .020
        curve.bevel_depth, curve.bevel_resolution = .016, 3
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        obj = kit.link(bpy.data.objects.new(f"Letter{i}", curve), "Title")
        bpy.context.view_layer.update()
        wide = obj.dimensions.x
        letters.append((obj, x + wide / 2, i))
        x += wide + .055
    for k, (obj, at, i) in enumerate(letters):
        color = INKS[(k * 5 + k // 6) % len(INKS)]
        obj.data.materials.append(kit.material(f"Letter{color}", color, rough=.34, coat=.35))
        spot = Vector((at - x / 2, DEEP / 2 - .36 + rng.uniform(-.03, .03), .20))
        tilt = rng.uniform(-.11, .11)

        def hop(frame, spot=spot, tilt=tilt, i=i):
            u = (kit.beat(kit.held(frame)) / 4 - i / len(TITLE) * .8) % 1.0
            up = math.sin(math.pi * min(u / .16, 1)) * .16
            return {"location": spot + Vector((0, 0, up)), "rotation_euler": (math.radians(34), 0, tilt)}
        kit.animate(obj, hop)


def area(name, loc, target, size, power, color):
    data = bpy.data.lights.new(name, "AREA")
    data.shape, data.size, data.energy, data.color = "DISK", size, power, srgb(color)[:3]
    obj = kit.link(bpy.data.objects.new(name, data), "Lights")
    obj.location = loc
    kit.look_at(obj, target)


def build_lights():
    area("Key", (-5.2, -4.6, 7.4), (0, 0, .6), 3.2, 700, "#FFF1DE")
    area("Fill", (5.5, -5.0, 4.5), (0, 0, .8), 5.0, 170, "#DDE4FF")
    area("Rim", (2.8, 6.0, 5.4), (0, 0, 1.0), 2.4, 420, "#FFFFFF")
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    back.inputs["Color"].default_value = srgb("#CFCBDD")
    back.inputs["Strength"].default_value = .34


def build_camera():
    data = bpy.data.cameras.new("Camera")
    data.lens = 56
    cam = kit.link(bpy.data.objects.new("Camera", data), "Lights")
    a, e = math.radians(CORNER), math.radians(HEIGHT)
    aim = Vector((-.14, -.80, .34))
    cam.location = aim + AWAY * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    kit.look_at(cam, aim)
    data.dof.use_dof = True
    data.dof.focus_distance, data.dof.aperture_fstop = AWAY - .9, 9
    bpy.context.scene.camera = cam


def build():
    build_page()
    build_title()
    build_lights()
    build_camera()
