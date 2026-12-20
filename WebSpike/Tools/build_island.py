"""
Museumsinsel, where the avenue crosses the Spree island (called from build_street.py).

Layout, from the city plan (x runs east along the ride, -Y is north). The island is at about 0.85 of true size:

  x 31000 .. 33600   Kupfergraben, crossed by the Schlossbruecke (three arches, eight marble groups)
  x 33600 .. 55600   the island
        north of the street: the Lustgarten with its fountain and the granite bowl; the Altes Museum closes its
        north side, the Berliner Dom its east side (the Dom's entrance front faces the garden and the fountain);
        behind the Altes Museum the Neues Museum (west) and the Alte Nationalgalerie on its podium (east), then
        the Pergamonmuseum and the Bode-Museum with its dome at the far end
        south of the street: the Humboldt Forum (the rebuilt palace) with its dome over the west end
  x 55600 .. 60200   the Spree, crossed by the Liebknechtbruecke; the Friedrichsbruecke crosses it further north,
        between the Dom and the Nationalgalerie, and the Eiserne Bruecke crosses the Kupfergraben behind the
        Altes Museum

Slots of the island's buildings: 0 stone, 1 dark recess, 2 glass, 3 copper, 4 gilding.
"""
import os
import math
import random

import unreal

import build_city as bc
import build_landmarks as lm
import build_dom as bd

CANAL = (31000.0, 33600.0)
SPREE = (55600.0, 60200.0)
CHANNELS = (CANAL, SPREE)
WATER_Z = bc.WATER_Z
BRIDGE_HALF = 3700.0
STONE, DARK, GLASS, COPPER, GOLD, LIT = range(6)

GARDEN = (34400.0, 45600.0, -16800.0, -5400.0)            # Lustgarten: x0, x1, y0 (north), y1 (street side)
FOUNTAIN = (40000.0, -10400.0)
BOWL = (40000.0, -15300.0)
ALTES = (35800.0, 44200.0, -17400.0)                      # x0, x1, y of the colonnade front
DOM = (46800.0, 54200.0, -17300.0, -5900.0)               # x0 (entrance front), x1 (apse), y0, y1
FORUM = (35400.0, 35400.0 + 44 * 420.0, 5400.0)           # x0, x1, y of its north front
FRIEDRICH_Y, EISERNE_Y = -20500.0, -23800.0


def in_channel(x):
    return any(a - 50 <= x <= b + 50 for a, b in CHANNELS)


def ground_and_water(c, M):
    """Snow ground cut by the two channels, granite quay walls (also mirrored below the water, which is
    see-through over the mirrored riverside so it shows reflections), and the water itself."""
    g = c.Mesh()
    xs = [-60000.0, CANAL[0], CANAL[1], SPREE[0], SPREE[1], 140000.0]
    for i in range(0, len(xs), 2):
        g.box(xs[i], xs[i + 1], -60000, 60000, -30, 0)
    c.place(g.save("SM_CityGround", uv_box=500.0), [c.ground], (0, 0, 0), label="CityGround", shadow=False)
    q = c.Mesh()
    for a, b in CHANNELS:
        for ya, yb in ((-60000, -BRIDGE_HALF + 40), (BRIDGE_HALF - 40, 60000)):
            q.box(a - 120, a, ya, yb, 2 * WATER_Z - 25, 25)
            q.box(b, b + 120, ya, yb, 2 * WATER_Z - 25, 25)
            q.box(a - 150, a + 10, ya, yb, 25, 40)                              # coping stones
            q.box(b - 10, b + 150, ya, yb, 25, 40)
    c.place(q.save("SM_Quays", uv_box=250.0, angle=60.0), [M["granite"]], (0, 0, 0), label="Quays", shadow=False)
    w = c.Mesh()
    for a, b in CHANNELS:
        w.box(a, b, -60000, 60000, WATER_Z - 20, WATER_Z)
    c.place(w.save("SM_Water", uv_box=1000.0), [M["water"]], (0, 0, 0), label="Water", shadow=False)


def fountain(c):
    """The Lustgarten fountain: a wide round basin with a moulded rim, a stem carrying an upper bowl, and the jets
    (slots: 0 stone, 1 water, 2 spray)."""
    m = c.Mesh()
    x, y = FOUNTAIN
    R = 680.0
    c.revolve(m, x, y, 0, [(R + 60, 0), (R + 60, 22), (R + 30, 30), (R + 30, 62), (R + 44, 70), (R + 44, 84), (R - 20, 84),
                          (R - 20, 40), (0, 40)], 0, steps=64)
    m.cyl(x, y, 40, R - 20, 30, mat=1, steps=64)                                # water in the basin
    c.revolve(m, x, y, 40, [(110, 0), (110, 60), (70, 80), (55, 230), (80, 250), (230, 300), (250, 330), (250, 345),
                           (0, 345)], 0, steps=32)                              # stem and upper bowl
    m.cyl(x, y, 338, 235, 12, mat=1, steps=32)
    m.cone(x, y, 340, 22, 5, 520, mat=2, steps=12)                              # the main jet
    m.sphere(x, y, 870, 34, mat=2, s=(1.4, 1.4, 0.8), phi=6, theta=10)
    for k in range(12):                                                         # a ring of arching jets
        a = 2 * math.pi * k / 12
        for t in range(6):
            u = t / 5.0
            r_ = 520 - 330 * u
            z_ = 70 + 300 * math.sin(math.pi * (0.5 + 0.5 * u)) * 1.0 + 60 * u
            m.sphere(x + math.cos(a) * r_, y + math.sin(a) * r_, z_, 10 - 4 * abs(u - 0.4), mat=2, phi=4, theta=6)
    return m.save("SM_Fountain", uv_box=200.0, angle=50.0)


def _aim(d):
    """Pitch and yaw that turn a primitive's own up axis to point along d."""
    L = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    pitch = math.degrees(math.acos(max(-1.0, min(1.0, d[2] / L))))
    yaw = math.degrees(math.atan2(-d[1], -d[0])) if abs(d[0]) + abs(d[1]) > 1e-4 else 0.0
    return L, pitch, yaw


def _limb(m, a, b, r0, r1, mat=1):
    """A tapered limb from a to b with rounded joints."""
    L, pitch, yaw = _aim((b[0] - a[0], b[1] - a[1], b[2] - a[2]))
    m.cone(a[0], a[1], a[2], r0, r1, L, mat=mat, steps=12, pitch=pitch, yaw=yaw)
    m.sphere(a[0], a[1], a[2], r0, mat=mat, phi=8, theta=12)
    m.sphere(b[0], b[1], b[2], r1, mat=mat, phi=8, theta=12)


def _blade(m, root, d, length, mat=1, flat=(0.1, 0.32, 1.0)):
    """A long flattened leaf from root along d: a wing feather, a crest, a sword."""
    L, pitch, yaw = _aim(d)
    k = length / 2 / L
    m.sphere(root[0] + d[0] * k, root[1] + d[1] * k, root[2] + d[2] * k, length / 2, mat=mat, s=flat, phi=8, theta=10,
             pitch=pitch, yaw=yaw)


def _figure(m, ox, oy, z, H, hip=0.52, lean=0.0, legs=None, arms=None, robe=False, helmet=False, wings=False, shield=False):
    """A sculpted figure facing +x, H tall when standing. Joint positions are given in units of H from the hip
    (legs: knee, ankle) and from the shoulder (arms: elbow, wrist); y is mirrored for the second limb."""
    def P(x, y, zz):
        return (ox + x * H, oy + y * H, z + zz * H)
    hz = hip
    sx, sz = lean * 0.3, hz + 0.3                                                # shoulders sit over the hips, leaning
    # Torso: pelvis, belly, chest, neck and head.
    m.sphere(*P(0, 0, hz), 0.09 * H, mat=1, s=(0.85, 1.2, 0.95), phi=10, theta=14)
    m.sphere(*P(sx * 0.4, 0, hz + 0.11), 0.082 * H, mat=1, s=(0.82, 1.1, 1.35), phi=10, theta=14)
    m.sphere(*P(sx * 0.85, 0, hz + 0.22), 0.1 * H, mat=1, s=(0.82, 1.28, 1.3), phi=10, theta=14)
    _limb(m, P(sx, 0, sz + 0.015), P(sx + 0.01, 0, sz + 0.075), 0.032 * H, 0.03 * H)
    m.sphere(*P(sx + 0.015, 0, sz + 0.125), 0.062 * H, mat=1, s=(1.0, 0.88, 1.16), phi=10, theta=14)
    if helmet:
        m.sphere(*P(sx + 0.005, 0, sz + 0.14), 0.068 * H, mat=1, s=(1.05, 0.95, 1.0), phi=10, theta=14)
        _blade(m, P(sx - 0.07, 0, sz + 0.13), (0.5, 0, 0.75), 0.2 * H, flat=(0.5, 0.12, 1.0))   # crest
    # Legs.
    for sy, (knee, ankle) in zip((1, -1), legs or [((0.02, 0.0, -0.25), (0.0, 0.0, -0.49))] * 2):
        h0 = P(0, sy * 0.06, hz - 0.02)
        k0 = P(knee[0], sy * (0.06 + knee[1]), hz + knee[2])
        a0 = P(ankle[0], sy * (0.06 + ankle[1]), hz + ankle[2])
        if not robe:
            _limb(m, h0, k0, 0.058 * H, 0.042 * H)
            _limb(m, k0, a0, 0.042 * H, 0.026 * H)
            m.sphere(a0[0] + 0.035 * H, a0[1], a0[2], 0.03 * H, mat=1, s=(1.9, 0.9, 0.7), phi=6, theta=10)   # foot
    if robe:                                                                     # a long robe in deep folds
        m.cone(*P(0, 0, 0), 0.17 * H, 0.1 * H, hz * H, mat=1, steps=20, hsteps=3)
        for k in range(10):
            a = 2 * math.pi * k / 10
            _limb(m, P(0.165 * math.cos(a), 0.165 * math.sin(a), 0.0),
                  P(0.085 * math.cos(a + 0.25), 0.085 * math.sin(a + 0.25), hz + 0.02), 0.03 * H, 0.014 * H)
        _limb(m, P(sx - 0.05, 0.11, sz - 0.02), P(-0.1, -0.1, hz - 0.12), 0.03 * H, 0.02 * H)   # the cloak across the body
    # Arms.
    hands = []
    for sy, (elbow, wrist) in zip((1, -1), arms or [((0.0, 0.02, -0.16), (0.03, 0.02, -0.31))] * 2):
        s0 = P(sx, sy * 0.125, sz)
        e0 = P(sx + elbow[0], sy * (0.125 + elbow[1]), sz + elbow[2])
        w0 = P(sx + wrist[0], sy * (0.125 + wrist[1]), sz + wrist[2])
        m.sphere(*s0, 0.045 * H, mat=1, phi=8, theta=12)
        _limb(m, s0, e0, 0.036 * H, 0.029 * H)
        _limb(m, e0, w0, 0.029 * H, 0.022 * H)
        m.sphere(*w0, 0.027 * H, mat=1, phi=6, theta=10)
        hands.append(w0)
    if wings:                                                                    # two wings, five long feathers each
        for sy in (1, -1):
            root = P(sx - 0.07, sy * 0.05, sz - 0.03)
            for k in range(7):                                                   # a folded wing: the feathers overlap
                t = k / 6.0
                d = (-0.5 - 0.2 * t, sy * (0.34 - 0.14 * t), 0.62 - 1.5 * t)
                _blade(m, root, d, (0.5 + 0.22 * t) * H, flat=(0.07, 0.44, 1.0))
    if shield:
        w0 = hands[0]
        m.sphere(w0[0] + 0.02 * H, w0[1] + 0.03 * H, w0[2] + 0.03 * H, 0.17 * H, mat=1, s=(0.5, 0.14, 1.0), phi=8, theta=18,
                 yaw=20.0)
    return hands


def bridge_group(c, variant):
    """One of the Schlossbruecke's marble groups on its tall granite pedestal (slot 0 pedestal, 1 marble): a winged
    goddess standing over a young warrior, who kneels (variant 0) or stands with his shield (variant 1)."""
    m = c.Mesh()
    m.box(-100, 100, -100, 100, 0, 26)                                           # stepped base
    m.box(-88, 88, -88, 88, 26, 60)
    m.box(-74, 74, -74, 74, 60, 300)                                             # die, with a sunk panel on each face
    for sx_, sy_ in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        m.obox(sx_ * 75, sy_ * 75, 180, 4 if sx_ else 104, 4 if sy_ else 104, 190)
    m.box(-80, 80, -80, 80, 300, 316)                                            # cap mouldings
    m.box(-92, 92, -92, 92, 316, 340)
    m.box(-84, 84, -84, 84, 340, 356)
    m.box(-66, 66, -70, 70, 356, 372, mat=1)                                     # the marble plinth of the group
    z = 372.0
    # The figures are public-domain scans of plaster casts (SMK, the National Gallery of Denmark; see SourceArt/smk):
    # the goddess is the Athena Giustiniani, the warrior one of the two from the Aphaia pediments, crouched behind
    # his shield (variant 0) or striding with it raised (variant 1). She faces the roadway; he is turned along it.
    m.add_obj(os.path.join(c.SMK, "athena_giustiniani.obj"), 215.0 / 128.4, yaw=-90.0, at=(-34, 0, z), pivot=(29.0, 18.0, 0.0), mat=1)
    if variant == 0:
        m.add_obj(os.path.join(c.SMK, "kneeling_warrior.obj"), 110.0 / 1681.0, yaw=90.0, at=(28, 0, z), pivot=(957.0, 538.0, 0.0), mat=1)
    else:
        m.add_obj(os.path.join(c.SMK, "standing_warrior.obj"), 150.0 / 1385.0, yaw=90.0, at=(28, 0, z), pivot=(538.0, 348.0, 0.0), mat=1)
    return m.save(f"SM_BridgeGroup_{variant}", uv_box=150.0, angle=60.0)


def granite_bowl(c):
    """The Granitschale before the museum steps: a shallow bowl nearly seven metres across on a low foot."""
    m = c.Mesh()
    x, y = BOWL
    m.box(x - 190, x + 190, y - 190, y + 190, 0, 26)
    c.revolve(m, x, y, 26, [(150, 0), (150, 30), (95, 50), (80, 110), (120, 150), (260, 200), (330, 245), (345, 262),
                           (335, 268), (300, 250), (0, 215)], 0, steps=48)
    return m.save("SM_GraniteBowl", uv_box=200.0, angle=50.0)


def altes_museum(c):
    """Schinkel's museum: a broad stair between cheek walls, eighteen Ionic columns between end piers the full
    width of the front, a plain entablature and attic, and the square block over the rotunda behind."""
    m = c.Mesh()
    x0, x1, yf = ALTES
    W = x1 - x0
    cx = (x0 + x1) / 2
    D = 5600.0
    f = bc.Face(m, "y", yf, 1)
    P, C1, E1, H = 300.0, 1440.0, 1740.0, 1920.0                                # podium, column top, cornice, attic
    f.box(x0 - 70, x1 + 70, -D - 70, 70, 0, P)
    f.box(x0 + 30, x1 - 30, -D, -760, P, H)                                     # the building behind the portico
    for k in range(10):                                                         # the stair
        f.box(cx - 1500, cx + 1500, 70, 70 + (10 - k) * 62, k * 30, (k + 1) * 30)
    for s in (-1, 1):                                                           # cheek walls with their bronzes
        xa, xb = sorted((cx + s * 1500, cx + s * 1820))
        f.box(xa, xb, 70, 720, 0, P + 40)
        f.box(xa + 60, xb - 60, 300, 600, P + 40, P + 150)
        f.statue((xa + xb) / 2, 450, P + 150, 1.6)
    AW = 300.0                                                                  # end piers (antae)
    for xa in (x0, x1 - AW):
        f.box(xa, xa + AW, -760, 0, P, C1)
        f.box(xa - 12, xa + AW + 12, -772, 12, C1 - 70, C1)
    n = 18
    step = (W - 2 * AW) / n
    for i in range(n):
        c.column(m, x0 + AW + (i + 0.5) * step, yf - 95, P, C1, 60, mat=STONE, flutes=20, taper=0.86)
    f.box(x0, x1, -760, 0, C1, C1 + 150)                                        # architrave
    f.box(x0, x1, -760, -8, C1 + 150, E1 - 60)                                  # frieze, where the inscription runs
    f.box(x0 - 40, x1 + 40, -790, 44, E1 - 60, E1)                              # cornice
    f.box(x0, x1, -760, -30, E1, H)                                             # attic
    for i in range(n):                                                          # the eagles over the columns
        xe = x0 + AW + (i + 0.5) * step
        f.box(xe - 20, xe + 20, -70, -30, H, H + 46)
    # The wall behind the columns: a dark field between pilaster strips, and the wide opening to the stair hall.
    f.box(x0 + 330, x1 - 330, -760, -752, P + 130, C1 - 120, mat=DARK)
    f.box(cx - 900, cx + 900, -760, -748, P, C1 - 200, mat=LIT)                # the stair hall, evenly lit
    for k in range(5):                                                          # four columns stand in the opening
        f.box(cx - 900 + k * 450 - 34, cx - 900 + k * 450 + 34, -760, -700, P, C1 - 200)
    for k in range(4):                                                          # a glazed screen between them
        ua = cx - 900 + k * 450 + 34
        for j in range(1, 3):
            f.box(ua + j * 382 / 3 - 3, ua + j * 382 / 3 + 3, -748, -742, P, C1 - 200)
        zz = P + 150.0
        while zz < C1 - 220:
            f.box(ua, ua + 382, -748, -742, zz, zz + 6)
            zz += 150.0
    f.box(cx - 940, cx + 940, -760, -720, C1 - 200, C1 - 150)                   # lintel
    for i in range(0, n + 1, 3):                                                # pilaster strips on the back wall
        xp = x0 + AW + i * step
        if abs(xp - cx) > 950:
            f.box(xp - 40, xp + 40, -760, -735, P, C1 - 80)
    # The block over the rotunda, with the horse-tamers at its corners.
    f.box(cx - 1350, cx + 1350, -4300, -1500, H, H + 640)
    f.box(cx - 1390, cx + 1390, -4340, -1460, H + 640, H + 700)
    for sx in (-1, 1):
        f.box(cx + sx * 1250 - 110, cx + sx * 1250 + 110, -1720, -1500, H + 700, H + 760)
        f.statue(cx + sx * 1250, -1610, H + 760, 1.8)
    # Side walls: two storeys of windows.
    for at, out in ((x0, -1), (x1, 1)):
        fs = bc.Face(m, "x", at, out)
        ua, ub = yf - D, yf - 760
        fs.box(ua, ub, -30, -25, P, H, mat=GLASS)
        lm.wall(fs, ua, ua + int((ub - ua) / 440) * 440, 440.0, [(P + 220, 330, 160), (P + 860, 330, 160)], E1 - 60, z0=P)
        fs.box(ua + int((ub - ua) / 440) * 440, ub, -25, 0, P, E1 - 60)
        fs.box(ua, ub, -25, 30, E1 - 60, E1)
        fs.box(ua, ub, -25, 0, E1, H)
    return m.save("SM_AltesMuseum", uv_box=400.0, angle=40.0)


def humboldt_forum(c):
    """The rebuilt palace along the south side of the street: three storeys of windows over a banded ground floor,
    two portals framed by giant columns, a balustrade, and the dome over the west end."""
    m = c.Mesh()
    x0, x1, yf = FORUM
    f = bc.Face(m, "y", yf, -1)
    D, G, S = 9000.0, 560.0, 620.0
    H = G + 3 * S + 110
    f.box(x0 + 30, x1 - 30, -D, -30, 0, H)
    f.box(x0 + 1, x1 - 1, -30, -25, 0, H, mat=GLASS)
    lm.wall(f, x0, x1, 420.0, [(120, 300, 180)], G)
    n = int(round((x1 - x0) / 420.0))
    z = 0.0
    while z < G - 60:                                                           # banded courses, broken at the windows
        if z + 62 <= 120 or z + 8 >= 420:
            f.box(x0, x1, 0, 7, z + 8, z + 62)
        else:
            for i in range(n + 1):
                f.box(max(x0, x0 + (i - 0.5) * 420.0 + 104), min(x1, x0 + (i + 0.5) * 420.0 - 104), 0, 7, z + 8, z + 62)
        z += 70
    for i in range(n):                                                          # plain surrounds to the ground windows
        bx = x0 + (i + 0.5) * 420.0
        f.box(bx - 104, bx - 90, 0, 12, 120, 420)
        f.box(bx + 90, bx + 104, 0, 12, 120, 420)
        f.box(bx - 110, bx + 110, 0, 16, 420, 444)
    f.box(x0, x1, 0, 24, G - 20, G + 24)
    lm.wall(f, x0, x1, 420.0, [(G + 120, 340, 170), (G + S + 110, 360, 170), (G + 2 * S + 110, 290, 170)], H - 40, z0=G,
            surround=True)
    f.box(x0, x1, 0, 26, H - 40, H)
    f.box(x0 - 30, x1 + 30, 0, 80, H, H + 50)                                   # main cornice
    f.box(x0, x1, -50, 0, H + 50, H + 150)                                      # balustrade as a parapet
    f.box(x0 - 6, x1 + 6, -56, 8, H + 150, H + 164)
    for i in range(0, n + 1, 2):
        bx = min(x1 - 34, max(x0 + 34, x0 + i * 420.0))
        f.box(bx - 34, bx + 34, -60, 12, H + 50, H + 190)
    # The two portals: a block standing forward, four giant columns, an attic with figures, a tall arched gateway.
    for cxp in (x0 + (x1 - x0) * 0.27, x0 + (x1 - x0) * 0.73):
        f.box(cxp - 1050, cxp + 1050, 0, 150, 0, H)
        f.box(cxp - 330, cxp + 330, 150, 158, 0, 900, mat=DARK)
        f.disc(cxp, 158, 900, 330, 8, mat=DARK, steps=32)
        for k in (-1, 1):
            ux = cxp + k * 640
            f.box(ux - 90, ux + 90, 150, 154, G + 160, G + 900, mat=GLASS)
            f.box(ux - 112, ux - 90, 150, 166, G + 150, G + 900)                # surround, mullion, transoms, hood
            f.box(ux + 90, ux + 112, 150, 166, G + 150, G + 900)
            f.box(ux - 4, ux + 4, 154, 160, G + 160, G + 900)
            for zt in (G + 400, G + 650):
                f.box(ux - 90, ux + 90, 154, 160, zt, zt + 8)
            f.box(ux - 130, ux + 130, 150, 176, G + 900, G + 930)
            f.box(ux - 126, ux + 126, 150, 172, G + 136, G + 160)
        for dx in (-900, -480, 480, 900):
            c.column(m, cxp + dx, f.at + f.out * 260, G - 40, H - 150, 78, mat=STONE, flutes=20, taper=0.88)
            f.box(cxp + dx - 110, cxp + dx + 110, 150, 380, 0, G - 40)
        f.box(cxp - 1090, cxp + 1090, 0, 400, H - 150, H + 50)
        f.box(cxp - 1120, cxp + 1120, 0, 440, H + 50, H + 100)
        f.box(cxp - 1050, cxp + 1050, 0, 300, H + 100, H + 380)
        f.box(cxp - 1080, cxp + 1080, -10, 330, H + 380, H + 420)
        for dx in (-900, -300, 300, 900):
            f.statue(cxp + dx, 180, H + 420, 1.7)
    # The dome over the west end: an octagonal drum with tall windows, the ribbed copper dome, lantern and cross.
    cxd, cyd = x0 + 2600.0, yf + 3200.0
    R = 1500.0
    m.box(cxd - R - 250, cxd + R + 250, cyd - R - 250, cyd + R + 250, H, H + 260)
    c.revolve(m, cxd, cyd, H + 260, [(R, 0), (R, 900), (R + 90, 900), (R + 90, 990), (R - 30, 1000)], STONE, steps=8)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        px, py = cxd + math.cos(a) * R * 0.925, cyd + math.sin(a) * R * 0.925
        m.obox(px, py, H + 260 + 470, 20, 330, 620, mat=GLASS, yaw=math.degrees(a))
        m.obox(px, py, H + 260 + 470, 26, 400, 700, mat=STONE, yaw=math.degrees(a))
    Z = H + 1260
    prof = [(R - 40, 0), (R - 60, 300), (R - 180, 700), (R - 420, 1080), (R - 760, 1380), (R - 1120, 1560), (R - 1290, 1620)]
    c.revolve(m, cxd, cyd, Z, prof, COPPER, steps=48)
    for k in range(8):
        bc.dome_rib(m, cxd, cyd, 2 * math.pi * k / 8, [(r + 14, Z + z_) for r, z_ in prof], 70, 40, COPPER)
    c.revolve(m, cxd, cyd, Z + 1610, [(230, 0), (230, 420), (280, 440), (280, 480), (170, 620), (40, 760), (0, 780)], STONE, steps=16)
    m.sphere(cxd, cyd, Z + 2420, 55, mat=GOLD, phi=8, theta=12)
    m.cyl(cxd, cyd, Z + 2440, 12, 360, mat=GOLD, steps=8)
    m.obox(cxd, cyd, Z + 2700, 20, 180, 20, mat=GOLD)
    return m.save("SM_HumboldtForum", uv_box=400.0, angle=40.0)


def north_museums(c):
    """The museums behind the Altes Museum, in their places: the Neues Museum, the Alte Nationalgalerie on its
    high podium with the temple front and double stair, the Pergamonmuseum's three wings round a court, and the
    Bode-Museum with its dome at the far end of the island."""
    m = c.Mesh()
    # Neues Museum: a long three-storey block with a taller centre.
    x0, x1, y1 = 35600.0, 40400.0, -24600.0
    f = bc.Face(m, "y", y1, 1)
    f.box(x0 + 30, x1 - 30, -9200, -30, 0, 2250)
    f.box(x0 + 1, x1 - 1, -30, -25, 0, 2250, mat=GLASS)
    lm.wall(f, x0, x1, 400.0, [(150, 330, 160), (830, 380, 160), (1500, 330, 160)], 2170, surround=True)
    f.box(x0 - 10, x1 + 10, 0, 30, 0, 110)                                      # plinth
    for zc in (700, 1380):                                                      # string courses between the storeys
        f.box(x0, x1, 0, 18, zc, zc + 36)
    for xa in (x0, x1 - 150, (x0 + x1) / 2 - 900, (x0 + x1) / 2 + 750):         # pilasters at the corners and the centre
        f.box(xa, xa + 150, 0, 22, 110, 2090)
    f.box(x0, x1, 0, 24, 2090, 2170)                                            # frieze
    f.box(x0 - 20, x1 + 20, 0, 50, 2170, 2210)                                  # cornice in two steps
    f.box(x0 - 40, x1 + 40, 0, 80, 2210, 2250)
    f.box((x0 + x1) / 2 - 900, (x0 + x1) / 2 + 900, -9200, -40, 2250, 2800)
    lm.pediment(m, f, (x0 + x1) / 2, -400, 30, 2800, 930, 240)
    # Alte Nationalgalerie: podium, stairs, temple.
    px0, px1, py1 = 45200.0, 49200.0, -23200.0
    f = bc.Face(m, "y", py1, 1)
    cx = (px0 + px1) / 2
    f.box(px0, px1, -7800, 0, 0, 900)
    z = 0.0
    while z < 840:
        f.box(px0, px1, 0, 7, z + 8, z + 62)
        z += 70
    for s in (-1, 1):                                                           # the two flights of the outer stair
        for k in range(12):
            xa, xb = sorted((cx + s * (1900 - k * 110), cx + s * (1900 - (k + 1) * 110)))
            f.box(xa, xb, 0, 520, 0, (k + 1) * 75)
    f.box(cx - 580, cx + 580, 0, 520, 0, 900)
    f.box(cx - 150, cx + 150, 180, 380, 900, 1050)                              # the king on horseback
    f.statue(cx, 280, 1050, 2.2)
    f.box(px0 + 350, px1 - 350, -7500, -900, 900, 2450)
    for i in range(8):
        c.column(m, px0 + 420 + (i + 0.5) * (px1 - px0 - 840) / 8, f.at - 480, 900, 2200, 66, mat=STONE, flutes=20, taper=0.88)
    f.box(px0 + 330, px1 - 330, -900, -330, 2200, 2400)
    f.box(px0 + 290, px1 - 290, -7540, -290, 2400, 2450)
    lm.pediment(m, f, cx, -900, -290, 2450, (px1 - px0) / 2 - 290, 380)
    f.box(px0 + 700, px1 - 700, -900, -894, 1000, 2100, mat=DARK)
    f.box(cx - 260, cx + 260, -894, -888, 900, 1900, mat=LIT)                   # the lit doorway behind the columns
    f.box(cx - 300, cx - 260, -894, -870, 900, 1940)
    f.box(cx + 260, cx + 300, -894, -870, 900, 1940)
    f.box(cx - 330, cx + 330, -894, -860, 1900, 1960)
    for at, out in ((px0 + 350, -1), (px1 - 350, 1)):                           # pilasters down the long sides
        fs = bc.Face(m, "x", at, out)
        for k in range(13):
            ya = py1 - 7500 + k * (6600 - 120) / 12
            fs.box(ya, ya + 120, 0, 26, 900, 2400)
        fs.box(py1 - 7500, py1 - 900, 0, 34, 2330, 2400)
    # Pergamonmuseum: three wings round a court open to the west.
    for xa, xb, ya, yb in ((37000, 48000, -44500, -41500), (45000, 48000, -41500, -37500), (37000, 40000, -41500, -37500)):
        m.box(xa, xb, ya, yb, 0, 2500)
        m.box(xa - 30, xb + 30, ya - 30, yb + 30, 2500, 2580)
    for xa in (37600, 45600):
        for k in range(6):
            c.column(m, xa + k * 360, -37440, 200, 2300, 70, mat=STONE, flutes=16, taper=0.9, base=False)
    # Bode-Museum: the block and its dome at the tip.
    m.box(36500, 46500, -53500, -47500, 0, 2300)
    m.box(36470, 46530, -53530, -47470, 2300, 2380)
    c.revolve(m, 38600, -52000, 0, [(1700, 0), (1700, 2700), (1800, 2700), (1800, 2820), (1650, 2840)], STONE, steps=32)
    c.revolve(m, 38600, -52000, 2840, [(1650, 0), (1600, 380), (1380, 820), (1000, 1180), (520, 1420), (160, 1500), (0, 1510)],
              COPPER, steps=40)
    return m.save("SM_NorthMuseums", uv_box=400.0, angle=40.0)


def build(c, M, props, xf):
    mi, tex, place = M["mi"], M["tex"], c.place
    # Clean dressed stone: a fine jointless surface (no blotch to repeat across a long wall) with the ashlar courses
    # drawn by the material, about 50 cm high and 1.3 m long.
    def tset(aid):
        return {"BaseTex": tex[aid]["diff"], "NormalTex": tex[aid]["nor_gl"], "RoughTex": tex[aid]["arm"]}

    K = (1.04, 1.15, 1.14)                         # white / the texture's average colour, so tints are true colours

    def stone(name, tint, glow, glow_h, grime=0.6, aid="painted_plaster_wall", joints=0.45):
        return mi(c.m_surface, name, {"UVScale": 1.5, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": grime,
                                      "GrimeHeight": 500.0, "NormalStrength": 0.4, "Streaks": 0.0,
                                      "Joints": joints, "JointsU": 0.001, "JointsV": 5.33,
                                      "StreetGlow": glow, "GlowHeight": glow_h},
                  {"Tint": tuple(a * b for a, b in zip(tint, K)), "GlowColor": (1.0, 0.86, 0.7)}, textures=tset(aid))
    pale = stone("MI_IslandStone", (0.84, 0.87, 0.92), 0.26, 2600.0)             # cool pale stone, as under a winter dusk
    far = stone("MI_IslandStoneFar", (0.76, 0.8, 0.86), 0.2, 3200.0)
    palace = stone("MI_PalaceStone", (0.86, 0.86, 0.84), 0.26, 3400.0)           # the palace a touch creamier
    m_window = unreal.load_asset(c.ROOT + "/Materials/M_Window")

    def glass(name, cx, cz, z0, lit, strength=1.0):
        return mi(m_window, name, {"CX": cx, "CZ": cz, "Z0": z0, "Lit": lit, "Shop": 0.3, "Seed": 11.0, "GlowStrength": strength},
                  {"Warm": (1.0, 0.62, 0.3)})
    copper = mi(c.m_solid, "MI_IslandCopper", {"Roughness": 0.8, "Metallic": 0.0, "SnowAmount": 0.55, "SnowFrom": 0.8},
                {"Color": (0.24, 0.34, 0.2)})
    gold = M["gold"]
    hall = mi(c.m_solid, "MI_AltesHall", {"Roughness": 0.5, "SnowAmount": 0.0, "EmissiveStrength": 0.35},
              {"Color": (0.05, 0.035, 0.025), "EmissiveColor": (1.0, 0.55, 0.24)})
    bridge_stone = stone("MI_BridgeStone", (0.62, 0.66, 0.74), 0.0, 1000.0, grime=0.5)

    ground_and_water(c, M)

    # --- bridges
    place(bc.bridge(c, "SM_Schlossbruecke", CANAL[0], CANAL[1], BRIDGE_HALF, 3), [bridge_stone], (0, 0, 0), label="Schlossbruecke")
    place(bc.bridge(c, "SM_Liebknechtbruecke", SPREE[0], SPREE[1], BRIDGE_HALF, 3), [bridge_stone], (0, 0, 0), label="Liebknechtbruecke")
    sm_f = bc.bridge(c, "SM_Friedrichsbruecke", SPREE[0], SPREE[1], 750.0, 3)
    place(sm_f, [bridge_stone], (0, FRIEDRICH_Y, 0), label="Friedrichsbruecke")
    place(sm_f, [bridge_stone], (0, FRIEDRICH_Y, 2 * WATER_Z), label="FriedrichsbrueckeReflection", scale=(1, 1, -1), shadow=False)
    place(bc.bridge(c, "SM_EiserneBruecke", CANAL[0], CANAL[1], 650.0, 1), [bridge_stone], (0, EISERNE_Y, 0), label="EiserneBruecke")
    # The Schlossbruecke's eight marble groups, four on each parapet.
    statues = [bridge_group(c, v) for v in (0, 1)]
    marble = mi(c.m_solid, "MI_StatueMarble", {"Roughness": 0.55, "Metallic": 0.0, "SnowAmount": 0.6, "SnowFrom": 0.75},
                {"Color": (0.62, 0.63, 0.64)})
    for i in range(4):
        x = CANAL[0] + 260 + i * (CANAL[1] - CANAL[0] - 520) / 3
        for sgn in (-1, 1):
            place(statues[(i + (sgn > 0)) % 2], [bridge_stone, marble], (x, sgn * (BRIDGE_HALF - 130), 0), yaw=-90.0 * sgn,
                  label=f"BridgeGroup_{i}", scale=(1.45, 1.45, 1.45))

    # --- Lustgarten: paved paths crossing at the fountain, the fountain, the bowl, rows of trees along both sides
    gx0, gx1, gy0, gy1 = GARDEN
    fx, fy = FOUNTAIN
    pm = c.Mesh()
    pm.box(fx - 260, fx + 260, gy0, gy1 + 200, -5, 1.4)
    pm.box(gx0, gx1, fy - 260, fy + 260, -5, 1.4)
    pm.cyl(fx, fy, -5, 1250, 6.4, steps=48)
    for xa, xb in ((gx0, gx0 + 420), (gx1 - 420, gx1)):
        pm.box(xa, xb, gy0, gy1, -5, 1.4)
    pm.box(gx0, gx1, gy0, gy0 + 900, -5, 1.4)                                  # the museum's forecourt
    pm.box(gx1, DOM[0], DOM[2], DOM[3], -5, 1.4)                               # the Dom's forecourt
    place(pm.save("SM_GardenPaths", uv_box=400.0), [c.square], (0, 0, 0), label="GardenPaths", shadow=False)
    water = M["water"]
    spray = mi(c.m_solid, "MI_FountainSpray", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 0.45},
               {"Color": (0.75, 0.82, 0.9), "EmissiveColor": (0.8, 0.88, 1.0)})
    place(fountain(c), [M["granite"], water, spray], (0, 0, 0), label="Fountain")
    c.point_light((fx, fy, 260), 180.0, 2600.0, (255, 214, 170), label="FountainLight")
    place(granite_bowl(c), [M["granite"]], (0, 0, 0), label="GraniteBowl")
    tr = random.Random(9)
    rows = {i: [] for i in range(len(c.sm_trees))}
    for xr in (gx0 + 800, gx0 + 1700, gx1 - 1700, gx1 - 800):
        y = gy0 + 1700.0
        while y < gy1 - 500:
            if abs(y - fy) > 700:
                s = tr.uniform(1.3, 1.7)
                rows[tr.randrange(len(c.sm_trees))].append(xf(xr + tr.uniform(-60, 60), y, 0, tr.uniform(0, 360), s))
            y += 1150
    for k, xs in rows.items():
        props(f"GardenTrees_{k}", c.sm_trees[k], [c.bark], xs, cull=40000.0)

    # --- the buildings
    place(altes_museum(c), [pale, c.stone_dark, glass("MI_AltesGlass", 440.0, 640.0, 300.0, 0.5), copper, gold, hall], (0, 0, 0),
          label="AltesMuseum")
    ax = (ALTES[0] + ALTES[1]) / 2
    for dx in (-3000, -1000, 1000, 3000):                                       # warm light inside the colonnade
        c.point_light((ax + dx, ALTES[2] - 380, 1000), 110.0, 2400.0, (255, 180, 115), label="AltesPorticoLight")
    bd.X0, bd.X1, bd.Y0, bd.Y1 = DOM
    sm_dom = bd.berliner_dom(c, bc.Face, bc.dome_rib)
    dom_stone, dom_copper, dom_windows, dom_bronze, dom_mosaic, dom_shade, dom_rib = bd.dom_materials(c, M)
    place(sm_dom, [dom_stone, dom_copper, dom_windows, gold, dom_bronze, dom_mosaic, dom_shade, dom_rib], (0, 0, 0), label="BerlinerDom")
    # Floodlighting: uplights close to the walls so the light grazes the columns, cornices and window reveals;
    # narrow beams up each tower; a ring of lights on the roof for the drum and the dome; two on the portal.
    dx0, dx1, dy0, dy1 = DOM
    dcx, dcy = (dx0 + dx1) / 2, (dy0 + dy1) / 2
    warm, cool = (255, 232, 206), (226, 232, 240)
    for i in range(5):                                                         # south wall (the street side) and north
        x = dx0 + 1000 + i * (dx1 - dx0 - 2000) / 4
        c.spot_light((x, dy1 + 1700, 40), -90.0, 42.0, 3400.0, 6500.0, warm, 52.0, "DomWashSouth")
        if i % 2 == 0:
            c.spot_light((x, dy0 - 1700, 40), 90.0, 42.0, 2800.0, 6500.0, warm, 52.0, "DomWashNorth")
    for i in range(5):                                                         # the entrance front
        y = dy0 + 1000 + i * (dy1 - dy0 - 2000) / 4
        c.spot_light((dx0 - 1700, y, 40), 0.0, 42.0, 3400.0, 6500.0, warm, 52.0, "DomWashWest")
    for sy in (-1, 1):                                                         # the portal and its mosaic
        c.spot_light((dx0 - 1500, dcy + sy * 700, 60), -sy * 14.0, 34.0, 650.0, 5200.0, (255, 226, 190), 26.0, "DomPortalLight")
    for i in range(3):                                                         # the apse on the Spree
        a = math.radians(-60 + i * 60)
        c.spot_light((dx1 + 2800 * math.cos(a), dcy + 2800 * math.sin(a), 40), math.degrees(a) + 180.0, 42.0, 3000.0, 6500.0,
                     warm, 52.0, "DomWashApse")
    for tx, ty in ((dx0, dy0), (dx0, dy1), (dx1, dy0), (dx1, dy1)):            # a beam up each corner tower
        ox, oy = (-1 if tx == dx0 else 1), (-1 if ty == dy0 else 1)
        c.spot_light((tx + ox * 1100, ty + oy * 1100, 60), math.degrees(math.atan2(-oy, -ox)), 64.0, 11000.0, 9000.0, cool, 20.0,
                     "DomTowerBeam")
    for i in range(8):                                                         # the drum and dome, from the roof
        a = 2 * math.pi * (i + 0.5) / 8
        c.spot_light((dcx + 3150 * math.cos(a), dcy + 3150 * math.sin(a), 2860), math.degrees(a) + 180.0, 58.0, 2600.0, 6500.0,
                     cool, 44.0, "DomDrumLight")
    place(sm_dom, [dom_stone, dom_copper, dom_windows, gold, dom_bronze, dom_mosaic], (0, 0, 2 * WATER_Z), label="BerlinerDomReflection",
          scale=(1, 1, -1), shadow=False)
    place(humboldt_forum(c), [palace, c.stone_dark, glass("MI_ForumGlass", 420.0, 620.0, 560.0, 0.4), copper, gold], (0, 0, 0),
          label="HumboldtForum")
    place(north_museums(c), [far, c.stone_dark, glass("MI_NorthGlass", 400.0, 680.0, 150.0, 0.35), copper, gold, hall], (0, 0, 0),
          label="NorthMuseums")

    # --- lamps on the bridge parapets and along the quays north of the street, so the water carries their light
    spots = []
    for a, b in CHANNELS:
        spots += [(x, sgn * (BRIDGE_HALF - 250)) for x in (a + 250, (a + b) / 2, b - 250) for sgn in (-1, 1)]
    quay = [(SPREE[0] - 260, -y) for y in range(5600, 26000, 2300)] + [(SPREE[1] + 260, -y) for y in range(5600, 26000, 2300)]
    props("IslandLanterns", c.sm_lantern, [c.iron, c.glass], [xf(x, y, 0, 90.0) for x, y in spots + quay], cull=40000.0, shadow=False)
    props("IslandLanternReflections", c.sm_lantern, [c.iron, c.glass],
          [xf(x, y, 2 * WATER_Z, 0.0, 1.0, -1.0) for x, y in quay], cull=40000.0, shadow=False)
    for i, (x, y) in enumerate(spots):
        c.point_light((x, y, 470), 110.0, 1700.0, (255, 208, 155), label=f"BridgeLampLight_{i}")
    for i, (xr, yr, rad) in enumerate(((57900, -5000, 9000), (57900, -15000, 9000), (32300, -5000, 6000))):
        rc = c.spawn(unreal.SphereReflectionCapture, (xr, yr, 250), label=f"RiverReflection_{i}")
        comp = rc.get_component_by_class(unreal.SphereReflectionCaptureComponent)
        comp.set_editor_property("influence_radius", rad)
