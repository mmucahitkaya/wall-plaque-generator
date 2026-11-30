# Wall Plaque Generator

**🇹🇷 [Türkçe README](README.tr.md)**

Two-colour text wall plaques for multi-material FDM printers. You write the text, colours and size into a TOML file. The generator gives you a **Bambu Studio 3MF** with the base on filament 1 and the raised text on filament 2. It also writes plain STLs, a flat preview and, optionally, a photo-style Blender render.

<p align="center">
  <img src="docs/hero.jpg" width="49%" alt="Plaque hanging on a wall">
  <img src="docs/detail.jpg" width="49%" alt="Close-up of the raised text">
</p>

The default design reads *"İlim ilim bilmektir… ayda 20 dolara."* That is a twist on Yunus Emre's line *"Knowledge is knowing…"*, finished with *"…for $20 a month."* Under it is a short story about a young man who spent ten years learning, only to see the same knowledge sold as a $20 subscription.

## Just want to print it?

Download [`examples/ilim-ilim-bilmektir.3mf`](examples/ilim-ilim-bilmektir.3mf) and open it in Bambu Studio. Put the base colour (e.g. black) in **slot 1** and the text colour (e.g. white) in **slot 2**, then slice. The other designs are listed under [Examples](#examples).

## Quick start

You need Python **3.11 or newer**.

**Linux / macOS**
```bash
git clone https://github.com/mmucahitkaya/wall-plaque-generator.git
cd wall-plaque-generator
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python generate.py                 # uses config.toml
```

**Windows (PowerShell)**
```powershell
git clone https://github.com/mmucahitkaya/wall-plaque-generator.git
cd wall-plaque-generator
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python generate.py
```

If PowerShell refuses to run the activation script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

Output goes to `out/`:

| File | What it is |
|---|---|
| `<name>.3mf` | Bambu Studio file: one object, two parts. Base = filament 1, relief = filament 2 |
| `<name>_1_base.stl`, `<name>_2_relief.stl` | The same two parts as plain STLs, for other slicers |
| `<name>_preview.png` | Flat colour preview (also used as the 3MF thumbnail) |
| `<name>_scene.json` | Input for the optional Blender render |

## Customize: text, colours, size

Copy `config.toml`, edit the copy and run `python generate.py -c my-plaque.toml`. Every option is commented in the file. The main ones are:

| Section | Keys | Notes |
|---|---|---|
| `[output]` | `name`, `dir` | File name prefix and output folder |
| `[plate]` | `width`, `height`, `corner_radius`, `base_thickness`, `relief_height` | mm. Keep both thicknesses multiples of your layer height (0.2) |
| `[colors]` | `base`, `relief`, `wall` | `"#RRGGBB"`. Used by the preview, the 3MF thumbnail and the render |
| `[[frame]]` | `inset`, `width`, `radius` | One block per frame line. Delete them all for no frame |
| `[fonts.<name>]` | `file`, `weight` | Any TTF/OTF. `weight` (100–900) applies to variable fonts |
| `[[block]]` | `type`, `font`, `size`, `lines`, `gap`, `leading`, `tracking` | The content, top to bottom. `type = "text"` or `"divider"` |
| `[layout]` | `auto_fit`, `padding`, `vertical_offset` | Text that doesn't fit inside the frame is scaled down automatically |
| `[keyholes]` | `enabled`, `from_top`, `spacing`, `head_diameter`, … | Hangers on the back |
| `[printer]` | `bed_size`, `bed_center` | Defaults are for the Bambu Lab H2S (340 × 320 mm) |

A text block looks like this:

```toml
[[block]]
type = "text"
font = "body"        # one of the [fonts.*] entries
size = 10.8          # font size in mm
gap = 19.0           # distance from the previous block's last baseline
leading = 14.6       # line spacing inside this block
lines = [
  "First line",
  "Second line",
]
```

The block is centred on the plate automatically. The generator warns you when:
- the text had to be shrunk to fit, or
- some strokes are thinner than 0.4 mm, which a 0.4 mm nozzle can't print. Keep body text at about 9 mm or bigger, or use a bolder weight.

> **About colours:** a 3MF doesn't decide filament colours, because your slicer does. The `[colors]` values drive the preview and the render. In Bambu Studio, load the matching filaments in slot 1 (base) and slot 2 (relief). To swap the colours, swap the filaments.

### Examples

| `config.toml` | `examples/knowledge-is-power.toml` | `examples/minimal.toml` |
|---|---|---|
| ![](docs/preview.png) | ![](docs/knowledge-is-power_preview.png) | ![](docs/minimal_preview.png) |

```bash
python generate.py -c examples/knowledge-is-power.toml
python generate.py -c examples/minimal.toml
```

## Printing notes

- **Layer height 0.2 mm.** The 5 mm base is 25 layers and the 1.2 mm relief is 6 layers.
- **Only one colour change**, at z = 5 mm. Everything below is filament 1 and everything above is filament 2, so purge waste is minimal.
- **Without an AMS:** in the Bambu Studio preview, add a *pause / filament change* at the first layer above 5.0 mm (5.2 mm) and swap the filament by hand.
- **If the text part opens as filament 1:** select the part *relief (filament 2)* in the object list and set its filament to 2. If your slicer can't read the parts, import both STLs together as a single object with multiple parts.
- **Filament use (default design, 15 % infill):** roughly 170 g for the base and 10 g for the text.
- **Hanging:** two T-slot keyholes 150 mm apart. Use 4 mm screws with heads up to 9 mm wide, and leave the head about 2 mm out of the wall. Hook the plaque on and slide it down.

## Photo render (optional)

`render_blender.py` builds a studio-lit scene with Cycles: a plaster wall, a warm key light and a subtle FDM texture on the plastic.

<p align="center"><img src="docs/knowledge-is-power_hero.jpg" width="45%" alt="Render of examples/knowledge-is-power.toml"></p>

```bash
# Option A: Blender as a Python module (Python 3.13 only, ~400 MB)
pip install -r requirements-render.txt
python render_blender.py out/ilim-ilim-bilmektir_scene.json --shot hero

# Option B: an installed Blender 4.2+ (any Python)
blender -b -P render_blender.py -- out/ilim-ilim-bilmektir_scene.json --shot hero
```

| Shot | Size |
|---|---|
| `hero` | 1080 × 1350, 4:5 for Instagram |
| `detail` | 1080 × 1080 close-up |
| `front` | 1200 × 900 straight-on view |

Add `--scale 40 --samples 16` for a quick test or `--gpu` to use your graphics card. A full CPU render takes a few minutes.

## How it works

- **Text:** shaped with HarfBuzz (kerning, Turkish characters) and turned into outlines.
- **Geometry:** built with [manifold3d](https://github.com/elalish/manifold), so every mesh is watertight. The base and the relief are two separate solids that touch at z = 5 mm.
- **3MF:** follows Bambu Studio's project layout: `3D/Objects/object_1.model` with the two meshes, a component object in `3D/3dmodel.model`, and `Metadata/model_settings.config` that assigns `extruder` 1 and 2 to the parts.

```
config.toml               default design (all options documented)
generate.py               CLI: config -> 3MF, STL, preview
render_blender.py         optional Cycles render
plaque/                   geometry, text, 3MF/STL export, preview
fonts/                    Lora (SIL Open Font License)
examples/                 extra configs + ready-to-print 3MF
```

## License

- **Code:** MIT, see [LICENSE](LICENSE).
- **Lora font in `fonts/`:** © The Lora Project Authors, under the [SIL Open Font License 1.1](fonts/OFL.txt).
