#!/usr/bin/env python3
"""Photo-style Cycles render of a generated plaque hanging on a plaster wall.

Run `python generate.py` first; it writes out/<name>_scene.json.

With the `bpy` pip package (Python 3.13, see requirements-render.txt):
    python render_blender.py out/<name>_scene.json --shot hero
With an installed Blender (4.2 or newer):
    blender -b -P render_blender.py -- out/<name>_scene.json --shot hero

Shots: hero (1080x1350, 4:5 for Instagram), detail (1080x1080 close-up), front (straight on).
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
import bpy
from mathutils import Vector

MM = 0.001


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description="Render a plaque with Blender Cycles")
    ap.add_argument("scene", help="<name>_scene.json written by generate.py")
    ap.add_argument("--shot", choices=["hero", "detail", "front"], default="hero")
    ap.add_argument("--samples", type=int, default=128, help="Cycles samples (default 128)")
    ap.add_argument("--scale", type=int, default=100, help="resolution percentage (e.g. 50 for a quick test)")
    ap.add_argument("--gpu", action="store_true", help="try to render on the GPU")
    ap.add_argument("-o", "--output", help="output PNG (default: next to the scene file)")
    return ap.parse_args(argv)


def hex_to_linear(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def read_stl(path):
    data = Path(path).read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    rec = np.frombuffer(data, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], count=n, offset=84)
    pts = rec["v"].reshape(-1, 3).astype(np.float64)
    uniq, inv = np.unique(np.round(pts, 5), axis=0, return_inverse=True)
    return uniq, inv.reshape(-1, 3)


def add_mesh(name, stl, mat):
    v, t = read_stl(stl)
    me = bpy.data.meshes.new(name)
    me.from_pydata((v * MM).tolist(), [], t.tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = False
    return ob


def fdm_material(name, color, rough, coat=0.0):
    """Principled PLA with a subtle FDM texture: 45 deg top-surface lines + 0.2 mm layer lines on walls."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    N, L = mat.node_tree.nodes, mat.node_tree.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.35

    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    nsep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Normal"], nsep.inputs[0])

    def op(kind, a, b=None):
        n = N.new("ShaderNodeMath")
        n.operation = kind
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs[0]

    top = op("SINE", op("MULTIPLY", op("ADD", sep.outputs["X"], sep.outputs["Y"]),
                        2 * math.pi / (0.42 * MM) / math.sqrt(2)))
    lay = op("SINE", op("MULTIPLY", sep.outputs["Z"], 2 * math.pi / (0.2 * MM)))
    nz = op("ABSOLUTE", nsep.outputs["Z"])
    h = op("ADD", op("MULTIPLY", top, nz), op("MULTIPLY", lay, op("SUBTRACT", 1.0, nz)))
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.00004
    L.new(h, bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def plaster_material(color):
    mat = bpy.data.materials.new("plaster")
    mat.use_nodes = True
    N, L = mat.node_tree.nodes, mat.node_tree.links
    b = N["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.9
    fine = N.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 180.0
    fine.inputs["Detail"].default_value = 8.0
    blotch = N.new("ShaderNodeTexNoise")
    blotch.inputs["Scale"].default_value = 6.0
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*[c * 0.92 for c in color], 1)
    ramp.color_ramp.elements[1].color = (*[c * 1.07 for c in color], 1)
    L.new(blotch.outputs["Fac"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bp = N.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    bp.inputs["Distance"].default_value = 0.0006
    L.new(fine.outputs["Fac"], bp.inputs["Height"])
    L.new(bp.outputs["Normal"], b.inputs["Normal"])
    return mat


def area_light(name, loc, target, size, size_y, power, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.color, ld.shape, ld.size, ld.size_y = power, color, "RECTANGLE", size, size_y
    ob = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def main():
    args = parse_args()
    scene_path = Path(args.scene)
    S = json.loads(scene_path.read_text(encoding="utf-8"))
    root = scene_path.parent
    P = S["plate"]
    W, H = P["width"], P["height"]
    k = max(W, H * 300 / 210) / 300.0        # framing scale relative to the 300x210 default

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    if args.gpu:
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for dev in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
                try:
                    prefs.compute_device_type = dev
                    prefs.get_devices()
                    if any(d.type == dev for d in prefs.devices):
                        for d in prefs.devices:
                            d.use = True
                        sc.cycles.device = "GPU"
                        break
                except TypeError:
                    continue
        except Exception as e:  # noqa: BLE001
            print("GPU not available, using CPU:", e)
    sc.cycles.samples = args.samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format = "PNG"
    sc.render.resolution_percentage = args.scale

    col = S["colors"]
    mat_base = fdm_material("pla_base", hex_to_linear(col["base"]), 0.42, coat=0.08)
    mat_relief = fdm_material("pla_relief", hex_to_linear(col["relief"]), 0.45)
    obs = [add_mesh("base", root / S["stl_base"], mat_base),
           add_mesh("relief", root / S["stl_relief"], mat_relief)]

    # STL coords: plate centred on XY, back face at z=0, front facing +Z.
    # Hang it on a wall at y=0: model Z -> world -Y, model Y -> world Z, 2 mm off the wall.
    gap = 0.002
    for ob in obs:
        ob.rotation_euler = (math.radians(90), 0, 0)
        ob.location = (0, -gap, 0)
    front_y = -gap - (P["base_thickness"] + P["relief_height"]) * MM

    bpy.ops.mesh.primitive_plane_add(size=6 * k, rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(plaster_material(hex_to_linear(col["wall"])))

    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.58, 0.65, 1)
    bg.inputs["Strength"].default_value = 0.05

    area_light("key", (-1.1 * k, -0.85 * k, 0.85 * k), (0.05 * k, 0, -0.05 * k), 0.6 * k, 0.9 * k,
               150 * k * k, (1.0, 0.88, 0.74))
    area_light("fill", (1.3 * k, -1.6 * k, 0.2 * k), (0, 0, 0), 1.5 * k, 1.5 * k, 22 * k * k, (0.82, 0.88, 1.0))

    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cd.sensor_fit = "AUTO"
    cd.sensor_width = 36

    def place(target, ang_deg, elev_deg, dist):
        a, e = math.radians(ang_deg), math.radians(elev_deg)
        cam.location = (target[0] - dist * math.sin(a) * math.cos(e),
                        target[1] - dist * math.cos(a) * math.cos(e),
                        target[2] + dist * math.sin(e))
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        return (Vector(target) - cam.location).length

    if args.shot == "hero":
        sc.render.resolution_x, sc.render.resolution_y = 1080, 1350
        cd.lens = 70
        target = (-0.016 * k, front_y, -0.002 * k)
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = 5.6
        # the default camera sits 24 deg to the left of the plaque centre
        a, e, d = math.radians(24), math.radians(6), 0.77 * k
        cam.location = (-d * math.sin(a) * math.cos(e), front_y - d * math.cos(a) * math.cos(e), d * math.sin(e))
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cd.dof.focus_distance = (Vector(target) - cam.location).length
    elif args.shot == "detail":
        sc.render.resolution_x, sc.render.resolution_y = 1080, 1080
        cd.lens = 100
        fb = S.get("first_line_bounds") or S["content_bounds"]
        tx = fb[0] + 0.30 * (fb[2] - fb[0])
        ty = fb[1] - 0.45 * (fb[3] - fb[1])
        target = (tx * MM, front_y, ty * MM)
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = 6.3
        cd.dof.focus_distance = place(target, 32, 12, 0.42 * k)
    else:
        sc.render.resolution_x, sc.render.resolution_y = 1200, 900
        cd.lens = 85
        place((0, front_y, 0), 0, 0, 1.15 * k)

    out = Path(args.output) if args.output else root / f"{S['name']}_{args.shot}.png"
    sc.render.filepath = str(out.resolve())
    bpy.ops.render.render(write_still=True)
    print("rendered", out)


if __name__ == "__main__":
    main()
