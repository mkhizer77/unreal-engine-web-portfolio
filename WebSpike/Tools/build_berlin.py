"""
Builds the Berlin journey level (/Game/Berlin/Journey) from primitives.

Run headless:
  UnrealEditor-Cmd WebSpike.uproject -AgentMode -nullrhi -run=pythonscript -script=Tools/build_berlin.py

Everything visual is generated here as rows of [shape, x, y, z, pitch, yaw, roll, sx, sy, sz, colour, roughness,
emissive] and handed to ABerlinKit actors, so the look can be iterated without touching C++.
Units are centimetres; X runs east along the journey, -Y is north, Z is up.
"""
import json
import math
import os
import random

import unreal

TOOLS = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(TOOLS)
OUT = os.path.join(PROJECT, "Saved", "BerlinKits")
os.makedirs(OUT, exist_ok=True)
CONTENT = json.load(open(os.path.join(TOOLS, "journey_content.json"), encoding="utf-8"))

SHAPE = {"cube": 0, "cyl": 1, "sph": 2, "cone": 3, "plane": 4}
rng = random.Random(1989)

# ------------------------------------------------------------------------------------------------------------------
# Palette (warm, soft, matching the three.js site)

STONE = "#eadbc9"
STONE_DARK = "#cdbba6"
COPPER = "#5f9c8a"
COBBLE = ["#6f625b", "#776a61", "#695d56", "#7c6f66"]
COBBLE_GAP = "#4b423e"
ASPHALT = "#4a4a50"
SIDEWALK = "#a59c93"
GRAVEL = "#b9a68b"
GRASS = ["#7b9c63", "#86a76c", "#6f915a"]
LEAF = ["#6f8f5e", "#7d9c66", "#5f7f55", "#89a46e"]
TRUNK = "#6b4f3f"
FACADES = ["#ecc6b2", "#e3b3a2", "#f2d6bf", "#d9a596", "#e9cfb6", "#dcb39c", "#f0c9b0", "#e6bfa8"]
GDR = ["#d8d1c8", "#c9c2b8", "#e0d8cc", "#bfb7ad", "#d2c6b4"]
ROOF = ["#6d6a72", "#77706f", "#8a6b65", "#5f626b"]
WINDOW = "#3b3740"
WINDOW_LIT = "#ffc98a"
BRICK = ["#9c4f3c", "#a5573f", "#8f4a3a"]
WATER = "#58798f"
LAMP = "#3a3e45"
GLOW = "#ffd59a"


class Kit:
    """Collects primitive rows for one ABerlinKit actor."""

    def __init__(self, name, shadow=True):
        self.name = name
        self.shadow = shadow
        self.rows = []

    def add(self, shape, x, y, z, sx, sy, sz, col, rough=0.85, em=0.0, pitch=0.0, yaw=0.0, roll=0.0):
        self.rows.append([SHAPE[shape], round(x, 1), round(y, 1), round(z, 1), round(pitch, 2), round(yaw, 2),
                          round(roll, 2), round(abs(sx), 1), round(abs(sy), 1), round(abs(sz), 1), col,
                          round(rough, 2), round(em, 2)])

    def box(self, x0, x1, y0, y1, z0, z1, col, **kw):
        self.add("cube", (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, col, **kw)

    def cyl(self, x, y, z0, z1, dia, col, dia_y=None, **kw):
        self.add("cyl", x, y, (z0 + z1) / 2, dia, dia_y or dia, z1 - z0, col, **kw)

    def sph(self, x, y, z, dx, dy, dz, col, **kw):
        self.add("sph", x, y, z, dx, dy, dz, col, **kw)

    def cone(self, x, y, z0, z1, dia, col, **kw):
        self.add("cone", x, y, (z0 + z1) / 2, dia, dia, z1 - z0, col, **kw)

    def write(self):
        path = os.path.join(OUT, self.name + ".json")
        with open(path, "w") as f:
            json.dump(self.rows, f, separators=(",", ":"))
        return path


class Frame:
    """A local frame on the ground: local x along a facade, local y away from the street, rotated by yaw."""

    def __init__(self, kit, ox, oy, yaw):
        self.kit, self.ox, self.oy, self.yaw = kit, ox, oy, yaw
        self.c, self.s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def p(self, x, y):
        return self.ox + x * self.c - y * self.s, self.oy + x * self.s + y * self.c

    def box(self, x0, x1, y0, y1, z0, z1, col, **kw):
        wx, wy = self.p((x0 + x1) / 2, (y0 + y1) / 2)
        self.kit.add("cube", wx, wy, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, col, yaw=self.yaw, **kw)

    def cyl(self, x, y, z0, z1, dia, col, **kw):
        wx, wy = self.p(x, y)
        self.kit.add("cyl", wx, wy, (z0 + z1) / 2, dia, dia, z1 - z0, col, yaw=self.yaw, **kw)

    def sph(self, x, y, z, dx, dy, dz, col, **kw):
        wx, wy = self.p(x, y)
        self.kit.add("sph", wx, wy, z, dx, dy, dz, col, yaw=self.yaw, **kw)

    def cone(self, x, y, z0, z1, dia, col, **kw):
        wx, wy = self.p(x, y)
        self.kit.add("cone", wx, wy, (z0 + z1) / 2, dia, dia, z1 - z0, col, yaw=self.yaw, **kw)


def facing(x0, x1, y_front, side):
    """Frame for a facade spanning x0..x1 at y_front. side=+1: the building faces south (+Y, street to the south),
    so it extends north; side=-1: faces north."""
    return (x1, y_front, 180.0) if side > 0 else (x0, y_front, 0.0)


# ------------------------------------------------------------------------------------------------------------------
# Building blocks


def building(kit, ox, oy, yaw, width, depth, floors, wall, floor_h=380, ground_h=480, roof=None, lit=0.12,
             style="classic", seed=0):
    """A city block with a street facade along local x (0..width), extending back to local y=depth."""
    r = random.Random(seed)
    f = Frame(kit, ox, oy, yaw)
    top = ground_h + floors * floor_h
    base = STONE_DARK if style == "classic" else "#9d968e"
    f.box(0, width, 0, depth, 0, top, wall)
    f.box(-5, width + 5, -12, depth, 0, ground_h * 0.18, base)  # plinth
    f.box(-8, width + 8, -16, 40, ground_h - 18, ground_h + 12, STONE)  # band above the shops
    roof = roof or r.choice(ROOF)

    if style == "classic":
        f.box(-14, width + 14, -30, depth + 14, top, top + 46, STONE)  # cornice
        f.box(30, width - 30, 40, depth - 30, top + 46, top + 300, roof)  # mansard roof
        for i in range(max(1, int(width // 700))):  # dormers
            x = 260 + i * 700 + r.uniform(-40, 40)
            if x < width - 200:
                f.box(x - 70, x + 70, 26, 120, top + 120, top + 260, wall)
                f.box(x - 40, x + 40, 20, 30, top + 140, top + 230, WINDOW, rough=0.2)
        for i in range(r.randint(1, 3)):
            cx = r.uniform(150, width - 150)
            f.box(cx - 40, cx + 40, depth * 0.5 - 40, depth * 0.5 + 40, top + 280, top + 420, "#8a6f66")
    else:  # GDR slab
        f.box(-6, width + 6, -10, depth + 6, top, top + 60, "#b9b1a6")

    spacing = 260 if style == "classic" else 220
    cols = max(1, int((width - 160) // spacing))
    margin = (width - (cols - 1) * spacing) / 2
    for fl in range(floors):
        z0 = ground_h + fl * floor_h + (90 if style == "classic" else 70)
        h = 200 if style == "classic" else 150
        if style != "classic":  # continuous window band
            f.box(40, width - 40, -10, 0, z0 - 10, z0 + h + 10, "#8e8a86")
        for c in range(cols):
            x = margin + c * spacing
            is_lit = r.random() < lit
            if style == "classic":
                f.box(x - 72, x + 72, -6, 0, z0 - 18, z0 + h + 22, STONE)  # frame
                if fl == 0 or fl == floors - 1:
                    f.box(x - 82, x + 82, -14, 0, z0 + h + 22, z0 + h + 44, STONE)  # pediment line
            f.box(x - 56, x + 56, -9, 0, z0, z0 + h, WINDOW_LIT if is_lit else WINDOW, rough=0.18,
                  em=1.6 if is_lit else 0.0)
    # Ground floor: shop windows and a door.
    for c in range(max(1, int(width // 520))):
        x = 260 + c * 520
        if x > width - 160:
            break
        lit_shop = r.random() < 0.5
        f.box(x - 170, x + 170, -10, 0, 80, ground_h - 60, WINDOW_LIT if lit_shop else WINDOW, rough=0.15,
              em=0.9 if lit_shop else 0.0)
        if r.random() < 0.35:  # awning
            f.box(x - 190, x + 190, -120, 0, ground_h - 70, ground_h - 40, r.choice(["#b0483f", "#3f6f5f", "#d9b26f", "#4f6d8f"]))


def building_row(kit, x0, x1, y_front, side, depth=1600, floors=(4, 6), style="classic", palette=None,
                 widths=(1500, 3000), lit=0.12, gap=0, seed=0):
    r = random.Random(seed)
    x = x0
    while x < x1 - 600:
        w = min(r.uniform(*widths), x1 - x)
        ox, oy, yaw = facing(x, x + w, y_front, side)
        building(kit, ox, oy, yaw, w, depth, r.randint(*floors), r.choice(palette or (FACADES if style == "classic" else GDR)),
                 style=style, lit=lit, seed=r.randint(0, 10 ** 6))
        x += w + gap


def tree(kit, x, y, scale=1.0, r=rng):
    h = 380 * scale
    kit.cyl(x, y, 0, h, 38 * scale, TRUNK)
    for i in range(3):
        d = r.uniform(260, 380) * scale
        kit.sph(x + r.uniform(-80, 80) * scale, y + r.uniform(-80, 80) * scale, h + r.uniform(30, 190) * scale,
                d, d, d * 0.85, r.choice(LEAF), rough=0.95)


def lamp(kit, x, y, h=460):
    kit.cyl(x, y, 0, 40, 46, LAMP)
    kit.cyl(x, y, 0, h, 16, LAMP)
    kit.box(x - 30, x + 30, y - 30, y + 30, h, h + 70, GLOW, em=3.0, rough=0.3)
    kit.cone(x, y, h + 70, h + 120, 80, LAMP)


def bench(kit, x, y, yaw=0.0):
    f = Frame(kit, x, y, yaw)
    f.box(-90, 90, -22, 22, 42, 50, "#b58a63")
    f.box(-90, 90, 18, 24, 50, 92, "#b58a63")
    for sx in (-75, 75):
        f.box(sx - 4, sx + 4, -20, 22, 0, 42, LAMP)


def car(kit, x, y, yaw, col):
    f = Frame(kit, x, y, yaw)
    f.box(-210, 210, -88, 88, 30, 110, col, rough=0.35)
    f.box(-110, 110, -80, 80, 110, 170, col, rough=0.35)
    f.box(-100, 100, -82, 82, 118, 162, WINDOW, rough=0.1)
    for wx in (-130, 130):
        for wy in (-86, 86):
            wx2, wy2 = f.p(wx, wy)
            kit.add("cyl", wx2, wy2, 32, 64, 64, 22, "#1d1f24", roll=90, yaw=yaw)


def figure(kit, x, y, z, col, scale=1.0):
    """A pale statue on a pedestal."""
    kit.box(x - 45, x + 45, y - 45, y + 45, z, z + 120, STONE_DARK)
    kit.cyl(x, y, z + 120, z + 260 * scale, 50 * scale, col)
    kit.sph(x, y, z + 290 * scale, 44 * scale, 44 * scale, 50 * scale, col)


def stairs(kit, x0, x1, y0, y1, z_bottom, z_top, col, steps=22):
    """Stairs rising from y0 (z_bottom) to y1 (z_top) between x0 and x1."""
    dy = (y1 - y0) / steps
    dz = (z_top - z_bottom) / steps
    for i in range(steps):
        ya, yb = y0 + i * dy, y0 + (i + 1) * dy
        kit.box(x0, x1, min(ya, yb), max(ya, yb), z_bottom, z_bottom + (i + 1) * dz, col)
    for x in (x0 - 8, x1 + 8):  # rails
        kit.add("cube", x, (y0 + y1) / 2, (z_bottom + z_top) / 2 + 95, 8, abs(y1 - y0) * 1.04, 8, LAMP,
                roll=-math.degrees(math.atan2(z_top - z_bottom, y1 - y0)))


# ------------------------------------------------------------------------------------------------------------------
# Route


def catmull(points, step=220.0):
    """Densify control points with Catmull-Rom; returns dense points and the dense index of each control point."""
    out, idx = [], []
    n = len(points)
    for i in range(n - 1):
        p0 = points[max(i - 1, 0)]
        p1, p2 = points[i], points[i + 1]
        p3 = points[min(i + 2, n - 1)]
        seg = math.dist(p1, p2)
        k = max(1, int(seg // step))
        idx.append(len(out))
        for j in range(k):
            t = j / k
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[a]) + (-p0[a] + p2[a]) * t + (2 * p0[a] - 5 * p1[a] + 4 * p2[a] - p3[a]) * t2
                                    + (-p0[a] + 3 * p1[a] - 3 * p2[a] + p3[a]) * t3) for a in range(3)))
    idx.append(len(out))
    out.append(points[-1])
    return out, idx


RAIL_Z = 920.0
PLATFORM_Z = 1020.0
TRACK_Y = 3200.0
RIVER_Y0, RIVER_Y1 = 14000.0, 22000.0          # the Spree, running east-west
WALL_Y = 13300.0                               # East Side Gallery, on the north bank, murals face north
WALK_Y = 12550.0
GALLERY_X1, GALLERY_X0 = 76500, 52300          # the wall runs from Warschauer Straße west
MURAL_STEP = 1850
OBERBAUM_X = 80300.0

ROUTE = [
    # Pariser Platz, sunset: walk from the bench through the gate.
    ("start", (-3600, 0, 0)),
    (None, (-1000, 0, 0)),
    ("gate", (4600, 0, 0)),
    (None, (6200, 0, 0)),
    # Night: the scooter down Unter den Linden, past the Dom, to Alexanderplatz.
    ("scooter", (7400, 0, 0)),
    (None, (10500, 0, 0)),
    (None, (16000, 0, 0)),
    (None, (22000, 0, 0)),
    (None, (24700, 0, 0)),
    (None, (27800, 300, 0)),
    (None, (31500, 500, 0)),
    (None, (35400, 0, 0)),
    (None, (39500, -600, 0)),
    ("alex", (43600, -1100, 0)),
    (None, (45600, -1000, 0)),
    # Up the stairs to the elevated platform.
    ("alexwalk", (46400, -500, 0)),
    (None, (46400, 600, 0)),
    (None, (46400, 1500, 560)),
    (None, (46400, 2250, PLATFORM_Z)),
    (None, (46700, 2650, PLATFORM_Z)),
    (None, (47600, 2700, PLATFORM_Z)),
    # Dawn: the yellow U-Bahn over the Spree, along Kreuzberg, back over the Oberbaumbrücke.
    ("train", (48300, TRACK_Y, RAIL_Z)),
    (None, (51500, TRACK_Y + 150, RAIL_Z)),
    ("c0", (54500, 4800, RAIL_Z)),
    (None, (56600, 8400, RAIL_Z)),
    (None, (57200, 12500, RAIL_Z)),
    (None, (57400, 18000, RAIL_Z)),
    (None, (57700, 23500, RAIL_Z)),
    ("c1", (59800, 26600, RAIL_Z)),
    ("c2", (64000, 27600, RAIL_Z)),
    ("c3", (68600, 27700, RAIL_Z)),
    (None, (73000, 27600, RAIL_Z)),
    (None, (77000, 26500, RAIL_Z)),
    (None, (79700, 24000, RAIL_Z)),
    ("oberbaum", (OBERBAUM_X, 20000, RAIL_Z)),
    (None, (OBERBAUM_X, 16000, RAIL_Z)),
    ("c4", (OBERBAUM_X, 11800, RAIL_Z)),
    (None, (OBERBAUM_X, 9000, RAIL_Z)),
    # Day: off the train, down the stairs, west along the wall.
    ("warschau", (79750, 9200, PLATFORM_Z)),
    (None, (79750, 10400, PLATFORM_Z)),
    (None, (79450, 11000, PLATFORM_Z)),
    (None, (78400, 11000, 520)),
    (None, (77500, 11000, 0)),
    ("gallery", (76800, 12200, 0)),
]
for i in range(12):
    cx = GALLERY_X1 - 450 - 750 - i * MURAL_STEP
    ROUTE.append((f"p{i}", (cx + 250, WALK_Y, 0)))
CONTACT_X = GALLERY_X1 - 450 - 750 - 12 * MURAL_STEP
ROUTE.append(("contact", (CONTACT_X + 250, WALK_Y, 0)))
ROUTE.append(("end", (CONTACT_X - 1600, WALK_Y - 150, 0)))

ctrl = [p for _, p in ROUTE]
DENSE, CIDX = catmull(ctrl)
NAMED = {name: CIDX[i] for i, (name, _) in enumerate(ROUTE) if name}
TRAIN_PTS = DENSE[NAMED["train"] - 10:NAMED["warschau"] + 1]
SCOOTER_RANGE = (NAMED["scooter"], NAMED["alex"])

# ------------------------------------------------------------------------------------------------------------------
# Districts

kits = {}


def kit(name, shadow=True):
    kits[name] = kits.get(name) or Kit(name, shadow)
    return kits[name]


def build_ground():
    k = kit("ground", shadow=False)
    k.box(-30000, 140000, -40000, 60000, -40, -2, "#7d736b")


def build_pariser():
    k = kit("pariser")
    # Cobblestones with dark joints.
    k.box(-8200, 5400, -5300, 5300, -2, 0, COBBLE_GAP)
    s = 400
    x = -8200
    while x < 5400:
        y = -5300
        while y < 5300:
            k.box(x + 6, min(x + s, 5400) - 6, y + 6, min(y + s, 5300) - 6, 0, 3, rng.choice(COBBLE), rough=0.95)
            y += s
        x += s
    # A lighter walking strip toward the gate.
    k.box(-6500, 4000, -320, 320, 3, 4, "#8a7c71", rough=0.95)
    # Surrounding blocks (north, south, west).
    building_row(k, -8000, 3600, -5400, +1, floors=(4, 5), seed=11)
    building_row(k, -8000, 3600, 5400, -1, floors=(4, 5), seed=12)
    for y0, y1, seed in ((-5300, -1400, 13), (1400, 5300, 14)):
        building(k, -8300, y0, 90, y1 - y0, 1600, 5, rng.choice(FACADES), seed=seed)
    # Fountains, lamps, trees, benches.
    for fy in (-3000, 3000):
        k.cyl(-2400, fy, 0, 60, 900, STONE_DARK)
        k.cyl(-2400, fy, 0, 66, 820, WATER, rough=0.08)
        k.cyl(-2400, fy, 66, 220, 26, "#e9f3f7", em=0.4, rough=0.2)
        k.sph(-2400, fy, 230, 70, 70, 40, "#e9f3f7", em=0.4, rough=0.2)
    for lx in range(-7000, 4000, 1500):
        lamp(k, lx, -4700)
        lamp(k, lx, 4700)
    for tx, ty in ((-7200, -4400), (-7200, 4400), (2600, -4400), (2600, 4400), (-5600, -4300), (-5600, 4300)):
        tree(k, tx, ty, 1.1)
    bench(k, -3600, 120, 180)  # the bench the journey starts from
    bench(k, -4800, -2600, 90)
    bench(k, -4800, 2600, 90)


def build_gate():
    k = kit("gate")
    gx = 5000
    # Stylobate
    k.box(gx - 800, gx + 800, -2500, 2500, 0, 60, STONE_DARK)
    k.box(gx - 720, gx + 720, -2420, 2420, 60, 120, STONE)
    # Columns: two rows, five passages (the middle one wider).
    ys = [412, 1067, 1722]
    for row in (gx - 520, gx + 520):
        for y in ys + [-v for v in ys]:
            k.cyl(row, y, 120, 180, 230, STONE_DARK)
            k.cyl(row, y, 180, 1440, 175, STONE)
            for fl in range(8):  # fluting hint
                a = fl * math.pi / 4
                k.cyl(row + math.cos(a) * 84, y + math.sin(a) * 84, 200, 1420, 14, STONE_DARK)
            k.box(row - 120, row + 120, y - 120, y + 120, 1440, 1490, STONE)
    # End pylons
    for sgn in (-1, 1):
        k.box(gx - 640, gx + 640, sgn * 1840 - 330, sgn * 1840 + 330, 120, 1490, STONE)
        k.box(gx - 650, gx - 630, sgn * 1840 - 160, sgn * 1840 + 160, 400, 1100, STONE_DARK)
    # Entablature: architrave, triglyph frieze, cornice
    k.box(gx - 660, gx + 660, -2200, 2200, 1490, 1710, STONE)
    k.box(gx - 640, gx + 640, -2180, 2180, 1710, 1910, STONE_DARK)
    for i in range(-21, 22):
        k.box(gx - 666, gx - 640, i * 100 - 22, i * 100 + 22, 1720, 1900, STONE)
    k.box(gx - 720, gx + 720, -2280, 2280, 1910, 1990, STONE)
    # Attic with relief panels
    k.box(gx - 560, gx + 560, -1500, 1500, 1990, 2440, STONE)
    for i in range(-2, 3):
        k.box(gx - 576, gx - 556, i * 540 - 220, i * 540 + 220, 2080, 2340, STONE_DARK)
    k.box(gx - 420, gx + 420, -800, 800, 2440, 2600, STONE)
    # Quadriga (faces east)
    qz = 2600
    for i, hy in enumerate((-330, -110, 110, 330)):
        hx = gx + 80 + (abs(hy) < 200) * 30
        k.sph(hx, hy, qz + 170, 210, 70, 95, COPPER, rough=0.5)  # body
        k.add("cyl", hx + 110, hy, qz + 250, 50, 50, 140, COPPER, pitch=-40, rough=0.5)  # neck
        k.add("cube", hx + 160, hy, qz + 310, 80, 34, 40, COPPER, pitch=-25, rough=0.5)  # head
        for lx in (-70, 70):
            for ly in (-22, 22):
                lift = 40 if (lx > 0 and i % 2 == 0) else 0
                k.add("cube", hx + lx + lift * 0.4, hy + ly, qz + 70 + lift * 0.5, 18, 18, 140, COPPER, rough=0.5,
                      pitch=-lift * 0.6)
    k.box(gx - 160, gx - 20, -170, 170, qz, qz + 150, COPPER, rough=0.5)  # chariot
    k.cyl(gx - 90, 0, qz + 150, qz + 330, 70, COPPER, rough=0.5)  # Victoria
    k.sph(gx - 90, 0, qz + 360, 46, 46, 52, COPPER, rough=0.5)
    for sgn in (-1, 1):  # wings
        k.add("cube", gx - 110, sgn * 70, qz + 330, 20, 120, 60, COPPER, roll=sgn * 25, rough=0.5)
    k.cyl(gx - 40, 40, qz + 260, qz + 560, 10, COPPER, rough=0.5)  # staff
    k.box(gx - 44, gx - 36, 10, 70, qz + 520, qz + 540, COPPER, rough=0.5)
    k.box(gx - 44, gx - 36, 30, 50, qz + 500, qz + 560, COPPER, rough=0.5)
    # Side colonnades
    for sgn in (-1, 1):
        y0, y1 = sgn * 2400, sgn * 5200
        lo, hi = min(y0, y1), max(y0, y1)
        k.box(gx - 520, gx + 520, lo, hi, 0, 60, STONE_DARK)
        k.box(gx - 480, gx + 480, lo, hi, 650, 760, STONE)
        k.box(gx - 500, gx + 500, lo - 20, hi + 20, 760, 800, "#6f8a80")  # roof
        y = lo + 150
        while y < hi:
            for cx in (gx - 420, gx + 420):
                k.cyl(cx, y, 60, 650, 70, STONE)
            y += 300
        k.box(gx - 300, gx + 300, lo + 100, hi - 100, 60, 640, "#d7c6b2")  # back wall
        for hx in range(-400, 401, 200):  # hedges
            k.sph(gx - 640, sgn * 2800 + hx * 4, 60, 220, 220, 120, rng.choice(LEAF), rough=0.95)


def build_linden():
    k = kit("linden")
    x0, x1 = 5400, 23900
    k.box(x0, x1, -1500, 1500, 0, 3, GRAVEL, rough=0.95)
    for s in (-1, 1):
        k.box(x0, x1, min(s * 1500, s * 2900), max(s * 1500, s * 2900), 0, 2, ASPHALT, rough=0.7)
        k.box(x0, x1, min(s * 2900, s * 3750), max(s * 2900, s * 3750), 0, 14, SIDEWALK, rough=0.9)
        k.box(x0, x1, min(s * 1460, s * 1500), max(s * 1460, s * 1500), 0, 16, STONE_DARK)
        for x in range(x0 + 200, x1, 900):
            k.box(x, x + 360, s * 2200 - 8, s * 2200 + 8, 2, 3, "#e6e1d8")
        for x in range(x0 + 500, x1 - 300, 900):
            for ty in (700, 1300):
                tree(k, x + rng.uniform(-60, 60), s * ty + rng.uniform(-40, 40), rng.uniform(1.15, 1.35))
        for x in range(x0 + 950, x1, 1800):
            lamp(k, x, s * 1000, 420)
        building_row(k, x0 + 300, x1 - 100, s * 3750, -s, floors=(4, 6), seed=20 + s)
    for i in range(10):
        s = rng.choice((-1, 1))
        car(k, rng.uniform(x0 + 800, x1 - 800), s * rng.choice((1850, 2550)), 0 if s > 0 else 180,
            rng.choice(["#c0392b", "#2c3e50", "#ecf0f1", "#7f8c8d", "#d4ac0d", "#1f6f8b"]))
    for x in range(x0 + 1200, x1, 4000):
        bench(k, x, -350, 0)
        bench(k, x + 1800, 350, 180)


def build_museum_island():
    k = kit("museum")
    # Kupfergraben (Spree arm) under the Schlossbrücke.
    k.box(24000, 25400, -40000, 60000, -260, -200, WATER, rough=0.06)
    k.box(23900, 24000, -40000, 60000, -260, 0, STONE_DARK)
    k.box(25400, 25500, -40000, 60000, -260, 0, STONE_DARK)
    k.box(23900, 25500, -3750, 3750, -80, 2, "#9a8f86")  # bridge deck
    k.box(23900, 25500, -1500, 1500, 2, 4, GRAVEL)
    for s in (-1, 1):
        k.box(23900, 25500, s * 3750 - 60, s * 3750 + 60, 2, 110, STONE)
        for i, fx in enumerate((24100, 24500, 24900, 25300)):
            figure(k, fx, s * 3600, 110, "#f4efe8")
    # Lustgarten lawn, Granitschale, Altes Museum.
    k.box(25500, 29000, -9500, -3750, 0, 4, GRASS[0], rough=0.95)
    k.box(25500, 29000, -6800, -6400, 4, 6, GRAVEL)
    k.box(27100, 27400, -9500, -3750, 4, 6, GRAVEL)
    k.cyl(27250, -6600, 6, 160, 140, STONE_DARK)
    k.cyl(27250, -6600, 160, 260, 690, "#b7aea6", rough=0.3)
    f = Frame(k, 29200, -9600, 180)
    f.box(0, 3900, 0, 2400, 0, 1650, STONE)
    f.box(-20, 3920, -20, 2400, 1650, 1760, STONE_DARK)
    f.box(600, 3300, 600, 1800, 1760, 2300, STONE)  # rotunda block
    for i in range(18):
        f.cyl(200 + i * 206, -160, 120, 1500, 110, STONE)
    f.box(100, 3800, -320, 0, 0, 120, STONE_DARK)
    f.box(100, 3800, -300, 0, 1500, 1650, STONE)
    # Berliner Dom
    dx0, dx1, dy0, dy1 = 29200, 34600, -10600, -4300
    cx, cy = (dx0 + dx1) / 2, (dy0 + dy1) / 2
    domst, domst2 = "#d6cbb9", "#bfb19c"
    k.box(dx0, dx1, dy0, dy1, 0, 2700, domst)
    k.box(dx0 - 30, dx1 + 30, dy0 - 30, dy1 + 30, 2700, 2840, domst2)
    k.box(dx0 - 40, dx1 + 40, dy0 - 40, dy1 + 40, 0, 300, domst2)
    for x in range(int(dx0) + 400, int(dx1), 600):  # arched windows south face
        k.box(x - 120, x + 120, dy1, dy1 + 14, 700, 1700, WINDOW, rough=0.2)
        k.sph(x, dy1 + 6, 1700, 240, 20, 240, WINDOW, rough=0.2)
        k.box(x - 150, x + 150, dy1, dy1 + 30, 1950, 2500, domst2)
    for y in range(int(dy0) + 500, int(dy1), 700):  # west face
        k.box(dx0 - 14, dx0, y - 120, y + 120, 700, 1700, WINDOW, rough=0.2)
        k.sph(dx0 - 6, y, 1700, 20, 240, 240, WINDOW, rough=0.2)
    # West portico with six columns and a pediment (faces Lustgarten).
    k.box(dx0 - 700, dx0, cy - 1500, cy + 1500, 0, 160, domst2)
    for i in range(6):
        y = cy - 1250 + i * 500
        k.cyl(dx0 - 520, y, 160, 2250, 150, domst)
    k.box(dx0 - 700, dx0, cy - 1550, cy + 1550, 2250, 2500, domst)
    k.add("cube", dx0 - 360, cy, 2500, 680, 2200, 2200, domst, roll=45, rough=0.85)  # pediment (diamond, half hidden)
    k.box(dx0 - 720, dx0 + 20, cy - 1600, cy + 1600, 2280, 2500, domst2)
    # Central drum and dome
    k.cyl(cx, cy, 2840, 3900, 3000, domst)
    for i in range(16):
        a = i * math.pi / 8
        k.cyl(cx + math.cos(a) * 1520, cy + math.sin(a) * 1520, 2840, 3800, 130, domst2)
        k.box(cx + math.cos(a) * 1505 - 70, cx + math.cos(a) * 1505 + 70, cy + math.sin(a) * 1505 - 70,
              cy + math.sin(a) * 1505 + 70, 3100, 3600, WINDOW, rough=0.2)
    k.cyl(cx, cy, 3900, 4000, 3150, domst2)
    k.sph(cx, cy, 4000, 3000, 3000, 3500, COPPER, rough=0.45)
    for i in range(12):  # ribs
        a = i * math.pi / 6
        k.add("cube", cx + math.cos(a) * 1150, cy + math.sin(a) * 1150, 4900, 60, 60, 1500, "#d8c9a0",
              yaw=math.degrees(a), pitch=-38, rough=0.5)
    k.cyl(cx, cy, 5700, 6200, 450, domst)
    k.sph(cx, cy, 6250, 520, 520, 520, COPPER, rough=0.45)
    k.cyl(cx, cy, 6450, 6800, 60, "#d8b45a", em=0.3, rough=0.3)
    k.box(cx - 90, cx + 90, cy - 12, cy + 12, 6680, 6710, "#d8b45a", em=0.3)
    # Corner towers
    for tx in (dx0 + 450, dx1 - 450):
        for ty in (dy0 + 450, dy1 - 450):
            k.box(tx - 450, tx + 450, ty - 450, ty + 450, 0, 3700, domst)
            k.box(tx - 480, tx + 480, ty - 480, ty + 480, 3700, 3800, domst2)
            k.cyl(tx, ty, 3800, 4300, 700, domst)
            k.sph(tx, ty, 4300, 800, 800, 1000, COPPER, rough=0.45)
            k.cyl(tx, ty, 4700, 5100, 60, "#d8b45a", em=0.3)
    # Humboldt Forum (south side)
    f = Frame(k, 33200, 3750, 180)
    f.box(0, 7600, 0, 6000, 0, 2600, "#dcb38c")
    f.box(-20, 7620, -30, 6000, 2600, 2720, STONE)
    for fl in range(4):
        for c in range(26):
            x = 240 + c * 290
            z = 300 + fl * 560
            f.box(x - 70, x + 70, -10, 0, z, z + 300, WINDOW, rough=0.2)
            f.box(x - 95, x + 95, -16, 0, z + 300, z + 330, STONE)
    f.box(3300, 4300, -160, 0, 0, 2720, "#e6c39b")
    for i in range(4):
        f.cyl(3400 + i * 270, -180, 0, 2400, 110, STONE)
    f.cyl(3800, 3000, 2720, 3400, 1500, STONE)
    f.sph(3800, 3000, 3400, 1600, 1600, 1900, COPPER, rough=0.45)
    f.cyl(3800, 3000, 4250, 4600, 260, STONE)
    f.cyl(3800, 3000, 4600, 4900, 50, "#d8b45a", em=0.3)
    # Second Spree arm and the Liebknecht bridge.
    k.box(34900, 36200, -40000, 60000, -260, -200, WATER, rough=0.06)
    k.box(34800, 34900, -40000, 60000, -260, 0, STONE_DARK)
    k.box(36200, 36300, -40000, 60000, -260, 0, STONE_DARK)
    k.box(34800, 36300, -3000, 3000, -80, 2, "#9a8f86")
    for s in (-1, 1):
        k.box(34800, 36300, s * 3000 - 40, s * 3000 + 40, 2, 100, LAMP)
    # Road from the island to Alexanderplatz.
    k.box(25500, 34800, -3750, 3750, 0, 2, ASPHALT, rough=0.7)
    k.box(25500, 34800, -900, 900, 2, 4, GRAVEL)
    for x in range(26000, 34500, 1500):
        lamp(k, x, -1100, 420)
        lamp(k, x, 1100, 420)


def build_tv_tower():
    k = kit("tvtower")
    tx, ty = 43200, 9800
    concrete = "#e2ddd6"
    # Pavilion with folded roof.
    for i in range(6):
        a = i * math.pi / 3
        k.add("cube", tx + math.cos(a) * 1500, ty + math.sin(a) * 1500, 450, 1700, 1100, 900, "#cfcac2",
              yaw=math.degrees(a) + 90)
        k.add("cube", tx + math.cos(a) * 1500, ty + math.sin(a) * 1500, 950, 1800, 1300, 120, "#efeae4",
              yaw=math.degrees(a) + 90, pitch=8)
    # Tapering shaft.
    z, dia = 0, 3200
    for i in range(20):
        nz = z + 1050
        k.cyl(tx, ty, z, nz, dia, concrete, rough=0.6)
        z, dia = nz, max(950, dia - 120)
    # The sphere.
    k.sph(tx, ty, 21200, 3300, 3300, 3200, "#c3c7cf", rough=0.3)
    k.cyl(tx, ty, 20700, 21300, 3360, "#565c66", rough=0.15, em=0.25)
    for i in range(24):  # facets
        a = i * math.pi / 12
        k.add("cube", tx + math.cos(a) * 1560, ty + math.sin(a) * 1560, 21900, 40, 40, 1300, "#a7adb6",
              yaw=math.degrees(a), roll=0, pitch=0)
    # Upper shaft and antenna.
    k.cyl(tx, ty, 22800, 25500, 800, concrete)
    for i in range(10):
        col = "#d64535" if i % 2 == 0 else "#f3f0ea"
        k.cyl(tx, ty, 25500 + i * 1100, 26600 + i * 1100, 260 - i * 12, col, rough=0.4)
    k.sph(tx, ty, 36700, 60, 60, 60, "#ff4a3a", em=8.0)


def build_alex():
    k = kit("alex")
    ax0, ax1 = 44200, 53000
    k.box(ax0, ax1, -10000, 2300, -2, 2, "#b9b2a8", rough=0.9)
    for x in range(ax0, ax1, 600):
        k.box(x, x + 8, -10000, 2300, 2, 3, "#a49c92")
    for y in range(-10000, 2300, 600):
        k.box(ax0, ax1, y, y + 8, 2, 3, "#a49c92")
    # Weltzeituhr
    wx, wy = 47400, -3600
    k.cyl(wx, wy, 0, 60, 900, STONE_DARK)
    k.cyl(wx, wy, 60, 300, 80, "#8b8f97", rough=0.3)
    k.cyl(wx, wy, 300, 560, 600, "#d9d4c7", rough=0.4)
    k.cyl(wx, wy, 330, 530, 620, "#2c3e57", rough=0.2, em=0.15)
    k.cyl(wx, wy, 560, 600, 660, "#8b8f97", rough=0.3)
    k.cyl(wx, wy, 600, 800, 20, "#8b8f97")
    for i in range(6):
        a = i * math.pi / 3
        k.add("cyl", wx, wy, 840, 300, 300, 8, "#c9a84c", pitch=60, yaw=math.degrees(a), rough=0.3, em=0.2)
    for i in range(9):
        a = i * math.pi * 2 / 9
        k.sph(wx + math.cos(a) * 140, wy + math.sin(a) * 140, 840 + math.sin(a * 2) * 90, 50, 50, 50, "#c9a84c", rough=0.3)
    # Brunnen der Völkerfreundschaft
    bx, by = 50200, -3800
    for i, (d, h) in enumerate(((1700, 60), (1300, 140), (900, 230), (500, 330))):
        k.cyl(bx, by, 0, h, d, "#c97b5a" if i % 2 else "#d7c7b5")
        k.cyl(bx, by, h - 6, h + 4, d - 80, WATER, rough=0.06)
    # Galeria department store with its honeycomb facade.
    f = Frame(k, ax0 + 200, -6500, 0)
    f.box(0, 4600, -3200, 0, 0, 2800, "#e8e2d8")
    for row in range(8):
        for c in range(17):
            x = 150 + c * 260 + (row % 2) * 130
            f.box(x - 100, x + 100, -8, 0, 500 + row * 280, 700 + row * 280, "#c9c1b5")
    f.box(0, 4600, -10, 0, 0, 420, WINDOW_LIT, em=0.8, rough=0.15)
    # Park Inn tower
    px, py = 50200, -8800
    k.box(px, px + 3200, py - 1400, py, 0, 12500, "#e6e3df")
    for fl in range(36):
        z = 600 + fl * 330
        k.box(px + 40, px + 3160, py, py + 12, z, z + 170, WINDOW_LIT if rng.random() < 0.15 else "#56606e",
              rough=0.15, em=1.2 if rng.random() < 0.08 else 0.0)
    k.box(px - 20, px + 3220, py - 1420, py + 20, 12500, 12700, "#bdb8b1")
    k.box(px - 2000, px + 5200, py - 2400, py + 200, 0, 1400, "#d4cec6")
    # Haus des Lehrers frieze block and other slabs (east and north)
    building_row(k, 53200, 60000, -3500, +1, floors=(8, 11), style="modern", depth=1800, seed=41, widths=(3000, 4500))
    # Tram-like benches and lamps, flower beds.
    for x in range(ax0 + 600, ax1, 1600):
        lamp(k, x, -1600, 520)
        lamp(k, x, -6000, 520)
    for i in range(10):
        bench(k, rng.uniform(ax0 + 400, ax1 - 400), rng.uniform(-7000, -1500), rng.choice((0, 90, 180)))


def build_kls_and_park():
    k = kit("kls")
    x0, x1 = 36300, 44200
    k.box(x0, x1, -3600, 2600, 0, 2, ASPHALT, rough=0.7)
    k.box(x0, x1, -1700, -500, 2, 4, GRAVEL)
    for x in range(x0 + 200, x1, 900):
        k.box(x, x + 360, 1000, 1016, 2, 3, "#e6e1d8")
    for x in range(x0 + 600, x1, 1500):
        lamp(k, x, -1800, 480)
    building_row(k, x0 + 200, x1 - 200, -3600, +1, floors=(7, 9), style="modern", depth=1500, seed=31,
                 widths=(2500, 3800), lit=0.22)
    # Rathausforum park with the TV tower and the Marienkirche.
    k.box(x0, 46000, 2600, 10500, 0, 4, GRASS[1], rough=0.95)
    for i in range(55):
        x, y = rng.uniform(x0 + 300, 45500), rng.uniform(3600, 10000)
        if math.hypot(x - 43200, y - 6800) > 2600:
            tree(k, x, y, rng.uniform(0.9, 1.3))
    k.box(37000, 45000, 5600, 6000, 4, 6, GRAVEL)
    # Marienkirche: brick nave and a green spire.
    mx, my = 38400, 3800
    k.box(mx, mx + 3200, my, my + 1500, 0, 1500, BRICK[0])
    k.add("cube", mx + 1600, my + 750, 1500, 3200, 1060, 1060, "#6d5f5c", roll=45)
    k.box(mx - 700, mx, my + 300, my + 1200, 0, 3300, BRICK[1])
    k.cone(mx - 350, my + 750, 3300, 5800, 800, COPPER, rough=0.45)
    k.cyl(mx - 350, my + 750, 5800, 6200, 30, "#d8b45a", em=0.3)
    for x in range(int(mx) + 300, int(mx) + 3100, 450):
        k.box(x - 90, x + 90, my - 12, my, 300, 1200, WINDOW_LIT, rough=0.2, em=0.8)
    # Neptunbrunnen
    k.cyl(39800, 8600, 4, 70, 1500, STONE_DARK)
    k.cyl(39800, 8600, 4, 76, 1400, WATER, rough=0.06)
    k.cyl(39800, 8600, 76, 300, 260, "#7f8f73", rough=0.4)
    k.sph(39800, 8600, 380, 160, 160, 220, "#7f8f73", rough=0.4)
    # Rotes Rathaus, facing the park.
    f = Frame(k, 37400, 10600, 0)
    f.box(0, 5600, 0, 3000, 0, 2400, BRICK[2])
    f.box(-20, 5620, -20, 3000, 2400, 2500, "#7c3d30")
    for fl in range(3):
        for c in range(16):
            x = 200 + c * 340
            lit = rng.random() < 0.4
            f.box(x - 80, x + 80, -10, 0, 400 + fl * 650, 750 + fl * 650, WINDOW_LIT if lit else WINDOW, rough=0.2,
                  em=1.2 if lit else 0.0)
    f.box(2300, 3300, 600, 1600, 2500, 6200, BRICK[2])
    f.box(2250, 3350, 550, 1650, 6200, 6400, "#7c3d30")
    f.cyl(2800, 1100, 6400, 7000, 500, COPPER, rough=0.45)
    f.cyl(2800, 1100, 7000, 7300, 40, "#d8b45a", em=0.3)
    wx, wy = f.p(2800, 590)
    k.add("cyl", wx, wy, 5400, 420, 420, 14, "#f6efe2", em=1.2, roll=90)  # clock face


def build_station(k, x0, x1, track_y, roof_col="#9ec2d6"):
    """An elevated station along X: brick hall, platform on the north side, glass barrel roof."""
    y0, y1 = track_y - 1000, track_y + 1100
    k.box(x0, x1, y0, y1, 0, 880, BRICK[0])
    for x in range(int(x0) + 350, int(x1) - 200, 700):
        for yy, sgn in ((y0, -1), (y1, 1)):
            k.box(x - 220, x + 220, yy - 14 if sgn < 0 else yy, yy if sgn < 0 else yy + 14, 0, 620, "#3b2f2c")
            k.add("cyl", x, yy + sgn * 4, 620, 440, 16, 440, "#3b2f2c", roll=90)
    k.box(x0 - 30, x1 + 30, y0 - 30, y1 + 30, 880, 900, "#7a3e30")
    k.box(x0, x1, track_y - 760, track_y - 300, 900, PLATFORM_Z, "#b9b2a8")
    k.box(x0, x1, track_y - 320, track_y - 300, PLATFORM_Z, PLATFORM_Z + 2, "#e8d24a", em=0.2)
    for x in range(int(x0) + 400, int(x1), 900):
        k.cyl(x, track_y - 530, PLATFORM_Z, PLATFORM_Z + 300, 22, LAMP)
        k.box(x - 120, x + 120, track_y - 545, track_y - 515, PLATFORM_Z + 220, PLATFORM_Z + 280, "#ffe2a8", em=2.0)
    for x in range(int(x0) + 100, int(x1), 1200):
        for yy in (y0 + 80, y1 - 80):
            k.cyl(x, yy, 900, 1600, 40, "#55606b", rough=0.4)
    k.box(x0, x1, y0 + 40, y1 - 40, 1600, 1640, "#55606b", rough=0.4)
    k.add("cube", (x0 + x1) / 2, track_y + 50, 1640, x1 - x0, 1200, 1200, roof_col, roll=45, rough=0.08, em=0.05)


def on_river(y):
    return RIVER_Y0 - 200 < y < RIVER_Y1 + 200


def build_viaduct():
    k = kit("viaduct")
    pts = TRAIN_PTS
    for i in range(len(pts) - 1):
        (xa, ya, _), (xb, yb, _) = pts[i], pts[i + 1]
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        L = math.hypot(xb - xa, yb - ya) + 4
        yaw = math.degrees(math.atan2(yb - ya, xb - xa))
        in_station = 44400 < mx < 49300 and my < 4500
        on_oberbaum = abs(mx - OBERBAUM_X) < 600 and RIVER_Y0 - 400 < my < RIVER_Y1 + 400
        in_warschau = abs(mx - OBERBAUM_X) < 600 and my < 12300
        if not (in_station or in_warschau):
            deck_col = "#6f5b55" if on_river(my) and not on_oberbaum else BRICK[i % 2]
            k.add("cube", mx, my, 760, L, 700, 280, deck_col, yaw=yaw)
            k.add("cube", mx, my, 905, L, 740, 10, "#7a3e30" if not on_river(my) else "#4d4a4d", yaw=yaw)
        nx, ny = -(yb - ya) / L, (xb - xa) / L
        for off in (-60, 60):
            k.add("cube", mx + nx * off, my + ny * off, RAIL_Z - 6, L, 9, 12, "#8e8f93", rough=0.25, yaw=yaw)
        k.add("cube", mx, my, RAIL_Z - 14, L, 220, 6, "#5b524c", yaw=yaw)
        near_wall = 11500 < my < 13800
        if i % 6 == 0 and not (in_station or in_warschau or on_oberbaum or near_wall):
            col = "#5d5e63" if on_river(my) else BRICK[2]
            k.add("cube", mx, my, 300 if not on_river(my) else 300, 240, 700, 620, col, yaw=yaw)
            if not on_river(my):  # arch soffit between piers, a dark recess
                k.add("cube", mx + (xb - xa) * 1.5 / L * 0, my, 560, L * 0.2, 702, 80, "#3b2f2c", yaw=yaw)
        if i % 12 == 0 and not in_station:
            for side in (-1, 1):  # BVG lamp masts
                k.cyl(mx + nx * side * 330, my + ny * side * 330, 910, 1350, 16, LAMP)
                k.box(mx + nx * side * 330 - 20, mx + nx * side * 330 + 20, my + ny * side * 330 - 20,
                      my + ny * side * 330 + 20, 1350, 1390, GLOW, em=2.5)
    build_station(k, 44400, 49300, TRACK_Y)
    stairs(k, 46200, 46600, -400, 2250, 0, PLATFORM_Z, "#a8a199", steps=26)
    k.box(46150, 46650, 2250, 2450, 880, PLATFORM_Z, "#a8a199")
    # The U-Bahn sign at the foot of the stairs.
    k.box(46660, 46700, -460, -380, 0, 330, LAMP)
    k.box(46600, 46760, -500, -340, 330, 490, "#1f5fa8", em=1.5)


def build_spree_and_kreuzberg():
    k = kit("kreuzberg")
    r = random.Random(77)
    # The Spree with stone embankments.
    k.box(36300, 140000, RIVER_Y0, RIVER_Y1, -10, 1, WATER, rough=0.05)
    for y in (RIVER_Y0, RIVER_Y1):
        k.box(36300, 140000, y - 60, y + 60, 0, 70, STONE_DARK)
    k.box(36300, 140000, RIVER_Y1 + 60, RIVER_Y1 + 700, 0, 8, GRASS[0], rough=0.95)
    # The U-Bahn bridge over the Spree: steel spans on stone piers in the water.
    for y in range(int(RIVER_Y0) + 1300, int(RIVER_Y1), 2600):
        k.box(57000, 57800, y - 250, y + 250, -10, 620, "#9a8f86")
    # Kreuzberg: the line runs on its brick viaduct down the middle of a wide street.
    k.box(56000, 79000, 23000, 32000, 0, 2, ASPHALT, rough=0.7)
    for s, yf in ((+1, 24400), (-1, 30800)):
        k.box(56000, 79000, min(yf, yf - s * 900), max(yf, yf - s * 900), 0, 14, SIDEWALK)
        building_row(k, 58500, 78500, yf, s, floors=(4, 6), seed=60 + s, depth=1500,
                     palette=["#e7c3a5", "#d9a58e", "#f0d3b3", "#c99f8a", "#e2b9a0", "#b9a48e"], lit=0.25)
        for x in range(59000, 78500, 1500):
            tree(k, x + r.uniform(-200, 200), yf - s * 1300, r.uniform(1.0, 1.25))
    build_station(k, 66400, 70400, 27650, roof_col="#a9c4d4")
    # Warschauer Straße: platform on the west side of the track, canopy, stairs down to the wall.
    sx0, sx1 = OBERBAUM_X - 400, OBERBAUM_X + 400
    k.box(sx0 - 600, sx1, 6600, 12300, 0, 880, BRICK[0])
    k.box(sx0 - 600, sx0, 6600, 12300, 880, PLATFORM_Z, "#b9b2a8")
    k.box(sx0 - 20, sx0, 6600, 12300, PLATFORM_Z, PLATFORM_Z + 2, "#e8d24a", em=0.2)
    k.box(sx0, sx1, 6600, 12300, 880, 900, "#7a3e30")
    for y in range(6900, 12300, 800):
        k.cyl(sx0 - 300, y, PLATFORM_Z, PLATFORM_Z + 420, 26, LAMP)
    k.box(sx0 - 700, sx1 + 100, 6600, 12300, PLATFORM_Z + 420, PLATFORM_Z + 450, "#3d6b8a")
    stairs_x(k, 79450, 77500, 10800, 11200, PLATFORM_Z, 0, "#a8a199", steps=24)
    # Rail yard, footbridge, RAW sheds and Oberbaum City east of the station.
    k.box(81000, 92000, 2000, 9000, 0, 3, "#6d625a", rough=0.95)
    for t in range(6):
        y = 2600 + t * 1100
        for off in (-60, 60):
            k.box(81000, 92000, y + off - 5, y + off + 5, 3, 15, "#8e8f93", rough=0.25)
    k.box(84000, 84400, 1800, 9200, 900, 960, "#55606b")
    for y in (1900, 9100):
        k.box(84050, 84350, y - 100, y + 100, 0, 900, "#55606b")
    for i in range(4):
        x = 86500 + i * 1500
        k.box(x, x + 1200, -2600, 1200, 0, 700, BRICK[i % 3])
        k.add("cube", x + 600, -700, 700, 1200, 2700, 2700, "#5e4a44", roll=45)
    k.box(84500, 89500, 9600, 12800, 0, 2600, "#b25e45")
    for fl in range(5):
        for c in range(14):
            k.box(84600 + c * 350, 84800 + c * 350, 9590, 9600, 300 + fl * 450, 620 + fl * 450, WINDOW_LIT if r.random() < 0.3 else WINDOW,
                  rough=0.2, em=1.0 if r.random() < 0.3 else 0.0)
    k.box(87000, 88200, 10200, 11800, 2600, 5200, "#8fb3c9", rough=0.1, em=0.05)
    # Friedrichshain blocks north of the river along the route.
    building_row(k, 50500, 76000, 10000, -1, floors=(5, 8), style="modern", seed=71, depth=1500, widths=(2600, 4200),
                 lit=0.25)


def stairs_x(kit_, x_top, x_bottom, y0, y1, z_top, z_bottom, col, steps=22):
    """Stairs running along X, from x_top (z_top) down to x_bottom (z_bottom)."""
    dx = (x_bottom - x_top) / steps
    dz = (z_bottom - z_top) / steps
    for i in range(steps):
        xa, xb = x_top + i * dx, x_top + (i + 1) * dx
        kit_.box(min(xa, xb), max(xa, xb), y0, y1, 0, z_top + (i + 1) * dz, col)


def build_oberbaum():
    k = kit("oberbaum")
    bx0, bx1 = OBERBAUM_X - 1000, OBERBAUM_X + 1000
    brick = "#a5573f"
    y0, y1 = RIVER_Y0 - 300, RIVER_Y1 + 300
    k.box(bx0, bx1, y0, y1, 380, 600, brick)  # road deck
    k.box(bx0 + 60, bx1 - 60, y0, y1, 600, 610, ASPHALT)
    for y in range(int(RIVER_Y0) + 900, int(RIVER_Y1), 1800):
        k.box(bx0 - 40, bx1 + 40, y - 260, y + 260, -10, 380, brick)
        k.add("cyl", OBERBAUM_X, y + 900, 300, 1300, 2080, 160, "#7b3a2a", pitch=0, roll=90, yaw=90)
    # The U-Bahn runs on the upper deck under a brick arcade on the west side.
    k.box(OBERBAUM_X - 420, OBERBAUM_X + 420, y0, y1, 600, 900, brick)
    for y in range(int(y0), int(y1), 420):
        for xx in (OBERBAUM_X - 470, OBERBAUM_X + 370):
            k.box(xx, xx + 100, y, y + 140, 900, 1450, brick)
        k.add("cyl", OBERBAUM_X - 420, y + 280, 1360, 20, 280, 280, "#7b3a2a", roll=90, yaw=0)
    for ty in ((RIVER_Y0 + RIVER_Y1) / 2 - 900, (RIVER_Y0 + RIVER_Y1) / 2 + 900):
        for tx in (bx0 + 250, bx1 - 250):
            k.box(tx - 250, tx + 250, ty - 300, ty + 300, 600, 3600, brick)
            for z in (1700, 2400, 3000):
                k.box(tx - 252, tx + 252, ty - 80, ty + 80, z, z + 380, WINDOW, rough=0.2)
            k.box(tx - 280, tx + 280, ty - 330, ty + 330, 3600, 3700, "#7b3a2a")
            k.cone(tx, ty, 3700, 5200, 620, COPPER, rough=0.45)
    # Molecule Man, three aluminium figures meeting in the river.
    mx, my = OBERBAUM_X + 4500, (RIVER_Y0 + RIVER_Y1) / 2
    for i in range(3):
        a = i * 2 * math.pi / 3
        fx, fy = mx + math.cos(a) * 520, my + math.sin(a) * 520
        yaw = math.degrees(a) + 90
        lean = 8
        k.add("cube", fx, fy, 1400, 520, 60, 1300, "#c9ccd1", yaw=yaw, roll=lean, rough=0.25)
        k.add("cyl", fx - math.cos(a) * 80, fy - math.sin(a) * 80, 2250, 300, 300, 60, "#c9ccd1", yaw=yaw, pitch=90, rough=0.25)
        for leg in (-1, 1):
            lx, ly = fx + math.cos(a + math.pi / 2) * leg * 160, fy + math.sin(a + math.pi / 2) * leg * 160
            k.add("cube", lx, ly, 380, 160, 60, 800, "#c9ccd1", yaw=yaw, roll=leg * 6, rough=0.25)
        k.add("cube", fx, fy, 1600, 900, 60, 120, "#c9ccd1", yaw=yaw, roll=lean, rough=0.25)  # arms
        for h in range(5):  # the holes, as dark discs
            k.add("cyl", fx + math.cos(a) * 31, fy + math.sin(a) * 31, 900 + h * 230, 90, 90, 4, "#3f454c",
                  yaw=yaw, pitch=90, rough=0.5)
    # Eastern Comfort hostel boat moored on the north bank.
    bx, by = OBERBAUM_X - 3200, RIVER_Y0 + 450
    k.box(bx - 1500, bx + 1500, by - 300, by + 300, -40, 160, "#f2f2ee", rough=0.4)
    k.box(bx - 1500, bx + 1500, by - 305, by + 305, 40, 90, "#2c5f8a", rough=0.4)
    k.box(bx - 1200, bx + 1100, by - 250, by + 250, 160, 420, "#f7f4ec", rough=0.5)
    for x in range(int(bx) - 1100, int(bx) + 1000, 260):
        k.box(x, x + 160, by - 252, by + 252, 230, 360, WINDOW_LIT, em=1.2, rough=0.2)
    k.box(bx - 1200, bx + 1100, by - 270, by + 270, 420, 450, "#2c5f8a")


def build_gallery():
    k = kit("gallery")
    # Mühlenstraße: road, wide pavement in setts and slabs, then the wall, then the river bank.
    k.box(GALLERY_X0 - 2500, GALLERY_X1 + 3000, 10200, 11900, 0, 2, ASPHALT, rough=0.7)
    for x in range(GALLERY_X0 - 2400, GALLERY_X1 + 3000, 900):
        k.box(x, x + 360, 11050 - 8, 11050 + 8, 2, 3, "#e6e1d8")
    k.box(GALLERY_X0 - 2500, GALLERY_X1 + 3000, 11900, WALL_Y, 0, 12, SIDEWALK)
    x = GALLERY_X0 - 2500
    while x < GALLERY_X1 + 3000:  # slab joints
        k.box(x, x + 6, 11900, WALL_Y, 12, 13, "#8f877f")
        x += 300
    k.box(GALLERY_X0 - 2500, GALLERY_X1 + 3000, WALL_Y + 40, RIVER_Y0 - 60, 0, 8, GRASS[2], rough=0.95)
    for x in range(GALLERY_X0 - 2000, GALLERY_X1 + 2500, 2200):
        lamp(k, x, 12000, 480)
    for x in range(GALLERY_X0 - 1500, GALLERY_X1 + 1500, 1700):
        tree(k, x + rng.uniform(-200, 200), 13700, rng.uniform(1.0, 1.3))
    concrete = "#dcd8d0"
    x = GALLERY_X0
    while x < GALLERY_X1:
        k.box(x + 1, x + 119, WALL_Y, WALL_Y + 40, 12, 372, concrete)
        x += 120
    k.add("cyl", (GALLERY_X0 + GALLERY_X1) / 2, WALL_Y + 20, 382, 52, 52, GALLERY_X1 - GALLERY_X0, concrete, pitch=90)
    murals = []
    y = WALL_Y - 1
    for i, p in enumerate(CONTENT["projects"]):
        mx1 = GALLERY_X1 - 450 - i * MURAL_STEP
        mx0 = mx1 - 1500
        pal = p["palette"]
        r = random.Random(1000 + i)
        k.box(mx0, mx1, y - 1, y, 20, 368, pal[0], rough=0.7)
        for _ in range(9):
            d = r.uniform(120, 420)
            k.add("cyl", r.uniform(mx0 + 100, mx1 - 100), y - 2.5, r.uniform(80, 320), d, d, 2, r.choice(pal[1:]),
                  roll=90, rough=0.6)
        for _ in range(6):
            w = r.uniform(300, 900)
            cx = r.uniform(mx0 + w / 2, mx1 - w / 2)
            k.add("cube", cx, y - 4, r.uniform(60, 330), w, 2, r.uniform(16, 40), r.choice(pal[1:]),
                  pitch=r.uniform(-25, 25), rough=0.6)
        for _ in range(4):
            s = r.uniform(80, 200)
            k.add("cube", r.uniform(mx0 + 150, mx1 - 150), y - 5, r.uniform(90, 300), s, 2, s, r.choice(pal[1:]),
                  pitch=45, rough=0.6)
        k.box(mx0 + 150, mx1 - 150, y - 8, y - 6, 205, 345, "#1d1b22", rough=0.6)
        murals.append(((mx0 + mx1) / 2, y - 12, p))
    # Contact mural after the last project.
    cx1 = GALLERY_X1 - 450 - 12 * MURAL_STEP
    k.box(cx1 - 1500, cx1, y - 1, y, 20, 368, "#1d1b22", rough=0.6)
    k.box(cx1 - 1450, cx1 - 50, y - 3, y - 2, 30, 50, "#d8b45a", em=0.6)
    contact = ((cx1 - 750), y - 12)
    # Tags on the panels between murals.
    for i in range(len(CONTENT["projects"])):
        gx1 = GALLERY_X1 - 450 - i * MURAL_STEP + 350
        r = random.Random(500 + i)
        for _ in range(10):
            k.add("cube", r.uniform(gx1 - 320, gx1 - 30), y - 1.5, r.uniform(60, 220), r.uniform(40, 160), 2,
                  r.uniform(8, 18), r.choice(["#e84a5f", "#2a363b", "#99b898", "#feceab", "#355c7d"]),
                  pitch=r.uniform(-40, 40), rough=0.6)
    return murals, contact


def build_sky():
    k = kit("clouds", shadow=False)
    r = random.Random(5)
    for _ in range(46):
        cx, cy, cz = r.uniform(-30000, 140000), r.uniform(-45000, 60000), r.uniform(16000, 32000)
        s = r.uniform(1.0, 2.6)
        col = r.choice(["#f6c9a8", "#f3b8a2", "#f8d7b8", "#eeb39c"])
        for _ in range(r.randint(3, 6)):
            k.sph(cx + r.uniform(-1800, 1800) * s, cy + r.uniform(-700, 700) * s, cz + r.uniform(-200, 300),
                  r.uniform(1400, 2600) * s, r.uniform(900, 1500) * s, r.uniform(350, 650) * s, col, em=0.35, rough=1.0)
    k.sph(70000, -60000, 42000, 3200, 3200, 3200, "#e9eef8", em=2.5, rough=1.0)  # the moon
    k2 = kit("skyline", shadow=False)
    for _ in range(140):
        side = r.choice(("n", "s", "e", "w"))
        if side in ("n", "s"):
            x, y = r.uniform(-30000, 150000), (-38000 if side == "n" else 58000) + r.uniform(-4000, 4000)
        else:
            x, y = (-28000 if side == "w" else 140000) + r.uniform(-3000, 3000), r.uniform(-40000, 60000)
        w, d, h = r.uniform(1500, 5000), r.uniform(1500, 5000), r.uniform(1500, 7000)
        k2.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, 0, h, r.choice(["#c8a7a0", "#b9a3a6", "#d1b2a4"]))


# ------------------------------------------------------------------------------------------------------------------
# Unreal: material, level, actors

MAT_PATH = "/Game/Berlin/M_Berlin"
MAP_PATH = "/Game/Berlin/Journey"
mel = unreal.MaterialEditingLibrary


def make_material():
    if unreal.EditorAssetLibrary.does_asset_exist(MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(MAT_PATH)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    m = tools.create_asset("M_Berlin", "/Game/Berlin", unreal.Material, unreal.MaterialFactoryNew())

    def cd(i, default, y):
        e = mel.create_material_expression(m, unreal.MaterialExpressionPerInstanceCustomData, -700, y)
        e.set_editor_property("data_index", i)
        e.set_editor_property("const_default_value", default)
        return e

    r, g, b = cd(0, 0.8, -200), cd(1, 0.8, -100), cd(2, 0.8, 0)
    rough, emis = cd(3, 0.85, 120), cd(4, 0.0, 240)
    rg = mel.create_material_expression(m, unreal.MaterialExpressionAppendVector, -450, -150)
    mel.connect_material_expressions(r, "", rg, "A")
    mel.connect_material_expressions(g, "", rg, "B")
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionAppendVector, -300, -100)
    mel.connect_material_expressions(rg, "", rgb, "A")
    mel.connect_material_expressions(b, "", rgb, "B")
    mel.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, 200)
    mel.connect_material_expressions(rgb, "", mul, "A")
    mel.connect_material_expressions(emis, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    spec = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -150, 60)
    spec.set_editor_property("r", 0.35)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m


def make_sky():
    path = "/Game/Berlin/M_Sky"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    m = tools.create_asset("M_Sky", "/Game/Berlin", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("is_sky", True)
    m.set_editor_property("two_sided", True)
    lum = mel.create_material_expression(m, unreal.MaterialExpressionSkyAtmosphereViewLuminance, -400, 0)
    mel.connect_material_property(lum, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    a = spawn(unreal.StaticMeshActor, (40000, 10000, 0), (0, 0, 0), "SkySphere")
    c = a.static_mesh_component
    c.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Sphere"))
    c.set_material(0, m)
    c.set_cast_shadow(False)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    a.set_actor_scale3d(unreal.Vector(6000.0, 6000.0, 6000.0))


def vec(x, y, z):
    return unreal.Vector(float(x), float(y), float(z))


def spawn(cls, loc=(0, 0, 0), rot=(0, 0, 0), label=None):
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(cls, vec(*loc), unreal.Rotator(rot[2], rot[0], rot[1]))
    if label:
        a.set_actor_label(label)
    return a


def text_actor(text, loc, yaw, size, color, align=unreal.HorizTextAligment.EHTA_CENTER):
    a = spawn(unreal.TextRenderActor, loc, (0, yaw, 0))
    c = a.text_render
    c.set_text(text)
    c.set_world_size(size)
    c.set_text_render_color(color)
    c.set_horizontal_alignment(align)
    c.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
    c.set_text_material(unreal.load_asset("/Engine/EngineMaterials/DefaultTextMaterialOpaque"))
    c.set_font(unreal.load_asset("/Engine/EngineFonts/RobotoDistanceField"))
    c.set_cast_shadow(False)
    return a


def train_car():
    """A yellow BVG small-profile U-Bahn car, 13 m long, floor 90 cm above the rails."""
    k = Kit("train_car")
    L, W = 1300, 236
    yellow, dark = "#f2c230", "#2a2d33"
    h0 = 90
    k.box(-L / 2, L / 2, -W / 2, W / 2, h0, h0 + 270, yellow, rough=0.35)
    k.add("cyl", 0, 0, h0 + 270, 60, W, L - 20, "#d7d9dc", pitch=90, rough=0.5)
    k.box(-L / 2, L / 2, -W / 2 - 1, W / 2 + 1, h0 + 140, h0 + 235, dark, rough=0.08, em=0.0)
    for s in (-1, 1):
        y = s * (W / 2 + 1.5)
        for x in range(-560, 561, 160):
            k.box(x - 62, x + 62, min(y, y + s * 2), max(y, y + s * 2), h0 + 150, h0 + 228, "#ffe1a6", rough=0.1, em=1.4)
        for dx in (-330, 330):
            k.box(dx - 55, dx + 55, min(y, y + s * 3), max(y, y + s * 3), h0 + 10, h0 + 238, "#e0aa1f", rough=0.35)
    for end in (-1, 1):
        x = end * (L / 2 + 1)
        k.box(min(x, x + end * 2), max(x, x + end * 2), -80, 80, h0 + 150, h0 + 235, dark, rough=0.08)
        for ly in (-80, 80):
            k.box(min(x, x + end * 3), max(x, x + end * 3), ly - 16, ly + 16, h0 + 30, h0 + 56, "#fff4d6", em=5.0)
    for bx in (-430, 430):
        k.box(bx - 150, bx + 150, -100, 100, 15, h0, "#24262b")
        for wx in (-90, 90):
            for wy in (-98, 98):
                k.add("cyl", bx + wx, wy, 40, 70, 70, 16, "#3a3c42", roll=90)
    return k.write()


def configure_lighting():
    sun = spawn(unreal.DirectionalLight, (0, 0, 3000), (192, -7, 0), "Sun")
    lc = sun.light_component
    lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("atmosphere_sun_light", True)
    lc.set_editor_property("intensity", 6.0)
    lc.set_editor_property("light_color", unreal.Color(r=255, g=176, b=120, a=255))
    lc.set_editor_property("dynamic_shadow_distance_movable_light", 9000.0)
    lc.set_editor_property("dynamic_shadow_cascades", 3)
    lc.set_editor_property("cascade_distribution_exponent", 2.4)
    spawn(unreal.SkyAtmosphere, (0, 0, 0), (0, 0, 0), "SkyAtmosphere")
    sky = spawn(unreal.SkyLight, (0, 0, 2000), (0, 0, 0), "SkyLight")
    sc = sky.light_component
    sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("real_time_capture", True)
    sc.set_editor_property("intensity", 1.0)
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, -200), (0, 0, 0), "Fog")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.0022)
    fc.set_editor_property("fog_height_falloff", 0.05)
    fc.set_editor_property("start_distance", 4000.0)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.7, 0.38, 0.3, 1.0))
    pp = spawn(unreal.PostProcessVolume, (0, 0, 0), (0, 0, 0), "PostProcess")
    pp.set_editor_property("unbound", True)
    s = pp.settings
    for prop, val in (("override_bloom_intensity", True), ("bloom_intensity", 0.8),
                      ("override_vignette_intensity", True), ("vignette_intensity", 0.35),
                      ("override_color_saturation", True), ("color_saturation", unreal.Vector4(1.12, 1.08, 1.04, 1.0)),
                      ("override_color_contrast", True), ("color_contrast", unreal.Vector4(1.08, 1.08, 1.08, 1.0)),
                      ("override_auto_exposure_bias", True), ("auto_exposure_bias", -0.5)):
        try:
            s.set_editor_property(prop, val)
        except Exception as e:  # property names drift between versions; keep building
            unreal.log_warning(f"post process {prop}: {e}")
    pp.set_editor_property("settings", s)


NIGHT, DAWN, DAY, SUNSET = 0, 1, 2, 3


def journey_stage(point, mode, speed, offset, look, time_of_day, blend=2500.0):
    st = unreal.JourneyStage()
    st.set_editor_property("start_point", point)
    st.set_editor_property("mode", mode)
    st.set_editor_property("speed_scale", speed)
    st.set_editor_property("camera_offset", vec(*offset))
    st.set_editor_property("look_ahead", look)
    st.set_editor_property("time_of_day", time_of_day)
    st.set_editor_property("light_blend", blend)
    return st


def label(point, title, subtitle=""):
    lb = unreal.JourneyLabel()
    lb.set_editor_property("at_point", point)
    lb.set_editor_property("title", title)
    lb.set_editor_property("subtitle", subtitle)
    return lb


def main():
    unreal.log("BERLIN BUILD start")
    make_material()
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)

    build_ground()
    build_pariser()
    build_gate()
    build_linden()
    build_museum_island()
    build_kls_and_park()
    build_tv_tower()
    build_alex()
    build_viaduct()
    build_spree_and_kreuzberg()
    build_oberbaum()
    murals, contact = build_gallery()
    build_sky()

    total = 0
    for name, k in kits.items():
        path = k.write()
        a = spawn(unreal.BerlinKit, (0, 0, 0), (0, 0, 0), "Kit_" + name)
        a.set_editor_property("cast_shadow", k.shadow)
        ok = a.load_pieces_from_json(path)
        total += len(k.rows)
        unreal.log(f"BERLIN kit {name}: {len(k.rows)} pieces, loaded={ok}")

    C = CONTENT
    white = unreal.Color(r=255, g=250, b=240, a=255)
    gold = unreal.Color(r=255, g=214, b=160, a=255)
    # Murals: project title and tag, verbatim.
    for (mx, my, p) in murals:
        text_actor(p["title"], (mx, my, 300), -90, 64, white)
        text_actor(p["tag"], (mx, my, 240), -90, 30, gold)
    text_actor(C["contact"]["title"], (contact[0], contact[1], 290), -90, 70, gold)
    text_actor(C["name"], (contact[0], contact[1], 210), -90, 40, white)
    # Street banner: three lines, one behind the other, facing the oncoming scooter.
    for i, line in enumerate(("Come", "Along On", "My Skill Ride")):
        bx = 8600 + i * 700
        k = Kit(f"banner_{i}")
        k.box(bx - 4, bx + 4, -1300, 1300, 560, 760, "#7a1f2b", rough=0.6)
        for s in (-1, 1):
            k.cyl(bx, s * 1350, 0, 800, 18, LAMP)
        a = spawn(unreal.BerlinKit, (0, 0, 0), (0, 0, 0), f"Kit_banner_{i}")
        a.load_pieces_from_json(k.write())
        text_actor(line, (bx - 8, 0, 660), 180, 90, gold)
    # Train banner over the platform.
    for i, line in enumerate(("My", "Career", "Journey")):
        text_actor(line, (48600 + i * 260, TRACK_Y - 300 + i * 0, PLATFORM_Z + 700 - i * 120), 180, 70, gold)
    # Station boards.
    text_actor(C["places"]["alex"], (46800, TRACK_Y - 520, PLATFORM_Z + 250), 180, 40, white)
    text_actor(C["places"]["warschauer"], (OBERBAUM_X - 700, 8000, PLATFORM_Z + 350), 90, 42, white)

    # Route and stages.
    path_actor = spawn(unreal.JourneyPath, (0, 0, 0), (0, 0, 0), "JourneyPath")
    path_actor.set_points([vec(*p) for p in DENSE])
    path_actor.set_editor_property("header_name", C["name"])
    path_actor.set_editor_property("header_role", C["role"])
    M = unreal.JourneyMode
    path_actor.set_editor_property("stages", [
        journey_stage(NAMED["start"], M.WALK, 1.0, (720, 0, 300), 1100, SUNSET),
        journey_stage(NAMED["scooter"], M.SCOOTER, 3.2, (760, 0, 300), 1600, NIGHT, 3000),
        journey_stage(NAMED["alexwalk"], M.WALK, 1.0, (620, -200, 300), 800, NIGHT),
        journey_stage(NAMED["train"], M.TRAIN, 5.0, (1300, -280, 820), 2400, DAWN, 5000),
        journey_stage(NAMED["warschau"], M.WALK, 1.4, (700, 520, 300), 1100, DAY, 4000),
    ])
    labels = [
        label(NAMED["start"], C["intro"]["title"], C["intro"]["subtitle"]),
        label(NAMED["gate"], C["places"]["gate"]),
        label(NAMED["scooter"], C["skill_banner"]),
    ]
    s0, s1 = SCOOTER_RANGE
    for i, sk in enumerate(C["skills"]):
        labels.append(label(s0 + int((s1 - s0) * (i + 1) / (len(C["skills"]) + 1.3)), sk["title"], sk["subtitle"]))
    labels.append(label(NAMED["alex"], C["places"]["alex"]))
    labels.append(label(NAMED["train"], C["career_banner"]))
    for i, c in enumerate(C["career"]):
        labels.append(label(NAMED[f"c{i}"], c["title"], c["subtitle"]))
    labels.append(label(NAMED["gallery"], C["places"]["gallery"]))
    for i, p in enumerate(C["projects"]):
        labels.append(label(NAMED[f"p{i}"], p["title"], f'{p["company"]} · {p["tag"]}\n{p["subtitle"]}'))
    labels.append(label(NAMED["contact"], C["contact"]["title"], C["contact"]["subtitle"]))
    labels.sort(key=lambda lb: lb.get_editor_property("at_point"))
    path_actor.set_editor_property("labels", labels)

    train = spawn(unreal.JourneyTrain, (48300, TRACK_Y, RAIL_Z), (0, 0, 0), "UBahn")
    train.set_editor_property("num_cars", 4)
    train.set_editor_property("car_length", 1300.0)
    train.set_editor_property("car_gap", 50.0)
    train.load_car_from_json(train_car())

    crowds = [
        ((-2000, 0, 0), (4500, 4200, 0), 34, False),
        ((15000, 0, 4), (8500, 500, 0), 14, True),
        ((27200, -6600, 4), (1500, 2500, 0), 8, False),
        ((48500, -4500, 2), (3800, 2800, 0), 26, False),
        ((64000, 11550, 14), (11000, 200, 0), 22, True),
        ((42000, 5800, 4), (3500, 200, 0), 8, True),
        ((67000, 25000, 14), (8000, 200, 0), 14, True),
    ]
    for i, (loc, ext, count, along) in enumerate(crowds):
        c = spawn(unreal.BerlinCrowd, loc, (0, 0, 0), f"Crowd_{i}")
        c.set_editor_property("extent", vec(*ext))
        c.set_editor_property("count", count)
        c.set_editor_property("seed", 100 + i)
        c.set_editor_property("use_preferred_yaw", along)

    configure_lighting()
    make_sky()
    spawn(unreal.PlayerStart, (-3600, 0, 100), (0, 0, 0), "PlayerStart")

    ok = unreal.EditorLoadingAndSavingUtils.save_map(unreal.EditorLevelLibrary.get_editor_world(), MAP_PATH)
    unreal.log(f"BERLIN BUILD done: {total} pieces in {len(kits)} kits, route {len(DENSE)} points, saved={ok}")


main()
