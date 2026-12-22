"""Royal dress: pleated tunic, rippled trousers, sleeves, belt, and a cloak held by two rings."""
import math

import bpy
from mathutils import Vector

import cloth
import kit
from kit import TAU
from king_rig import ANKLE, ARM_Z, ELBOW, KNEE, SIDES, side
from parts import COLL, blob, capsule, merge, skin, spline, step

TUNIC = [  # z, half width, half depth
    (1.268, .095, .088), (1.262, .118, .098), (1.240, .160, .110), (1.205, .196, .122), (1.150, .206, .134),
    (1.070, .198, .136), (.985, .182, .130), (.925, .170, .126), (.895, .168, .126), (.860, .186, .143),
    (.800, .222, .180), (.720, .264, .220), (.640, .300, .256), (.575, .324, .280)]
AROUND, DOWN = 112, 58
WIND = 1200


def on_tunic(a, z, lift=0.0):
    """A point on the tunic's plain shape at angle a (front is -90 degrees)."""
    for (z0, x0, y0), (z1, x1, y1) in zip(TUNIC, TUNIC[1:]):
        if z >= z1:
            u = (z0 - z) / (z0 - z1)
            return Vector(((x0 + (x1 - x0) * u + lift) * math.cos(a), (y0 + (y1 - y0) * u + lift) * math.sin(a), z))
    return Vector((TUNIC[-1][1] * math.cos(a), TUNIC[-1][2] * math.sin(a), z))


def torso(co):
    """Weights for anything worn on the trunk."""
    up, mid, low = step(co.z, 1.0, 1.12), step(co.z, .87, .97), step(.80 - co.z, 0, .40) * .7
    left = step(co.x, -.16, .16)
    return {"chest": up, "spine": mid - up, "hips": (1 - mid) * (1 - low),
            "thigh.L": (1 - mid) * low * left, "thigh.R": (1 - mid) * low * (1 - left)}


def inlay(obj, columns, pick):
    """Give each quad of a grid its own material: pick(row, column) -> slot."""
    for poly in obj.data.polygons:
        poly.material_index = pick(poly.index // columns, poly.index % columns)


def tile(row, col):
    """A row of jewelled tiles round the skirt: a turquoise stone in a square of gold."""
    a, b = abs(row), min(col % 14, -col % 14)
    return 2 if a + b == 0 else 1 if max(a, b) == 1 else 0


def thicken(obj, depth=.010):
    mod = obj.modifiers.new("Thick", "SOLIDIFY")
    mod.thickness, mod.offset = depth, -1


def build_tunic(rig, m):
    rings = []
    for rx, ry, z in spline([Vector((rx, ry, z)) for z, rx, ry in TUNIC], DOWN):
        loose = step(.88 - z, 0, .26)
        ring = []
        for i in range(AROUND):
            a = TAU * i / AROUND
            pleat = .036 * loose * (.7 * math.cos(14 * a) + .3 * math.cos(7 * a + 1))
            snug = .0045 * math.sin(62 * z + 2.2 * math.cos(2 * a)) * step(z, .93, 1.0) * step(1.23, z, z + .06)
            k = 1 + (pleat + snug) / rx
            dip = -.026 * step(z, 1.235, 1.268) * max(-math.sin(a), 0) ** 2
            ring.append((rx * k * math.cos(a), ry * k * math.sin(a), z + dip))
        rings.append(ring)
    tunic = kit.loft("Tunic", rings, m["linen"], COLL, caps=False, subsurf=1)
    tunic.data.materials.append(m["gold"])
    tunic.data.materials.append(m["turquoise"])
    front = AROUND * 3 // 4
    last = DOWN - 2

    def pick(row, col):
        off = abs(col - front + .5)
        if row <= 2 or row in (last - 6, last, last - 1):
            return 1
        if last - 6 < row < last - 1:
            return 2 if col % 8 in (2, 3, 4) and last - 5 < row + 1 < last - 1 else 1
        if off < 4.6:
            return 2 if off < 1.6 and row % 7 in (3, 4, 5) else 1
        return tile(row - 41, col - front)
    inlay(tunic, AROUND, pick)
    skin(tunic, rig, torso)
    thicken(tunic)
    tunic["around"] = AROUND
    return tunic


def build_trousers(rig, m):
    """Full, rippling legs gathered at the ankle, as on all his reliefs."""
    for tag, s in SIDES.items():
        path = spline([side(p, s) for p in ((.088, .005, .80), (.100, .005, .62), KNEE + Vector((.01, .005, 0)),
                                            (.105, .012, .26), (ANKLE.x, .012, .125), (ANKLE.x, .012, .085))], 54)
        rings = []
        for i, p in enumerate(path):
            u = i / 53
            r = .104 + .032 * math.sin(math.pi * min(u / .92, 1)) ** .8 - .054 * step(u, .72, .93)
            ring = []
            for k in range(56):
                a = TAU * k / 56
                fall = math.sin(TAU * 8.5 * u + 1.7 * math.sin(a + .5) + .8 * math.sin(3 * a))
                gather = .10 * math.cos(16 * a) * step(u, .74, .90)
                rr = r * (1 + .050 * fall * step(u, .05, .2) * (1 - step(u, .86, .93)) + gather * .5)
                ring.append((p.x + rr * math.cos(a), p.y + rr * math.sin(a), p.z))
            rings.append(ring)
        leg = kit.loft(f"Trousers.{tag}", rings, m["trouser"], COLL, subsurf=1)
        leg.data.materials.append(m["gold"])
        leg.data.materials.append(m["turquoise"])
        inlay(leg, 56, lambda row, col: (2 if col % 7 in (2, 3) and row == 50 else 1) if row >= 49 else 0)
        skin(leg, rig, lambda co, tag=tag: {
            "hips": .5 * step(co.z, .66, .80), f"thigh.{tag}": step(co.z, .33, .54) * (1 - .5 * step(co.z, .66, .80)),
            f"shin.{tag}": (1 - step(co.z, .33, .54))})


def build_sleeves(rig, m):
    for tag, s in SIDES.items():
        rings = []
        for i in range(46):
            u = i / 45
            x = .118 + .487 * u
            r = .080 - .020 * step(u, 0, .45) - .012 * step(u, .5, .9) + (.008 if u > .90 else 0)
            crush = .0065 * (math.exp(-((x - ELBOW) / .07) ** 2) + .45)
            ring = []
            for k in range(40):
                a = TAU * k / 40
                rr = r + (crush * math.sin(62 * u + 1.6 * math.cos(a)) if .06 < u < .90 else 0)
                ring.append(side((x, rr * math.cos(a), ARM_Z + rr * math.sin(a)), s))
            rings.append(ring)
        sleeve = kit.loft(f"Sleeve.{tag}", rings, m["linen"], COLL, caps=False, subsurf=1)
        sleeve.data.materials.append(m["gold"])
        sleeve.data.materials.append(m["turquoise"])

        def pick(row, col):
            if row >= 40 or 14 <= row <= 17:
                return 2 if col % 8 in (2, 3, 4) and row in (15, 16, 42, 43) else 1
            return 0
        inlay(sleeve, 40, pick)

        def arm(co, tag=tag):
            x = abs(co.x)
            root, fore = 1 - step(x, .13, .23), step(x, ELBOW - .06, ELBOW + .06)
            return {"chest": root, f"upper_arm.{tag}": (1 - root) * (1 - fore), f"forearm.{tag}": (1 - root) * fore}
        skin(sleeve, rig, arm)
        thicken(sleeve, .008)


def gem(center, normal, size, m, rim=True):
    """A turquoise dome in a gold setting."""
    turn = normal.to_track_quat("Z", "Y").to_matrix().to_4x4()
    out = {"turquoise": [blob(center + normal * size * .25, (size * .74, size * .74, size * .42), m["turquoise"], turn)]}
    if rim:
        out["gold"] = [blob(center, (size, size, size * .34), m["gold"], turn)]
    return out


def gather(pieces, name, rig, weights):
    """Merge a pile of {material: [objects]} dicts into one skinned object per material."""
    pile = {}
    for piece in pieces:
        for key, objs in piece.items():
            pile.setdefault(key, []).extend(objs)
    for key, objs in pile.items():
        skin(merge(objs, f"{name}.{key}"), rig, weights)


def build_jewels(rig, m):
    band = []
    for z, lift in ((.868, .010), (.872, .017), (.925, .019), (.930, .010)):
        band.append([on_tunic(TAU * i / 72, z, lift) for i in range(72)])
    belt = kit.loft("Belt", band, m["gold"], COLL, caps=False, subsurf=1)
    skin(belt, rig, torso)
    pieces = []
    for i in range(14):
        a = -TAU / 4 + TAU * (i + .5) / 14
        p = on_tunic(a, .899, .018)
        pieces.append(gem(p, Vector((p.x, p.y * 1.4, 0)).normalized(), .019, m))
    pieces.append(gem(on_tunic(-TAU / 4, .899, .024), Vector((0, -1, 0)), .044, m))
    pieces.append(gem(on_tunic(-TAU / 4, .962, .012), Vector((0, -1, .15)), .027, m))
    gather(pieces, "BeltGems", rig, torso)

    pearls = []
    for i in range(30):
        a = TAU * i / 30
        drop = .050 * max(-math.sin(a), 0) ** 2
        pearls.append(blob(on_tunic(a, 1.222 - drop, .012), .0185, m["pearl"]))
    skin(merge(pearls, "Necklace"), rig, "chest")

    # The cloak's front bands run to a pair of gold rings on the chest.
    rings = []
    for s in (1, -1):
        path = spline([on_tunic(math.radians(a if s > 0 else 180 - a), z, lift) for a, z, lift in
                       ((38, 1.232, .020), (8, 1.222, .022), (-28, 1.185, .020), (-60, 1.140, .018), (-76, 1.112, .018))], 18)
        strip = []
        for i, p in enumerate(path):
            ahead = (path[min(i + 1, 17)] - path[max(i - 1, 0)]).normalized()
            out = Vector((p.x, p.y * 1.5, .1)).normalized()
            across = ahead.cross(out).normalized()
            half = .036 - .016 * i / 17
            strip.append([p + across * half * c + out * h for c, h in
                          ((-1, -.006), (1, -.006), (1, .006), (.6, .012), (0, .008), (-.6, .012), (-1, .006))])
        skin(kit.loft("CloakBand", strip, m["cloak"], COLL, subsurf=1), rig, "chest")
        c = on_tunic(math.radians(-90 + 11 * s), 1.106, .026)
        ring = [c + Vector((.027 * math.cos(b), 0, .027 * math.sin(b))) for b in [TAU * i / 24 for i in range(25)]]
        rings.append({"gold": [kit.tube("Ring", ring, .0075, m["gold"], COLL, sides=8)]})
        rings.append({"turquoise": [blob(c, (.016, .010, .016), m["turquoise"])]})
    gather(rings, "CloakRings", rig, "chest")


def build_cloak(rig, m):
    cols, rows = 60, 46
    top = spline([Vector(p) for p in ((-.200, .045, 1.232), (-.125, .100, 1.258), (0, .128, 1.262), (.125, .100, 1.258),
                                      (.200, .045, 1.232))], cols + 1)
    grid = []
    for r in range(rows + 1):
        v = r / rows
        line = []
        for c in range(cols + 1):
            u = c / cols
            a = math.radians(172 - 164 * u)
            wide = .74 + .045 * math.cos(TAU * 7 * u)
            foot = Vector((wide * math.cos(a), .10 + .46 * math.sin(a) + .040 * math.cos(TAU * 7 * u), .30))
            k = v ** .85
            line.append(Vector((top[c].x * (1 - k) + foot.x * k, top[c].y * (1 - k) + foot.y * k,
                                top[c].z * (1 - v) + foot.z * v)))
        grid.append(line)
    cloak = kit.loft("Cloak", grid, m["cloak"], COLL, closed=False, subsurf=1)
    cloak.data.materials.append(m["gold"])
    cloak.data.materials.append(m["turquoise"])

    def pick(row, col):
        edge = min(rows - 1 - row, col, cols - 1 - col)
        if edge < 4:
            along = col if rows - 1 - row < 4 else row
            return 2 if edge in (1, 2) and along % 7 in (2, 3, 4) else 1
        return 0
    inlay(cloak, cols, pick)
    skin(cloak, rig, "chest")
    thicken(cloak, .010)
    # Marble outside, a turquoise lining inside.
    for extra in ("lining", "gold", "turquoise"):
        cloak.data.materials.append(m[extra])
    cloak.modifiers["Thick"].material_offset = 3
    cloak["around"], cloak["open"] = cols + 1, True
    return cloak


def build(rig, m):
    """Returns the garments to simulate."""
    build_trousers(rig, m)
    build_sleeves(rig, m)
    tunic, cloak = build_tunic(rig, m), build_cloak(rig, m)
    build_jewels(rig, m)
    # Unseen shapes for the cloth to rest on.
    unseen = []
    pelvis = blob((0, .005, .80), (.150, .112, .115), m["linen"])
    pelvis.name = "Pelvis"
    unseen.append(skin(pelvis, rig, "hips"))
    trunk = kit.loft("Trunk", [[on_tunic(TAU * i / 40, z, .012) for i in range(40)] for z in
                               (1.255, 1.20, 1.12, 1.04, .96, .90, .84, .77, .70, .63, .58)], m["linen"], COLL, subsurf=1)
    unseen.append(skin(trunk, rig, torso))
    for tag, s in SIDES.items():
        arm = capsule([side((x, 0, ARM_Z), s) for x in (.20, .30, ELBOW, .50, .60)], [.066, .064, .060, .056, .054], m["linen"])
        arm.name = f"ArmShape.{tag}"
        unseen.append(skin(arm, rig, lambda co, tag=tag: {
            f"upper_arm.{tag}": 1 - step(abs(co.x), ELBOW - .05, ELBOW + .05),
            f"forearm.{tag}": step(abs(co.x), ELBOW - .05, ELBOW + .05)}))
    for obj in unseen:
        obj.hide_render = True
        cloth.collider(obj)
    for tag in SIDES:
        cloth.collider(bpy.data.objects[f"Trousers.{tag}"], .006)
    cloth.add_cloth(tunic, lambda co: step(co.z, .835, .872), ["Pelvis", "Trousers.L", "Trousers.R"])
    cloth.add_cloth(cloak, lambda co: step(co.z, 1.195, 1.225), ["Trunk", "ArmShape.L", "ArmShape.R", "Trousers.L", "Trousers.R"],
                    mass=.16, bending=.25)
    tunic.modifiers["Cloth"].settings.effector_weights.wind = .03
    cloak.modifiers["Cloth"].settings.effector_weights.gravity = .40     # so it floats rather than hangs
    bpy.ops.object.effector_add(type="WIND")
    wind = bpy.context.object
    wind.name = "Wind"
    wind.field.strength = WIND
    wind.rotation_euler = Vector((-.85, .50, .32)).to_track_quat("Z", "Y").to_euler()
    return [tunic, cloak]
