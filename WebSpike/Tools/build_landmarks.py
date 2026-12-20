"""
Two landmarks on the avenue, built to the same standard as the terraces (real window openings, clean stone) and
with the gate's own fluted Doric columns, so they sit with the first scene:

  - the Neue Wache (north side): a low stone block between corner pylons, behind a Doric portico and pediment;
  - the opera house (south side): a long palace front with a rusticated ground floor, tall main-floor windows,
    and a six-column portico with a pediment at the top of a flight of steps.

Slots: 0 stone, 1 dark recess, 2 glass.
"""
import math

import unreal

import build_city as bc

STONE, DARK, GLASS = range(3)
GAP = (20100.0, 26100.0)          # the stretch of both street sides left free of terraces for them
WACHE_X, WACHE_Y = 23100.0, -5700.0
OPERA_X, OPERA_Y = 23100.0, 5500.0
OPERA_BAY, OPERA_G, OPERA_S = 400.0, 560.0, 670.0     # also its M_Window cell width, Z0 and cell height


def pediment(m, f, cx, d0, d1, z, half, rise, steps=16):
    """A triangular pediment over [cx - half, cx + half], from depth d0 (back) to d1 (front): the tympanum in thin
    courses, set back a little, under two raking cornices."""
    for k in range(steps):
        hw = half * (1 - (k + 0.5) / steps)
        f.box(cx - hw, cx + hw, d0, d1 - 40, z + k * rise / steps, z + (k + 1) * rise / steps)
    ang = math.degrees(math.atan2(rise, half))
    L = math.hypot(half, rise)
    ym = f.at + f.out * (d0 + d1) / 2
    for s in (-1, 1):
        m.obox(cx + s * half / 2, ym, z + rise / 2 + 12, L + 30, abs(d1 - d0) + 16, 30, mat=STONE, pitch=-s * ang)


def wall(f, x0, x1, bay, rows, top, t=25.0, z0=0.0, surround=False):
    """A wall 't' thick with real openings: rows is a list of (sill height, opening height, opening width)."""
    n = int(round((x1 - x0) / bay))
    z_prev = z0
    for zs, h, w in rows:
        f.box(x0, x1, -t, 0, z_prev, zs)
        z_prev = zs + h
        edges = [x0] + [x0 + (i + 0.5) * bay + s * w / 2 for i in range(n) for s in (-1, 1)] + [x1]
        for a, b in zip(edges[0::2], edges[1::2]):
            f.box(a, b, -t, 0, zs, zs + h)
        for i in range(n):
            cx = x0 + (i + 0.5) * bay
            f.box(cx - w / 2 - 14, cx + w / 2 + 14, 0, 14, zs - 10, zs)                       # sill
            f.box(cx - 3, cx + 3, -t, -t + 5, zs, zs + h)                                     # mullion
            if h > 250:
                f.box(cx - w / 2, cx + w / 2, -t, -t + 5, zs + h * 0.7, zs + h * 0.7 + 6)     # transom
            if surround and h > 250:
                f.box(cx - w / 2 - 12, cx - w / 2, 0, 6, zs, zs + h)
                f.box(cx + w / 2, cx + w / 2 + 12, 0, 6, zs, zs + h)
                f.box(cx - w / 2 - 12, cx + w / 2 + 12, 0, 6, zs + h, zs + h + 12)
                f.box(cx - w / 2 - 26, cx + w / 2 + 26, 0, 22, zs + h + 30, zs + h + 44)      # hood
    f.box(x0, x1, -t, 0, z_prev, top)


def neue_wache(c):
    m = c.Mesh()
    f = bc.Face(m, "y", WACHE_Y, 1)
    cx = WACHE_X
    f.box(cx - 1320, cx + 1320, -1900, 120, 0, 30)                             # two broad steps
    f.box(cx - 1280, cx + 1280, -1880, 70, 30, 60)
    # The block and its four corner pylons.
    f.box(cx - 1180, cx + 1180, -1840, -420, 60, 1040)
    f.box(cx - 1200, cx + 1200, -1860, -400, 1040, 1085)
    for sx in (-1, 1):
        for d0, d1 in ((-680, -340), (-1880, -1540)):
            xa, xb = sorted((cx + sx * 1220, cx + sx * 880))
            f.box(xa, xb, d0, d1, 60, 1130)
            f.box(xa - 16, xb + 16, d0 - 16, d1 + 16, 1130, 1170)
    # The recess behind the columns, dark, with the doorway wall.
    f.box(cx - 860, cx + 860, -420, -414, 60, 860, mat=DARK)
    for i in range(6):                                                         # the Doric portico
        c.column(m, cx + (i - 2.5) * 310, f.at + f.out * -70, 60, 860, 58, mat=STONE, flutes=18, taper=0.86, base=False)
    f.box(cx - 880, cx + 880, -420, -20, 860, 935)                             # architrave
    f.box(cx - 880, cx + 880, -420, -26, 935, 1010)                            # frieze
    for i in range(12):
        xt = cx - 825 + i * 150
        for k in (-1, 0, 1):
            f.box(xt + k * 16 - 6, xt + k * 16 + 6, -26, -18, 935, 1010)       # triglyphs
    f.box(cx - 915, cx + 915, -430, 20, 1010, 1045)                            # cornice
    pediment(m, f, cx, -430, 20, 1045, 915, 230)
    return m.save("SM_NeueWache", uv_box=400.0, angle=40.0)


def opera(c):
    m = c.Mesh()
    f = bc.Face(m, "y", OPERA_Y, -1)
    cx = OPERA_X
    W, D, H = 5600.0, 2200.0, 1900.0
    x0, x1 = cx - W / 2, cx + W / 2
    G, S = OPERA_G, OPERA_S
    f.box(x0, x1, -D, -30, 0, H)
    f.box(x0 + 1, x1 - 1, -30, -25, 0, H, mat=GLASS)
    # Ground floor: banded stone with plain openings; then the tall main floor and a low upper floor.
    wall(f, x0, x1, OPERA_BAY, [(110, 300, 170)], G)
    z = 0.0
    while z < G - 60:                                                          # rustication: broad courses
        f.box(x0, x1, 0, 7, z + 8, z + 62)
        z += 70
    # Cut the courses back where the openings are: narrow dark reveals read as the openings through the bands.
    n = int(W / OPERA_BAY)
    for i in range(n):
        bx = x0 + (i + 0.5) * OPERA_BAY
        f.box(bx - 85, bx + 85, 0, 9, 110, 410, mat=DARK)
    f.box(x0, x1, 0, 22, G - 20, G + 22)                                       # string course
    wall(f, x0, x1, OPERA_BAY, [(G + 110, 380, 160), (G + S + 90, 190, 160)], H - 60, z0=G, surround=True)
    for i in range(n + 1):                                                     # flat pilasters between the bays
        bx = x0 + i * OPERA_BAY
        f.box(max(x0, bx - 26), min(x1, bx + 26), 0, 10, G + 22, H - 110)
        f.box(max(x0, bx - 34), min(x1, bx + 34), 0, 16, H - 110, H - 70)
    f.box(x0, x1, 0, 24, H - 70, H - 30)                                       # entablature and cornice
    f.box(x0 - 30, x1 + 30, 0, 70, H - 30, H)
    f.box(x0, x1, -40, 0, H, H + 110)                                          # parapet with pedestals
    f.box(x0 - 6, x1 + 6, -46, 8, H + 110, H + 124)
    for i in range(0, n + 1, 2):
        bx = min(x1 - 30, max(x0 + 30, x0 + i * OPERA_BAY))
        f.box(bx - 30, bx + 30, -50, 12, H, H + 150)
    # The portico: steps, six columns, entablature and pediment.
    PH = 180.0
    for k in range(6):
        f.box(cx - 1060 - (5 - k) * 0, cx + 1060, 0, 620 - k * 42, k * 30, (k + 1) * 30)
    cols_z1 = 1480.0
    for i in range(6):
        c.column(m, cx + (i - 2.5) * 350, f.at + f.out * 330, PH, cols_z1, 72, mat=STONE, flutes=20, taper=0.88)
    f.box(cx - 990, cx + 990, 0, 410, cols_z1, cols_z1 + 150)
    f.box(cx - 1030, cx + 1030, 0, 450, cols_z1 + 150, cols_z1 + 200)
    pediment(m, f, cx, 0, 450, cols_z1 + 200, 1030, 300)
    return m.save("SM_Opera", uv_box=400.0, angle=40.0)


def build(c, M, props, xf):
    mi, tex, place = M["mi"], M["tex"], c.place
    # The gate's sandstone, a little warmer, washed by floodlights from the ground.
    stone = mi(c.m_surface, "MI_LandmarkStone", {"UVScale": 400.0 / 300.0, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": 0.35,
                                                 "GrimeHeight": 500.0, "NormalStrength": 0.9, "Streaks": 0.2,
                                                 "StreetGlow": 0.42, "GlowHeight": 2400.0},
               {"Tint": (0.74, 0.86, 1.02), "GlowColor": (1.0, 0.76, 0.52)},
               textures={"BaseTex": tex["sandstone_blocks_04"]["diff"], "NormalTex": tex["sandstone_blocks_04"]["nor_gl"],
                         "RoughTex": tex["sandstone_blocks_04"]["arm"]})
    glass = mi(unreal.load_asset(c.ROOT + "/Materials/M_Window"), "MI_OperaGlass",
               {"CX": OPERA_BAY, "CZ": OPERA_S, "Z0": OPERA_G, "Lit": 0.75, "Shop": 0.5, "Seed": 5.0, "GlowStrength": 1.0},
               {"Warm": (1.0, 0.62, 0.3)})
    # The Neue Wache is lit like the gate's own wings: the gate's stone, and warm lamps inside the portico.
    place(neue_wache(c), [c.stone, c.stone_dark, glass], (0, 0, 0), label="NeueWache")
    for dx in (-470, 470):
        c.point_light((WACHE_X + dx, WACHE_Y - 230, 520), 70.0, 1500.0, (255, 176, 108), label="WacheLight")
    c.spot_light((WACHE_X, WACHE_Y + 1300, 40), -90.0, 24.0, 700.0, 4200.0, (235, 215, 195), 42.0, "WacheWash")
    place(opera(c), [stone, c.stone_dark, glass], (0, 0, 0), label="Opera")
    # Forecourts paved like Pariser Platz, and a few bare chestnuts beside the Neue Wache.
    fm = c.Mesh()
    fm.box(GAP[0], GAP[1], -8000, -5200, -5, 9.5)
    fm.box(GAP[0], GAP[1], 5200, 8000, -5, 9.5)
    place(fm.save("SM_Forecourts", uv_box=400.0), [c.square], (0, 0, 0), label="Forecourts", shadow=False)
    spots = [(21000, -6300), (20700, -7300), (21500, -7500), (25200, -6300), (25500, -7300), (24700, -7500)]
    props("WacheTrees", c.sm_trees[0], [c.bark], [xf(x, y, 0, 37.0 * i, 1.7, 1.9) for i, (x, y) in enumerate(spots)], cull=30000.0)
