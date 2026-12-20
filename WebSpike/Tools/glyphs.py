"""
Glyph outlines straight from a TrueType file, with no dependencies: enough of the format (cmap, hmtx, loca, glyf)
to lay text out and get each letter's contours as polygons. Used by build_journey.py to model the letters that
stand in the world from Roboto (Engine/Content/Slate/Fonts), the same family the overlay is set in.

Coordinates are in ems (1.0 = the font size), y up.
"""
import struct


class Font:
    def __init__(self, path):
        self.d = d = open(path, "rb").read()
        n = struct.unpack(">H", d[4:6])[0]
        self.t = {}
        for i in range(n):
            tag, _, off, length = struct.unpack(">4sIII", d[12 + 16 * i:28 + 16 * i])
            self.t[tag.decode()] = (off, length)
        head = self.t["head"][0]
        self.em = struct.unpack(">H", d[head + 18:head + 20])[0]
        self.long_loca = struct.unpack(">h", d[head + 50:head + 52])[0] == 1
        self.num_glyphs = struct.unpack(">H", d[self.t["maxp"][0] + 4:self.t["maxp"][0] + 6])[0]
        self.num_hm = struct.unpack(">H", d[self.t["hhea"][0] + 34:self.t["hhea"][0] + 36])[0]
        self.cmap = self._cmap()
        self._cache = {}

    def _cmap(self):
        d, base = self.d, self.t["cmap"][0]
        n = struct.unpack(">H", d[base + 2:base + 4])[0]
        best = None
        for i in range(n):
            pid, eid, off = struct.unpack(">HHI", d[base + 4 + 8 * i:base + 12 + 8 * i])
            fmt = struct.unpack(">H", d[base + off:base + off + 2])[0]
            if fmt == 4 and (pid, eid) in ((3, 1), (0, 3), (0, 4), (0, 0), (0, 1), (0, 2)):
                best = base + off
        out = {}
        if best is None:
            return out
        segs = struct.unpack(">H", d[best + 6:best + 8])[0] // 2
        p = best + 14
        ends = struct.unpack(f">{segs}H", d[p:p + 2 * segs])
        p += 2 * segs + 2
        starts = struct.unpack(f">{segs}H", d[p:p + 2 * segs])
        p += 2 * segs
        deltas = struct.unpack(f">{segs}h", d[p:p + 2 * segs])
        p += 2 * segs
        ro_at = p
        ros = struct.unpack(f">{segs}H", d[p:p + 2 * segs])
        for i in range(segs):
            for ch in range(starts[i], min(ends[i], 0xFFFE) + 1):
                if ros[i] == 0:
                    g = (ch + deltas[i]) & 0xFFFF
                else:
                    q = ro_at + 2 * i + ros[i] + 2 * (ch - starts[i])
                    g = struct.unpack(">H", d[q:q + 2])[0]
                    g = (g + deltas[i]) & 0xFFFF if g else 0
                if g:
                    out[ch] = g
        return out

    def advance(self, ch):
        g = self.cmap.get(ord(ch), 0)
        i = min(g, self.num_hm - 1)
        q = self.t["hmtx"][0] + 4 * i
        return struct.unpack(">H", self.d[q:q + 2])[0] / self.em

    def _raw(self, g, depth=0):
        """A glyph's contours in font units: lists of (x, y, on_curve)."""
        d = self.d
        loca, glyf = self.t["loca"][0], self.t["glyf"][0]
        if self.long_loca:
            a, b = struct.unpack(">II", d[loca + 4 * g:loca + 4 * g + 8])
        else:
            a, b = (2 * v for v in struct.unpack(">HH", d[loca + 2 * g:loca + 2 * g + 4]))
        if a == b or depth > 4:
            return []
        p = glyf + a
        nc = struct.unpack(">h", d[p:p + 2])[0]
        p += 10
        if nc >= 0:
            ends = struct.unpack(f">{nc}H", d[p:p + 2 * nc])
            p += 2 * nc
            p += 2 + struct.unpack(">H", d[p:p + 2])[0]
            npts = ends[-1] + 1 if nc else 0
            flags = []
            while len(flags) < npts:
                f = d[p]
                p += 1
                flags.append(f)
                if f & 8:
                    flags += [f] * d[p]
                    p += 1
            def coords(short, same):
                nonlocal p
                v, out = 0, []
                for f in flags:
                    if f & short:
                        dv = d[p]
                        p += 1
                        v += dv if f & same else -dv
                    elif not f & same:
                        v += struct.unpack(">h", d[p:p + 2])[0]
                        p += 2
                    out.append(v)
                return out
            xs = coords(2, 16)
            ys = coords(4, 32)
            out, s = [], 0
            for e in ends:
                out.append([(xs[i], ys[i], bool(flags[i] & 1)) for i in range(s, e + 1)])
                s = e + 1
            return out
        out = []
        while True:                                                            # a composite: its parts, moved
            f, gi = struct.unpack(">HH", d[p:p + 4])
            p += 4
            if f & 1:
                dx, dy = struct.unpack(">hh", d[p:p + 4])
                p += 4
            else:
                dx, dy = struct.unpack(">bb", d[p:p + 2])
                p += 2
            sx = sy = 1.0
            if f & 8:
                sx = sy = struct.unpack(">h", d[p:p + 2])[0] / 16384.0
                p += 2
            elif f & 0x40:
                sx, sy = (v / 16384.0 for v in struct.unpack(">hh", d[p:p + 4]))
                p += 4
            elif f & 0x80:
                p += 8
            for c in self._raw(gi, depth + 1):
                out.append([(x * sx + dx, y * sy + dy, on) for x, y, on in c])
            if not f & 0x20:
                break
        return out

    def contours(self, ch, steps=5):
        """The letter's outline as closed polygons in ems, curves flattened: (outers, holes), both counter-clockwise."""
        if ch in self._cache:
            return self._cache[ch]
        outers, holes = [], []
        for c in self._raw(self.cmap.get(ord(ch), 0)):
            pts = []
            for i, (x, y, on) in enumerate(c):                                # between two control points lies a point
                px, py, pon = c[i - 1]
                if not on and not pon:
                    pts.append(((x + px) / 2, (y + py) / 2, True))
                pts.append((x, y, on))
            k = next((i for i, q in enumerate(pts) if q[2]), None)
            if k is None:
                continue
            pts = pts[k:] + pts[:k] + [pts[k]]
            poly, i = [(pts[0][0], pts[0][1])], 1
            while i < len(pts):
                x, y, on = pts[i]
                if on:
                    poly.append((x, y))
                    i += 1
                else:
                    (x0, y0), (x2, y2) = poly[-1], pts[i + 1][:2]
                    for s in range(1, steps + 1):
                        t = s / steps
                        poly.append(((1 - t) ** 2 * x0 + 2 * t * (1 - t) * x + t * t * x2, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * y + t * t * y2))
                    i += 2
            clean = []
            for q in poly:
                if not clean or abs(q[0] - clean[-1][0]) + abs(q[1] - clean[-1][1]) > 0.5:
                    clean.append(q)
            if len(clean) > 1 and abs(clean[0][0] - clean[-1][0]) + abs(clean[0][1] - clean[-1][1]) <= 0.5:
                clean.pop()
            if len(clean) < 3:
                continue
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(clean, clean[1:] + clean[:1])) / 2
            em = [(x / self.em, y / self.em) for x, y in clean]
            if area < 0:                                                      # TrueType: the outside runs clockwise
                outers.append(em[::-1])
            else:
                holes.append(em)
        self._cache[ch] = (outers, holes)
        return outers, holes


if __name__ == "__main__":
    import sys
    f = Font(sys.argv[1])
    for ch in sys.argv[2]:
        o, h = f.contours(ch)
        print(repr(ch), f"advance {f.advance(ch):.3f}", [len(p) for p in o], [len(p) for p in h],
              "x", min(x for p in o for x, _ in p) if o else None, "y", max(y for p in o for _, y in p) if o else None)
