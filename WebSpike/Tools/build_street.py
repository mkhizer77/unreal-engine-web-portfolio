"""
The ride east of the gate, rebuilt: one long winter avenue.

Kept from before: the slush roads, the snowy centre path the camera rides along, the lit lime trees and the lamps.
Everything else was discarded. The street is now lined with terraces of Berlin town houses from one generator,
built for clean facades:

  - every window is a real opening: the wall is made of piers and spandrels 25 cm thick, with one sheet of glass
    behind it, so windows have reveals and shadows instead of being painted on;
  - smooth, lightly textured plaster in a small warm palette, off-white mouldings, a sandstone ground floor;
  - one bay width (3 m), one storey height (3.4 m) and one ground-floor height for the whole street, so cornices
    and window rows line up from house to house and the lit-window pattern (M_Window) falls exactly on the windows.

Called from build_gate_scene.py. The route runs along +X; -Y is north (left), +Y is south (right).
"""
import math
import random

import unreal

import build_city as bc
import build_landmarks as lm
import build_island as isl
import build_opening as op
import build_alex as alex

BAY = 300.0            # width of one window bay; also M_Window's cell width
STOREY = 340.0         # storey height; also M_Window's cell height
GROUND = 480.0         # ground-floor height (shops); M_Window's Z0
DEPTH = 1400.0
REVEAL = 25.0          # wall thickness in front of the glass
FACE_Y = 4500.0        # the facades stand 45 m either side of the centre line
X_START, X_END = 5400.0, 87000.0
# The terraces stop for Museumsinsel (build_island.py); beyond the Spree the avenue curves, and build_alex.py lines it.
SEGMENTS = ((5400.0, 30300.0),)
# Material slots of a terrace mesh.
WALLS = 6
TRIM, GLASS, ROOF, BASE, IRON, AWNING = WALLS, WALLS + 1, WALLS + 2, WALLS + 3, WALLS + 4, WALLS + 5
# Awning cloth: AWNING + i for the colours below; the last is the cream of the stripes.
AWNING_COLOURS = [(0.05, 0.15, 0.10),   # bottle green
                  (0.06, 0.10, 0.22),   # navy
                  (0.26, 0.06, 0.07),   # burgundy
                  (0.10, 0.10, 0.11),   # charcoal
                  (0.50, 0.33, 0.10),   # mustard
                  (0.80, 0.76, 0.66)]   # cream
CREAM = AWNING + len(AWNING_COLOURS) - 1
HEAD = GROUND - 70     # head of the shop windows: the underside of the fascia, where awnings are fixed

# Stronger than they should look by day: the blue dusk light takes most of the colour out again.
PALETTE = [(0.84, 0.82, 0.76),   # warm white
           (0.70, 0.74, 0.80),   # blue grey
           (0.82, 0.76, 0.62),   # soft cream
           (0.66, 0.73, 0.64),   # sage
           (0.80, 0.67, 0.62),   # soft rose
           (0.78, 0.68, 0.52)]   # muted ochre

# Facade styles: window width and height, whether windows carry moulded surrounds and hoods, balconies, roof.
STYLES = [
    dict(ww=130.0, wh=215.0, surround=True, hood=True, balcony=True, roof="mansard", dormers=1),
    dict(ww=140.0, wh=205.0, surround=True, hood=False, balcony=False, roof="mansard", dormers=2),
    dict(ww=120.0, wh=220.0, surround=True, hood=True, balcony=False, roof="flat", dormers=0),
    dict(ww=150.0, wh=200.0, surround=False, hood=False, balcony=True, roof="mansard", dormers=2),
    dict(ww=130.0, wh=210.0, surround=True, hood=True, balcony=False, roof="mansard", dormers=1, attic=True),
]


def sheet(m, f, u0, u1, z, proj, drop, thick, mat):
    """A sloping sheet from the wall at height z down to z - drop at proj out from the facade, between u0 and u1.
    Extruded in both windings so it shows from above and from below."""
    prof = [(0.0, 0.0), (-drop, f.out * proj), (-drop - thick, f.out * proj), (-thick, 0.0)]
    for order in (prof, prof[::-1]):
        unreal.GeometryScript_Primitives.append_simple_extrude_polygon(
            m.m, m.opts(mat), unreal.Transform(unreal.Vector(u1, f.at, z), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0),
                                               unreal.Vector(1, 1, 1)),
            [unreal.Vector2D(px, py) for px, py in order], u1 - u0)


def awning(m, f, ua, ub, kind, col):
    """One awning between ua and ub, fixed at the head of the shop window."""
    if kind == "roll":                                                        # rolled up in its box under the fascia
        f.box(ua, ub, 0, 16, HEAD - 16, HEAD, mat=col)
        f.box(ua, ub, 16, 19, HEAD - 22, HEAD - 2, mat=IRON)
        return
    proj, drop, val = {"slope": (125.0, 70.0, 24.0), "stripe": (125.0, 70.0, 24.0), "long": (170.0, 85.0, 20.0),
                       "hood": (65.0, 105.0, 0.0)}[kind]
    f.box(ua, ub, 0, 6, HEAD - 8, HEAD, mat=IRON)                             # the rail it hangs from
    if kind == "stripe":
        n = max(2, int(round((ub - ua) / 26.0)) | 1)                          # odd, so both ends are the colour
        w = (ub - ua) / n
        strips = [(ua + i * w, ua + (i + 1) * w, col if i % 2 == 0 else CREAM) for i in range(n)]
    else:
        strips = [(ua, ub, col)]
    for a, b, c_ in strips:
        sheet(m, f, a, b, HEAD, proj, drop, 4.0, c_)
        if val:
            f.box(a, b, proj - 3, proj, HEAD - drop - val, HEAD - drop, mat=c_)
    if kind == "hood":                                                        # closed cheeks at the two ends
        for a in (ua, ub - 3):
            f.box(a, a + 3, 0, 6, HEAD - drop, HEAD, mat=col)
    else:                                                                     # the two folding arms under the cloth
        for a in (ua + 8, ub - 11):
            sheet(m, f, a, a + 3, HEAD - 40, proj - 6, drop - 36, 3.0, IRON)


def shop_awnings(m, f, x0, lo, hi, r):
    """The awnings of one shop, which fills bays lo..hi-1: nothing, one cloth right across, or one per window."""
    kind = r.choice(("none", "none", "none", "slope", "slope", "stripe", "stripe", "long", "hood", "roll"))
    if kind == "none":
        return
    col = AWNING + r.randrange(len(AWNING_COLOURS) - 1)
    if kind == "long" or (kind in ("slope", "stripe") and hi - lo >= 2 and r.random() < 0.4):
        awning(m, f, x0 + lo * BAY + 26, x0 + hi * BAY - 26, kind, col)       # one cloth over the whole shop front
        return
    for i in range(lo, hi):
        awning(m, f, x0 + i * BAY + 30, x0 + (i + 1) * BAY - 30, kind, col)


def house(m, f, side, x0, bays, floors, style, wall, r, depth=DEPTH):
    """One town house on facade plane f (see build_city.Face; d > 0 is toward the street), from x0, bays wide."""
    W = bays * BAY
    x1 = x0 + W
    H = GROUND + floors * STOREY
    ww, wh = style["ww"], style["wh"]
    # The body behind the facade, and the sheet of glass between them.
    f.box(x0, x1, -depth, -REVEAL - 5, 0, H, mat=wall)
    f.box(x0 + 1, x1 - 1, -REVEAL - 5, -REVEAL, 0, H, mat=GLASS)

    # --- ground floor: sandstone piers between shop windows, a door in one bay, a fascia above
    door = r.randrange(1, bays - 1)
    f.box(x0, x1, -REVEAL, 3, 0, 42, mat=BASE)                                # plinth
    for i in range(bays + 1):
        xb = x0 + i * BAY
        f.box(max(x0, xb - 38), min(x1, xb + 38), -REVEAL, 0, 42, GROUND - 70, mat=BASE)
    f.box(x0 + BAY * door + 38, x0 + BAY * door + 80, -REVEAL, 0, 42, GROUND - 70, mat=BASE)       # door jambs
    f.box(x0 + BAY * (door + 1) - 80, x0 + BAY * (door + 1) - 38, -REVEAL, 0, 42, GROUND - 70, mat=BASE)
    f.box(x0 + BAY * door + 80, x0 + BAY * (door + 1) - 80, -REVEAL, -REVEAL + 6, 42, 290, mat=IRON)   # the door
    for i in range(bays):                                                     # shop fronts
        if i == door:
            continue
        xa, xb = x0 + i * BAY + 38, x0 + (i + 1) * BAY - 38
        f.box(xa, xb, -REVEAL, -REVEAL + 8, 42, 85, mat=BASE)                 # stall riser under the window
        f.box(xa, xb, -REVEAL, -REVEAL + 6, 300, 308, mat=IRON)               # transom
        f.box((xa + xb) / 2 - 3, (xa + xb) / 2 + 3, -REVEAL, -REVEAL + 6, 85, 300, mat=IRON)   # mullion
    # Awnings: the bays left and right of the door are two shops, and each shop has one kind and one colour.
    for lo, hi in ((0, door), (door + 1, bays)):
        if hi > lo:
            shop_awnings(m, f, x0, lo, hi, r)
    if r.random() < 0.4:                                                      # an iron and glass canopy over the door
        xa, xb = x0 + BAY * door + 60, x0 + BAY * (door + 1) - 60
        f.box(xa, xb, 0, 90, 300, 305, mat=IRON)
        for xc in (xa + 6, xb - 6):
            f.box(xc - 2, xc + 2, 0, 4, 305, 372, mat=IRON)
            sheet(m, f, xc - 2, xc + 2, 372, 84, 67, 3, IRON)                 # the stay from the wall to the front edge
    f.box(x0, x1, -REVEAL, 0, GROUND - 70, GROUND, mat=BASE)                  # fascia
    f.box(x0, x1, 0, 14, GROUND - 16, GROUND + 14, mat=TRIM)                  # string course over the shops

    # --- upper floors: spandrels across, piers between the windows
    z_prev = GROUND
    for k in range(floors):
        top = k == floors - 1
        h = wh - 25 if top else wh
        zs = GROUND + k * STOREY + 85
        f.box(x0, x1, -REVEAL, 0, z_prev, zs, mat=wall)                       # spandrel below this row
        z_prev = zs + h
        edges = [x0] + [x0 + (i + 0.5) * BAY + s * ww / 2 for i in range(bays) for s in (-1, 1)] + [x1]
        for a, b in zip(edges[0::2], edges[1::2]):
            f.box(a, b, -REVEAL, 0, zs, zs + h, mat=wall)                     # piers
        for i in range(bays):
            cx = x0 + (i + 0.5) * BAY
            f.box(cx - ww / 2 - 13, cx + ww / 2 + 13, 0, 13, zs - 9, zs, mat=TRIM)            # sill
            if style["surround"]:
                f.box(cx - ww / 2 - 10, cx - ww / 2, 0, 5, zs, zs + h, mat=TRIM)
                f.box(cx + ww / 2, cx + ww / 2 + 10, 0, 5, zs, zs + h, mat=TRIM)
                f.box(cx - ww / 2 - 10, cx + ww / 2 + 10, 0, 5, zs + h, zs + h + 10, mat=TRIM)
            if style["hood"] and k == 0:
                f.box(cx - ww / 2 - 20, cx + ww / 2 + 20, 0, 17, zs + h + 24, zs + h + 34, mat=TRIM)
            # The window's own frame: a mullion and a transom just in front of the glass.
            f.box(cx - 2.5, cx + 2.5, -REVEAL, -REVEAL + 5, zs, zs + h, mat=TRIM)
            f.box(cx - ww / 2, cx + ww / 2, -REVEAL, -REVEAL + 5, zs + h * 0.68, zs + h * 0.68 + 5, mat=TRIM)
    f.box(x0, x1, -REVEAL, 0, z_prev, H, mat=wall)                            # up to the eaves
    if floors >= 5:
        zc = GROUND + (floors - 1) * STOREY
        f.box(x0, x1, 0, 8, zc - 4, zc + 10, mat=TRIM)                        # course under the top floor
    for xe in (x0, x1 - 20):                                                  # plain strips marking the party walls
        f.box(xe, xe + 20, 0, 6, GROUND + 14, H - 44, mat=TRIM)

    # --- balconies on the two middle bays of the first and second floors
    if style["balcony"] and bays >= 5:
        mid = bays // 2
        xa, xb = x0 + (mid - 1) * BAY + 40, x0 + (mid + 1) * BAY - 40
        for k in (0, 1):
            z = GROUND + k * STOREY + 62
            f.box(xa, xb, 0, 95, z, z + 14, mat=TRIM)
            for xc in (xa + 30, xb - 30):
                f.box(xc - 9, xc + 9, 0, 70, z - 34, z, mat=TRIM)             # brackets
            for d0, d1, u0, u1 in ((90, 94, xa, xb), (0, 94, xa, xa + 4), (0, 94, xb - 4, xb)):
                f.box(u0, u1, d0, d1, z + 100, z + 105, mat=IRON)             # hand rail
                f.box(u0, u1, d0, d1, z + 22, z + 26, mat=IRON)
            u = xa + 15
            while u < xb:
                f.box(u - 1.5, u + 1.5, 90, 93, z + 14, z + 100, mat=IRON)    # bars
                u += 30

    # --- cornice and roof
    f.box(x0, x1, 0, 18, H - 44, H - 20, mat=TRIM)
    f.box(x0, x1, 0, 40, H - 20, H, mat=TRIM)
    f.box(x0, x1, 0, 58, H, H + 14, mat=TRIM)
    if style["roof"] == "mansard":
        rh, inset = 290.0, 250.0
        d = depth - 40
        # The roof is extruded twice, once in each winding: whichever copy faces outward is the one that is drawn
        # (the other is back-face culled), so the slopes and the flat top always carry their snow.
        prof = [(0.0, 0.0), (0.0, d * side), (rh, (d - inset * 0.4) * side), (rh, inset * side)]
        for order in (prof, prof[::-1]):
            unreal.GeometryScript_Primitives.append_simple_extrude_polygon(
                m.m, m.opts(ROOF), unreal.Transform(unreal.Vector(x1, f.at + side * 20, H + 14),
                                                    unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0), unreal.Vector(1, 1, 1)),
                [unreal.Vector2D(px, py) for px, py in order], x1 - x0)
        # Dormers: small houses of their own standing on the slope, each with a window and a flat lead cap.
        mid = bays // 2
        attic = style.get("attic") and bays >= 6
        step = style["dormers"]
        for i in range(bays if step else 0):
            if i % step or (attic and i in (mid - 1, mid)):
                continue
            cx = x0 + (i + 0.5) * BAY
            f.box(cx - 62, cx + 62, -300, -48, H + 14, H + 212, mat=TRIM)
            f.box(cx - 44, cx + 44, -48, -45, H + 58, H + 186, mat=GLASS)
            f.box(cx - 2.5, cx + 2.5, -45, -42, H + 58, H + 186, mat=TRIM)
            f.box(cx - 78, cx + 78, -310, -34, H + 212, H + 224, mat=ROOF)
        if attic:
            # A raised centre over the two middle bays: one more storey of wall, with its own windows and cornice.
            xa, xb = x0 + (mid - 1) * BAY, x0 + (mid + 1) * BAY
            zt = H + 14 + STOREY
            f.box(xa, xb, -depth * 0.6, -REVEAL - 5, H, zt, mat=wall)
            f.box(xa + 1, xb - 1, -REVEAL - 5, -REVEAL, H + 14, zt, mat=GLASS)
            zs, hh = H + 14 + 75, 190.0
            f.box(xa, xb, -REVEAL, 0, H + 14, zs, mat=wall)
            edges = [xa, xa + BAY / 2 - ww / 2, xa + BAY / 2 + ww / 2, xb - BAY / 2 - ww / 2, xb - BAY / 2 + ww / 2, xb]
            for a, b in zip(edges[0::2], edges[1::2]):
                f.box(a, b, -REVEAL, 0, zs, zs + hh, mat=wall)
            f.box(xa, xb, -REVEAL, 0, zs + hh, zt, mat=wall)
            for cx in (xa + BAY / 2, xb - BAY / 2):
                f.box(cx - ww / 2 - 13, cx + ww / 2 + 13, 0, 13, zs - 9, zs, mat=TRIM)
                f.box(cx - 2.5, cx + 2.5, -REVEAL, -REVEAL + 5, zs, zs + hh, mat=TRIM)
            f.box(xa - 10, xb + 10, 0, 30, zt - 20, zt, mat=TRIM)
            f.box(xa - 16, xb + 16, -depth * 0.6, 44, zt, zt + 14, mat=TRIM)
        n = max(1, bays // 4)
        for i in range(n):                                                    # chimney stacks behind the ridge
            xc = x0 + (i + 0.5) * W / n + r.uniform(-120, 120)
            f.box(xc - 45, xc + 45, -depth * 0.72, -depth * 0.6, H + rh - 10, H + rh + r.uniform(130, 210), mat=wall)
    else:
        f.box(x0, x1, -REVEAL - 5, 0, H + 14, H + 84, mat=wall)               # attic parapet
        f.box(x0, x1, -REVEAL - 9, 6, H + 84, H + 96, mat=TRIM)
        f.box(x0, x1, -depth, -REVEAL - 5, H, H + 30, mat=ROOF)
    return W


def platz_front(m, n_mod, corner_at_end, wall=0, balcony=True):
    """One of the two long fronts that stand either side of the gate in the opening view, as the loading screen's
    drawing has them: four storeys of windows in pairs under a flat roof with a cornice, a door with a balcony over
    it, and one wide window near the corner by the gate. Built along its own X (the facade in the plane y = 0,
    facing +y) at op.PF_H high, and scaled up to the drawing when placed. The corner by the gate is at x = 0, or at
    the far end with corner_at_end. Windows are real openings over one sheet of glass, as in house()."""
    f = bc.Face(m, "y", 0.0, 1)
    M_, H, depth = op.PF_MODULE, op.PF_H, op.PF_DEPTH
    L = n_mod * M_
    ww = 97.0
    f.box(0, L, -depth, -REVEAL - 5, 0, H, mat=wall)
    f.box(1, L - 1, -REVEAL - 5, -REVEAL, 0, H, mat=GLASS)
    f.box(0, L, -REVEAL, 5, 0, 45, mat=BASE)                                   # plinth
    f.box(-20, L + 20, 5, 46, 0, 12, mat=BASE)                                 # two steps along its foot
    f.box(-10, L + 10, 5, 26, 12, 24, mat=BASE)
    corner = n_mod - 1 if corner_at_end else 0
    rows = [(87.0, 243.0), (500.0, 208.0), (861.0, 208.0), (1236.0, 111.0)]   # sill height and height of each row
    z_prev = 45.0
    for k, (zs, h) in enumerate(rows):
        f.box(0, L, -REVEAL, 0, z_prev, zs, mat=wall)                         # the wall below this row
        z_prev = zs + h
        opens = []
        for i in range(n_mod):
            if k == 2 and i == corner:                                        # the wide window by the corner
                opens.append((i * M_ + M_ / 3 - ww / 2 - 26, i * M_ + 2 * M_ / 3 + ww / 2 + 26))
            else:
                opens += [(i * M_ + j * M_ / 3 - ww / 2, i * M_ + j * M_ / 3 + ww / 2) for j in (1, 2)]
        edges = [0.0] + [e for o in opens for e in o] + [L]
        for a, b in zip(edges[0::2], edges[1::2]):
            f.box(a, b, -REVEAL, 0, zs, zs + h, mat=wall)                     # piers
        for a, b in opens:
            wide = b - a > ww + 10
            f.box(a - 22, b + 22, 0, 15, zs - 11, zs, mat=TRIM)               # sill, on two small brackets
            for cu in (a - 12, b + 12):
                f.box(cu - 5, cu + 5, 0, 10, zs - 26, zs - 11, mat=TRIM)
            if not wide:                                                      # a moulded frame in two steps, as drawn
                f.box(a - 19, a, 0, 9, zs, zs + h, mat=TRIM)
                f.box(b, b + 19, 0, 9, zs, zs + h, mat=TRIM)
                f.box(a - 19, b + 19, 0, 9, zs + h, zs + h + 19, mat=TRIM)
                f.box(a - 7, a, -REVEAL + 4, 13, zs, zs + h, mat=TRIM)
                f.box(b, b + 7, -REVEAL + 4, 13, zs, zs + h, mat=TRIM)
                f.box(a - 7, b + 7, -REVEAL + 4, 13, zs + h, zs + h + 7, mat=TRIM)
            if k in (1, 2):
                f.box(a - 26, b + 26, 0, 20, zs + h + 30, zs + h + 43, mat=TRIM)      # hood, on brackets
                f.box(a - 20, b + 20, 0, 12, zs + h + 23, zs + h + 30, mat=TRIM)
                for cu in (a - 13, b + 13):
                    f.box(cu - 6, cu + 6, 0, 14, zs + h + 4, zs + h + 30, mat=TRIM)
                if not wide:                                                  # a sunk apron under the sill
                    for a2, b2, z2, z3 in ((a - 8, b + 8, zs - 66, zs - 60), (a - 8, b + 8, zs - 34, zs - 28),
                                           (a - 8, a - 2, zs - 60, zs - 34), (b + 2, b + 8, zs - 60, zs - 34)):
                        f.box(a2, b2, 0, 5, z2, z3, mat=TRIM)
            n_bars = 5 if wide else 1
            for j in range(n_bars):                                           # mullions and a transom
                cu = a + (b - a) * (j + 1) / (n_bars + 1)
                f.box(cu - 5, cu + 5, -REVEAL, -REVEAL + 7, zs, zs + h, mat=TRIM)
            if h > 150:
                for fz in (0.36, 0.68):                                       # two transoms: six panes, as drawn
                    f.box(a, b, -REVEAL, -REVEAL + 7, zs + h * fz - 4.5, zs + h * fz + 4.5, mat=TRIM)
            else:                                                             # the low top windows: one transom
                f.box(a, b, -REVEAL, -REVEAL + 7, zs + h * 0.5 - 4, zs + h * 0.5 + 4, mat=TRIM)
            if wide:                                                          # its frame and a low rail
                # A frame round the opening (four pieces: a single slab here once closed the window off).
                f.box(a - 19, a, 0, 9, zs, zs + h, mat=TRIM)
                f.box(b, b + 19, 0, 9, zs, zs + h, mat=TRIM)
                f.box(a - 19, b + 19, 0, 9, zs + h, zs + h + 19, mat=TRIM)
                f.box(a - 19, b + 19, 0, 9, zs - 20, zs, mat=TRIM)
                f.box(a, b, 2, 8, zs + 46, zs + 52, mat=IRON)
    f.box(0, L, -REVEAL, 0, z_prev, H, mat=wall)
    f.box(0, L, 0, 9, 430, 452, mat=TRIM)                                     # course over the ground floor
    f.box(0, L, 0, 13, 452, 460, mat=TRIM)
    f.box(0, L, 0, 8, 1190, 1206, mat=TRIM)                                   # and under the top one
    # The door, between the second and third pairs from the corner, and the balcony over it.
    ud = (n_mod - 2) * M_ if corner_at_end else 2 * M_
    f.box(ud - 96, ud + 96, 0, 4, 45, 392, mat=BASE)
    for a in (ud - 92, ud + 6):                                                # its two leaves, panelled
        f.box(a, a + 86, 4, 6, 60, 380, mat=IRON)
    f.box(ud - 1.5, ud + 1.5, 4, 6, 45, 392, mat=TRIM)
    for a, b in ((ud - 122, ud - 96), (ud + 96, ud + 122)):
        f.box(a, b, 0, 14, 45, 392, mat=TRIM)
    f.box(ud - 136, ud + 136, 0, 20, 392, 428, mat=TRIM)
    if balcony:
        f.box(ud - 200, ud + 200, 0, 80, 462, 476, mat=TRIM)
        for a, b, d0, d1 in ((ud - 200, ud + 200, 76, 80), (ud - 200, ud - 196, 0, 80), (ud + 196, ud + 200, 0, 80)):
            f.box(a, b, d0, d1, 476, 556, mat=IRON)
        u = ud - 185
        while u < ud + 190:
            f.box(u - 1.5, u + 1.5, 77, 80, 476, 552, mat=IRON)
            u += 26
    # Cornice and the flat roof, carried round the corner by the gate.
    f.box(-22, L + 22, -depth - 22, 22, H - 34, H, mat=TRIM)
    f.box(-40, L + 40, -depth - 40, 40, H, H + 26, mat=TRIM)
    f.box(-58, L + 58, -depth - 58, 58, H + 26, H + 60, mat=TRIM)
    f.box(-40, L + 40, -depth - 40, 40, H + 60, H + 76, mat=ROOF)
    # Two narrow windows in the end wall by the gate.
    xa, xb = (L, L + 4) if corner_at_end else (-4, 0)
    for zs, h in rows[1:3]:
        m.box(xa, xb, -depth * 0.42 - 22, -depth * 0.42 + 22, zs + 30, zs + h, mat=GLASS)
        m.box(xa - 3, xb + 3, -depth * 0.42 - 30, -depth * 0.42 + 30, zs + 22, zs + 30, mat=TRIM)
    return L


def pariser_platz(c):
    """The buildings round the square behind the gate. Either side of the gate stands a long front facing west,
    toward the bench (platz_front): these are what the opening view shows. Behind each, a row of two houses from
    the avenue's generator faces the square, in the plane of the front's end wall.
    Returns [(name, Mesh, location, yaw, scale)]."""
    out = []
    style = STYLES[2]
    yc, k = op.PF_YC, op.PF_SCALE
    for side, tag in ((-1, "N"), (1, "S")):
        r = random.Random(7 + side)
        m = c.Mesh()
        f = bc.Face(m, "y", side * yc, -side)
        x = op.PF_BACK
        for bays, wall in ((5, 2), (5, 0)) if side < 0 else ((5, 0), (5, 2)):
            x += house(m, f, side, x, bays, 5, style, wall, r)
        out.append((f"SM_Pariser_{tag}", m, (0, 0, 0), 0.0, 1.0))
        # The west front is built along its own X and turned to face west: its X runs south.
        e = c.Mesh()
        length = platz_front(e, op.PF_MODULES, corner_at_end=side < 0, wall=0 if side < 0 else 2, balcony=side > 0) * k
        out.append((f"SM_PlatzFront_{tag}", e, (op.PF_X, -yc - length if side < 0 else yc, 0.0), 90.0, k))
    return out


def terraces(c):
    """Both sides of the avenue as a list of (mesh name, Mesh): houses in rows, a side street after every few."""
    out = []
    for side in (-1, 1):
        r = random.Random(100 + side)
        f = None
        m = None
        chunk = -1
        x = X_START
        in_row = 0
        last = (-1, -1)
        while x < X_END:
            seg = next((sg for sg in SEGMENTS if sg[0] <= x < sg[1] - 4 * BAY), None)
            if seg is None:                                                   # between segments: jump to the next
                nxt = [sg[0] for sg in SEGMENTS if sg[0] > x]
                if not nxt:
                    break
                x = nxt[0]
                in_row = 0
                continue
            k = int((x - X_START) // 13500)
            if k != chunk:                                                    # a new mesh every 135 m, for culling
                chunk = k
                m = c.Mesh()
                f = bc.Face(m, "y", side * FACE_Y, -side)
                out.append((f"SM_Terrace_{'N' if side < 0 else 'S'}{k}", m))
            bays = min(r.choice((5, 6, 6, 7, 8)), int((seg[1] - x) // BAY))
            if x < lm.GAP[1] and x + bays * BAY > lm.GAP[0]:                 # the landmarks' stretch stays free
                fit = int((lm.GAP[0] - x) // BAY)
                if fit >= 4:
                    bays = min(fit, 9)
                else:
                    x = lm.GAP[1]
                    in_row = 0
                    continue
            floors = r.choice((4, 5, 5, 5, 6))
            si = r.randrange(len(STYLES))
            wi = r.randrange(WALLS)
            while (si, wi) == last or wi == last[1]:
                si, wi = r.randrange(len(STYLES)), r.randrange(WALLS)
            last = (si, wi)
            x += house(m, f, side, x, bays, floors, STYLES[si], wi, r)
            in_row += 1
            if in_row >= r.choice((5, 6, 7)):
                x += 3 * BAY                                                  # a side street
                in_row = 0
    return out


def materials(c, M):
    """The terrace materials, in slot order: clean plaster in the palette, mouldings, glass, roof, base stone, iron."""
    import build_buildings as bt
    mi, tex = M["mi"], M["tex"]
    plaster = {"BaseTex": tex["painted_plaster_wall"]["diff"], "NormalTex": tex["painted_plaster_wall"]["nor_gl"],
               "RoughTex": tex["painted_plaster_wall"]["arm"]}
    k = (1.04, 1.15, 1.14)                         # white / the texture's average colour, so tints are true colours

    def wall(name, col, glow=0.24):
        # Fresh paint: almost no grime or streaks, a soft normal, and the warm wash of the street on the lower floors.
        return mi(c.m_surface, name, {"UVScale": 1.5, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": 0.18, "GrimeHeight": 400.0,
                                      "NormalStrength": 0.35, "Streaks": 0.05, "StreetGlow": glow, "GlowHeight": 2600.0},
                  {"Tint": tuple(a * b for a, b in zip(col, k)), "GlowColor": (1.0, 0.84, 0.66)}, textures=plaster)
    mats = [wall(f"MI_Plaster{i}", col) for i, col in enumerate(PALETTE)]
    mats.append(wall("MI_PlasterTrim", (0.9, 0.92, 0.95), glow=0.22))
    # The fronts by the gate are seen from far off: their mouldings are a shade paler than their walls, so the
    # window frames read as drawn.
    global FRONT_TRIM
    FRONT_TRIM = wall("MI_PlatzFrontTrim", (1.12, 1.15, 1.2), glow=0.22)
    m_window = unreal.load_asset(c.ROOT + "/Materials/M_Window") or bt.make_window_material(c)
    mats.append(mi(m_window, "MI_TerraceGlass", {"CX": BAY, "CZ": STOREY, "Z0": GROUND, "Lit": 0.36, "Shop": 0.8, "Seed": 3.0,
                                                 "GlowStrength": 1.0}, {"Warm": (1.0, 0.58, 0.26)}))
    mats.append(M["roof"])
    mats.append(mi(c.m_surface, "MI_TerraceBase", {"UVScale": 1.0, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": 0.3,
                                                   "GrimeHeight": 300.0, "NormalStrength": 0.8, "Streaks": 0.1,
                                                   "StreetGlow": 0.2, "GlowHeight": 900.0},
                   {"Tint": (0.56, 0.7, 0.94), "GlowColor": (1.0, 0.84, 0.66)},
                   textures={"BaseTex": tex["sandstone_blocks_04"]["diff"], "NormalTex": tex["sandstone_blocks_04"]["nor_gl"],
                             "RoughTex": tex["sandstone_blocks_04"]["arm"]}))
    mats.append(c.iron)
    for i, col in enumerate(AWNING_COLOURS):
        mats.append(mi(c.m_solid, f"MI_Awning{i}", {"Roughness": 0.85, "SnowAmount": 0.35, "SnowFrom": 0.5}, {"Color": col}))
    return mats


def build(g, l):
    c = bc.Ctx(g, l)
    bc.add_extrude_x(c.Mesh)
    log, place, mi = c.log, c.place, c.mi
    log("street start")
    M = bc.city_materials(c)
    import build_buildings as bt

    # --- ground, slush roads, pavements and the centre path's kerbs
    # (the ground itself, cut by the island's two channels, is laid by build_island)
    pp = c.Mesh()
    pp.box(600, 5400, -op.PF_YC, op.PF_YC, -5, 0.6)                           # Pariser Platz, paved in granite
    place(pp.save("SM_PariserPlatz", uv_box=400.0), [c.square], (0, 0, 0), label="PariserPlatz", shadow=False)
    lanes, walks, kerbs = c.Mesh(), c.Mesh(), c.Mesh()
    far = alex.BEND_X                                                         # from there on: build_alex.strips
    dry = ((5000.0, isl.CANAL[0]), (isl.CANAL[1], isl.SPREE[0]), (isl.SPREE[1], far))    # pavements stop at the water
    for sgn in (-1, 1):
        lanes.box(800, far, *sorted((sgn * 1000, sgn * 3600)), -5, 1.2)
        for xa, xb in dry:
            walks.box(xa, xb, *sorted((sgn * 3600, sgn * 5200)), -5, 9)
            kerbs.box(xa, xb, *sorted((sgn * 3582, sgn * 3618)), -5, 12)
        kerbs.box(5200, far, *sorted((sgn * 985, sgn * 1015)), -5, 12)
    deck = c.Mesh()                                                           # the snowy centre path over the bridges
    for a, b in isl.CHANNELS:
        deck.box(a, b, -985, 985, -5, 0.0)        # flush with the ground either side: an overlap there flickered
    place(deck.save("SM_BridgeDecks", uv_box=500.0), [c.ground], (0, 0, 0), label="BridgeDecks", shadow=False)
    place(lanes.save("SM_CityLanes", uv_box=400.0), [c.slush], (0, 0, 0), label="Lanes", shadow=False)
    place(walks.save("SM_CityWalks", uv_box=300.0), [c.walk], (0, 0, 0), label="Walks", shadow=False)
    place(kerbs.save("SM_CityKerbs", uv_box=100.0, angle=60.0), [c.kerb], (0, 0, 0), label="Kerbs", shadow=False)

    def props(label, mesh, mats_, xforms, cull=0.0, shadow=True):
        for i, m_ in enumerate(mats_):
            if m_:
                mesh.set_material(i, m_)
        c.eal.save_loaded_asset(mesh)
        a = c.spawn(unreal.InstancedProps, (0, 0, 0), label=label)
        a.set_editor_property("mesh", mesh)
        a.set_editor_property("materials", mats_)
        a.set_editor_property("instances", xforms)
        a.set_editor_property("cull_distance", cull)
        a.set_editor_property("cast_shadow", shadow)
        a.rebuild()
        return a

    def xf(x, y, z=0.0, yaw=0.0, s=1.0, sz=None):
        return unreal.Transform(unreal.Vector(x, y, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), unreal.Vector(s, s, sz or s))

    BM = bt.materials(c, bc.city_materials_cache)        # also creates M_Window, which the terraces' glass uses
    # --- the terraces
    mats = materials(c, bc.city_materials_cache)
    for name, m in terraces(c):
        place(m.save(name, uv_box=300.0, angle=40.0), mats, (0, 0, 0), label=name)
    # The west fronts pair their windows on a wider module than the avenue's bays: their glass has its own cells.
    front_mats = list(mats)
    front_mats[GLASS] = mi(unreal.load_asset(c.ROOT + "/Materials/M_Window"), "MI_PlatzFrontGlass",
                           {"CX": op.PF_MODULE / 2, "CZ": STOREY, "Z0": GROUND, "Lit": 0.3, "Shop": 0.3, "Seed": 5.0,
                            "GlowStrength": 1.0}, {"Warm": (1.0, 0.58, 0.26)})
    front_mats[TRIM] = FRONT_TRIM
    for name, m, loc, yaw, k in pariser_platz(c):
        place(m.save(name, uv_box=300.0, angle=40.0), front_mats if "Front" in name else mats, loc, yaw=yaw, label=name,
              scale=(k, k, k))
    log("terraces done")
    lm.build(c, bc.city_materials_cache, props, xf)
    isl.build(c, bc.city_materials_cache, props, xf)
    alex.build(c, bc.city_materials_cache, mats, props, xf)
    # Rows of houses along the far banks of both channels north of the street, facing the water, so the views up
    # the Spree and the Kupfergraben are closed by lit fronts instead of open snow. Each row is built along its own
    # X and turned to face the water.
    for tag, x_face, y_start, yaw in (("SpreeBank", isl.SPREE[1] + 900.0, -25900.0, 90.0),
                                      ("CanalBank", isl.CANAL[0] - 900.0, -6400.0, -90.0)):
        rr = random.Random(len(tag))
        bm = c.Mesh()
        bf = bc.Face(bm, "y", 0.0, 1)
        u, last_w = 0.0, -1
        while u < 19200:
            wi = rr.choice([w for w in range(WALLS) if w != last_w])
            last_w = wi
            u += house(bm, bf, -1, u, rr.choice((5, 6, 7)), rr.choice((4, 5, 5)), STYLES[rr.randrange(len(STYLES))], wi, rr, depth=1200.0)
        place(bm.save(f"SM_{tag}", uv_box=300.0, angle=40.0), mats, (x_face, y_start, 0.0), yaw=yaw, label=tag)

    # --- lime trees with strings of warm lights down both sides of the centre path, the whole way
    tr = random.Random(41)
    lit_trees = [c.build_tree(20 + i, name=f"SM_LitTree_{i}", lights=True) for i in range(3)]
    rows = {i: [] for i in range(len(lit_trees))}
    x = 5600.0
    while x < alex.X_CROSS - 400 - 5 * 950:                                   # round the curve (alex.along); the last five
                                                                              # pairs are left out, to open the view of the square
        if isl.CANAL[0] - 500 < x < isl.SPREE[1] + 700:                       # the Linden's limes end at the Schlossbruecke
            x += 950
            continue
        for sgn in (-1, 1):
            s = tr.uniform(1.15, 1.4)
            px, py, _ = alex.along(x + tr.uniform(-120, 120), sgn * tr.uniform(560, 760))
            rows[tr.randrange(len(lit_trees))].append(xf(px, py, 0, tr.uniform(0, 360), s, s * tr.uniform(1.05, 1.2)))
        x += 950
    fairy = mi(c.m_solid, "MI_FairyLights", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 2.0},
               {"Color": (1, 0.8, 0.5), "EmissiveColor": (1.0, 0.62, 0.3)})
    for k, xs in rows.items():
        props(f"LitTrees_{k}", lit_trees[k], [c.bark, fairy], xs, cull=30000.0)

    # --- snow ploughed into low banks along the kerbs
    banks = c.Mesh()
    br = random.Random(77)
    for sgn in (-1, 1):
        x = 5200.0
        while x < alex.X_CROSS - 600:
            seg = br.uniform(300, 900)
            if br.random() < 0.8 and not (isl.CANAL[0] - 300 < x < isl.CANAL[1] + 100 or isl.SPREE[0] - 300 < x < isl.SPREE[1] + 100):
                rad = br.uniform(25, 45)
                px, py, hd = alex.along(x + seg / 2, sgn * (3640 + rad * 0.6))
                banks.capsule(px, py, 2, rad, max(seg - 2 * rad, 10), pitch=-90, yaw=hd, s=(1.0, 1.0, 0.55), hs=3, cs=8)
            x += seg + br.uniform(0, 200)
    place(banks.save("SM_SnowBanks", uv_box=200.0, angle=70.0), [c.snow_pile], (0, 0, 0), label="SnowBanks", shadow=False)

    # --- lamps along both pavements (one instanced mesh), every other pair with its light
    spots = [alex.along(x, sgn * 3900) for x in range(5600, int(alex.X_CROSS), 2600) for sgn in (-1, 1) if not isl.in_channel(x)]
    props("CityLanterns", c.sm_lantern, [c.iron, c.glass], [xf(x, y, 0, 90.0 + hd) for x, y, hd in spots], cull=30000.0, shadow=False)
    for i, (x, y, _hd) in enumerate(spots):
        if (i // 2) % 2 == 0:
            c.point_light((x, y, 470), 110.0, 1700.0, (255, 208, 155), label=f"CityLampLight_{i}")
    log("street done")
