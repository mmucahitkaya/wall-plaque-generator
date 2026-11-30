#!/usr/bin/env python3
"""Generate a 2-colour wall plaque from a TOML config.

    python generate.py                      # uses config.toml
    python generate.py -c examples/knowledge-is-power.toml

Outputs (in [output].dir):
    <name>.3mf             Bambu Studio file: base = filament 1, relief = filament 2
    <name>_1_base.stl      plain STL of the base plate
    <name>_2_relief.stl    plain STL of the raised text / frame
    <name>_preview.png     flat colour preview
    <name>_scene.json      input for render_blender.py
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

from plaque import config as config_mod
from plaque.geometry import build
from plaque.export3mf import write_3mf, write_stl, mesh_arrays
from plaque.preview import render_preview


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-c", "--config", default="config.toml", help="TOML config (default: config.toml)")
    ap.add_argument("-o", "--out", help="output directory (overrides [output].dir)")
    ap.add_argument("--no-preview", action="store_true", help="skip the PNG preview")
    args = ap.parse_args(argv)

    try:
        cfg = config_mod.load(args.config)
    except (config_mod.ConfigError, OSError) as e:
        sys.exit(f"config error: {e}")

    name = cfg["output"]["name"]
    out = Path(args.out or cfg["output"]["dir"])
    out.mkdir(parents=True, exist_ok=True)

    print(f"building '{name}' from {args.config} ...")
    pl = build(cfg)
    for w in pl.warnings:
        print("  WARNING:", w)

    preview = None
    thumb = None
    if not args.no_preview:
        preview = out / f"{name}_preview.png"
        render_preview(pl, cfg, preview)
        thumb = Path(tempfile.mkdtemp()) / "plate_1.png"
        render_preview(pl, cfg, thumb, square=True, dpi=60)

    p3mf = out / f"{name}.3mf"
    write_3mf(p3mf, pl.base, pl.relief, name,
                       bed_center=cfg["printer"]["bed_center"], thumbnail_png=thumb)
    stl_base = out / f"{name}_1_base.stl"
    stl_relief = out / f"{name}_2_relief.stl"
    write_stl(stl_base, *mesh_arrays(pl.base), name="base")
    write_stl(stl_relief, *mesh_arrays(pl.relief), name="relief")

    P = cfg["plate"]
    scene = {
        "name": name,
        "plate": {k: P[k] for k in ("width", "height", "corner_radius", "base_thickness", "relief_height")},
        "colors": cfg["colors"],
        "content_bounds": pl.info["content_bounds"],
        "first_line_bounds": pl.info["first_line_bounds"],
        "stl_base": stl_base.name,
        "stl_relief": stl_relief.name,
    }
    (out / f"{name}_scene.json").write_text(json.dumps(scene, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"  plate   {P['width']:g} x {P['height']:g} x {P['base_thickness'] + P['relief_height']:g} mm")
    print(f"  volume  base {pl.info['base_volume_cm3']:.0f} cm3 (filament 1), "
          f"relief {pl.info['relief_volume_cm3']:.1f} cm3 (filament 2)")
    print(f"  colour change at z = {P['base_thickness']:g} mm (only one swap)")
    print("  wrote:")
    for f in [p3mf, stl_base, stl_relief] + ([preview] if preview else []):
        print("   ", f)


if __name__ == "__main__":
    main()
