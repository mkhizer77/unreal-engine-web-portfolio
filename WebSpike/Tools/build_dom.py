"""
The Berliner Dom, modelled from scratch for the ride (called from build_city.py).

Slots: 0 sandstone, 1 verdigris copper, 2 lit windows, 3 gilding, 4 bronze, 5 mosaic, 6 stone in shade, 7 pale copper.

The route passes its south side (+Y) and looks back at its east end (the apse on the Spree) from the bridge, so
those are the faces with the most care; the west front on the Lustgarten carries the great portal.

  z      0 ..  160  plinth
  z    160 ..  900  basement storey, in broad rusticated courses
  z    900 .. 2500  main storey: a giant order of engaged columns framing tall arched windows
  z   2500 .. 2780  entablature
  z   2780 .. 2960  parapet with pedestals and figures
  above: four corner towers, the drum and the ribbed copper dome with its lantern
"""
import math
import os

import unreal

X0, X1, Y0, Y1 = 41400.0, 46800.0, -12800.0, -6200.0
PL, B1, M1, E1, A1 = 160.0, 900.0, 2500.0, 2780.0, 2960.0
T = 1350.0                      # corner pavilion (tower base) size
STONE, COPPER, GLASS, GOLD, BRONZE, MOSAIC, SHADE, RIB = range(8)

RV = 55.0                       # depth of the window reveals: the wall is a skin this thick in front of the core


def _col(m, c, x, y, z0, z1, r, mat=STONE):
    """A fluted column with entasis on an Attic base, under a Corinthian capital: a flaring bell wrapped in two
    tiers of leaves, volutes at the corners and a moulded abacus. z1 is the top of the abacus."""
    rev = c.revolve
    m.box(x - r * 1.3, x + r * 1.3, y - r * 1.3, y + r * 1.3, z0, z0 + r * 0.28, mat=mat)
    rev(m, x, y, z0 + r * 0.28, [(r * 1.24, 0), (r * 1.28, r * 0.1), (r * 1.2, r * 0.2), (r * 1.04, r * 0.24),
                                 (r * 1.0, r * 0.32), (r * 1.12, r * 0.38), (r * 1.1, r * 0.46), (r, r * 0.5)], mat, steps=20)
    zb = z0 + r * 0.78
    h = r * 2.1
    zs = z1 - h
    c.GS.append_simple_swept_polygon(m.m, m.opts(mat), m.xf(x, y, zb),
                                     [unreal.Vector2D(px, py) for px, py in c.fluted(r, 16, samples=6)],
                                     [unreal.Vector(0, 0, 0), unreal.Vector(0, 0, zs - zb)], False, True, 1.0, 0.86)
    rt = r * 0.86
    rev(m, x, y, zs, [(rt, 0), (rt * 1.1, h * 0.03), (rt * 1.1, h * 0.07), (rt * 0.98, h * 0.1), (rt * 0.98, h * 0.3),
                      (rt * 1.06, h * 0.58), (rt * 1.3, h * 0.8), (rt * 1.48, h * 0.86)], mat, steps=20)
    for tier, (zf, rf, lr) in enumerate(((0.3, 1.02, 0.2), (0.56, 1.12, 0.19))):
        for k in range(8):
            a = 2 * math.pi * (k + 0.5 * tier) / 8
            m.sphere(x + math.cos(a) * rt * rf, y + math.sin(a) * rt * rf, zs + h * zf, h * lr, mat=mat,
                     s=(0.42, 0.9, 1.3), phi=5, theta=8, yaw=math.degrees(a))
    for k in range(4):                                                        # volutes
        a = math.pi / 4 + k * math.pi / 2
        m.sphere(x + math.cos(a) * rt * 1.62, y + math.sin(a) * rt * 1.62, zs + h * 0.8, h * 0.11, mat=mat, phi=5, theta=8)
    m.box(x - rt * 1.5, x + rt * 1.5, y - rt * 1.5, y + rt * 1.5, zs + h * 0.86, zs + h * 0.93, mat=mat)
    m.box(x - rt * 1.62, x + rt * 1.62, y - rt * 1.62, y + rt * 1.62, zs + h * 0.93, z1, mat=mat)


def _fcol(m, c, f, u, d, z0, z1, r, mat=STONE):
    x, y = f.pt(u, d)
    _col(m, c, x, y, z0, z1, r, mat)


def _wedge(f, uc, pts, d0, d1, mat=STONE):
    """A prism through the wall: pts are (offset along the wall from uc, height) outlining it on the wall face, and it
    runs from depth d0 to d1. Only used in mirror pairs about uc, so which way 'along' runs does not matter."""
    wa, wb = f.at + f.out * d0, f.at + f.out * d1
    wmax, length = max(wa, wb), abs(wb - wa)
    if f.axis == "x":
        xform = unreal.Transform(unreal.Vector(wmax, uc, 0), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0), unreal.Vector(1, 1, 1))
    else:
        xform = unreal.Transform(unreal.Vector(uc, wmax, 0), unreal.Rotator(roll=0.0, pitch=90.0, yaw=90.0), unreal.Vector(1, 1, 1))
    prof = [(z, du) for du, z in pts]
    for order in (prof, prof[::-1]):                                          # both windings: one of them faces out
        unreal.GeometryScript_Primitives.append_simple_extrude_polygon(
            f.m.m, f.m.opts(mat), xform, [unreal.Vector2D(a, b) for a, b in order], length)


def _arch(f, u, zs, r, top, d0, d1, frame, n=28):
    """A true round arch cut through the wall skin above the springing line zs, with a moulded archivolt in two
    steps standing proud of the wall round it."""
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        _wedge(f, u, [(r * c0, zs + r * s0), (r * c0, top), (r * c1, top), (r * c1, zs + r * s1)], d0, d1)
        for ra, rb, da, db in ((r, r + frame, d1, d1 + 9), (r + frame * 0.3, r + frame * 0.72, d1 + 9, d1 + 16)):
            _wedge(f, u, [(ra * c0, zs + ra * s0), (rb * c0, zs + rb * s0), (rb * c1, zs + rb * s1), (ra * c1, zs + ra * s1)],
                   da, db)


def _entab(f, ua, ub, z0, z1, d0=0.0):
    """A full classical entablature from z0 to z1, its face at depth d0: an architrave in three fasciae, a plain
    frieze, a row of dentils, the bed mould, the projecting corona and a cyma in two steps."""
    H = z1 - z0
    f.box(ua, ub, 0, d0 + 8, z0, z1)                                           # backing
    for k in range(3):
        f.box(ua - 6 * k, ub + 6 * k, d0, d0 + 10 + 8 * k, z0 + H * 0.095 * k, z0 + H * 0.095 * (k + 1))
    f.box(ua - 22, ub + 22, d0, d0 + 36, z0 + H * 0.285, z0 + H * 0.32)
    f.box(ua, ub, d0, d0 + 12, z0 + H * 0.32, z0 + H * 0.56, mat=SHADE)        # frieze, in the corona's shade
    f.box(ua - 14, ub + 14, d0, d0 + 26, z0 + H * 0.56, z0 + H * 0.66)
    u = ua - 10.0
    while u < ub + 10:                                                         # dentils
        f.box(u, min(u + 24, ub + 10), d0 + 26, d0 + 52, z0 + H * 0.57, z0 + H * 0.655)
        u += 46.0
    f.box(ua - 50, ub + 50, d0, d0 + 62, z0 + H * 0.66, z0 + H * 0.71)         # bed mould
    f.box(ua - 110, ub + 110, d0, d0 + 122, z0 + H * 0.71, z0 + H * 0.88)      # corona
    f.box(ua - 122, ub + 122, d0, d0 + 134, z0 + H * 0.88, z0 + H * 0.94)      # cyma
    f.box(ua - 136, ub + 136, d0, d0 + 148, z0 + H * 0.94, z1)


def _balustrade(f, ua, ub, z0, z1, d):
    """An open balustrade: plinth rail, turned balusters, top rail."""
    f.box(ua, ub, d - 16, d + 16, z0, z0 + 24)
    f.box(ua, ub, d - 18, d + 18, z1 - 26, z1)
    hb = (z1 - z0 - 50) / 2
    u = ua + 18.0
    while u < ub - 10:
        x, y = f.pt(u, d)
        f.m.cone(x, y, z0 + 24, 7, 11.5, hb, steps=6)
        f.m.cone(x, y, z0 + 24 + hb, 11.5, 6.5, hb, steps=6)
        u += 36.0


def _skin(f, ua, ub, z0, z1, d0, d1, openings, strips=40, frame=24.0):
    """A wall skin from d0 to d1 across ua..ub, z0..z1, left open at round-headed windows (u, z, w, h), so every
    window is a real recess with the glass at the back of it. The arch is a true round arch with a moulded archivolt; each window gets
    its glass, stone tracery, moulded jambs, impost blocks, a keystone, a sill and a sunk apron below."""
    edge = ua
    for u, z, w, h in sorted(openings):
        r = w / 2
        f.box(edge, u - r, d0, d1, z0, z1)
        f.box(u - r, u + r, d0, d1, z0, z)
        _arch(f, u, z + h, r, z1, d0, d1, frame)
        edge = u + r
        f.box(u - r, u + r, d0, d0 + 4, z, z + h + r, mat=GLASS)
        for du in (-r / 3, r / 3):                                            # two mullions
            f.box(u + du - 7, u + du + 7, d0 + 4, d0 + 16, z, z + h + r * 0.94)
        f.box(u - r, u + r, d0 + 4, d0 + 16, z + h * 0.5, z + h * 0.5 + 14)   # transoms
        f.box(u - r, u + r, d0 + 4, d0 + 18, z + h - 8, z + h + 8)
        zz = z + 58.0                                                         # leaded lattice: fine bars across the glass
        while zz < z + h + r - 20:
            half = r if zz < z + h else math.sqrt(max(r * r - (zz - z - h) ** 2, 0.0))
            f.box(u - half, u + half, d0 + 4, d0 + 8, zz, zz + 4)
            zz += 58.0
        for du in (-r * 2 / 3, 0.0, r * 2 / 3):
            f.box(u + du - 2, u + du + 2, d0 + 4, d0 + 8, z, z + h + math.sqrt(max(r * r - du * du, 0.0)))
        f.disc(u, d0 + 4, z + h + r * 0.42, r * 0.36, 10, steps=16)           # roundel under the arch head
        f.disc(u, d0 + 3, z + h + r * 0.42, r * 0.25, 13, mat=GLASS, steps=16)
        for sgn in (-1, 1):                                                   # jambs and impost blocks
            e = u + sgn * r
            f.box(min(e, e + sgn * frame), max(e, e + sgn * frame), d1, d1 + 8, z, z + h)
            f.box(min(e - sgn * 4, e + sgn * (frame + 12)), max(e - sgn * 4, e + sgn * (frame + 12)), d1, d1 + 16,
                  z + h - 16, z + h + 16)
        f.box(u - 22, u + 22, d1, d1 + 20, z + h + r - 6, z + h + r + 70)     # keystone
        f.box(u - r - frame - 14, u + r + frame + 14, d0 + 10, d1 + 22, z - 20, z)   # sill
        f.box(u - r - 6, u + r + 6, d1, d1 + 7, z - 230, z - 50)              # apron panel
    f.box(edge, ub, d0, d1, z0, z1)


def _radial_disc(m, cx, cy, ang, rad, z, r, h, mat, steps=20):
    """A disc standing upright on a round wall, facing outward at angle ang (its axis is the wall's radius)."""
    m.cyl(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, z, r, h, mat=mat, steps=steps, roll=90,
          yaw=math.degrees(ang) - 90.0)


def _round_window(m, cx, cy, ang, rad, z, w, h, frame=18.0):
    """A tall round-headed window on a round wall: stone surround, glass, one mullion and a transom."""
    deg = math.degrees(ang)
    ca, sa = math.cos(ang), math.sin(ang)

    def slab(r_, zc, ww, hh, t, mat):
        m.obox(cx + ca * r_, cy + sa * r_, zc, t, ww, hh, mat=mat, yaw=deg)
    slab(rad + 3, z + h / 2 - frame / 2, w + 2 * frame, h + frame, 14, STONE)
    _radial_disc(m, cx, cy, ang, rad - 4, z + h, w / 2 + frame, 14, STONE)
    slab(rad + 9, z + h / 2, w, h, 10, GLASS)
    _radial_disc(m, cx, cy, ang, rad + 4, z + h, w / 2, 10, GLASS)
    slab(rad + 13, z + (h + w / 2) / 2, 10, h + w / 2 - 6, 8, STONE)          # mullion
    zz = z + 60.0                                                             # leaded lattice
    while zz < z + h:
        slab(rad + 13, zz, w, 4, 5, STONE)
        zz += 60.0
    for du in (-w / 4, w / 4):
        m.obox(cx + ca * (rad + 13) - sa * du, cy + sa * (rad + 13) + ca * du, z + h / 2, 5, 4, h, mat=STONE, yaw=deg)
    slab(rad + 13, z + h, w, 10, 8, STONE)                                    # transom at the springing
    slab(rad + 8, z - frame - 8, w + 2 * frame + 24, 16, 30, STONE)           # sill


def _statue(c, f, u, d, z, s=1.0, mat=STONE):
    """A robed figure on a block, facing out from the wall: the Athena Giustiniani (a public-domain scan, see
    SourceArt/smk), 1.5 m tall at s = 1."""
    x, y = f.pt(u, d)
    f.m.box(x - 30 * s, x + 30 * s, y - 30 * s, y + 30 * s, z, z + 40 * s, mat=mat)
    face = (0.0 if f.out > 0 else 180.0) if f.axis == "x" else (90.0 if f.out > 0 else -90.0)
    f.m.add_obj(os.path.join(c.SMK, "athena_lo.obj"), 150.0 * s / 128.4, yaw=face - 90.0, at=(x, y, z + 40 * s),
                pivot=(29.0, 18.0, 0.0), mat=mat)


def _urn(m, x, y, z, s=1.0, mat=STONE):
    m.box(x - 26 * s, x + 26 * s, y - 26 * s, y + 26 * s, z, z + 30 * s, mat=mat)
    m.cone(x, y, z + 30 * s, 10 * s, 26 * s, 50 * s, mat=mat, steps=10)
    m.sphere(x, y, z + 96 * s, 27 * s, mat=mat, s=(1, 1, 0.8), phi=6, theta=10)
    m.cone(x, y, z + 112 * s, 12 * s, 2 * s, 40 * s, mat=mat, steps=8)


def _tower(m, c, Face, tx, ty, top, r_dome, dome_rib):
    """A corner tower above the parapet: a belfry stage whose arched openings stand between columns and corner
    piers under a pediment, urns on its cornice, a round drum with round windows, a ribbed copper dome and a
    lantern with a gilded ball and cross."""
    rev = c.revolve
    half = T / 2 - 110
    z0, z1 = A1, top
    m.box(tx - half + 30, tx + half - 30, ty - half + 30, ty + half - 30, E1, z1)
    for f in (Face(m, "x", tx - half, -1), Face(m, "x", tx + half, 1), Face(m, "y", ty - half, -1), Face(m, "y", ty + half, 1)):
        u = ty if f.axis == "x" else tx
        ow = 150.0
        zs = z0 + 150 + (z1 - z0 - 150) * 0.5                                 # the arch springs here
        f.box(u - half + 120, u + half - 120, -30, -24, z0, z1 - 150, mat=SHADE)                  # the field, in shade
        f.disc(u, -30, zs, ow + 52, 16)                                       # archivolt
        f.box(u - ow, u + ow, -14, -8, z0 + 150, zs, mat=BRONZE)              # the open belfry, dark
        f.disc(u, -14, zs, ow, 6, mat=BRONZE)
        for sg in (-1, 1):
            f.box(u + sg * (ow + 26) - 26, u + sg * (ow + 26) + 26, -30, -8, z0, zs)              # jambs
            f.box(u + sg * (ow + 26) - 34, u + sg * (ow + 26) + 34, -30, 0, zs - 20, zs + 20)     # imposts
            f.column(u + sg * (ow + 150), 14, z0, z1 - 150, 42)
        f.box(u - 22, u + 22, -14, 6, zs + ow - 10, zs + ow + 80)             # keystone
        f.box(u - ow - 70, u + ow + 70, -30, 26, z0 + 110, z0 + 150)          # the sill, and a rail across the opening
        f.box(u - ow, u + ow, -8, 0, z0 + 150, z0 + 162)
        f.box(u - ow, u + ow, -8, 0, z0 + 236, z0 + 250)
        for k in range(6):
            f.box(u - ow + (k + 0.5) * ow / 3 - 6, u - ow + (k + 0.5) * ow / 3 + 6, -8, -2, z0 + 162, z0 + 236)
        for du in (-half + 70, half - 70):                                    # corner piers with a cap
            f.box(u + du - 62, u + du + 62, -30, 34, z0, z1 - 220)
            f.box(u + du - 78, u + du + 78, -30, 46, z1 - 220, z1 - 150)
        f.box(u - half - 6, u + half + 6, -30, 40, z1 - 150, z1 - 90)         # architrave
        f.box(u - half, u + half, -30, 30, z1 - 90, z1 - 20, mat=SHADE)       # frieze, in shade
        f.box(u - half - 30, u + half + 30, -30, 70, z1 - 20, z1 + 60)        # cornice
        f.box(u - half - 50, u + half + 50, -30, 100, z1 + 60, z1 + 105)
        pw = half * 0.62                                                      # a pediment on the cornice over the opening
        for i in range(7):
            hw = pw * (1 - i / 7)
            f.box(u - hw, u + hw, -30, 96, z1 + 105 + i * 30, z1 + 135 + i * 30)
        for i in range(4):
            hw = pw * 0.6 * (1 - i / 4)
            f.box(u - hw, u + hw, 96, 100, z1 + 135 + i * 30, z1 + 165 + i * 30, mat=SHADE)
    zc = z1 + 105
    for sx_ in (-1, 1):                                                       # an urn at each corner
        for sy_ in (-1, 1):
            _urn(m, tx + sx_ * (half + 30), ty + sy_ * (half + 30), zc, 1.5)
    rd = half - 60
    rev(m, tx, ty, zc, [(rd, 0), (rd, 240)], STONE, steps=24)                 # the drum, its frieze in shade
    rev(m, tx, ty, zc + 240, [(rd - 8, 0), (rd - 8, 50)], SHADE, steps=24)
    rev(m, tx, ty, zc + 290, [(rd + 10, 0), (rd + 50, 24), (rd + 50, 64), (r_dome, 90)], STONE, steps=24)
    for k in range(8):                                                        # round windows in pale rings
        a = 2 * math.pi * k / 8
        _radial_disc(m, tx, ty, a, rd - 4, zc + 120, 62, 12, STONE, steps=14)
        _radial_disc(m, tx, ty, a, rd + 2, zc + 120, 42, 8, BRONZE, steps=14)
    zd = zc + 380
    cup = [(r_dome, 0), (r_dome * 1.02, 70), (r_dome * 0.97, 220), (r_dome * 0.84, 400), (r_dome * 0.62, 560),
           (r_dome * 0.36, 670), (r_dome * 0.24, 710)]
    rev(m, tx, ty, zd, cup, COPPER, steps=32)
    for k in range(12):
        dome_rib(m, tx, ty, 2 * math.pi * (k + 0.5) / 12, [(pr + 8, zd + pz) for pr, pz in cup], 34, 24, RIB)
    rev(m, tx, ty, zd - 6, [(r_dome + 4, 0), (r_dome + 20, 6), (r_dome + 20, 22), (r_dome + 2, 28)], GOLD, steps=32)
    zl = zd + 700
    rl = r_dome * 0.24
    rev(m, tx, ty, zl - 20, [(rl + 44, 0), (rl + 44, 22), (rl + 16, 30)], STONE, steps=16)
    m.cyl(tx, ty, zl, rl, 230, mat=GLASS, steps=12)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        m.cyl(tx + math.cos(a) * (rl + 14), ty + math.sin(a) * (rl + 14), zl, 15, 230, mat=STONE, steps=6)
    rev(m, tx, ty, zl + 200, [(rl + 8, 0), (rl + 8, 30)], SHADE, steps=16)
    rev(m, tx, ty, zl + 230, [(rl + 46, 0), (rl + 46, 26), (rl + 12, 40), (rl * 0.8, 130), (rl * 0.35, 210), (10, 250)],
        COPPER, steps=16)
    m.sphere(tx, ty, zl + 500, 32, mat=GOLD, phi=8, theta=12)
    m.cyl(tx, ty, zl + 520, 7, 200, mat=GOLD, steps=6)
    m.obox(tx, ty, zl + 660, 12, 100, 12, mat=GOLD)
    m.obox(tx, ty, zl + 660, 100, 12, 12, mat=GOLD)


def berliner_dom(c, Face, dome_rib):
    m = c.Mesh()
    rev = c.revolve
    x0, x1, y0, y1 = X0, X1, Y0, Y1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    # --- the body
    m.box(x0 - 70, x1 + 70, y0 - 70, y1 + 70, 0, PL)
    m.box(x0 + RV, x1 - RV, y0 + RV, y1 - RV, PL, E1)                      # the core, behind the wall skin
    faces = {"s": (Face(m, "y", y1, 1), x0, x1), "n": (Face(m, "y", y0, -1), x0, x1),
             "w": (Face(m, "x", x0, -1), y0, y1), "e": (Face(m, "x", x1, 1), y0, y1)}
    for key, (f, ua, ub) in faces.items():
        # Basement in broad rusticated courses, a string course, the entablature and the parapet.
        z = PL
        while z < B1 - 40:
            f.box(ua, ub, 0, 16, z, min(z + 104, B1 - 30))
            z += 122
        f.box(ua - 14, ub + 14, 0, 34, B1 - 30, B1 + 30)
        _entab(f, ua, ub, M1, E1, d0=62.0)                                    # the main entablature, over the columns
        _balustrade(f, ua, ub, E1, A1, 60.0)
        # The corner pavilions stand a little forward: one large arched window between paired columns.
        for pu in (ua, ub - T):
            _skin(f, pu, pu + T, PL, M1, 0, 60, [(pu + T / 2, B1 + 330, 380, 720)])
            _entab(f, pu - 10, pu + T + 10, M1, E1, d0=136.0)                 # the pavilion's entablature breaks forward
            for cu in (pu + 150, pu + 330, pu + T - 330, pu + T - 150):
                _fcol(m, c, f, cu, 120, B1 + 30, M1, 58)
        # Between them, bays of tall arched windows framed by engaged columns, a figure over every column.
        inner = (ub - T) - (ua + T)
        skip_mid = key in ("w", "e")                                          # the portal and the apse take the middle
        n = max(3, int(round(inner / 820)))
        if n % 2 == 0:
            n += 1
        bay = inner / n
        wins = []
        for i in range(n):
            u = ua + T + (i + 0.5) * bay
            if skip_mid and abs(u - cy) < 1250:
                continue
            wins.append((u, B1 + 330, 340, 700))
        if key == "w":
            # The entrance front has two storeys instead: an open loggia below, pedimented windows above.
            for u, _, _, _ in wins:
                hb = bay / 2 - 70
                f.box(u - hb + 50, u + hb - 50, 0, 3, B1 + 40, 1560, mat=BRONZE)      # the loggia's dark opening
                for du in (-hb + 50, hb - 50):
                    _fcol(m, c, f, u + du, 30, B1 + 40, 1560, 36)
                f.box(u - hb, u + hb, 0, 44, 1560, 1640)                              # its entablature
                f.box(u - hb - 20, u + hb + 20, 0, 60, 1640, 1670)
                f.box(u - 105, u + 105, 0, 3, 1820, 2230, mat=GLASS)                  # upper window
                f.box(u - 4, u + 4, 3, 9, 1820, 2230)
                f.box(u - 105, u + 105, 3, 9, 2090, 2098)
                for sg in (-1, 1):
                    f.box(u + sg * 118 - 13, u + sg * 118 + 13, 0, 16, 1800, 2240)
                f.box(u - 150, u + 150, 0, 26, 1776, 1800)
                f.box(u - 160, u + 160, 0, 30, 2240, 2272)                            # hood and a small pediment
                for q in range(4):
                    f.box(u - 150 + q * 38, u + 150 - q * 38, 0, 26, 2272 + q * 20, 2292 + q * 20)
            wins = []
        _skin(f, ua, ub, PL, M1, -RV, 0, wins)
        f.box(ua, ub, -RV, 0, M1, E1)
        for i in range(n + 1):
            u = ua + T + i * bay
            if skip_mid and abs(u - cy) < 1250:
                continue
            _fcol(m, c, f, u, 50, B1 + 30, M1, 56)
            f.box(u - 62, u + 62, 20, 104, E1, A1 + 22)                       # pedestal in the balustrade
            _statue(c, f, u, 62, A1 + 22, 1.25)

    # --- west front on the Lustgarten: the portal as a triumphal arch, under a stepped attic with figures
    w = faces["w"][0]
    PW = 1250.0
    w.box(cy - PW, cy + PW, 0, 300, 0, PL + 60)
    _skin(w, cy - PW + 40, cy + PW - 40, PL + 60, M1, 0, 240, [(cy, PL + 80, 860, 1750 - PL - 80)], strips=60, frame=40.0)
    w.box(cy - PW + 40, cy + PW - 40, 0, 240, M1, E1)
    w.box(cy - 430, cy + 430, 4, 40, PL + 60, 820)                            # door screen inside the niche
    w.box(cy - 450, cy + 450, 4, 60, 820, 880)
    for k in (-270, 0, 270):                                                  # three bronze doors
        w.box(cy + k - 95, cy + k + 95, 40, 46, PL + 60, 700, mat=BRONZE)
        w.disc(cy + k, 40, 700, 95, 6, mat=BRONZE, steps=20)
    for k in (-1040, -760, 760, 1040):
        _fcol(m, c, w, cy + k, 330, PL + 60, M1, 76)
    _entab(w, cy - PW, cy + PW, M1, E1, d0=348.0)
    # Over the portal: an attic block carrying an aedicule (a niche with its figure under a small pediment) that
    # stands in front of the drum, with copper figures on it and at the ends of the attic.
    w.box(cy - PW + 60, cy + PW - 60, 200, 420, E1, E1 + 300)                 # attic
    w.box(cy - PW + 20, cy + PW - 20, 190, 440, E1 + 300, E1 + 350)           # its cornice
    w.box(cy - 620, cy + 620, 420, 428, E1 + 60, E1 + 250)                    # inscription panel
    for k in (-1, 1):
        w.box(cy + k * 1000 - 120, cy + k * 1000 + 120, 240, 420, E1 + 350, E1 + 470)
        _statue(c, w, cy + k * 1000, 330, E1 + 470, 1.9, mat=COPPER)
    w.box(cy - 330, cy + 330, 230, 430, E1 + 350, E1 + 950)                   # the aedicule
    w.box(cy - 150, cy + 150, 430, 434, E1 + 430, E1 + 800, mat=BRONZE)       # its niche
    w.disc(cy, 430, E1 + 800, 150, 4, mat=BRONZE, steps=24)
    _statue(c, w, cy, 450, E1 + 430, 2.0, mat=COPPER)
    for k in (-1, 1):
        _fcol(m, c, w, cy + k * 250, 470, E1 + 350, E1 + 950, 40)
    w.box(cy - 370, cy + 370, 220, 520, E1 + 950, E1 + 1010)
    for q in range(5):                                                        # small pediment
        w.box(cy - 370 + q * 70, cy + 370 - q * 70, 230, 500, E1 + 1010 + q * 30, E1 + 1040 + q * 30)
    _statue(c, w, cy, 360, E1 + 1160, 1.8, mat=COPPER)
    # In the arch of the portal, above the doors: the gilded mosaic.
    w.box(cy - 430, cy + 430, 20, 26, 880, 1750, mat=MOSAIC)
    w.disc(cy, 20, 1750, 430, 6, mat=MOSAIC, steps=40)
    w.box(cy - 430, cy + 430, 26, 44, 1735, 1765)                             # the springing band across it
    for k in (-900, 900):                                                     # copper figures between the columns
        w.box(cy + k - 70, cy + k + 70, 240, 360, PL + 60, 760)
        _statue(c, w, cy + k, 300, 760, 2.4, mat=COPPER)

    # --- east end on the Spree: the apse with its half dome
    AR = 1150.0
    m.cyl(x1, cy, 0, AR + 50, PL, steps=48)
    m.cyl(x1, cy, PL, AR, M1 - PL, steps=48)
    rev(m, x1, cy, M1, [(AR + 10, 0), (AR + 10, 120), (AR + 40, 120), (AR + 40, 170), (AR + 100, 170), (AR + 100, 280),
                        (AR, 280)], STONE, steps=48)
    for i in range(5):
        a = -math.pi / 2 + math.pi * (i + 0.5) / 5
        _round_window(m, x1, cy, a, AR, B1 + 330, 300, 680)
    for i in range(6):
        a = -math.pi / 2 + math.pi * i / 5
        if 0 < i < 5:
            px, py = x1 + math.cos(a) * (AR + 40), cy + math.sin(a) * (AR + 40)
            _col(m, c, px, py, B1 + 30, M1, 54)
            m.cyl(px, py, PL, 70, B1 + 30 - PL, steps=12)
    rev(m, x1, cy, E1, [(AR, 0), (AR - 30, 240), (AR - 160, 500), (AR - 380, 720), (AR - 700, 880), (AR - 1000, 950),
                        (0, 960)], COPPER, steps=48)

    # --- the four corner towers; the western pair is taller
    for tx, ty, top, rd in ((x0 + T / 2, y0 + T / 2, 4050.0, 520.0), (x0 + T / 2, y1 - T / 2, 4050.0, 520.0),
                            (x1 - T / 2, y0 + T / 2, 3700.0, 470.0), (x1 - T / 2, y1 - T / 2, 3700.0, 470.0)):
        _tower(m, c, Face, tx, ty, top, rd, dome_rib)

    # --- the great dome: podium, drum ringed by paired columns and arched windows, attic, ribbed copper dome
    R = 2150.0
    k = R / 1600.0                                                             # everything above the drum scales with it
    m.box(cx - R - 330, cx + R + 330, cy - R - 330, cy + R + 330, E1, 3360)
    m.box(cx - R - 370, cx + R + 370, cy - R - 370, cy + R + 370, 3360, 3420)
    D0, D1 = 3520.0, 4860.0
    rev(m, cx, cy, 3420, [(R + 190, 0), (R + 190, 70), (R + 150, 100), (R, 100)], STONE, steps=64)
    m.cyl(cx, cy, D0, R, D1 - D0, steps=64)
    n = 16
    for i in range(n):
        a = 2 * math.pi * i / n
        _round_window(m, cx, cy, a, R, D0 + 330, 260, 600)
        am = a + math.pi / n
        for da in (-0.052, 0.052):
            px, py = cx + math.cos(am + da) * (R + 86), cy + math.sin(am + da) * (R + 86)
            _col(m, c, px, py, D0 + 110, D1, 44)
        m.obox(cx + math.cos(am) * (R + 86), cy + math.sin(am) * (R + 86), D0 + 55, 150, 330, 110, yaw=math.degrees(am))
    rev(m, cx, cy, D1, [(R + 60, 0), (R + 60, 28), (R + 68, 28), (R + 68, 56), (R + 76, 56), (R + 76, 84), (R + 96, 84),
                        (R + 96, 96), (R + 70, 96), (R + 70, 150), (R + 110, 150), (R + 110, 164), (R + 150, 170),
                        (R + 215, 176), (R + 215, 206), (R + 228, 208), (R + 240, 230), (R + 40, 230)], STONE, steps=64)
    rev(m, cx, cy, D1 + 96, [(R + 72, 0), (R + 72, 54)], SHADE, steps=64)                       # its frieze, in shade
    for i in range(160):                                                      # dentils under the drum cornice
        a = 2 * math.pi * i / 160
        m.obox(cx + math.cos(a) * (R + 124), cy + math.sin(a) * (R + 124), D1 + 157, 28, 26, 14, yaw=math.degrees(a))
    Z = D1 + 230
    rev(m, cx, cy, Z, [(R + 40, 0), (R + 40, 230), (R + 70, 230), (R + 70, 270), (R - 10, 270)], STONE, steps=64)   # attic
    Z += 270
    prof = [(R - a_ * k, h_ * k) for a_, h_ in ((10, 0), (20, 260), (90, 640), (230, 1040), (440, 1410), (720, 1730),
                                                (1040, 1970), (1290, 2090))]
    rev(m, cx, cy, Z, prof, COPPER, steps=64)
    # A figure on a pedestal at sixteen points round the foot of the dome, on the attic.
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        px, py = cx + math.cos(a) * (R + 50), cy + math.sin(a) * (R + 50)
        m.obox(px, py, Z - 270 + 135, 150, 150, 270, yaw=math.degrees(a))
        m.obox(px, py, Z + 12, 176, 176, 24, yaw=math.degrees(a))
        m.add_obj(os.path.join(c.SMK, "athena_lo.obj"), 330.0 / 128.4, yaw=math.degrees(a) - 90.0, at=(px, py, Z + 24),
                  pivot=(29.0, 18.0, 0.0))
    # Twenty-four ribs in a paler copper, and a gilded band at the dome's foot and under the lantern.
    rib = [(r + 12, Z + z) for r, z in prof]
    for i in range(24):
        dome_rib(m, cx, cy, 2 * math.pi * (i + 0.5) / 24, rib, 70, 40, RIB)
    for (ra, za) in ((prof[0][0], 30.0), (prof[-1][0] + 40, prof[-1][1] - 120)):
        rev(m, cx, cy, Z + za - 20, [(ra + 6, 0), (ra + 34, 12), (ra + 34, 46), (ra + 4, 58)], GOLD, steps=64)
    # Round lucarnes in pale rings: a larger one low in every other bay, a smaller one higher in the bays between.
    for i in range(24):
        a = 2 * math.pi * i / 24
        hz, inset, rw = ((560.0, 60.0, 105.0), (1180.0, 290.0, 72.0))[i % 2]
        tilt = (14.0, 34.0)[i % 2]
        ox, oy, oz = cx + math.cos(a) * (R - inset * k - 60), cy + math.sin(a) * (R - inset * k - 60), Z + hz * k
        m.cyl(ox, oy, oz, rw + 34, 80, mat=RIB, steps=20, pitch=-(90.0 - tilt), yaw=math.degrees(a))
        m.cyl(ox, oy, oz, rw, 90, mat=GLASS if i % 4 == 0 else BRONZE, steps=20, pitch=-(90.0 - tilt), yaw=math.degrees(a))
    # Lantern: a ring of columns round a glazed core on a balustraded gallery, its entablature, a copper spire, the
    # gilded ball and cross.
    L = Z + 2090 * k
    rl = R - 1290 * k
    rev(m, cx, cy, L - 30, [(rl + 110, 0), (rl + 110, 50), (rl + 70, 50), (rl + 70, 90), (rl + 20, 100)], STONE, steps=32)
    for q in range(32):                                                       # the gallery's balusters and rail
        a = 2 * math.pi * q / 32
        m.cyl(cx + math.cos(a) * (rl + 96), cy + math.sin(a) * (rl + 96), L + 20, 9, 70, steps=6)
    rev(m, cx, cy, L + 90, [(rl + 106, 0), (rl + 106, 16), (rl + 86, 16)], STONE, steps=32)
    m.cyl(cx, cy, L + 70, rl - 70, 470, mat=GLASS, steps=16)
    for q in range(12):
        a = 2 * math.pi * (q + 0.5) / 12
        px, py = cx + math.cos(a) * (rl - 20), cy + math.sin(a) * (rl - 20)
        m.cyl(px, py, L + 70, 40, 30, steps=10)
        m.cyl(px, py, L + 100, 30, 400, steps=10)
        m.cyl(px, py, L + 500, 42, 40, steps=10)
    rev(m, cx, cy, L + 540, [(rl + 30, 0), (rl + 30, 40)], STONE, steps=32)
    rev(m, cx, cy, L + 580, [(rl + 16, 0), (rl + 16, 44)], SHADE, steps=32)
    rev(m, cx, cy, L + 624, [(rl + 30, 0), (rl + 90, 20), (rl + 90, 56), (rl + 10, 70)], STONE, steps=32)
    for q in range(8):
        a = 2 * math.pi * q / 8
        _urn(m, cx + math.cos(a) * (rl + 50), cy + math.sin(a) * (rl + 50), L + 694, 1.3)
    rev(m, cx, cy, L + 694, [(rl - 10, 0), (rl - 40, 140), (rl - 130, 300), (rl - 240, 430), (70, 560), (46, 760), (30, 800)],
        COPPER, steps=32)
    for q in range(8):
        dome_rib(m, cx, cy, 2 * math.pi * q / 8, [(rl - 4, L + 694), (rl - 34, L + 834), (rl - 124, L + 994), (rl - 234, L + 1124),
                                                 (76, L + 1254)], 30, 22, RIB)
    m.sphere(cx, cy, L + 1540, 78, mat=GOLD, phi=10, theta=16)
    m.cyl(cx, cy, L + 1580, 15, 470, mat=GOLD, steps=8)
    m.obox(cx, cy, L + 1920, 26, 240, 26, mat=GOLD)
    m.obox(cx, cy, L + 1920, 240, 26, 26, mat=GOLD)
    return m.save("SM_BerlinerDom", uv_box=400.0, angle=40.0)


def dom_materials(c, M):
    """Weathered sandstone washed by floodlights from the ground, verdigris copper, and amber-lit windows."""
    mi, tex = M["mi"], M["tex"]
    # Dressed sandstone with faint joints (sandstone_blocks_04, 3 m square), a shade darker and greyer than the gate.
    # The floodlighting is the material's own warm wash, strongest at the ground and gone by the dome's foot: it is
    # even across the walls where spot lights left blotches.
    # Sandstone blackened by a century of soot: nearly black on the towers and drum, a paler warm grey on the
    # lower storeys (the material's own wash, fading with height), with rain streaks and a few lighter patches.
    dom_stone = mi(c.m_surface, "MI_DomStone", {"UVScale": 1.0, "SnowAmount": 1.0, "SnowFrom": 0.55,
                                                "Grime": 0.75, "GrimeHeight": 600.0, "NormalStrength": 1.2, "Streaks": 0.35,
                                                "Detile": 1.0, "Joints": 0.6, "JointsU": 0.001, "JointsV": 8.0,
                                                "StreetGlow": 0.32, "GlowHeight": 3400.0},
                   {"Tint": (0.46, 0.5, 0.56), "GlowColor": (1.0, 0.92, 0.82)},
                   textures={"BaseTex": tex["sandstone_blocks_08"]["diff"], "NormalTex": tex["sandstone_blocks_08"]["nor_gl"],
                             "RoughTex": tex["sandstone_blocks_08"]["arm"]})
    dom_windows = mi(c.m_solid, "MI_DomWindows", {"Roughness": 0.35, "SnowAmount": 0.0, "EmissiveStrength": 0.22},
                     {"Color": (0.03, 0.025, 0.02), "EmissiveColor": (1.0, 0.4, 0.1)})
    dom_copper = mi(c.m_solid, "MI_DomCopper", {"Roughness": 0.8, "Metallic": 0.0, "SnowAmount": 0.55, "SnowFrom": 0.8},
                    {"Color": (0.075, 0.24, 0.11)})
    # Stone in a cornice's shade, and the paler verdigris of the ribs and window rings: far off, the mouldings read
    # by tone alone.
    dom_shade = mi(c.m_surface, "MI_DomShade", {"UVScale": 1.0, "SnowAmount": 0.0, "Grime": 0.75, "GrimeHeight": 600.0,
                                                "Streaks": 0.2, "Detile": 1.0},
                   {"Tint": (0.13, 0.15, 0.19)},
                   textures={"BaseTex": tex["sandstone_blocks_08"]["diff"], "NormalTex": tex["sandstone_blocks_08"]["nor_gl"],
                             "RoughTex": tex["sandstone_blocks_08"]["arm"]})
    dom_rib = mi(c.m_solid, "MI_DomRib", {"Roughness": 0.75, "Metallic": 0.0, "SnowAmount": 0.55, "SnowFrom": 0.8},
                 {"Color": (0.34, 0.56, 0.34)})
    dom_bronze = mi(c.m_solid, "MI_DomBronze", {"Roughness": 0.6, "Metallic": 0.1, "SnowAmount": 0.0},
                    {"Color": (0.02, 0.016, 0.013)})
    dom_mosaic = mi(c.m_solid, "MI_DomMosaic", {"Roughness": 0.45, "Metallic": 0.0, "SnowAmount": 0.0, "EmissiveStrength": 0.05},
                    {"Color": (0.42, 0.27, 0.07), "EmissiveColor": (1.0, 0.7, 0.28)})
    return dom_stone, dom_copper, dom_windows, dom_bronze, dom_mosaic, dom_shade, dom_rib
