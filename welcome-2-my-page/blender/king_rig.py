"""The king's skeleton and his eight-beat routine.

Every pose is solved here in plain matrices (two-bone IK for the limbs, FK for the rest)
and keyed on the bones, so the armature carries no constraints. He faces -Y; .L is +X.
"""
import math

import bpy
from mathutils import Matrix, Vector

import kit
from kit import BEATS, LOOP

SIDES = {"L": 1, "R": -1}
SHOULDER, ELBOW, WRIST = 0.170, 0.400, 0.610
ARM_Z = 1.185
KNUCKLE = (0.722, -0.041, 1.198)
FINGER = 0.066
HIP = Vector((0.085, 0, 0.76))
KNEE = Vector((0.095, -0.01, 0.43))
ANKLE = Vector((0.100, 0.01, 0.09))
BALL = Vector((0.100, -0.11, 0.0))

SPINE = [("hips", (0, 0, .78), (0, 0, .90), None), ("spine", (0, 0, .90), (0, 0, 1.05), "hips"),
         ("chest", (0, 0, 1.05), (0, 0, 1.25), "spine"), ("neck", (0, 0, 1.25), (0, 0, 1.33), "chest"),
         ("head", (0, 0, 1.33), (0, 0, 1.75), "neck"), ("hair", (0, .02, 1.55), (0, .02, 1.38), "head"),
         ("globe", (0, .01, 1.69), (0, .01, 1.86), "head")]


def side(p, s):
    return Vector((p[0] * s, p[1], p[2]))


def layout():
    bones = list(SPINE)
    for tag, s in SIDES.items():
        kx, ky, kz = KNUCKLE
        bones += [
            (f"upper_arm.{tag}", side((SHOULDER, 0, ARM_Z), s), side((ELBOW, 0, ARM_Z), s), "chest"),
            (f"forearm.{tag}", side((ELBOW, 0, ARM_Z), s), side((WRIST, 0, ARM_Z), s), f"upper_arm.{tag}"),
            (f"hand.{tag}", side((WRIST, 0, ARM_Z), s), side((kx, 0, ARM_Z), s), f"forearm.{tag}"),
            (f"index1.{tag}", side(KNUCKLE, s), side((kx + FINGER, ky, kz), s), f"hand.{tag}"),
            (f"index2.{tag}", side((kx + FINGER, ky, kz), s), side((kx + 2 * FINGER, ky, kz), s), f"index1.{tag}"),
            (f"thigh.{tag}", side(HIP, s), side(KNEE, s), "hips"),
            (f"shin.{tag}", side(KNEE, s), side(ANKLE, s), f"thigh.{tag}"),
            (f"foot.{tag}", side(ANKLE, s), side((.1, -.13, .03), s), f"shin.{tag}")]
    return bones


def build():
    data = bpy.data.armatures.new("King")
    rig = kit.link(bpy.data.objects.new("KingRig", data), "King")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, parent in layout():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    data.display_type = "STICK"
    return rig


# ------------------------------------------------------------------- solving

def rot(x=0.0, y=0.0, z=0.0):
    """Degrees about the armature's axes: x nods, y tilts, z turns."""
    return (Matrix.Rotation(math.radians(z), 4, "Z") @ Matrix.Rotation(math.radians(y), 4, "Y")
            @ Matrix.Rotation(math.radians(x), 4, "X"))


class Pose:
    def __init__(self, rig):
        self.bones = rig.data.bones
        self.now = {}

    def rest(self, name):
        return self.bones[name].matrix_local

    def carried(self, name):
        """Where the bone sits if it just follows its parent."""
        parent = self.bones[name].parent
        if not parent:
            return self.rest(name).copy()
        return self.now[parent.name] @ self.rest(parent.name).inverted() @ self.rest(name)

    def fk(self, name, turn=Matrix(), shift=(0, 0, 0)):
        axes = self.rest(name).to_3x3().to_4x4()
        self.now[name] = (Matrix.Translation(shift) @ self.carried(name)
                          @ axes.inverted() @ turn @ axes)

    def aim(self, name, head, tail, hinge, rest_hinge):
        """Point the bone from head to tail with its hinge axis on `hinge`."""
        def frame(along, normal):
            y = along.normalized()
            z = (normal - normal.dot(y) * y).normalized()
            return Matrix((y.cross(z), y, z)).transposed()
        bone = self.bones[name]
        turn = frame(tail - head, hinge) @ frame(bone.tail_local - bone.head_local,
                                                 Vector(rest_hinge)).inverted()
        self.now[name] = (Matrix.Translation(head) @ turn.to_4x4()
                          @ self.rest(name).to_3x3().to_4x4())

    def limb(self, upper, lower, target, pole, rest_hinge):
        a, b = self.bones[upper].length, self.bones[lower].length
        start = self.carried(upper).translation
        reach = target - start
        dist = min(max(reach.length, abs(a - b) + .01), (a + b) * .998)
        d = reach.normalized()
        p = (pole - pole.dot(d) * d).normalized()
        along = (a * a - b * b + dist * dist) / (2 * dist)
        joint = start + d * along + p * math.sqrt(max(a * a - along * along, 0))
        end = start + d * dist
        hinge = p.cross(d)
        self.aim(upper, start, joint, hinge, rest_hinge)
        self.aim(lower, joint, end, hinge, rest_hinge)

    def basis(self, name):
        return self.carried(name).inverted() @ self.now[name]


# -------------------------------------------------------------- choreography

def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (6 * u - 15) + 10)


def flow(keys, t, hold=0.30, spring=0.07):
    """Land on keys[i] on beat i, settle with a small overshoot, then leave for the next."""
    i = int(t) % BEATS
    u = t - int(t)
    prev, here, after = keys[i - 1], keys[i], keys[(i + 1) % BEATS]
    e = smooth((u - hold) / (1 - hold))
    # The overshoot is zero on the beat and has died out before he leaves.
    settle = spring * math.sin(math.pi * min(u / .55, 1)) ** 2 * (1 - e)
    if isinstance(here, (int, float)):
        return here + (after - here) * e + (here - prev) * settle
    return here.lerp(after, e) + (here - prev) * settle


# Bar one leads with the left arm, bar two mirrors it. lead: which arm; up: point high or low.
LEAD = [1, 1, 1, 1, -1, -1, -1, -1]
UP = [1, 0, 1, 0, 1, 0, 1, 0]
SWAY = [-LEAD[i] if UP[i] else LEAD[i] for i in range(BEATS)]


FREE = {tag: [SWAY[i] * s < 0 for i in range(BEATS)] for tag, s in SIDES.items()}


def step_of(tag, t):
    """(how far this foot has stepped in, how high it is off the plinth)."""
    i, u = int(t) % BEATS, t - int(t)
    now, after = FREE[tag][i], FREE[tag][(i + 1) % BEATS]
    if now and not after:       # put it back down early, so there is a leg to stand on
        k = min(max((u - .06) / .42, 0), 1)
        return 1 - smooth(k), .055 * math.sin(math.pi * k)
    if after and not now:       # then pick up the other and tap it in on the beat
        k = min(max((u - .50) / .50, 0), 1)
        return smooth(k), .120 * math.sin(math.pi * k)
    return float(now), (.075 * math.sin(math.pi * u) ** 2 if now else 0.0)


def solve(rig, frame):
    """The whole body on one frame: a proud, unhurried disco."""
    t = kit.beat(frame)
    pose = Pose(rig)
    sway, up = flow(SWAY, t), flow(UP, t)
    lead = flow(LEAD, t, hold=.15, spring=0)
    hop = kit.bounce(frame)
    dip = sum(math.exp(-((t - c) / .22) ** 2) for c in (3.5, 7.5))
    pose.fk("hips", rot(x=3 - 2 * hop, y=-8 * sway, z=7 * sway), (.084 * sway, .012, -.066 + .028 * hop - .026 * dip))
    pose.fk("spine", rot(x=-4, y=6 * sway, z=-4 * sway))
    pose.fk("chest", rot(x=-7 * up + 2 * (1 - up), y=7 * sway, z=-lead * (4 + 12 * (1 - up))))
    pose.fk("neck", rot(x=-3 * hop, y=-3 * sway))
    # The camera looks down on him, so he holds his chin high.
    pose.fk("head", rot(x=-13 - 4 * up + 4 * math.cos(math.tau * t), y=-5 * sway, z=lead * (12 * up - 7)))
    late = kit.beat(frame - 3)
    trail = flow(SWAY, late) - sway
    pose.fk("hair", rot(x=5 * math.cos(math.tau * late), y=9 * trail))
    pose.fk("globe", rot(x=3 * math.cos(math.tau * late), y=5 * trail))

    for tag, s in SIDES.items():
        leading = flow([float(v == s) for v in LEAD], t, hold=.15, spring=0)
        shoulder = pose.carried(f"upper_arm.{tag}").translation
        high = shoulder + Vector((.50 * s, -.24, .84)).normalized() * .437
        low = pose.now["hips"].translation + Vector((.43 * s, -.22, .10))
        point = low.lerp(high, up) + Vector((.12 * s, -.14, 0)) * math.sin(math.pi * up)
        rest = pose.now["hips"] @ pose.rest("hips").inverted() @ Vector((.262 * s, -.045, .915))
        target = rest.lerp(point, leading) + Vector((.12 * s, -.12, 0)) * math.sin(math.pi * leading)
        pole = Vector((.95 * s, .35, -.15)).lerp(Vector((.5 * s, .4, -.8)), leading)
        pose.limb(f"upper_arm.{tag}", f"forearm.{tag}", target, pole, (0, 0, -s))
        pose.fk(f"hand.{tag}", rot(y=(30 - 34 * leading) * s, z=-22 * s * (1 - leading)))
        curl = (1 - leading) * s
        pose.fk(f"index1.{tag}", rot(y=78 * curl))
        pose.fk(f"index2.{tag}", rot(y=98 * curl))

        inward, lift = step_of(tag, t)
        ball = side(BALL, s)
        ground = Vector((s * (.140 - .060 * inward), -.02 * s - .045 * inward, lift))
        foot = (Matrix.Translation(ground + ball) @ rot(z=s * (24 - 16 * inward)) @ rot(x=24 * inward)
                @ Matrix.Translation(-ball))
        pose.limb(f"thigh.{tag}", f"shin.{tag}", foot @ side(ANKLE, s),
                  Vector((s * (.38 - .35 * inward), -1, 0)), (1, 0, 0))
        pose.now[f"foot.{tag}"] = foot @ pose.rest(f"foot.{tag}")
    return pose


def animate(rig, first=0, final=LOOP + 1):
    last = {}
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    for frame in range(first, final + 1):
        pose = solve(rig, frame)
        for name in pose.now:
            loc, quat, _ = pose.basis(name).decompose()
            if name in last and last[name].dot(quat) < 0:
                quat.negate()
            last[name] = quat.copy()
            bone = rig.pose.bones[name]
            bone.location, bone.rotation_quaternion = loc, quat
            bone.keyframe_insert("location", frame=frame)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
