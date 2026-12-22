"""Shapur I as a marble statue come to life: head, curls, ringed beard, crown, hands, boots, ribbons, plinth.

After the Sasanian reliefs: a crown of stepped battlements under a globe of hair, bunched curls, a beard drawn
through a ring, a pearl necklace and earrings, a belted tunic, a cloak on two rings, and pleated diadem ribbons.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import cloth
import garments
import kit
import king_rig as skeleton
from garments import gather, gem
from king_rig import ANKLE, ARM_Z, FINGER, KNUCKLE, SIDES, side
from kit import LOOP, TAU
from parts import COLL, blob, capsule, merge, skin, spline, step
from props import morph
from stone import marble

PLINTH, SIZE, TALL = .24, 1.36, 1.10            # a touch taller, as he is seen from above
PLACE, FACING = Vector((-.10, -1.62, PLINTH * SIZE * TALL)), -14
NAPE, HEAD = Vector((0, 0, 1.29)), .86          # the head and crown are modelled large, then drawn in


def mats():
    return {
        "skin": marble("Marble", "#F2DFC6", "#EBD3B4", rough=.40),
        "hair": marble("MarbleHair", "#9A7044", "#7E5932", rough=.44),
        "linen": marble("MarbleTunic", "#F4EDE0", "#D6C8B2", rough=.42),
        "trouser": marble("MarbleTrouser", "#E6D9C3", "#C9B697", rough=.42),
        "cloak": marble("MarbleCloak", "#E6D5B8", "#C2A87F", rough=.44),
        "lining": kit.material("Lining", "#0B8F95", rough=.45, coat=.25),
        "brow": kit.material("Brow", "#5E3D20", rough=.5),
        "plinth": marble("MarblePlinth", "#DDD0BB", "#B8A587", rough=.55),
        "lip": kit.material("Lip", "#C98371", rough=.42),
        "iris": kit.material("Iris", "#5A3118", rough=.15, coat=1),
        "pupil": kit.material("Pupil", "#0E0906", rough=.08, coat=1),
        "eye": kit.material("Eye", "#FFFBF2", rough=.15, coat=.8),
        "gold": kit.material("Gold", "#F2BF58", rough=.27, metal=1),
        "turquoise": kit.material("Turquoise", "#0FAFA6", rough=.22, coat=.8),
        "pearl": kit.material("Pearl", "#FBF6EE", rough=.16, coat=.9, sss=.1),
    }


# ------------------------------------------------------------ hands and boots

def build_hand(rig, m, tag, s):
    kx, ky, kz = KNUCKLE
    parts = [blob(side((.668, 0, ARM_Z), s), (.062, .054, .034), m["skin"]),
             capsule([side((.58, 0, ARM_Z), s), side((.66, 0, ARM_Z), s)], [.034, .040], m["skin"])]
    for i, y in enumerate((-.014, .013, .038)):
        short = 1 - .06 * i
        parts.append(capsule([side(p, s) for p in (
            (kx - .02, y, kz - .004), (kx + .020 * short, y, kz - .008), (kx + .026 * short, y, kz - .044),
            (kx - .012, y, kz - .056))], .0195 * short, m["skin"]))
    parts.append(capsule([side(p, s) for p in ((.640, -.040, 1.176), (.690, -.068, 1.158), (.728, -.050, 1.140))],
                         [.023, .021, .018], m["skin"]))
    parts.append(capsule([side((x, ky, kz), s) for x in (kx - .03, kx, kx + FINGER, kx + 2 * FINGER - .012)],
                         [.020, .0205, .0195, .0165], m["skin"]))
    hand = kit.fuse(parts, f"Hand.{tag}", voxel=.0055, smooth=5)

    def weights(co):
        x = abs(co.x)
        far = x > kx - .015 and co.y < ky + .016 and co.z > kz - .023 or x > kx + .05
        first = step(x, kx - .012, kx + .014) if far else 0
        second = step(x, kx + FINGER - .012, kx + FINGER + .012) if far else 0
        return {f"hand.{tag}": 1 - first, f"index1.{tag}": first - second, f"index2.{tag}": second}
    skin(hand, rig, weights)


def build_boot(rig, m, tag, s):
    x = ANKLE.x
    parts = [capsule([side(p, s) for p in ((x, .035, .045), (x, -.05, .046), (x, -.135, .038))], [.047, .050, .036], m["lining"]),
             capsule([side((x, .012, .14), s), side((x, .014, .06), s)], [.050, .050], m["lining"]),
             blob(side((x, -.165, .046), s), (.024, .030, .024), m["lining"])]
    boot = kit.fuse(parts, f"Boot.{tag}", voxel=.008, smooth=5)
    for vert in boot.data.vertices:
        vert.co.z = max(vert.co.z, .003)
    skin(boot, rig, f"foot.{tag}")
    strap = [side((x + .058 * math.cos(a), -.035, .016 + .088 * max(math.sin(a), 0) ** .8), s) for a in
             [math.pi * i / 14 for i in range(15)]]
    pieces = [{"gold": [kit.tube("Strap", strap, .0095, m["gold"], COLL, sides=8)]},
              gem(side((x, -.052, .104), s), Vector((0, -.6, .8)), .022, m)]
    gather(pieces, f"BootStrap.{tag}", rig, f"foot.{tag}")


# ---------------------------------------------------------------------- head

def snail(center, out, size, mat, spin=1, turn=0.0):
    """One carved curl: a cord wound up into a dome."""
    out = out.normalized()
    x = out.orthogonal().normalized()
    y = out.cross(x)
    path = []
    for i in range(20):
        u = i / 19
        a = turn + spin * TAU * 1.9 * u
        r = size * .74 * (1 - u) ** .8
        path.append(center + (x * math.cos(a) + y * math.sin(a)) * r + out * size * (.05 + .62 * u))
    return kit.tube("Snail", path, [size * (.36 - .06 * i / 19) for i in range(20)], mat, COLL, sides=7, subsurf=1)


def lock(path, radius, mat, rng, lobes=4):
    """A grooved, tapering strand of beard."""
    n = len(path)
    radii = [radius * (.70 + .30 * step(i / (n - 1), 0, .3)) * (1 - .62 * step(i / (n - 1), .7, 1.02)) for i in range(n)]
    rings, phase = kit.tube_rings(path, radii, 16), rng.uniform(0, TAU)
    for i, ring in enumerate(rings):
        for k in range(16):
            ring[k] = path[i] + (ring[k] - path[i]) * (1 + .13 * math.cos(lobes * TAU * k / 16 + phase + .35 * i))
    return kit.loft("Lock", rings, mat, COLL)


def eyelid(center, size, axis, reach, mat):
    """Part of a sphere shell, centred on axis: covers everything within `reach` degrees of it."""
    prof = [(max(math.sin(math.radians(reach) * i / 10), .003), math.cos(math.radians(reach) * i / 10)) for i in range(11)]
    prof += [(prof[-1][0] * .93, prof[-1][1] * .97)]
    lid = kit.lathe("Lid", [(r * size, z * size) for r, z in prof], mat, COLL, steps=32)
    lid.matrix_world = Matrix.Translation(center) @ Vector(axis).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    return lid


def build_head(rig, m):
    neck = kit.fuse([capsule([(0, .015, 1.15), (0, .012, 1.25), (0, 0, 1.38)], [.085, .068, .070], m["skin"]),
                     blob((0, .005, 1.13), (.150, .090, .105), m["skin"])], "Neck", voxel=.012)
    skin(neck, rig, lambda co: {"chest": 1 - step(co.z, 1.22, 1.32), "head": step(co.z, 1.22, 1.32)})
    parts = [blob((0, .012, 1.535), (.182, .192, .205), m["skin"]), blob((0, -.040, 1.405), (.136, .142, .122), m["skin"]),
             blob((0, -.098, 1.345), (.068, .068, .050), m["skin"]),
             capsule([(0, -.172, 1.572), (0, -.214, 1.512), (0, -.232, 1.474)], [.019, .025, .031], m["skin"]),
             blob((0, -.160, 1.578), (.110, .030, .020), m["skin"])]
    for s in (1, -1):
        parts += [blob((.096 * s, -.114, 1.446), (.048, .044, .038), m["skin"]),
                  blob((.030 * s, -.204, 1.466), (.021, .022, .017), m["skin"]),
                  blob((.186 * s, .012, 1.485), (.022, .036, .050), m["skin"], skeleton.rot(z=-18 * s))]
    head = kit.fuse(parts, "Head", voxel=.0075, smooth=5)
    tree = BVHTree.FromPolygons([v.co.copy() for v in head.data.vertices], [tuple(p.vertices) for p in head.data.polygons])

    def on_face(x, z, lift=0.0):
        hit, normal, _, _ = tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
        return hit + normal * lift
    skin(head, rig, "head")

    pile = {"eye": [], "iris": [], "pupil": [], "skin": [], "brow": [], "lip": []}
    for s in (1, -1):
        c = on_face(.074 * s, 1.527) + Vector((-.002 * s, .029, 0))
        look = Vector((.03 * s - .05, -1, .26)).normalized()
        turn = look.to_track_quat("Z", "Y").to_matrix().to_4x4()
        pile["eye"].append(blob(c, .0400, m["eye"]))
        pile["iris"].append(blob(c + look * .0306, (.0218, .0218, .0115), m["iris"], turn))
        pile["pupil"].append(blob(c + look * .0368, (.0118, .0118, .0070), m["pupil"], turn))
        pile["eye"].append(blob(c + look * .0430 + Vector((-.007, 0, .008)), .0042, m["eye"]))
        pile["skin"] += [eyelid(c, .0445, (.10 * s, -.05, 1), 50, m["skin"]),
                         eyelid(c, .0412, (.05 * s, -.16, -1), 48, m["skin"])]
        arc = [on_face((.024 + .100 * u) * s, 1.571 + .025 * math.sin(math.pi * (u * .80 + .14)), .009) for u in
               [i / 11 for i in range(12)]]
        pile["brow"].append(kit.tube("Brow", arc, [.0150 * (1 - .72 * (i / 11) ** 2.4) for i in range(12)], m["brow"], COLL))
    # A closed mouth with the corners just turned up.
    for z, thick, wide in ((1.4035, .0085, .054), (1.3885, .0115, .044)):
        arc = [on_face(x, z + 8.5 * x * x, .001) for x in [-wide + 2 * wide * i / 12 for i in range(13)]]
        pile["lip"].append(kit.tube("Lip", arc, [thick * (.30 + .70 * math.sin(math.pi * i / 12)) for i in range(13)],
                                    m["lip"], COLL))
    gather([pile], "Face", rig, "head")
    build_beard(rig, m, head, on_face)
    build_hair(rig, m)


def beard_line(a):
    stops = [(0, 1.362), (.30, 1.370), (.42, 1.425), (.75, 1.440), (1.15, 1.485), (1.45, 1.545), (9, 1.545)]
    for (a0, z0), (a1, z1) in zip(stops, stops[1:]):
        if a <= a1:
            return z0 + (z1 - z0) * (a - a0) / (a1 - a0)


def build_beard(rig, m, head, on_face):
    rng = random.Random(5)

    def inside(co):
        a = abs(math.atan2(co.x, -co.y))
        return a < 1.55 and 1.285 < co.z < beard_line(a)
    bm = bmesh.new()
    bm.from_mesh(head.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not inside(f.calc_center_median())], context="FACES")
    bm.normal_update()
    spots = [(f.calc_center_median(), f.normal.copy()) for f in bm.faces]
    for vert in bm.verts:
        vert.co += vert.normal * (-.004 if any(e.is_boundary for e in vert.link_edges) else .011)
    data = bpy.data.meshes.new("BeardBase")
    bm.to_mesh(data)
    bm.free()
    data.materials.clear()
    data.materials.append(m["hair"])
    data.shade_smooth()
    skin(kit.link(bpy.data.objects.new("BeardBase", data), COLL), rig, "head")
    rng.shuffle(spots)
    chosen = []
    for co, normal in spots:
        if normal.length > .5 and all((co - c).length > .027 for c, _ in chosen):
            chosen.append((co, normal))
    curls = [snail(co + n * .006, n, .0185, m["hair"], 1 if co.x > 0 else -1, rng.uniform(0, TAU)) for co, n in chosen]
    # The chin beard, drawn in through a gold ring and flaring out below it.
    knot = Vector((0, -.212, 1.232))
    for i in range(11):
        a = TAU * i / 11
        top = Vector((.058 * math.cos(a), -.142 + .040 * math.sin(a), 1.318 + .012 * math.sin(a)))
        end = knot + Vector((.030 * math.cos(a), -.004 + .026 * math.sin(a), -.092 - .012 * math.sin(3 * a)))
        mid = top.lerp(knot, .55) + Vector((.022 * math.cos(a), .014 * math.sin(a) - .010, 0))
        path = spline([top, mid, knot + Vector((.012 * math.cos(a), .012 * math.sin(a), 0)),
                       knot.lerp(end, .6) + Vector((.012 * math.cos(a), .010 * math.sin(a), 0)), end], 16)
        curls.append(lock(path, .0165, m["hair"], rng, 3))
    for s in (1, -1):
        for j in range(2):
            path = spline([on_face(x * s, z - .008 * j, lift) for x, z, lift in
                           ((.004, 1.432, .005), (.032, 1.434, .011), (.060, 1.424, .012), (.086, 1.428, .011), (.102, 1.446, .010))], 12)
            curls.append(lock(path, .0125, m["hair"], rng, 3))
    skin(merge(curls, "Beard"), rig, "head")
    ring = [knot + Vector((.030 * math.cos(b), .030 * math.sin(b), 0)) for b in [TAU * i / 24 for i in range(25)]]
    skin(kit.tube("BeardRing", ring, .0105, m["gold"], COLL), rig, "head")


def build_hair(rig, m):
    rng = random.Random(9)
    fringe = []
    for i in range(13):
        a = math.radians(-90 + (i - 6) * 13.5)
        p = Vector((.183 * math.cos(a), .012 + .193 * math.sin(a), 1.638))
        fringe.append(snail(p, Vector((math.cos(a), math.sin(a), .1)), .027, m["hair"], 1 if i % 2 else -1, a))
    skin(merge(fringe, "Fringe"), rig, "head")
    # Big round bunches at both sides, and curls down the back.
    curls = [blob((.232 * s, .045, 1.425), (.085, .098, .125), m["hair"]) for s in (1, -1)]
    curls.append(blob((0, .085, 1.470), (.185, .135, .150), m["hair"]))
    for center, radii, count in ((Vector((.232, .045, 1.425)), Vector((.102, .116, .146)), 34),
                                 (Vector((-.232, .045, 1.425)), Vector((.102, .116, .146)), 34),
                                 (Vector((0, .085, 1.470)), Vector((.200, .152, .165)), 48)):
        for i in range(count):
            z = 1 - 2 * (i + .5) / count
            a = i * 2.399963
            d = Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
            p = center + Vector((d.x * radii.x, d.y * radii.y, d.z * radii.z))
            if (p - Vector((0, -.02, 1.46))).length < .165 or p.y < -.055 and abs(p.x) < .175:
                continue
            curls.append(snail(p, d, rng.uniform(.040, .046), m["hair"], 1 if p.x > 0 else -1, rng.uniform(0, TAU)))
    skin(merge(curls, "Bunches"), rig, lambda co: {"head": 1 - .85 * step(1.56 - co.z, 0, .16), "hair": .85 * step(1.56 - co.z, 0, .16)})


def build_crown(rig, m):
    rx, ry, cy = .199, .209, .012

    def rim(a, z, lift=0.0):
        return Vector(((rx + lift) * math.cos(a), cy + (ry + lift) * math.sin(a), z))
    rows = ((1.640, .000), (1.640, .012), (1.652, .015), (1.708, .017), (1.720, .012), (1.720, -.012), (1.660, -.014))
    band = kit.loft("CrownBand", [[rim(TAU * i / 72, z, lift) for i in range(72)] for z, lift in rows], m["gold"], COLL,
                    caps=False, subsurf=1)
    skin(band, rig, "head")
    cap = [[rim(TAU * i / 48, z, k) for i in range(48)] for z, k in
           ((1.660, -.010), (1.715, -.014), (1.755, -.050), (1.782, -.105), (1.795, -.150))]
    skin(kit.loft("CrownCap", cap, m["lining"], COLL, subsurf=1), rig, "head")
    pieces, walls = [], []
    for i in range(36):
        pieces.append({"pearl": [blob(rim(TAU * i / 36, 1.646, .017), .0105, m["pearl"])]})
    for i in range(9):
        a = -TAU / 4 + TAU * i / 9
        out = Vector((math.cos(a), math.sin(a), 0))
        # A battlement of three steps.
        for wide, z0, z1 in ((.112, 1.712, 1.760), (.074, 1.756, 1.800), (.036, 1.796, 1.838)):
            block = kit.box("Merlon", (wide, .030, z1 - z0), m["gold"], COLL, rim(a, (z0 + z1) / 2, 0), bevel=.006, segments=3)
            block.rotation_euler.z = a + TAU / 4
            walls.append(block)
        pieces.append(gem(rim(a, 1.752, .018), out, .017, m, rim=False))
        pieces.append(gem(rim(a, 1.682, .017), out, .021, m))
        mid = a + TAU / 18
        pieces.append(gem(rim(mid, 1.682, .017), Vector((math.cos(mid), math.sin(mid), 0)), .013, m, rim=False))
    skin(merge(walls, "Battlements"), rig, "head")
    gather(pieces, "CrownGems", rig, "head")
    # The korymbos: his hair gathered up into a globe.
    center, r = Vector((0, .012, 1.940)), .128
    globe = [blob(center, r * .97, m["hair"]), capsule([(0, .012, 1.76), (0, .012, 1.86)], [.062, .066], m["hair"])]
    for i in range(62):
        z = 1 - 2 * (i + .5) / 62
        a = i * 2.399963
        d = Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
        if z > -.86:
            globe.append(snail(center + d * r, d, .0365, m["hair"], 1 if i % 2 else -1, a))
    skin(merge(globe, "Korymbos"), rig, "globe")
    tie = [Vector((.074 * math.cos(b), .012 + .074 * math.sin(b), 1.812)) for b in [TAU * i / 32 for i in range(33)]]
    skin(kit.tube("GlobeTie", tie, .013, m["turquoise"], COLL), rig, "globe")
    drops = []
    for s in (1, -1):
        c = Vector((.186 * s, -.092, 1.418))
        drops.append({"gold": [blob(c + Vector((0, 0, .030)), (.012, .012, .014), m["gold"])],
                      "pearl": [blob(c, .0225, m["pearl"])]})
    gather(drops, "Earrings", rig, "head")


RIBBON = NAPE + (Vector((0, .222, 1.668)) - NAPE) * HEAD


def build_ribbons(rig, m):
    """Pleated diadem ribbons. Each point follows the head a little later than the one before it."""
    poses = {f: skeleton.solve(rig, f) for f in range(1, LOOP + 1)}
    unrest = rig.data.bones["head"].matrix_local.inverted()

    def anchor(frame, s):
        frame = (frame - 1) % LOOP + 1
        low = int(frame)
        spots = [poses[(f - 1) % LOOP + 1].now["head"] @ unrest @ RIBBON + Vector((.045 * s, 0, 0)) for f in (low, low + 1)]
        return spots[0].lerp(spots[1], frame - low)
    n = 40
    for s in (1, -1):
        for k, (length, rise, spread, late) in enumerate(((.62, .02, .86, 11), (.52, -.34, .60, 9))):
            def verts(frame, s=s, length=length, rise=rise, spread=spread, late=late, k=k):
                t, spine = kit.beat(frame), []
                for i in range(n):
                    u = i / (n - 1)
                    p = anchor(frame - late * u, s)
                    swell = math.sin(TAU * (t / 2 - 1.15 * u) + k * 1.3 + (0 if s > 0 else .9))
                    p = p + Vector((s * spread * length * u, .22 * length * u + .035 * u * swell,
                                    length * (rise * u - .30 * u * u) + .062 * u ** .7 * swell))
                    spine.append(p)
                out = []
                for i, p in enumerate(spine):
                    u = i / (n - 1)
                    ahead = (spine[min(i + 1, n - 1)] - spine[max(i - 1, 0)]).normalized()
                    across = (Vector((0, -.35, 1)) - ahead * ahead.dot(Vector((0, -.35, 1)))).normalized()
                    face = ahead.cross(across)
                    half = .020 + .030 * step(u, 0, .35) + .010 * u
                    for j in range(7):
                        v = -1 + j / 3
                        pleat = .0065 * math.sin(TAU * 13 * u) * (1 - .3 * abs(v))
                        out.append(p + across * half * v + face * pleat)
                return out
            first = verts(1)
            ribbon = kit.loft("Ribbon", [first[i * 7:(i + 1) * 7] for i in range(n)], m["lining"], COLL, closed=False, subsurf=1)
            ribbon.data.materials.append(m["gold"])
            garments.inlay(ribbon, 6, lambda row, col: 1 if col in (0, 5) or row > 35 else 0)
            morph(ribbon, verts, hold=False)
            garments.thicken(ribbon, .007)
    skin(blob(RIBBON, (.056, .024, .030), m["gold"]), rig, "head")


# -------------------------------------------------------------------- plinth

def build_plinth(m):
    stone, gold, objs, bosses = m["plinth"], m["gold"], [], []
    for wide, deep, z0, z1 in ((1.10, .82, 0, .035), (1.02, .74, .035, .195), (1.08, .80, .195, PLINTH)):
        objs.append(kit.box("PlinthBlock", (wide, deep, z1 - z0), stone, COLL, (0, 0, (z0 + z1) / 2 - PLINTH), bevel=.010))

    def roundel(at, out):
        """A rosette inside a ring of pearls."""
        flat = out.to_track_quat("Z", "Y").to_matrix().to_4x4()
        x, y = flat.col[0].to_3d(), flat.col[1].to_3d()
        bits = [blob(at, (.018, .018, .014), gold, flat)]
        for i in range(8):
            a = TAU * i / 8
            d = x * math.cos(a) + y * math.sin(a)
            bits.append(blob(at + d * .032, (.016, .010, .010), gold, flat @ Matrix.Rotation(a, 4, "Z")))
        for i in range(18):
            a = TAU * i / 18
            bits.append(blob(at + (x * math.cos(a) + y * math.sin(a)) * .060, .0085, gold))
        return bits
    for i in range(5):
        bosses += roundel(Vector((-.40 + .20 * i, -.370, .115 - PLINTH)), Vector((0, -1, 0)))
    for i in range(3):
        for s in (1, -1):
            bosses += roundel(Vector((.510 * s, -.22 + .22 * i, .115 - PLINTH)), Vector((s, 0, 0)))
    merge(objs, "Plinth")
    merge(bosses, "PlinthGold")


def build():
    m = mats()
    rig = skeleton.build()
    for tag, s in SIDES.items():
        build_hand(rig, m, tag, s)
        build_boot(rig, m, tag, s)
    before = set(bpy.data.objects)
    build_head(rig, m)
    build_crown(rig, m)
    for obj in set(bpy.data.objects) - before:
        if obj.name != "Neck":
            for vert in obj.data.vertices:
                vert.co = NAPE + (vert.co - NAPE) * HEAD
    cloths = garments.build(rig, m)
    cloth.bake(rig, cloths)
    skeleton.animate(rig)
    build_ribbons(rig, m)
    build_plinth(m)
    root = kit.empty("KingRoot", "King", PLACE)
    root.rotation_euler.z = math.radians(FACING)
    root.scale = (SIZE, SIZE, SIZE * TALL)
    for obj in list(kit.collection(COLL).objects):
        if obj is not root and not obj.parent:
            obj.parent = root
