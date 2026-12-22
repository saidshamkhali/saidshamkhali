"""Simulate the tunic and cloak, make the result loop, and bake it to absolute shape keys.

Two loops are simulated. The second is kept, and its last frames cross-fade into the end of
the first, whose next frame is the kept loop's frame 1: so the seam has no jump.
The result is cached in render/, keyed by the scripts that shape it.
"""
import hashlib
from pathlib import Path

import bpy
import numpy as np

import kit
import king_rig as skeleton
from kit import LOOP

HERE = Path(__file__).resolve().parent
FADE = 24


def digest():
    text = b"".join((HERE / f).read_bytes() for f in ("king_rig.py", "cloth.py", "garments.py", "parts.py"))
    return hashlib.sha1(text + repr((kit.FPS, kit.BEAT, kit.BEATS)).encode()).hexdigest()[:12]


def collider(obj, outer=0.010, friction=6):
    obj.modifiers.new("Collision", "COLLISION")
    obj.collision.thickness_outer = outer
    obj.collision.cloth_friction = friction


def add_cloth(obj, pin, touches, mass=.22, bending=.15):
    group = obj.vertex_groups.new(name="Pin")
    for vert in obj.data.vertices:
        group.add([vert.index], pin(vert.co), "REPLACE")
    obj.shape_key_add(name="Basis")
    rest = obj.shape_key_add(name="Rest")
    rest.value = 0
    mod = obj.modifiers.new("Cloth", "CLOTH")
    obj.modifiers.move(len(obj.modifiers) - 1, 1)
    s = mod.settings
    s.quality, s.mass, s.air_damping = 7, mass, 1.2
    s.tension_stiffness = s.compression_stiffness = 14
    s.shear_stiffness, s.bending_stiffness = 4, bending
    s.tension_damping = s.compression_damping = 6
    s.bending_damping = .6
    s.vertex_group_mass, s.pin_stiffness = "Pin", 1
    s.rest_shape_key = rest
    # Each garment only touches what it should, not every collider in the scene.
    group = bpy.data.collections.new(f"{obj.name}Touches")
    for name in touches:
        group.objects.link(bpy.data.objects[name])
    mod.collision_settings.collection = group
    mod.collision_settings.collision_quality = 3
    mod.collision_settings.distance_min = .008
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, 2 * LOOP


def simulate(rig, cloths):
    scene = bpy.context.scene
    skeleton.animate(rig, 0, 2 * LOOP)
    scene.frame_end = 2 * LOOP
    paused = []
    for obj in cloths:
        for mod in obj.modifiers:
            if mod.type in {"SUBSURF", "SOLIDIFY"} and mod.show_viewport:
                mod.show_viewport = False
                paused.append(mod)
    takes = {obj.name: np.empty((2 * LOOP, len(obj.data.vertices), 3), np.float32) for obj in cloths}
    for frame in range(1, 2 * LOOP + 1):
        scene.frame_set(frame)
        deps = bpy.context.evaluated_depsgraph_get()
        for obj in cloths:
            obj.evaluated_get(deps).data.vertices.foreach_get("co", takes[obj.name][frame - 1].ravel())
    for mod in paused:
        mod.show_viewport = True
    scene.frame_end = LOOP
    rig.animation_data_clear()
    out = {}
    for name, take in takes.items():
        first, second = take[:LOOP], take[LOOP:].copy()
        for i in range(FADE):
            u = (i + 1) / FADE
            w = u * u * (3 - 2 * u)
            j = LOOP - FADE + i
            second[j] = (1 - w) * second[j] + w * first[j]
        out[name] = relax(second, next(o for o in cloths if o.name == name))
    return out


def relax(take, obj, rounds=2):
    """Iron out pinches: smooth the free cloth along its own grid of rings."""
    around = obj["around"]
    pins = np.array([obj.vertex_groups["Pin"].weight(i) for i in range(len(obj.data.vertices))], np.float32)
    grid = take.reshape(len(take), -1, around, 3)
    free = .5 * (1 - pins.reshape(1, -1, around, 1))
    for _ in range(rounds):
        ring = (np.roll(grid, 1, 2) + np.roll(grid, -1, 2)) / 2
        if obj.get("open"):
            ring[:, :, [0, -1]] = grid[:, :, [0, -1]]
        length = ring.copy()
        length[:, 1:-1] = (grid[:, :-2] + grid[:, 2:]) / 2
        grid = grid + free * ((ring + length) / 2 - grid)
    return grid.reshape(take.shape)


def bake(rig, cloths):
    """Swap the live simulation for its looped result."""
    store = HERE.parent / "render" / f"cloth-{digest()}.npz"
    if store.exists():
        loops = dict(np.load(store))
    else:
        loops = simulate(rig, cloths)
        store.parent.mkdir(exist_ok=True)
        np.savez(store, **loops)
    for obj in cloths:
        for mod in [m for m in obj.modifiers if m.type in {"CLOTH", "ARMATURE"}]:
            obj.modifiers.remove(mod)
        obj.shape_key_clear()
        loop = loops[obj.name]
        obj.data.vertices.foreach_set("co", loop[0].ravel())
        for frame in range(0, LOOP + 2):
            key = obj.shape_key_add(name=f"f{frame:03d}", from_mix=False)
            key.interpolation = "KEY_LINEAR"
            key.data.foreach_set("co", loop[(frame - 1) % LOOP].ravel())
        keys = obj.data.shape_keys
        keys.use_relative = False
        for frame, block in enumerate(keys.key_blocks):
            keys.eval_time = block.frame
            keys.keyframe_insert("eval_time", frame=frame)
    return loops
