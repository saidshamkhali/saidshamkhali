"""Build Welcome 2 My Page, save the .blend and optionally render.

blender --background --factory-startup --python build.py -- [--parts page props king]
        [--still 1 31] [--range 1 60] [--samples 64] [--percent 100] [--save FILE] [--out DIR]
"""
import argparse
import importlib
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import kit  # noqa: E402


def settings(samples, percent):
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, kit.LOOP
    render = scene.render
    render.fps = kit.FPS
    render.resolution_x, render.resolution_y = 1200, 900
    render.resolution_percentage = percent
    render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    cycles = scene.cycles
    cycles.device = "GPU"
    cycles.samples = samples
    cycles.use_adaptive_sampling = True
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_use_gpu = True
    cycles.max_bounces, cycles.sample_clamp_indirect = 6, 4
    render.use_persistent_data = True
    render.use_motion_blur = False
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    render.image_settings.file_format = "PNG"
    bloom(scene)


def bloom(scene):
    """A soft glow round the flame and the lamp."""
    tree = bpy.data.node_groups.new("Bloom", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    for name, value in (("Type", "Bloom"), ("Threshold", 1.6), ("Strength", .25), ("Size", .35)):
        glare.inputs[name].default_value = value
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], out.inputs["Image"])
    scene.compositing_node_group = tree


def forget_folders():
    """The saved window layout remembers a folder on this computer: point it at the .blend's own instead."""
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    space.params.directory = b"/" * 500   # a short path alone leaves the end of the old one behind
                    space.params.directory = b"//"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--parts", nargs="*", default=["page", "props", "king"])
    parser.add_argument("--still", nargs="*", type=int, default=[])
    parser.add_argument("--range", nargs=2, type=int)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--percent", type=int, default=100)
    parser.add_argument("--save")
    parser.add_argument("--look", nargs=3, type=float, metavar=("X", "Z", "SIZE"),
                        help="close-up: aim at X, Z and frame SIZE units of height")
    parser.add_argument("--out", default=str(HERE.parent / "render"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="cycles")
    start = time.time()
    settings(args.samples, args.percent)
    for part in args.parts:
        begun = time.time()
        importlib.import_module(part).build()
        print(f"PART {part} {time.time() - begun:.1f}s")
    print(f"BUILT {time.time() - start:.1f}s, {len(bpy.data.objects)} objects")
    scene = bpy.context.scene
    if args.look:
        x, z, size = args.look
        cam = scene.camera
        aim = Vector((x, -1.6, z))
        away = (cam.location - aim).normalized() * 9
        cam.location = aim + away
        cam.data.lens = 24 * 9 / size
        cam.data.dof.use_dof = False
        kit.look_at(cam, aim)
    if args.save:
        forget_folders()
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.save).resolve()), compress=True)
    frames = args.still or (range(args.range[0], args.range[1] + 1) if args.range else [])
    for frame in frames:
        start = time.time()
        scene.frame_set(frame)
        scene.render.filepath = str(Path(args.out).resolve() / f"{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"FRAME {frame} {time.time() - start:.1f}s")


main()
