"""Plaque geometry: base plate (filament 1) + raised relief (filament 2), built with manifold3d."""
from dataclasses import dataclass, field
import manifold3d as m
from .textgeo import Face, text_cs

CIRC_SEG = 96


@dataclass
class Plaque:
    base: m.Manifold
    relief: m.Manifold
    front: m.CrossSection           # 2D outline of the relief
    info: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)


def rounded_rect(w, h, r):
    r = max(min(r, w / 2 - 0.01, h / 2 - 0.01), 0.0)
    core = m.CrossSection.square((w - 2 * r, h - 2 * r), center=True)
    if r == 0:
        return core
    return core.offset(r, m.JoinType.Round, circular_segments=CIRC_SEG)


def frame_line(w, h, r, width):
    return rounded_rect(w, h, r) - rounded_rect(w - 2 * width, h - 2 * width, max(r - width, 0.5))


def diamond(cx, cy, s):
    return m.CrossSection([[(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)]])


def keyhole_cut(cx, cy, k, base_t):
    """T-slot keyhole cut into the back face (z=0, printed on the bed); slot runs upward (+Y)."""
    head_d, shank_w, slot_len = k["head_diameter"], k["shank_width"], k["slot_length"]
    z_open = round(base_t * 0.32, 2)          # 1.6 mm lip on a 5 mm plate
    z_chan = round(base_t * 0.76, 2)          # head channel up to 3.8 mm -> 1.2 mm ceiling
    entry = m.CrossSection.circle(head_d / 2, CIRC_SEG).translate((cx, cy))
    shank = (m.CrossSection.square((shank_w, slot_len)).translate((cx - shank_w / 2, cy))
             + m.CrossSection.circle(shank_w / 2, CIRC_SEG).translate((cx, cy + slot_len)))
    chan = (m.CrossSection.square((head_d, slot_len)).translate((cx - head_d / 2, cy))
            + m.CrossSection.circle(head_d / 2, CIRC_SEG).translate((cx, cy + slot_len)))
    lower = (entry + shank).extrude(z_open + 0.01).translate((0, 0, -0.01))
    upper = (entry + chan).extrude(z_chan - z_open + 0.01).translate((0, 0, z_open))
    return lower + upper


def _layout_blocks(cfg, faces):
    """Lay out all blocks from y=0 downward. Returns (block CrossSection, first line CrossSection)."""
    content, first_line = [], None
    y = 0.0
    for i, b in enumerate(cfg["block"]):
        if i > 0:
            y -= b["gap"]
        if b["type"] == "divider":
            dl, lw, gap = b["length"], b["width"], max(b["diamond"] * 2.3, 1.0)
            content.append(m.CrossSection.square((dl, lw)).translate((gap, y - lw / 2)))
            content.append(m.CrossSection.square((dl, lw)).translate((-gap - dl, y - lw / 2)))
            if b["diamond"] > 0:
                content.append(diamond(0, y, b["diamond"]))
            continue
        face = faces[b["font"]]
        for j, line in enumerate(b["lines"]):
            if j > 0:
                y -= b["leading"]
            if not line.strip():
                continue
            cs, _ = text_cs(face, line, b["size"], baseline=y, tracking_em=b["tracking"])
            if first_line is None:
                first_line = cs
            content.append(cs)
    block = m.CrossSection.batch_boolean(content, m.OpType.Add)
    return block, first_line


def thin_feature_report(front, min_width=0.4, min_area=0.3):
    """Regions of the relief thinner than `min_width` (would not print with a 0.4 mm nozzle)."""
    r = min_width / 2
    opened = front.offset(-r, m.JoinType.Round).offset(r, m.JoinType.Round)
    lost = front - opened
    return [p for p in lost.decompose() if p.area() > min_area]


def build(cfg):
    P = cfg["plate"]
    W, H = P["width"], P["height"]
    warnings = []

    bw, bh = cfg["printer"]["bed_size"]
    if not ((W <= bw and H <= bh) or (W <= bh and H <= bw)):
        warnings.append(f"plate {W:g}x{H:g} mm is larger than the bed {bw:g}x{bh:g} mm")

    faces = {name: Face(f["path"], wght=f.get("weight")) for name, f in cfg["fonts"].items()}

    # ---- frame ----
    parts = []
    inner_edge = 4.0
    for fr in cfg["frame"]:
        inset, width = fr["inset"], fr["width"]
        r = fr.get("radius", max(P["corner_radius"] - inset * 0.45, 1.0))
        parts.append(frame_line(W - 2 * inset, H - 2 * inset, r, width))
        inner_edge = max(inner_edge, inset + width)

    # ---- content ----
    block, first_line = _layout_blocks(cfg, faces)
    pad = cfg["layout"]["padding"]
    avail_w, avail_h = W - 2 * (inner_edge + pad), H - 2 * (inner_edge + pad)
    b = block.bounds()
    cw, ch = b[2] - b[0], b[3] - b[1]
    scale = min(1.0, avail_w / cw, avail_h / ch)
    if scale < 1.0:
        if cfg["layout"]["auto_fit"]:
            block = block.scale((scale, scale))
            first_line = first_line.scale((scale, scale)) if first_line else None
            warnings.append(f"text did not fit, scaled down to {scale * 100:.0f}% "
                            f"(make lines shorter or the plate bigger to avoid this)")
        else:
            warnings.append(f"text block {cw:.0f}x{ch:.0f} mm does not fit the "
                            f"{avail_w:.0f}x{avail_h:.0f} mm area inside the frame")
    b = block.bounds()
    dy = -(b[1] + b[3]) / 2 + cfg["layout"]["vertical_offset"]
    block = block.translate((0, dy))
    if first_line is not None:
        first_line = first_line.translate((0, dy))
    parts.append(block)
    front = m.CrossSection.batch_boolean(parts, m.OpType.Add)

    thin = thin_feature_report(front)
    if thin:
        warnings.append(f"{len(thin)} spot(s) of the relief are thinner than 0.4 mm and may not print; "
                        f"use a larger text size or a bolder weight")

    # ---- 3D ----
    base = rounded_rect(W, H, P["corner_radius"]).extrude(P["base_thickness"])
    k = cfg["keyholes"]
    if k["enabled"]:
        ky = H / 2 - k["from_top"]
        for kx in (-k["spacing"] / 2, k["spacing"] / 2):
            base = base - keyhole_cut(kx, ky, k, P["base_thickness"])
    relief = front.extrude(P["relief_height"]).translate((0, 0, P["base_thickness"]))

    info = {
        "content_bounds": list(block.bounds()),
        "first_line_bounds": list(first_line.bounds()) if first_line is not None else None,
        "fit_scale": scale if cfg["layout"]["auto_fit"] else 1.0,
        "base_volume_cm3": base.volume() / 1000,
        "relief_volume_cm3": relief.volume() / 1000,
    }
    for name, man in (("base", base), ("relief", relief)):
        if man.status() != m.Error.NoError or man.is_empty():
            raise RuntimeError(f"{name} mesh is invalid: {man.status()}")
    return Plaque(base, relief, front, info, warnings)
