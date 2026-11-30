"""Load and validate a plaque configuration (TOML)."""
import copy
import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

DEFAULTS = {
    "output": {"name": "plaque", "dir": "out"},
    "plate": {"width": 300.0, "height": 210.0, "corner_radius": 8.0,
              "base_thickness": 5.0, "relief_height": 1.2},
    "colors": {"base": "#1C1C1C", "relief": "#E8E4DA", "wall": "#A8A196"},
    "printer": {"bed_size": [340.0, 320.0], "bed_center": [170.0, 160.0]},
    "layout": {"auto_fit": True, "padding": 6.0, "vertical_offset": 1.0},
    "keyholes": {"enabled": True, "from_top": 42.0, "spacing": 150.0, "head_diameter": 10.0,
                 "shank_width": 5.0, "slot_length": 12.0},
    "frame": [],
    "fonts": {},
    "block": [],
}

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class ConfigError(ValueError):
    pass


def _resolve_font(file, cfg_dir):
    for base in (cfg_dir, REPO_ROOT, Path.cwd()):
        p = (base / file).expanduser()
        if p.is_file():
            return str(p)
    p = Path(file).expanduser()
    if p.is_file():
        return str(p)
    raise ConfigError(f"font file not found: {file}")


def load(path):
    path = Path(path)
    with open(path, "rb") as f:
        user = tomllib.load(f)
    cfg = copy.deepcopy(DEFAULTS)
    for key, val in user.items():
        if isinstance(val, dict) and isinstance(cfg.get(key), dict):
            cfg[key].update(val)
        else:
            cfg[key] = val

    for k, v in cfg["colors"].items():
        if not HEX.match(str(v)):
            raise ConfigError(f'colors.{k} must look like "#RRGGBB", got {v!r}')

    for name, f in cfg["fonts"].items():
        if "file" not in f:
            raise ConfigError(f"fonts.{name} needs a `file`")
        f["path"] = _resolve_font(f["file"], path.parent)

    if not cfg["block"]:
        raise ConfigError("no [[block]] entries - nothing to print")
    for i, b in enumerate(cfg["block"]):
        t = b.get("type", "text")
        b["type"] = t
        if t == "text":
            if b.get("font") not in cfg["fonts"]:
                raise ConfigError(f"block {i + 1}: font {b.get('font')!r} is not defined under [fonts.*]")
            if not isinstance(b.get("lines"), list):
                raise ConfigError(f"block {i + 1}: `lines` must be a list of strings")
            b.setdefault("size", 10.0)
            b.setdefault("leading", b["size"] * 1.35)
            b.setdefault("tracking", 0.0)
            b.setdefault("gap", b["size"] * 1.35)
        elif t == "divider":
            b.setdefault("gap", 14.0)
            b.setdefault("length", 34.0)
            b.setdefault("width", 0.8)
            b.setdefault("diamond", 2.6)
        else:
            raise ConfigError(f"block {i + 1}: unknown type {t!r} (use 'text' or 'divider')")

    p = cfg["plate"]
    if p["base_thickness"] <= 0 or p["relief_height"] <= 0:
        raise ConfigError("plate thicknesses must be > 0")
    cfg["_path"] = str(path)
    return cfg
