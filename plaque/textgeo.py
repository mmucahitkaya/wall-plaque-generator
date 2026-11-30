"""Font outline -> manifold3d CrossSection helpers (HarfBuzz shaping, curve flattening)."""
import math
import uharfbuzz as hb
import manifold3d as m


class FlattenPen:
    """fontTools-style pen that flattens curves into polylines (font units)."""

    def __init__(self, tol=2.0):
        self.tol = tol  # max segment length-ish in font units
        self.contours = []
        self.cur = None
        self.pt = None

    def moveTo(self, p):
        if self.cur:
            self.contours.append(self.cur)
        self.cur = [p]
        self.pt = p

    def lineTo(self, p):
        self.cur.append(p)
        self.pt = p

    def _n(self, length):
        return max(2, min(64, int(math.ceil(length / (self.tol * 6)))))

    def qCurveTo(self, *pts):
        # TrueType implied on-curve points
        pts = list(pts)
        on_end = pts[-1]
        offs = pts[:-1]
        if not offs:
            self.lineTo(on_end)
            return
        segs = []
        p0 = self.pt
        for i, c in enumerate(offs):
            if i < len(offs) - 1:
                n = offs[i + 1]
                e = ((c[0] + n[0]) / 2, (c[1] + n[1]) / 2)
            else:
                e = on_end
            segs.append((p0, c, e))
            p0 = e
        for a, c, b in segs:
            L = math.dist(a, c) + math.dist(c, b)
            k = self._n(L)
            for j in range(1, k + 1):
                t = j / k
                x = (1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0]
                y = (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1]
                self.cur.append((x, y))
        self.pt = on_end

    def curveTo(self, *pts):
        if len(pts) != 3:
            raise ValueError("unexpected cubic")
        a = self.pt
        c1, c2, b = pts
        L = math.dist(a, c1) + math.dist(c1, c2) + math.dist(c2, b)
        k = self._n(L)
        for j in range(1, k + 1):
            t = j / k
            mt = 1 - t
            x = mt**3 * a[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t**3 * b[0]
            y = mt**3 * a[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t**3 * b[1]
            self.cur.append((x, y))
        self.pt = b

    def closePath(self):
        if self.cur:
            if len(self.cur) > 1 and self.cur[0] == self.cur[-1]:
                self.cur.pop()
            self.contours.append(self.cur)
        self.cur = None

    endPath = closePath


class Face:
    def __init__(self, path, wght=None, features=None):
        blob = hb.Blob.from_file_path(path)
        self.face = hb.Face(blob)
        self.font = hb.Font(self.face)
        if wght is not None:
            self.font.set_variations({"wght": wght})
        self.upem = self.face.upem
        self.features = features or {"kern": True, "liga": True}
        ext = self.font.get_font_extents("ltr")
        self.ascender = ext.ascender
        self.descender = ext.descender

    def shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        buf.language = "tr"
        hb.shape(self.font, buf, self.features)
        return buf.glyph_infos, buf.glyph_positions

    def line_contours(self, text, size_mm, tracking_em=0.0):
        """Return (contours in mm, advance width in mm). Baseline at y=0, x starts at 0."""
        s = size_mm / self.upem
        infos, poss = self.shape(text)
        x = 0
        out = []
        n = len(infos)
        for i, (info, pos) in enumerate(zip(infos, poss)):
            pen = FlattenPen(tol=self.upem / 400)
            self.font.draw_glyph_with_pen(info.codepoint, pen)
            if pen.cur:
                pen.closePath()
            ox = x + pos.x_offset
            oy = pos.y_offset
            for c in pen.contours:
                out.append([((px + ox) * s, (py + oy) * s) for px, py in c])
            x += pos.x_advance
            if i < n - 1:
                x += tracking_em * self.upem
        return out, x * s

    def cap_height_mm(self, size_mm):
        pen = FlattenPen()
        infos, _ = self.shape("H")
        self.font.draw_glyph_with_pen(infos[0].codepoint, pen)
        if pen.cur:
            pen.closePath()
        ys = [p[1] for c in pen.contours for p in c]
        return max(ys) * size_mm / self.upem


def to_cs(contours):
    if not contours:
        return m.CrossSection()
    return m.CrossSection(contours, m.FillRule.NonZero)


def text_cs(face, text, size_mm, cx=0.0, baseline=0.0, align="center", tracking_em=0.0):
    contours, w = face.line_contours(text, size_mm, tracking_em)
    cs = to_cs(contours)
    if align == "center":
        # center on actual ink bounds (more optical than advance)
        b = cs.bounds()
        ink_c = (b[0] + b[2]) / 2
        dx = cx - ink_c
    elif align == "left":
        dx = cx
    else:
        dx = cx - w
    return cs.translate((dx, baseline)), w
