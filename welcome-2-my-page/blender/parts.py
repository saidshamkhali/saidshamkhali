"""Modelling helpers shared by the king and his clothes."""
import bmesh
import bpy
from mathutils import Matrix, Vector

import kit

COLL = "King"

def step(x, lo, hi):
    u = min(max((x - lo) / (hi - lo), 0), 1)
    return u * u * (3 - 2 * u)


def skin(obj, rig, weights):
    """Bind to the rig. weights: a bone name, or func(co) -> {bone: weight}."""
    groups = {}
    for vert in obj.data.vertices:
        share = {weights: 1.0} if isinstance(weights, str) else weights(vert.co)
        for bone, value in share.items():
            if value > 1e-4:
                if bone not in groups:
                    groups[bone] = obj.vertex_groups.new(name=bone)
                groups[bone].add([vert.index], value, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    # Deform first, then smooth.
    obj.modifiers.move(len(obj.modifiers) - 1, 0)
    return obj


def blob(center, radii, mat, turn=None):
    data = bpy.data.meshes.new("blob")
    bm = bmesh.new()
    size = Matrix.Diagonal((*radii, 1)) if hasattr(radii, "__len__") else Matrix.Scale(radii, 4)
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1,
                              matrix=Matrix.Translation(center) @ (turn or Matrix()) @ size)
    bm.to_mesh(data)
    bm.free()
    data.shade_smooth()
    data.materials.append(mat)
    return kit.link(bpy.data.objects.new("blob", data), COLL)


def capsule(points, radius, mat):
    """A tube with rounded ends through the points."""
    pts = [Vector(p) for p in points]
    radii = list(radius) if hasattr(radius, "__len__") else [radius] * len(pts)
    a, b = (pts[0] - pts[1]).normalized(), (pts[-1] - pts[-2]).normalized()
    head = [(pts[0] + a * radii[0] * k, radii[0] * r) for k, r in ((.98, .2), (.8, .6), (.45, .89))]
    tail = [(pts[-1] + b * radii[-1] * k, radii[-1] * r) for k, r in ((.45, .89), (.8, .6), (.98, .2))]
    path = head + list(zip(pts, radii)) + tail
    return kit.tube("capsule", [p for p, _ in path], [r for _, r in path], mat, COLL, sides=12)


def spline(points, count):
    """Catmull-Rom through the points."""
    pts = [Vector(p) for p in points]
    pts = [2 * pts[0] - pts[1], *pts, 2 * pts[-1] - pts[-2]]
    out = []
    for i in range(count):
        t = i / (count - 1) * (len(pts) - 3)
        k = min(int(t), len(pts) - 4)
        u = t - k
        p0, p1, p2, p3 = pts[k:k + 4]
        out.append(.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                         + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3))
    return out


def merge(objs, name):
    """Join meshes that share one material, without remeshing."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mat = objs[0].data.materials[0]
    for obj in objs:
        data = bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
        data.transform(obj.matrix_world)
        bm.from_mesh(data)
        bpy.data.meshes.remove(data)
    for obj in objs:
        bpy.data.objects.remove(obj, do_unlink=True)
    data = bpy.data.meshes.new(name)
    bm.to_mesh(data)
    bm.free()
    data.materials.clear()
    data.materials.append(mat)
    data.shade_smooth()
    return kit.link(bpy.data.objects.new(name, data), COLL)
