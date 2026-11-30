"""Fast flat 2D preview (no Blender needed)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.path import Path  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402
from .geometry import rounded_rect  # noqa: E402


def _patch(cs, color):
    verts, codes = [], []
    for poly in cs.to_polygons():
        pts = [tuple(p) for p in poly]
        if len(pts) < 3:
            continue
        verts += pts + [pts[0]]
        codes += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), fc=color, ec="none")


def render_preview(plaque, cfg, out_png, square=False, dpi=200):
    P = cfg["plate"]
    W, H = P["width"], P["height"]
    col = cfg["colors"]
    margin = 0.08 * max(W, H)
    fw, fh = W + 2 * margin, H + 2 * margin
    if square:
        fw = fh = max(fw, fh)
    fig, ax = plt.subplots(figsize=(fw / 25.4, fh / 25.4), dpi=dpi)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(-fw / 2, fw / 2)
    ax.set_ylim(-fh / 2, fh / 2)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor(col["wall"])
    shadow = rounded_rect(W, H, P["corner_radius"]).translate((1.6, -2.4))
    p = _patch(shadow, "black")
    p.set_alpha(0.25)
    ax.add_patch(p)
    ax.add_patch(_patch(rounded_rect(W, H, P["corner_radius"]), col["base"]))
    ax.add_patch(_patch(plaque.front, col["relief"]))
    fig.savefig(out_png, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png
