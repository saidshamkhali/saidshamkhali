"""Shared settings, materials, mesh builders and keyframe helpers for Welcome 2 My Page."""
import math

import bmesh
import bpy
from mathutils import Vector

FPS = 30
BEAT = 15            # frames per beat: 120 BPM
BEATS = 8            # two bars of four
LOOP = BEAT * BEATS  # 120 frames, 4 seconds
HOLD = 3             # the clip art holds each drawing for 3 frames, like a cheap GIF; the king does not

TAU = math.tau


def srgb(code, alpha=1.0):
    """#RRGGBB as linear RGBA."""
    code = code.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(code[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, alpha)


# ---------------------------------------------------------------- materials

def material(name, color, rough=0.45, metal=0.0, sss=0.0, coat=0.0,
             sheen=0.0, emit=0.0, emit_color=None, bump=None):
    """A Principled material, created once per name.

    bump: (scale, strength) of a fine noise, so big surfaces are never dead flat.
    """
    found = bpy.data.materials.get(name)
    if found:
        return found
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    rgba = srgb(color)
    values = {
        "Base Color": rgba, "Roughness": rough, "Metallic": metal,
        "Subsurface Weight": sss, "Coat Weight": coat, "Coat Roughness": 0.12,
        "Sheen Weight": sheen, "Sheen Roughness": 0.4,
        "Emission Color": srgb(emit_color) if emit_color else rgba,
        "Emission Strength": emit,
    }
    for key, value in values.items():
        bsdf.inputs[key].default_value = value
    if sss:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.04
    if bump:
        coord = nodes.new("ShaderNodeTexCoord")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump[0]
        noise.inputs["Detail"].default_value = 4
        node = nodes.new("ShaderNodeBump")
        node.inputs["Strength"].default_value = bump[1]
        node.inputs["Distance"].default_value = 0.01
        links.new(coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], node.inputs["Height"])
        links.new(node.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = rgba
    return mat


# ------------------------------------------------------------------ objects

def collection(name):
    found = bpy.data.collections.get(name)
    if not found:
        found = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(found)
    return found


def link(obj, coll, parent=None):
    collection(coll).objects.link(obj)
    if parent:
        obj.parent = parent
    return obj


def empty(name, coll, loc=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_size = 0.1
    obj.location = loc
    return link(obj, coll, parent)


def mesh(name, verts, faces, mat, coll, parent=None, smooth=True, subsurf=0,
         bevel=0.0, segments=3):
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(v) for v in verts], [], faces)
    data.validate()
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    if smooth:
        data.shade_smooth()
    if mat:
        data.materials.append(mat)
    obj = link(bpy.data.objects.new(name, data), coll, parent)
    if bevel:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments = bevel, segments
        mod.limit_method = "ANGLE"
        mod.harden_normals = True
    if subsurf:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = mod.render_levels = subsurf
    return obj


def box(name, size, mat, coll, loc=(0, 0, 0), parent=None, bevel=0.02,
        segments=4, taper=1.0):
    """A bevelled box centred on loc. taper scales the top face."""
    x, y, z = (s / 2 for s in size)
    t = taper
    verts = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
             (-x * t, -y * t, z), (x * t, -y * t, z), (x * t, y * t, z), (-x * t, y * t, z)]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    obj = mesh(name, verts, faces, mat, coll, parent, bevel=bevel, segments=segments)
    obj.location = loc
    return obj


def loft(name, rings, mat, coll, parent=None, closed=True, caps=True, subsurf=1):
    """Skin a list of equally long point rings."""
    count = len(rings[0])
    verts = [p for ring in rings for p in ring]
    faces = []
    for r in range(len(rings) - 1):
        for i in range(count if closed else count - 1):
            j = (i + 1) % count
            faces.append((r * count + i, r * count + j, (r + 1) * count + j, (r + 1) * count + i))
    if caps and closed:
        faces.append(tuple(reversed(range(count))))
        faces.append(tuple((len(rings) - 1) * count + i for i in range(count)))
    return mesh(name, verts, faces, mat, coll, parent, subsurf=subsurf)


def lathe(name, profile, mat, coll, parent=None, steps=48, subsurf=1):
    """Spin (radius, z) pairs round Z."""
    rings = [[(r * math.cos(TAU * i / steps), r * math.sin(TAU * i / steps), z)
              for i in range(steps)] for r, z in profile]
    return loft(name, rings, mat, coll, parent, subsurf=subsurf)


def tube_rings(points, radii, sides=10):
    """Rings along a path, carried by a parallel-transported frame so it never twists."""
    pts = [Vector(p) for p in points]
    tangents = []
    for i in range(len(pts)):
        tangents.append((pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized())
    side = tangents[0].orthogonal().normalized()
    rings = []
    for i, (p, t) in enumerate(zip(pts, tangents)):
        if i:
            side = tangents[i - 1].rotation_difference(t) @ side
        up = t.cross(side)
        rad = radii[i] if hasattr(radii, "__len__") else radii
        rings.append([p + rad * (math.cos(TAU * k / sides) * side + math.sin(TAU * k / sides) * up)
                      for k in range(sides)])
    return rings


def tube(name, points, radii, mat, coll, parent=None, sides=10, subsurf=1):
    return loft(name, tube_rings(points, radii, sides), mat, coll, parent, subsurf=subsurf)


def fuse(objs, name, voxel=0.02, smooth=6):
    """Join closed meshes and voxel-remesh them into one organic surface."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for obj in objs:
        data = obj.evaluated_get(deps).to_mesh()
        data.transform(obj.matrix_world)
        bm.from_mesh(data)
        obj.evaluated_get(deps).to_mesh_clear()
    target = objs[0]
    mats = [m for m in target.data.materials]
    data = bpy.data.meshes.new(name)
    bm.to_mesh(data)
    bm.free()
    for mat in mats:
        data.materials.append(mat)
    out = bpy.data.objects.new(name, data)
    target.users_collection[0].objects.link(out)
    for obj in objs:
        bpy.data.objects.remove(obj, do_unlink=True)
    remesh = out.modifiers.new("Remesh", "REMESH")
    remesh.mode, remesh.voxel_size, remesh.use_smooth_shade = "VOXEL", voxel, True
    relax = out.modifiers.new("Relax", "SMOOTH")
    relax.factor, relax.iterations = 0.5, smooth
    deps = bpy.context.evaluated_depsgraph_get()
    baked = bpy.data.meshes.new_from_object(out.evaluated_get(deps))
    baked.name = name
    out.modifiers.clear()
    out.data = baked
    baked.shade_smooth()
    return out


# ---------------------------------------------------------------- animation

def beat(frame):
    """Position in the loop, in beats (0 up to BEATS)."""
    return ((frame - 1) % LOOP) / BEAT


def wave(frame, per_beat=1.0, phase=0.0):
    """A sine that completes per_beat cycles each beat; seamless when BEATS * per_beat is whole."""
    return math.sin(TAU * (beat(frame) * per_beat + phase))


def bounce(frame, phase=0.0):
    """1 at the top of each hop, 0 on the beat."""
    return abs(math.sin(math.pi * (beat(frame) + phase)))


def held(frame):
    """The frame whose drawing the clip art is showing."""
    return (frame - 1) // HOLD * HOLD + 1


def animate(obj, func, step=1):
    """Key obj from func(frame) -> {channel: value}, for the loop plus one frame.

    The extra key equals frame 1, so motion blur at the seam sees the right velocity.
    """
    obj.rotation_mode = "XYZ"
    for frame in range(0, LOOP + 2, step):
        for channel, value in func(frame).items():
            setattr(obj, channel, value)
            obj.keyframe_insert(channel, frame=frame)


def morph(obj, verts_at):
    """Drive a mesh through verts_at(frame) for the whole loop, with absolute shape keys."""
    for frame in range(0, LOOP + 2):
        key = obj.shape_key_add(name=f"f{frame:03d}", from_mix=False)
        key.interpolation = "KEY_LINEAR"
        key.data.foreach_set("co", [c for v in verts_at(frame) for c in v])
    keys = obj.data.shape_keys
    keys.use_relative = False
    for frame, block in enumerate(keys.key_blocks):
        keys.eval_time = block.frame
        keys.keyframe_insert("eval_time", frame=frame)


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
