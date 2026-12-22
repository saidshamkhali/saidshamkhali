"""Render a saved .blend as it is: blender --background FILE --python render.py -- --range 1 60 ..."""
import argparse
import sys
import time
from pathlib import Path

import bpy

parser = argparse.ArgumentParser()
parser.add_argument("--frames", nargs="*", type=int, default=[])
parser.add_argument("--range", nargs=3, type=int, metavar=("FIRST", "LAST", "STEP"))
parser.add_argument("--samples", type=int, default=96)
parser.add_argument("--percent", type=int, default=100)
parser.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "render" / "frames"))
parser.add_argument("--look", nargs=3, type=float, metavar=("X", "Z", "SIZE"))
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type == "OPTIX"
scene = bpy.context.scene
scene.cycles.samples = args.samples
scene.render.resolution_percentage = args.percent
if args.look:
    from mathutils import Vector
    x, z, size = args.look
    cam = scene.camera
    aim = Vector((x, -1.6, z))
    cam.location = aim + (cam.location - aim).normalized() * 9
    cam.data.lens = 24 * 9 / size
    cam.data.dof.use_dof = False
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
frames = args.frames or range(args.range[0], args.range[1] + 1, args.range[2])
for frame in frames:
    target = Path(args.out).resolve() / f"{frame:04d}.png"
    start = time.time()
    scene.frame_set(frame)
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)
    print(f"FRAME {frame} {time.time() - start:.1f}s")
