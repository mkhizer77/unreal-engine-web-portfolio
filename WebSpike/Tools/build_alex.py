"""
The end of the ride: past the Spree the avenue curves gently to the right and runs straight at the Fernsehturm.
Before the tower it opens into a square with a Christmas market around a tall lit tree; the tower stands at the
far end of the square on the avenue's axis, with the station on its viaduct across the view behind it.

Called from build_street.py. Two frames are used:

  - street coordinates (x, y): x is the distance along the avenue's centre line, as everywhere west of the bend,
    and y the offset to the right of it. along(x, y) gives the world position and the heading there;
  - the square's frame (u, v): origin at the end of the curve, u along the last straight, v to its right. Meshes
    built in it are placed at END with yaw THETA.
"""
import math
import random

import unreal

import build_city as bc

BEND_X = 62000.0                       # the curve starts here (street x); west of it the avenue runs along world +X
THETA = 22.0                           # how far it turns to the right, in degrees
TOWER = (104000.0, 15000.0)            # keep in step with TV_TOWER_POS in build_gate_scene.py
_t = math.radians(THETA)
# The radius that puts the tower on the last straight's axis.
RADIUS = ((TOWER[0] - BEND_X) * math.sin(_t) - TOWER[1] * math.cos(_t)) / (1.0 - math.cos(_t))
ARC = RADIUS * _t
END = (BEND_X + RADIUS * math.sin(_t), RADIUS * (1.0 - math.cos(_t)))      # where the curve ends, in the world
DIR = (math.cos(_t), math.sin(_t))
U_TOWER = (TOWER[0] - END[0]) * DIR[0] + (TOWER[1] - END[1]) * DIR[1]      # the tower, along the last straight
U_CROSS = 18600.0                      # the street and its centre path end here, at a road across
ROAD = 2600.0                          # that road, kerb to kerb with its pavements
U_SQUARE = U_CROSS + ROAD              # the square begins on the road's far side
X_CROSS = BEND_X + ARC + U_CROSS       # the street's end, as a street x
SQUARE_HALF = 9600.0                   # the square's fronts stand this far either side of the axis
U_TREE = 29500.0                       # the Christmas tree, on the axis
U_STATION = U_TOWER + 3400.0           # the viaduct's near edge
U_STOP = U_SQUARE + 2000.0                       # where the ride ends, in the market's alley

WOOD, GLOW, ROOF, BULB, RED, CREAM, FIR, DARK, WARM, PINE = range(10)      # the market's slots
GS = unreal.GeometryScript_Primitives


def along(x, y=0.0):
    """Street coordinates to the world: (world x, world y, heading in degrees)."""
    s = x - BEND_X
    if s <= 0.0:
        px, py, h = x, 0.0, 0.0
    elif s < ARC:
        a = s / RADIUS
        px, py, h = BEND_X + RADIUS * math.sin(a), RADIUS * (1.0 - math.cos(a)), a
    else:
        px, py, h = END[0] + (s - ARC) * DIR[0], END[1] + (s - ARC) * DIR[1], _t
    return px - y * math.sin(h), py + y * math.cos(h), math.degrees(h)


def world(u, v=0.0):
    """The square's frame to the world."""
    return END[0] + u * DIR[0] - v * DIR[1], END[1] + u * DIR[1] + v * DIR[0]


def route_points():
    """The camera path's points from the bend to the end of the ride, and the indices (within this list) where the
    last straight begins, where the square is reached, and where the last look begins."""
    pts = [along(BEND_X + s)[:2] for s in (1500.0, 4000.0, 6800.0, ARC)]
    straight = len(pts) - 1
    pts += [world(u) for u in (4000.0, 8000.0, 12000.0, 15500.0, U_CROSS - 600.0)]
    square = len(pts) - 1
    pts += [world(u) for u in (U_SQUARE, U_STOP - 1000.0, U_STOP)]
    return pts, straight, square, len(pts) - 2


def _roll_down():
    """The sign of roll that tips a part's +Y edge down."""
    t = unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(roll=30.0, pitch=0.0, yaw=0.0), unreal.Vector(1, 1, 1))
    return 1.0 if unreal.MathLibrary.transform_direction(t, unreal.Vector(0, 1, 0)).z < 0 else -1.0


def strips(c, x0, x1):
    """The road from street x0 to x1, following the curve: slush lanes, pavements and kerbs, each as quads between
    samples of the centre line, so nothing overlaps on the bend."""
    lanes, walks, kerbs = c.Mesh(), c.Mesh(), c.Mesh()
    xs = [x0]
    while xs[-1] < x1:
        step = 450.0 if BEND_X - 1.0 <= xs[-1] < BEND_X + ARC else 4500.0
        nxt = min(xs[-1] + step, x1)
        if xs[-1] < BEND_X + ARC < nxt:
            nxt = BEND_X + ARC
        xs.append(nxt)

    def strip(m, ya, yb, z0, z1):
        for a, b in zip(xs, xs[1:]):
            q = [along(a, ya)[:2], along(b, ya)[:2], along(b, yb)[:2], along(a, yb)[:2]]
            for order in (q, q[::-1]):                                        # both windings: one faces up
                m.extrude(order, 0, 0, z0, z1 - z0)
    for sgn in (-1, 1):
        strip(lanes, sgn * 1000, sgn * 3600, -5, 1.2)
        strip(walks, sgn * 3600, sgn * 5200, -5, 9)
        strip(kerbs, sgn * 3582, sgn * 3618, -5, 12)
        strip(kerbs, sgn * 985, sgn * 1015, -5, 12)
    return lanes, walks, kerbs


def bend_houses(c, st, mats):
    """Houses round the curve, each its own mesh so its windows keep their lit pattern, set corner to corner on
    the chord of the building line. Returns, for each side, the street x at which the row ends."""
    ends = {}
    for side in (-1, 1):
        r = random.Random(300 + side)
        x = 60900.0                                                           # just past the Spree
        i, last = 0, -1
        while x < BEND_X + ARC - 300.0:
            bays = r.choice((5, 6, 6, 7))
            W = bays * st.BAY
            ax, ay, _ = along(x, side * st.FACE_Y)
            lo, hi = x, x + 2.0 * W
            for _k in range(40):                                              # the far corner, W along the chord
                mid = (lo + hi) / 2
                bx, by, _ = along(mid, side * st.FACE_Y)
                if math.hypot(bx - ax, by - ay) < W:
                    lo = mid
                else:
                    hi = mid
            bx, by, _ = along(hi, side * st.FACE_Y)
            m = c.Mesh()
            f = bc.Face(m, "y", 0.0, -side)
            wi = r.choice([w for w in range(st.WALLS) if w != last])
            last = wi
            st.house(m, f, side, 0.0, bays, r.choice((4, 5, 5, 6)), st.STYLES[r.randrange(len(st.STYLES))], wi, r)
            name = f"SM_BendHouse_{'N' if side < 0 else 'S'}{i}"
            c.place(m.save(name, uv_box=300.0, angle=40.0), mats, (ax, ay, 0.0), yaw=math.degrees(math.atan2(by - ay, bx - ax)),
                    label=name)
            x = hi
            i += 1
        ends[side] = x
    return ends


def rows(c, st, ends):
    """The houses of the last straight and round the square, in the square's frame: (name, Mesh) for each."""
    out = []
    for side in (-1, 1):
        r = random.Random(500 + side)
        u_start = math.floor((ends[side] - BEND_X - ARC) / st.BAY) * st.BAY
        for tag, face, u0, u1 in (("Last", st.FACE_Y, u_start, U_CROSS - st.DEPTH),
                                   ("Square", SQUARE_HALF, U_SQUARE + st.DEPTH, U_STATION)):
            m = c.Mesh()
            f = bc.Face(m, "y", side * face, -side)
            u, last, in_row = u0, -1, 0
            while u1 - u >= 4 * st.BAY:
                bays = min(r.choice((5, 6, 6, 7, 8)), int((u1 - u) // st.BAY))
                wi = r.choice([w for w in range(st.WALLS) if w != last])
                last = wi
                floors = r.choice((5, 5, 6)) if tag == "Square" else r.choice((4, 5, 5, 5, 6))
                u += st.house(m, f, side, u, bays, floors, st.STYLES[r.randrange(len(st.STYLES))], wi, r)
                in_row += 1
                if tag == "Last" and in_row >= 6:
                    u += 3 * st.BAY                                           # a side street
                    in_row = 0
            out.append((f"SM_{tag}Row_{'N' if side < 0 else 'S'}", m))
    return out


def beam(m, p0, p1, t, mat=0, w=None):
    """A straight member of section w x t from point p0 to p1."""
    d = unreal.Vector(p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    rot = unreal.MathLibrary.make_rot_from_z(d)
    m.obox((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2, w or t, t, d.length() * 1.01, mat=mat,
           yaw=rot.yaw, pitch=rot.pitch, roll=rot.roll)


def mix(p0, p1, f):
    return tuple(a + (b - a) * f for a, b in zip(p0, p1))


def prism_x(m, x_lo, length, pts, mat=0):
    """Extrude a (y, z) outline along +X from x_lo. Both windings, so the outward copy is always drawn."""
    rot = unreal.Rotator(roll=90.0, pitch=0.0, yaw=90.0)
    probe = unreal.Transform(unreal.Vector(0, 0, 0), rot, unreal.Vector(1, 1, 1))
    td = unreal.MathLibrary.transform_direction
    sy = 1.0 if td(probe, unreal.Vector(1, 0, 0)).y > 0 else -1.0
    sz = 1.0 if td(probe, unreal.Vector(0, 1, 0)).z > 0 else -1.0
    ex = td(probe, unreal.Vector(0, 0, 1)).x
    t = unreal.Transform(unreal.Vector(x_lo if ex > 0 else x_lo + length, 0, 0), rot, unreal.Vector(1, 1, 1))
    for order in (pts, pts[::-1]):
        GS.append_simple_extrude_polygon(m.m, m.opts(mat), t, [unreal.Vector2D(py * sy, pz * sz) for py, pz in order], length)


def string_of_lights(m, p0, p1, sag, n, wire, bulb, r=6.5):
    """Bulbs hanging from a wire strung from p0 to p1, sagging in between."""
    pts = [(*mix(p0, p1, j / n)[:2], mix(p0, p1, j / n)[2] - sag * math.sin(math.pi * j / n)) for j in range(n + 1)]
    for a, b in zip(pts, pts[1:]):
        beam(m, a, b, 2.4, mat=wire)
    for x, y, z in pts[1:-1]:
        m.obox(x, y, z - 6, 3.2, 3.2, 9, mat=wire)
        m.sphere(x, y, z - 15, r, mat=bulb, phi=4, theta=6)


def _pitch_up():
    """The sign of pitch that lifts a part's +X end."""
    t = unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=30.0, yaw=0.0), unreal.Vector(1, 1, 1))
    return 1.0 if unreal.MathLibrary.transform_direction(t, unreal.Vector(1, 0, 0)).z > 0 else -1.0


class Frame:
    """Parts placed in a stall's own frame (x along its length, +y toward the customer), turned yaw degrees about (cx, cy).
    roll > 0 tips a part's +y edge down, pitch > 0 lifts its +x end."""

    def __init__(self, m, cx, cy, yaw, down, up):
        self.m, self.cx, self.cy, self.yaw, self.down, self.up = m, cx, cy, yaw, down, up
        self.ca, self.sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def at(self, lx, ly):
        return self.cx + lx * self.ca - ly * self.sa, self.cy + lx * self.sa + ly * self.ca

    def box(self, lx, ly, z, sx, sy, sz, mat, roll=0.0, pitch=0.0):
        x, y = self.at(lx, ly)
        self.m.obox(x, y, z, sx, sy, sz, mat=mat, yaw=self.yaw, roll=roll * self.down, pitch=pitch * self.up)

    def ball(self, lx, ly, z, r, mat, s=(1, 1, 1)):
        x, y = self.at(lx, ly)
        self.m.sphere(x, y, z, r, mat=mat, s=s, phi=4, theta=6, yaw=self.yaw)

    def cyl(self, lx, ly, z0, r, h, mat, steps=10):
        x, y = self.at(lx, ly)
        self.m.cyl(x, y, z0, r, h, steps=steps, mat=mat)

    def cone(self, lx, ly, z0, r0, r1, h, mat, steps=10):
        x, y = self.at(lx, ly)
        self.m.cone(x, y, z0, r0, r1, h, steps=steps, mat=mat)

    def axle(self, lx, ly, z, r, h, mat, steps=10):
        """A cylinder lying along +y from ly."""
        x, y = self.at(lx, ly)
        self.m.cyl(x, y, z, r, h, steps=steps, mat=mat, yaw=self.yaw, roll=90.0 * self.down)


def stripes(f, x0, x1, n, ly, z, sy, roll, first=0):
    """A striped cloth: n red and cream bands from x0 to x1."""
    w = (x1 - x0) / n
    for k in range(n):
        f.box(x0 + (k + 0.5) * w, ly, z, w + 0.5, sy, 6, RED if (k + first) % 2 == 0 else CREAM, roll=roll)


def hut(m, cx, cy, yaw, down, up, kind):
    """A wooden market hut, its open counter toward local +y: a lit, boarded room with back-lit shelves and hanging
    lamps, a planked counter, a striped awning over the customers, a snowed gable roof with a signboard, and the
    wares of its trade (kind 0 .. 3)."""
    f = Frame(m, cx, cy, yaw, down, up)
    B = f.box
    B(0, -256, 7, 800, 510, 14, WOOD)                                          # the floor
    B(0, -492, 142, 760, 16, 256, PINE)                                        # back and side walls of pine boards laid flat
    for k in range(9):
        B(0, -501, 28 + k * 28, 762, 3, 3, DARK)
    for lx in (-372, 372):
        out = 1 if lx > 0 else -1
        B(lx, -256, 142, 16, 488, 256, PINE)
        for k in range(9):
            B(lx + out * 9, -256, 28 + k * 28, 3, 490, 3, DARK)
        B(lx * 0.975, -256, 170, 3, 460, 190, WARM)                            # the room's lining, warm in the lamplight
        # A lit window with shutters in each end wall.
        B(lx + out * 9, -256, 168, 5, 104, 88, WOOD)
        B(lx + out * 11, -256, 168, 4, 88, 72, GLOW)
        B(lx + out * 13, -256, 168, 3, 5, 72, WOOD)
        B(lx + out * 13, -256, 168, 3, 88, 5, WOOD)
        B(lx + out * 10, -256, 118, 12, 116, 6, WOOD)
        for sy in (-74, 74):
            B(lx + out * 10, -256 + sy, 168, 4, 40, 88, RED)
            B(lx + out * 12, -256 + sy, 168, 3, 30, 5, DARK)
        for ly in (-492, -20):                                                 # corner posts
            B(lx, ly, 135, 24, 24, 270, WOOD)
    B(0, -481, 170, 728, 3, 190, WARM)
    B(0, -256, 263, 728, 460, 3, WARM)
    # The back: a door with a lamp over it, a small lit window, crates stacked by the wall.
    B(-210, -502, 108, 96, 5, 204, WOOD)
    B(-210, -505, 108, 82, 3, 190, PINE)
    for z in (60, 150):
        B(-210, -507, z, 82, 3, 6, DARK)
    B(-178, -508, 104, 5, 5, 14, DARK)
    f.ball(-210, -512, 226, 8, BULB)
    B(150, -502, 168, 104, 5, 78, WOOD)
    B(150, -504, 168, 90, 4, 64, GLOW)
    B(150, -506, 168, 4, 3, 64, WOOD)
    B(300, -540, 22, 70, 52, 44, WOOD)
    B(296, -542, 62, 62, 46, 36, PINE)
    B(0, -20, 55, 760, 16, 82, PINE)                                           # the counter's front, planked
    for k in range(12):
        B(-352 + k * 64, -10, 55, 9, 6, 82, DARK)
    B(0, -2, 101, 800, 96, 10, WOOD)                                           # the counter
    B(0, -20, 252, 760, 16, 36, WOOD)                                          # the beam over the opening
    # Back-lit shelves of wares along the back wall, and lamps on cords from the ceiling.
    B(0, -476, 176, 690, 4, 150, GLOW)
    for z in (112, 158, 204):
        B(0, -458, z, 700, 36, 5, WOOD)
        for k in range(14):
            h = 14 + (k * 7 + int(z) + kind * 3) % 4 * 7
            wd = 20 + (k * 5 + kind) % 3 * 9
            if (k + int(z)) % 3 == 0:
                f.cyl(-325 + k * 50, -456, z + 2.5, wd * 0.4, h, (RED, CREAM, FIR, DARK)[(k + kind) % 4], steps=8)
            else:
                B(-325 + k * 50, -456, z + 2.5 + h / 2, wd, 22, h, (WOOD, RED, CREAM, FIR)[(k + kind) % 4])
    for lx in (-230, 0, 230):
        B(lx, -230, 248, 2, 2, 28, DARK)
        f.cone(lx, -230, 222, 16, 4, 14, DARK, steps=8)
        f.ball(lx, -230, 220, 8, BULB)
    # The roof: two slopes to a ridge, boards at the eaves and verges, the gables boarded, and lights along every edge.
    for sgn in (-1, 1):
        B(0, -256 + sgn * 152, 340, 860, 356, 16, ROOF, roll=sgn * 30.0)
        B(0, -256 + sgn * 306, 249, 864, 10, 26, WOOD, roll=sgn * 30.0)
        for lx in (-428, 428):
            B(lx, -256 + sgn * 152, 333, 8, 360, 24, WOOD, roll=sgn * 30.0)
            for k in range(7):
                off = 24 + k * 46
                B(lx, -256 + sgn * off, 414 - 0.577 * off, 3, 3, 10, DARK)
                f.ball(lx, -256 + sgn * off, 404 - 0.577 * off, 7, BULB)
    for k in range(12):                                                        # the back eave
        f.ball(-407 + k * 74, -568, 232, 7, BULB)
    B(0, -256, 418, 866, 30, 14, ROOF)
    for lx in (-372, 372):
        for k in range(8):
            B(lx, -256, 270 + (k + 0.5) * 16.5, 14, 480 * (1 - (k + 0.5) / 8.2), 17, PINE)
        out = 1 if lx > 0 else -1
        for k in range(9):                                                     # a wreath with a bow in the gable
            a = 2 * math.pi * k / 9
            f.ball(lx + out * 10, -256 + 26 * math.cos(a), 318 + 26 * math.sin(a), 11, FIR, s=(0.7, 1, 1))
        B(lx + out * 14, -256, 292, 5, 24, 14, RED)
    # A lit signboard standing on the front slope, a star over it.
    for lx in (-170, 170):
        B(lx, 30, 290, 8, 8, 60, WOOD)
    B(0, 34, 338, 440, 10, 84, WOOD)
    B(0, 40, 338, 416, 4, 64, GLOW)
    for k in range(9):                                                         # lettering
        B(-150 + k * 37.5, 43, 338, 20 + (k * 7) % 3 * 5, 3, 34, DARK if kind % 2 else RED)
    for k in range(9):
        f.ball(-208 + k * 52, 42, 386, 6, BULB)
    f.ball(0, 36, 412, 13, BULB)
    for pitch in (0.0, 45.0, 90.0, 135.0):
        B(0, 36, 412, 54, 5, 7, BULB, pitch=pitch)
    # The hatch, hinged up over the customers on two struts, snow on it; under its edge a cloth valance, a fir
    # garland with bows, and a string of bulbs.
    B(0, 118, 238, 800, 266, 8, PINE, roll=12.0)
    B(0, 118, 245, 808, 272, 7, ROOF, roll=12.0)
    for lx in (-320, -160, 0, 160, 320):
        B(lx, 118, 232, 12, 258, 6, WOOD, roll=12.0)
    for lx in (-392, 392):
        B(lx, 128, 160, 9, 206, 9, WOOD, roll=-32.0)
    w = 80.0
    for k in range(10):
        B(-400 + (k + 0.5) * w, 246, 196 - (k % 2) * 3, w + 0.5, 4, 22 + (k % 2) * 6, CREAM if (k + kind) % 2 == 0 else RED)
    B(0, 250, 214, 800, 18, 18, FIR)
    for k in range(17):
        f.ball(-392 + k * 49, 252 + (k % 2) * 6, 216 + (k % 3) * 4, 13, FIR, s=(1.5, 1, 1))
    for lx in (-300, -100, 100, 300):
        B(lx, 263, 214, 30, 5, 12, RED)
        B(lx, 264, 202, 9, 4, 20, RED)
    for k in range(11):
        f.ball(-390 + k * 78, 258, 194, 7, BULB)
    # The wares.
    top = 106.0
    if kind == 0:                                                              # mulled wine: urns, rows of mugs, barrel tables
        for lx in (-250, 250):
            f.cyl(lx, -8, top, 24, 52, DARK, steps=12)
            f.cone(lx, -8, top + 52, 24, 6, 14, DARK, steps=12)
            f.cyl(lx, 18, top + 12, 3, 5, CREAM, steps=6)
        for k in range(14):
            f.cyl(-170 + k * 26, 18 - (k % 2) * 22, top, 7, 13, RED if k % 3 else CREAM, steps=8)
        for lx in (-260, 240):
            f.cyl(lx, 420, 0, 34, 98, WOOD, steps=12)
            for z in (18, 76):
                f.cyl(lx, 420, z, 35.5, 5, DARK, steps=12)
            f.cyl(lx, 420, 98, 46, 5, WOOD, steps=14)
            for k in range(3):
                f.cyl(lx - 18 + k * 18, 410 + (k % 2) * 22, 103, 5, 11, RED if k else CREAM, steps=8)
    elif kind == 1:                                                            # gingerbread hearts on a rail
        for k in range(13):
            z = 206 - (k % 3) * 22
            B(-312 + k * 52, -6, z + 14, 2, 2, 30, CREAM)
            B(-312 + k * 52, -6, z, 30, 5, 30, RED if k % 2 == 0 else WOOD, pitch=45.0)
            B(-312 + k * 52, -3, z, 14, 3, 4, CREAM)
        for k in range(6):
            B(-250 + k * 100, 10, top + 5, 70, 46, 10, WOOD)
            for j in range(4):
                f.ball(-270 + k * 100 + j * 14, 10, top + 12, 7, (WOOD, RED, CREAM)[(k + j) % 3], s=(1, 1.4, 0.5))
    elif kind == 2:                                                            # paper stars and baubles
        for k in range(6):
            lx, z = -300 + k * 120, 186 - (k % 2) * 14
            B(lx, 196, z + 18, 2, 2, 30, DARK)
            f.ball(lx, 196, z, 17, BULB)
            for pitch in (0.0, 45.0, 90.0, 135.0):
                B(lx, 196, z, 56, 6, 6, BULB, pitch=pitch)
        for k in range(18):
            f.ball(-306 + k * 36, 10 - (k % 2) * 24, top + 9, 9, (RED, BULB, FIR, CREAM)[k % 4])
    else:                                                                      # sweets and roasted almonds in trays
        for k in range(6):
            lx = -290 + k * 116
            B(lx, 4, top + 10, 96, 70, 6, CREAM, roll=14.0)
            for j in range(3):
                f.ball(lx - 28 + j * 28, 4, top + 16, 16, (RED, WOOD, CREAM, FIR)[(k + j) % 4], s=(1, 1.3, 0.6))
        for k in range(5):
            f.cone(-200 + k * 100, -30, top, 4, 14, 34, (CREAM, RED)[k % 2], steps=8)


def cart(m, cx, cy, yaw, down, up, kind):
    """A vendor's wagon, its length along local x and its serving hatch toward local +y: a boarded pine body on four
    spoked wheels with iron tyres, a drawbar, a door with steps at one end, a snowed barrel roof with a signboard
    and a stovepipe, a hatch propped open over a counter, a lit room with shelves of wares (kind 0 chestnuts,
    1 sweets, 2 baubles), bulbs along the eaves, and a chalkboard, crate and sack beside it."""
    f = Frame(m, cx, cy, yaw, down, up)
    B = f.box
    L, W, z0, z1 = 340.0, 170.0, 78.0, 262.0
    hl, hw, zc, h = L / 2, W / 2, (z0 + z1) / 2, z1 - z0
    B(0, 0, z0 - 9, L + 10, W - 40, 10, DARK)                                  # the chassis and the floor
    for sgn in (-1, 1):
        B(0, sgn * 52, z0 - 20, L - 10, 10, 12, WOOD)
    B(0, 0, z0, L + 6, W + 6, 8, WOOD)
    B(0, -hw, zc, L, 8, h, PINE)                                               # the back and end walls, boards laid flat
    for k in range(6):
        B(0, -hw - 5, z0 + 16 + k * 30, L + 2, 3, 3, DARK)
    for lx in (-hl, hl):
        out = 1 if lx > 0 else -1
        B(lx, 0, zc, 8, W, h, PINE)
        for k in range(6):
            B(lx + out * 5, 0, z0 + 16 + k * 30, 3, W + 2, 3, DARK)
        B(lx * 0.96, 0, z0 + 120, 3, W - 16, 150, WARM)                        # the room's lining, warm in the lamplight
        for ly in (-hw, hw):                                                   # corner posts
            B(lx, ly, zc, 13, 13, h + 4, WOOD)
    B(0, -hw + 6, z0 + 120, L - 16, 3, 150, WARM)
    B(0, 0, z1 - 5, L - 16, W - 16, 3, WARM)
    B(hl + 5, 0, z0 + 132, 4, 74, 60, WOOD)                                    # a lit window in the front end
    B(hl + 7, 0, z0 + 132, 3, 62, 48, GLOW)
    B(hl + 9, 0, z0 + 132, 3, 4, 48, WOOD)
    B(-hl - 5, -20, z0 + 88, 4, 72, 168, RED)                                  # the door, its window and handle, and steps
    B(-hl - 7, -20, z0 + 124, 3, 44, 50, GLOW)
    B(-hl - 8, 6, z0 + 84, 4, 4, 14, DARK)
    for k, (dx, z) in enumerate(((30, z0 - 22), (62, z0 - 50))):
        B(-hl - dx, -20, z, 36, 76, 6, WOOD)
    for sy in (-58, 18):
        B(-hl - 46, sy, z0 - 34, 84, 4, 8, DARK, pitch=38.0)
    B(0, hw, z0 + 38, L, 8, 76, PINE)                                          # the front below the hatch, panelled
    for z in (z0 + 8, z0 + 70):
        B(0, hw + 5, z, L + 2, 3, 10, RED)
    for k in range(9):
        B(-hl + 20 + k * 37.5, hw + 5, z0 + 38, 3, 3, 52, DARK)
    B(0, hw, z1 - 13, L, 8, 26, PINE)
    B(0, hw + 12, z0 + 78, L - 6, 78, 6, WOOD)                                 # the counter, on brackets
    for lx in (-120, 0, 120):
        B(lx, hw + 28, z0 + 62, 6, 40, 6, DARK, roll=40.0)
    B(0, hw + 54, z1 - 34, L - 8, 112, 6, PINE, roll=10.0)                     # the hatch, propped open, snow on it
    B(0, hw + 54, z1 - 28, L, 118, 6, ROOF, roll=10.0)
    for lx in (-hl + 10, hl - 10):
        B(lx, hw + 62, z0 + 122, 6, 122, 6, WOOD, roll=-48.0)
    w = (L - 8) / 8
    for k in range(8):                                                         # a cloth valance and bulbs under its edge
        B(-hl + 4 + (k + 0.5) * w, hw + 109, z1 - 56 - (k % 2) * 2, w + 0.5, 4, 16 + (k % 2) * 6, CREAM if (k + kind) % 2 == 0 else RED)
    for k in range(7):
        f.ball(-hl + 20 + k * 50, hw + 113, z1 - 58, 5.5, BULB)
    # The roof: boards bent over hoops, snow on them, the arched ends closed, bulbs along both eaves.
    r, zb = 100.0, z1 - 45.0
    for j in range(7):
        th = math.radians(-63 + j * 21)
        B(0, r * math.sin(th), zb + r * math.cos(th), L + 44, 38, 7, ROOF, roll=math.degrees(th))
        B(0, (r - 6) * math.sin(th), zb + (r - 6) * math.cos(th), L + 36, 36, 5, RED, roll=math.degrees(th))
    for lx in (-hl, hl):
        for k in range(4):
            zz = z1 + 2 + k * 12
            B(lx, 0, zz + 6, 8, 2 * math.sqrt(max((r - 4) ** 2 - (zz + 6 - zb) ** 2, 100.0)), 12, CREAM if k % 2 else RED)
    for sgn in (-1, 1):
        for k in range(8):
            f.ball(-hl + 4 + k * (L - 8) / 7, sgn * (hw + 12), z1 - 4, 5.5, BULB)
    B(0, hw + 8, z1 + 30, 200, 6, 40, WOOD)                                    # the signboard, lit from behind
    B(0, hw + 12, z1 + 30, 186, 3, 30, GLOW)
    for k in range(7):
        B(-66 + k * 22, hw + 14, z1 + 30, 12 + (k * 5) % 3 * 3, 2, 16, DARK if kind % 2 else RED)
    f.cyl(-110, -40, z1 + 30, 7, 70, DARK, steps=8)                            # a stovepipe with a cap
    f.cone(-110, -40, z1 + 100, 14, 3, 10, DARK, steps=8)
    for wx, rad in ((-95.0, 58.0), (108.0, 44.0)):
        for sgn in (-1, 1):
            # A spoked wheel: wooden felloes in an iron tyre, twelve spokes, a hub.
            wy = sgn * (hw + 12.0)
            for k in range(20):
                a = 2 * math.pi * k / 20
                seg = 2 * rad * math.sin(math.pi / 20) * 1.12
                B(wx + math.cos(a) * rad, wy, rad + math.sin(a) * rad, seg, 9, 4, DARK, pitch=math.degrees(a) + 90.0)
                B(wx + math.cos(a) * (rad - 6), wy, rad + math.sin(a) * (rad - 6), seg, 7, 8, WOOD, pitch=math.degrees(a) + 90.0)
            for k in range(6):
                B(wx, wy, rad, 2 * rad - 14, 4, 4, WOOD, pitch=k * 30.0)
            f.axle(wx, wy - 7, rad, 11, 14, DARK, steps=10)
            f.ball(wx, wy + sgn * 8, rad, 6, DARK)
        f.axle(wx, -hw - 14, rad, 5, W + 28, DARK, steps=8)
        B(wx, 0, (rad + z0 - 14) / 2, 10, W - 50, z0 - 14 - rad + 8, DARK)
    B(hl + 78, 0, 46, 170, 9, 9, WOOD, pitch=-14.0)                            # the drawbar, down to its grip
    B(hl + 160, 0, 25, 6, 70, 6, DARK)
    # Inside: a lit back wall with two shelves of wares, a lamp on a cord at each end.
    B(0, -hw + 10, z0 + 150, L - 44, 4, 96, GLOW)
    for z in (z0 + 112, z0 + 156):
        B(0, -hw + 24, z, L - 40, 30, 4, WOOD)
        for k in range(9):
            hh = 14 + (k * 7 + int(z) + kind * 3) % 4 * 6
            if (k + int(z)) % 3 == 0:
                f.cyl(-130 + k * 32.5, -hw + 24, z + 2, 9, hh, (RED, CREAM, FIR, DARK)[(k + kind) % 4], steps=8)
            else:
                B(-130 + k * 32.5, -hw + 24, z + 2 + hh / 2, 20, 18, hh, (WOOD, RED, CREAM, FIR)[(k + kind) % 4])
    for lx in (-90, 90):
        B(lx, 10, z1 - 20, 2, 2, 26, DARK)
        f.cone(lx, 10, z1 - 46, 14, 4, 12, DARK, steps=8)
        f.ball(lx, 10, z1 - 48, 7, BULB)
    top, ys = z0 + 81.0, hw + 16.0
    if kind == 0:                                                              # roast chestnuts: a drum over coals, paper cones
        f.cyl(-95, ys - 12, top, 26, 34, DARK, steps=12)
        f.cyl(-95, ys - 12, top + 34, 23, 3, GLOW, steps=12)
        for k in range(9):
            f.ball(-109 + (k % 3) * 14, ys - 24 + (k // 3) * 12, top + 39, 6, WOOD)
        for k in range(7):
            f.cone(-30 + k * 26, ys + 14 - (k % 2) * 18, top, 3, 9, 22, CREAM, steps=8)
            f.ball(-30 + k * 26, ys + 14 - (k % 2) * 18, top + 23, 6, WOOD)
        B(120, ys, top + 6, 60, 50, 12, WOOD)
    elif kind == 1:                                                            # sweets: jars, heaps on trays, striped sticks
        for k in range(6):
            f.cyl(-140 + k * 30, ys - 20, top, 10, 24, (CREAM, RED)[k % 2], steps=10)
            f.cyl(-140 + k * 30, ys - 20, top + 24, 8, 4, DARK, steps=10)
        for k in range(5):
            B(-130 + k * 52, ys + 16, top + 3, 44, 30, 6, CREAM)
            f.ball(-130 + k * 52, ys + 16, top + 9, 14, (RED, CREAM, FIR, WOOD)[k % 4], s=(1.3, 1, 0.6))
        f.cyl(110, ys - 14, top, 12, 26, CREAM, steps=10)
        for k in range(5):
            B(110 + (k - 2) * 3, ys - 14 + (k - 2) * 3, top + 34, 3, 3, 34, RED if k % 2 else CREAM)
    else:                                                                      # baubles hanging in the hatch, boxed ones below
        B(0, hw - 2, z1 - 30, L - 30, 3, 3, DARK)
        for k in range(12):
            z = z1 - 52 - (k % 3) * 9
            B(-143 + k * 26, hw - 2, z + 12, 1.5, 1.5, 20, DARK)
            f.ball(-143 + k * 26, hw - 2, z, 8, (BULB, RED, BULB, FIR)[k % 4])
        for k in range(5):
            B(-124 + k * 62, ys + 6, top + 5, 50, 40, 10, (RED, CREAM)[k % 2])
            for j in range(3):
                f.ball(-138 + k * 62 + j * 14, ys + 6, top + 13, 7, (BULB, RED, FIR)[(k + j) % 3])
    # Beside it: a chalkboard on legs, a crate and a sack.
    B(-300, 70, 62, 6, 62, 100, DARK, pitch=12.0)
    B(-299, 70, 62, 4, 50, 84, DARK)
    for k in range(4):
        B(-303, 70, 86 - k * 16, 3, 40 - k * 6, 4, CREAM, pitch=12.0)
    B(-280, 70, 50, 5, 56, 100, WOOD, pitch=-10.0)
    B(-295, -100, 22, 62, 46, 44, WOOD)
    for z in (10, 34):
        B(-295, -123, z, 66, 3, 9, DARK)
    for k in range(5):
        f.ball(-315 + k * 10, -106 + (k % 2) * 12, 46, 9, (RED, FIR)[k % 2])
    f.ball(-352, -40, 26, 26, CREAM, s=(1, 0.9, 1.05))
    f.ball(-352, -40, 54, 9, CREAM, s=(1, 1, 0.6))


HUTS = ([(U_SQUARE + 700 + k * 900, -900.0, 0.0) for k in range(5)] + [(U_SQUARE + 700 + k * 900, 900.0, 180.0) for k in range(5)]
        + [(U_SQUARE + 1200 + k * 1150, -3600.0, 0.0) for k in range(5)] + [(U_SQUARE + 1200 + k * 1150, 3600.0, 180.0) for k in range(5)]
        + [(U_TREE + 2400 * math.cos(math.radians(a)), 2400 * math.sin(math.radians(a)), a + 90.0) for a in (48, 90, 132, 228, 270, 312)])
CARTS = [(U_SQUARE + 300, -2100.0, 20.0), (U_SQUARE + 300, 2100.0, 160.0),          # at the square's mouth
         (U_SQUARE + 1150, 470.0, 180.0), (U_SQUARE + 2050, -470.0, 0.0),            # down the alley, hatches to its middle
         (U_SQUARE + 2950, 470.0, 180.0), (U_SQUARE + 3850, -470.0, 0.0),
         (U_SQUARE + 5000, -900.0, 30.0), (U_SQUARE + 5000, 900.0, 150.0)]           # between the alley and the tree


def market(c, down, up):
    """The huts and carts, and the lights hung over them on wires (slots: wood, lit counter, roof, bulbs, red and
    cream cloth, fir, iron, lamplit wood): strings across the alley from ridge to ridge, zigzag strings out to the
    side rows, and strings from the top of the tree down to a ring of masts."""
    m = c.Mesh()
    for i, (u, v, yaw) in enumerate(HUTS):
        hut(m, u, v, yaw, down, up, (i * 3 + i // 5) % 4)
    for i, (u, v, yaw) in enumerate(CARTS):
        cart(m, u, v, yaw, down, up, i % 3)
    u0 = U_SQUARE + 320
    for k in range(11):                                                        # across the alley, ridge to ridge
        u = u0 + k * 436
        string_of_lights(m, (u, -1156, 424), (u, 1156, 424), 95, 26, DARK, BULB)
    for sgn in (-1, 1):                                                        # zigzag from the alley's roofs to the side rows
        posts = [(U_SQUARE + 900 + k * 1150, sgn * 3856) for k in range(5)]
        for k, (pu, pv) in enumerate(posts):
            m.cyl(pu, pv, 410, 7, 150, steps=6, mat=DARK)
            for du in (-520, 520):
                au = min(max(pu + du, u0), u0 + 10 * 436)
                string_of_lights(m, (au, sgn * 1156, 424), (pu, pv, 555), 150, 24, DARK, BULB)
    for k in range(12):                                                        # from the tree's top to a ring of masts
        a = 2 * math.pi * (k + 0.5) / 12
        ex, ey = U_TREE + 2900 * math.cos(a), 2900 * math.sin(a)
        m.cyl(ex, ey, 0, 11, 620, steps=8, mat=DARK)
        m.cyl(ex, ey, 0, 22, 30, steps=8, mat=DARK)
        string_of_lights(m, (U_TREE + 60 * math.cos(a), 60 * math.sin(a), 3330), (ex, ey, 612), 330, 34, DARK, BULB, r=7.5)
        b = 2 * math.pi * (k + 1.5) / 12                                       # and round the ring, mast to mast
        string_of_lights(m, (ex, ey, 600), (U_TREE + 2900 * math.cos(b), 2900 * math.sin(b), 600), 90, 16, DARK, BULB)
    return m


def christmas_tree(c, up):
    """The market's tree, a tall fir: whorls of drooping boughs on a trunk, lower ones heavy and hanging, upper ones
    lifting, each with side sprays; fairy lights and baubles on the boughs, a string of lights and a tinsel garland
    wound round it, a gold star on top, a boarded tub, a low fence and wrapped presents at its foot
    (slots: bark, fir, lights, red, gold and silver baubles, wood, cream)."""
    m = c.Mesh()
    r = random.Random(3)
    H, z_lo, whorls = 3450.0, 360.0, 23
    m.cone(U_TREE, 0, 0, 70, 22, H - 200, steps=10, mat=0)
    m.cone(U_TREE, 0, z_lo - 40, 330, 14, H - z_lo - 60, steps=12, mat=1)       # the dark heart of the tree

    def reach(t):
        return 1080.0 * (1 - t) ** 0.9 + 70.0

    def spray(x, y, z, yaw, pitch, a, b, cc):
        m.sphere(x, y, z, 1.0, mat=1, s=(a, b, cc), phi=4, theta=7, pitch=pitch * up, yaw=yaw)

    for i in range(whorls):
        t = i / (whorls - 1)
        z = z_lo + t * (H - z_lo - 170)
        L = reach(t)
        n = max(5, int(15 - 10 * t))
        droop = 20.0 - 34.0 * t                                                # low boughs hang, high ones lift
        base = r.uniform(0, 2 * math.pi)
        for k in range(n):
            a = base + 2 * math.pi * k / n + r.uniform(-0.16, 0.16)
            lb = L * r.uniform(0.82, 1.08)
            d = math.radians(droop + r.uniform(-6, 6))
            ca, sa = math.cos(a), math.sin(a)

            def at(f, lift=0.0):
                return U_TREE + ca * lb * f * math.cos(d), sa * lb * f * math.cos(d), z - lb * f * math.sin(d) + lift

            spray(*at(0.5), math.degrees(a), -math.degrees(d), lb * 0.56, lb * 0.19 + 22, lb * 0.06 + 13)
            spray(*at(0.92, lb * 0.03), math.degrees(a), -math.degrees(d) + 16, lb * 0.2, lb * 0.09 + 12, lb * 0.04 + 9)
            if t < 0.8:
                for sd in (-1, 1):
                    sx, sy, sz = at(0.6)
                    off = math.radians(math.degrees(a) + sd * 42)
                    spray(sx + math.cos(off) * lb * 0.2, sy + math.sin(off) * lb * 0.2, sz - 8, math.degrees(off),
                          -math.degrees(d) - 4, lb * 0.27, lb * 0.1 + 12, lb * 0.04 + 9)
            for _j in range(3):                                                # fairy lights along the bough
                fx, fy, fz = at(r.uniform(0.35, 1.0), 16)
                m.sphere(fx + r.uniform(-30, 30), fy + r.uniform(-30, 30), fz + r.uniform(0, 14), 6.5, mat=2, phi=3, theta=5)
            if r.random() < 0.7:                                               # a bauble under the tip
                bx, by, bz = at(r.uniform(0.82, 0.98))
                rr = r.uniform(17, 27) * (1 - 0.35 * t)
                m.sphere(bx, by, bz - rr - 14, rr, mat=r.choice((3, 3, 4, 4, 5)), phi=6, theta=9)
                m.cyl(bx, by, bz - 15, 2.5, 8, steps=5, mat=4)
    # A string of lights and a tinsel garland wound round the tree, opposite ways, drooping from bough to bough.
    for turns, sign, mat, step, rad in ((8.5, 1, 2, 62.0, 8.5), (5.5, -1, 4, 46.0, 10.0)):
        s_ = 0.0
        while s_ < 1.0:
            t = s_
            rr = reach(t) * 0.9 * math.cos(math.radians(max(20.0 - 34.0 * t, 0.0))) + 14
            a = sign * turns * 2 * math.pi * t + (0.0 if sign > 0 else 1.3)
            sag = 46 * abs(math.sin(a * 5.5)) * (1 - t) if mat == 4 else 12 * math.sin(a * 9)
            zz = z_lo + t * (H - z_lo - 170) - reach(t) * 0.9 * math.sin(math.radians(max(20.0 - 34.0 * t, 0.0))) + 26 - sag
            m.sphere(U_TREE + rr * math.cos(a), rr * math.sin(a), zz, rad, mat=mat, s=(1, 1, 1 if mat == 2 else 0.75),
                     phi=3, theta=5)
            s_ += step / max(2 * math.pi * rr * turns, 600.0)
    # The star: five points, gold, with a lit boss either side.
    star = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        rad = 150.0 if k % 2 == 0 else 60.0
        star.append((rad * math.cos(a), H + 60 + rad * math.sin(a)))
    prism_x(m, U_TREE - 14, 28, star, mat=4)
    for sgn in (-1, 1):
        m.sphere(U_TREE + sgn * 14, 0, H + 60, 44, mat=2, s=(0.45, 1, 1), phi=5, theta=10)
    m.cyl(U_TREE, 0, H - 110, 7, 60, steps=6, mat=4)
    # At its foot: a boarded tub, a low fence, and presents.
    m.cyl(U_TREE, 0, 0, 230, 130, steps=8, mat=6)
    for z in (14, 104):
        m.cyl(U_TREE, 0, z, 236, 12, steps=8, mat=0)
    m.cyl(U_TREE, 0, 130, 222, 10, steps=8, mat=7)
    ring = [(U_TREE + 860 * math.cos(2 * math.pi * k / 28), 860 * math.sin(2 * math.pi * k / 28)) for k in range(28)]
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        m.cyl(ax, ay, 0, 6, 96, steps=6, mat=6)
        m.sphere(ax, ay, 100, 8, mat=4, phi=4, theta=6)
        for z in (40, 82):
            beam(m, (ax, ay, z), (bx, by, z), 5, mat=6)
        for j in range(1, 5):
            m.sphere(ax + (bx - ax) * j / 5, ay + (by - ay) * j / 5, 88 - 9 * math.sin(math.pi * j / 5), 5, mat=2, phi=3, theta=5)
    for k in range(22):
        a, d = r.uniform(0, 2 * math.pi), r.uniform(300, 760)
        w, dp, h = r.uniform(45, 110), r.uniform(45, 110), r.uniform(35, 90)
        px, py, yw = U_TREE + d * math.cos(a), d * math.sin(a), r.uniform(0, 90)
        paper, ribbon = r.choice(((3, 4), (7, 3), (4, 3), (5, 3), (3, 7)))
        m.obox(px, py, h / 2, w, dp, h, mat=paper, yaw=yw)
        m.obox(px, py, h / 2, w + 2, dp * 0.16, h + 2, mat=ribbon, yaw=yw)
        m.obox(px, py, h / 2, w * 0.16, dp + 2, h + 2, mat=ribbon, yaw=yw)
        m.sphere(px, py, h + 6, 9, mat=ribbon, s=(1.6, 1, 0.7), phi=3, theta=5, yaw=yw)
    return m


def ferris_wheel(c, cx, cy):
    """A big wheel facing the avenue, in three meshes: the fixed part at (cx, cy) (slots: painted steel, bulbs, cabins,
    lit glass, deck, cream, iron, strip lights), which is the lattice A-frames with side stays, the axle, and a
    boarding deck with railings, a lit sign over the gate, a ticket booth and queue rails; the turning part about
    its hub (same slots), which is twin rims laced to inner rings and braced to each other, box spokes with strips
    of light, and the hub with a lit sun; and one round cabin hanging from its pivot (slots: body, trim, lit
    glass, steel, bulbs). Returns (fixed, turning, cabin, hub height, radius, number of cabins)."""
    m, rot, cab = c.Mesh(), c.Mesh(), c.Mesh()
    R = 2300.0
    cz = R + 520.0
    half, hub, n, spokes, cabins, deep = 170.0, 330.0, 40, 20, 20, 240.0
    LED = 7

    def pt(x, a, r):
        return x, math.cos(a) * r, math.sin(a) * r

    def bulb(p, r=10.0):
        rot.sphere(p[0], p[1], p[2], r, mat=1, phi=3, theta=5)

    def led(to, p0, p1, dx, t=10.0):
        """A strip of light along a member, on its face dx out along the axle."""
        beam(to, (p0[0] + dx, p0[1], p0[2]), (p1[0] + dx, p1[1], p1[2]), t, mat=LED)

    for sgn in (-1, 1):
        x = sgn * half
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            beam(rot, pt(x, a0, R), pt(x, a1, R), 46)                          # the rim: a heavy outer tube, an inner one,
            beam(rot, pt(x, a0, R - deep), pt(x, a1, R - deep), 34)            # and the lacing between them
            beam(rot, pt(x, a0, R - deep), pt(x, a0, R), 18)
            beam(rot, pt(x, a0, R - deep) if i % 2 else pt(x, a0, R), pt(x, a1, R) if i % 2 else pt(x, a1, R - deep), 16)
            led(rot, pt(x, a0, R), pt(x, a1, R), sgn * 27)
            for k in range(3):
                bulb(pt(x + sgn * 24, a0 + (a1 - a0) * (k + 0.5) / 3, R - deep), 9.0)
            if sgn > 0:                                                        # the two rims braced to each other
                beam(rot, pt(-half, a0, R), pt(half, a0, R), 22)
                if i % 2:                                                      # (the cabins hang at the even nodes)
                    beam(rot, pt(-half, a0, R - deep), pt(half, a0, R - deep), 16)
        # Box spokes from the hub's flange to the rim, each with a strip of light down its face, tied to the next
        # by two rings and a diagonal rod.
        ends = [(pt(sgn * hub, 2 * math.pi * i / spokes, 190), pt(x, 2 * math.pi * i / spokes, R - deep)) for i in range(spokes)]
        for i, (p0, p1) in enumerate(ends):
            q0, q1 = ends[(i + 1) % spokes]
            beam(rot, p0, p1, 30, w=24)
            led(rot, mix(p0, p1, 0.04), p1, sgn * 20)
            beam(rot, mix(p0, p1, 0.36), mix(q0, q1, 0.36), 16)
            beam(rot, mix(p0, p1, 0.67), mix(q0, q1, 0.67), 18)
            beam(rot, mix(p0, p1, 0.36), mix(q0, q1, 0.67), 9)
        hx = sgn * hub
        rot.sphere(hx, 0, 0, 300, mat=0, s=(0.18, 1, 1), phi=8, theta=24)      # the hub's flange, and on it a lit sun
        rot.sphere(hx + sgn * 52, 0, 0, 150, mat=LED, s=(0.25, 1, 1), phi=6, theta=18)
        for i in range(spokes):
            a = 2 * math.pi * (i + 0.5) / spokes
            beam(rot, pt(hx + sgn * 56, a, 175), pt(hx + sgn * 56, a, 520 if i % 2 == 0 else 370), 16, mat=LED)
        for i in range(24):
            bulb(pt(hx + sgn * 56, 2 * math.pi * i / 24, 268), 12.0)
        # The A-frame: two heavy box legs splayed fore and aft and outward, laced together, with a stay out to the side.
        top = (cx + sgn * (hub + 130), cy, cz)
        feet = [(cx + sgn * (hub + 560), cy + t * 1700.0, 60.0) for t in (-1, 1)]
        for foot in feet:
            beam(m, foot, top, 110, w=110)
            led(m, mix(foot, top, 0.03), mix(foot, top, 0.97), sgn * 62, 12.0)
            m.obox(foot[0], foot[1], 40, 300, 300, 80, mat=6)
        levels = (0.14, 0.3, 0.46, 0.62, 0.78)
        for j, f in enumerate(levels):
            la, lb_ = mix(feet[0], top, f), mix(feet[1], top, f)
            beam(m, la, lb_, 46)
            if j + 1 < len(levels):
                nb = mix(feet[1], top, levels[j + 1]) if j % 2 == 0 else mix(feet[0], top, levels[j + 1])
                beam(m, la if j % 2 == 0 else lb_, nb, 30)
        stay = (cx + sgn * (hub + 1750), cy, 0.0)
        beam(m, stay, top, 60)
        m.obox(stay[0], stay[1], 30, 300, 300, 60, mat=6)
    for roll in (0.0, 45.0):
        m.obox(cx, cy, cz, 2 * (hub + 130) + 110, 210, 210, mat=0, roll=roll)   # the axle
    for i in range(cabins):                                                    # the cabins' axles, between the rims
        _x, gy, gz = pt(0, 2 * math.pi * i / cabins, R)
        rot.sphere(0, gy, gz, 12, mat=6, s=(2 * half / 24, 1, 1), phi=4, theta=8)
    # A cabin: round and glazed all round, a domed roof, a door, a lamp under the floor, hung from a yoke on its axle.
    s = 1.2
    for off in (-112, 112):
        cab.obox(off, 0, -20 * s, 10, 12, 60 * s, mat=3)
        cab.obox(off * 0.62, 0, -60 * s, 86, 12, 10, mat=3, pitch=(18.0 if off > 0 else -18.0))
    cab.cone(0, 0, -100 * s, 120 * s, 30 * s, 40 * s, steps=16, mat=0)         # the roof, with a band and a finial
    cab.cyl(0, 0, -60 * s, 30 * s, 8, steps=10, mat=1)
    cab.sphere(0, 0, -48 * s, 10, mat=4, phi=4, theta=6)
    cab.cyl(0, 0, -109 * s, 124 * s, 9 * s, steps=16, mat=1)
    cab.cyl(0, 0, -186 * s, 104 * s, 77 * s, steps=16, mat=2)                  # the windows, between mullions
    for k in range(10):
        a = 2 * math.pi * (k + 0.5) / 10
        cab.obox(105 * s * math.cos(a), 105 * s * math.sin(a), -147 * s, 8, 8, 78 * s, mat=0, yaw=math.degrees(a))
    cab.cyl(0, 0, -192 * s, 113 * s, 8 * s, steps=16, mat=3)                   # the sill, the body below it, a stripe round it
    cab.cyl(0, 0, -264 * s, 110 * s, 74 * s, steps=16, mat=0)
    cab.cyl(0, 0, -236 * s, 112 * s, 9 * s, steps=16, mat=1)
    cab.obox(-108 * s, 0, -205 * s, 8, 62 * s, 150 * s, mat=1)                 # the door, toward the avenue
    cab.obox(-111 * s, 0, -160 * s, 6, 46 * s, 50 * s, mat=2)
    cab.cone(0, 0, -282 * s, 80 * s, 110 * s, 18 * s, steps=16, mat=0)
    cab.sphere(0, 0, -286 * s, 14, mat=4, phi=4, theta=6)

    def bulb(p, r=10.0):                                                       # from here on, lights on the fixed part
        m.sphere(p[0], p[1], p[2], r, mat=1, phi=3, theta=5)

    # The boarding deck: boards on a striped skirt, steps, railings, a lit sign over the gate.
    x0, x1, y0, y1 = cx - 1000, cx + 1000, cy - 1800, cy + 1800
    m.box(x0, x1, y0, y1, 44, 60, mat=4)
    m.box(x0 + 12, x1 - 12, y0 + 12, y1 - 12, 0, 44, mat=6)
    k, y = 0, y0
    while y < y1 - 1:
        m.box(x0, x0 + 12, y, y + 150, 0, 44, mat=2 if k % 2 == 0 else 5)
        y += 150
        k += 1
    for k in range(3):
        m.box(x0 - 55 * (3 - k), x0, cy - 280, cy + 280, 0, 60 * (k + 1) / 4, mat=4)
    for ya, yb in ((y0, cy - 280), (cy + 280, y1)):
        for z in (165, 112):
            m.box(x0 + 2, x0 + 9, ya, yb, z, z + 6, mat=0)
        cnt = int((yb - ya) / 38)
        for j in range(cnt + 1):
            y = ya + (yb - ya) * j / cnt
            big = j % 5 == 0
            m.box(x0 + 2, x0 + (10 if big else 6), y - (4 if big else 1.5), y + (4 if big else 1.5), 60, 171 if big else 165, mat=0)
            if big:
                m.sphere(x0 + 5, y, 180, 7, mat=1, phi=4, theta=6)
    for t in (-1, 1):
        m.box(x0 - 12, x0 + 12, cy + t * 300 - 12, cy + t * 300 + 12, 0, 430, mat=0)
    m.box(x0 - 16, x0 + 16, cy - 420, cy + 420, 430, 540, mat=2)
    m.box(x0 - 20, x0 - 16, cy - 390, cy + 390, 444, 526, mat=3)
    for k, wd in enumerate((46, 14, 40, 44, 40, 46, 46, 44, 48)):              # lettering on the sign
        y = cy + 330 - k * 82
        m.box(x0 - 23, x0 - 20, y - wd / 2, y + wd / 2, 458, 512, mat=6)
    for k in range(17):
        bulb((x0 - 20, cy - 420 + k * 52.5, 552), 11.0)
        bulb((x0 - 20, cy - 420 + k * 52.5, 420), 9.0)
    # The ticket booth, and rails for the queue.
    bx, by = x0 - 60, cy + 1150
    m.box(bx - 260, bx, by - 150, by + 150, 0, 260, mat=2)
    for z in (0, 92, 250):
        m.box(bx - 264, bx + 4, by - 154, by + 154, z, z + 10, mat=5)
    m.box(bx - 266, bx - 260, by - 100, by + 100, 112, 205, mat=3)
    m.box(bx - 300, bx - 258, by - 120, by + 120, 100, 108, mat=4)
    for k in range(6):
        m.obox(bx - 300, by - 125 + k * 50, 232, 96, 50.5, 5, mat=2 if k % 2 else 5, pitch=0.0, roll=0.0)
    m.cone(bx - 130, by, 260, 230, 14, 120, steps=4, mat=5, yaw=45.0)
    m.sphere(bx - 130, by, 392, 15, mat=1, phi=4, theta=6)
    for row in range(3):
        y = cy - 250 + row * 250
        m.box(x0 - 760, x0 - 190, y - 2.5, y + 2.5, 98, 104, mat=6)
        for k in range(4):
            m.cyl(x0 - 760 + k * 190, y, 0, 4, 104, steps=6, mat=6)
    return m, rot, cab, cz, R, cabins


def people(r):
    """Where people stand in the market, in the square's frame: (u, v, yaw)."""
    out = []
    for u, v, yaw in HUTS:
        ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        out.append((u + r.uniform(-200, 200) * ca + 150 * sa, v + r.uniform(-200, 200) * sa - 150 * ca, yaw + 90.0 + r.uniform(-20, 20)))
        for _k in range(r.randint(1, 3)):                                      # customers at the counter
            lx, ly = r.uniform(-300, 300), r.uniform(80, 160)
            out.append((u + lx * ca - ly * sa, v + lx * sa + ly * ca, yaw - 90.0 + r.uniform(-25, 25)))
    for u, v, yaw in CARTS:                                                    # the vendor, and someone buying
        ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for lx, ly, turn in ((r.uniform(-60, 60), -150.0, 90.0), (r.uniform(-80, 80), 165.0, -90.0)):
            out.append((u + lx * ca - ly * sa, v + lx * sa + ly * ca, yaw + turn + r.uniform(-15, 15)))
    for _i in range(18):                                                       # small groups, clear of the alley's middle
        gu, gv = r.uniform(U_SQUARE + 500, U_TREE + 1800), r.choice((-1, 1)) * r.uniform(330, 3000)
        if math.hypot(gu - U_TREE, gv) < 1300 or any(math.hypot(gu - u, gv - v) < 430 for u, v, _y in CARTS):
            continue
        n = r.randint(2, 3)
        for k in range(n):
            a = 2 * math.pi * k / n + r.uniform(-0.3, 0.3)
            out.append((gu + math.cos(a) * 55, gv + math.sin(a) * 55, math.degrees(a) + 180.0))
    return out


def build(c, M, mats, props, xf):
    import build_street as st
    log, place, mi = c.log, c.place, c.mi
    log("alex start")
    origin, yaw = (END[0], END[1], 0.0), THETA
    down = _roll_down()

    # --- the road round the curve and down the last straight, and the houses along it
    lanes, walks, kerbs = strips(c, BEND_X, X_CROSS)
    place(lanes.save("SM_BendLanes", uv_box=400.0), [c.slush], (0, 0, 0), label="BendLanes", shadow=False)
    place(walks.save("SM_BendWalks", uv_box=300.0), [c.walk], (0, 0, 0), label="BendWalks", shadow=False)
    place(kerbs.save("SM_BendKerbs", uv_box=100.0, angle=60.0), [c.kerb], (0, 0, 0), label="BendKerbs", shadow=False)
    ends = bend_houses(c, st, mats)
    for name, m in rows(c, st, ends):
        place(m.save(name, uv_box=300.0, angle=40.0), mats, origin, yaw=yaw, label=name)

    # --- the square: granite under trodden snow, from the street's end to the station
    # --- the road across: the centre path ends at its kerb, slush lanes run off either way between house fronts
    far_v = 27000.0
    a, b = U_CROSS + 450.0, U_SQUARE - 450.0                                    # the lanes, between the two pavements
    cl, cw, ck, cz = c.Mesh(), c.Mesh(), c.Mesh(), c.Mesh()
    cl.box(a, b, -far_v, far_v, -5, 1.2)
    cw.box(b, U_SQUARE, -far_v, far_v, -5, 9)
    ck.box(b - 18, b + 18, -far_v, far_v, -5, 12)
    for v0, v1 in ((-far_v, -3600.0), (-1000.0, 1000.0), (3600.0, far_v)):
        cw.box(U_CROSS, a, v0, v1, -5, 9)
        ck.box(a - 18, a + 18, v0, v1, -5, 12)
    for sgn in (-1, 1):
        lo, hi = sorted((sgn * 1000.0, sgn * 3600.0))
        cl.box(U_CROSS, a, lo, hi, -5, 1.2)                                     # the avenue's lanes run out into it
        for v in (1000.0, 3600.0):
            ck.box(U_CROSS, a, sgn * v - 18, sgn * v + 18, -5, 12)
    k = 0
    while a + 120 + k * 110 + 55 < b - 100:                                     # a crossing from the path to the square
        cz.box(a + 120 + k * 110, a + 175 + k * 110, -700, 700, 1.0, 2.2)
        k += 1
    place(cl.save("SM_CrossLanes", uv_box=400.0), [c.slush], origin, yaw=yaw, label="CrossLanes", shadow=False)
    place(cw.save("SM_CrossWalks", uv_box=300.0), [c.walk], origin, yaw=yaw, label="CrossWalks", shadow=False)
    place(ck.save("SM_CrossKerbs", uv_box=100.0, angle=60.0), [c.kerb], origin, yaw=yaw, label="CrossKerbs", shadow=False)
    place(cz.save("SM_Crossing", uv_box=100.0), [c.kerb], origin, yaw=yaw, label="Crossing", shadow=False)
    # Houses along it: the near side faces the square, the far side faces back, each row running out from the corner.
    for tag, out, u_face, v_in in (("Near", -1, U_CROSS, st.FACE_Y), ("Far", 1, U_SQUARE, SQUARE_HALF)):
        for sgn in (-1, 1):
            cm = c.Mesh()
            cf = bc.Face(cm, "y", 0.0, out)
            cr = random.Random(700 + sgn + out * 10)
            length = math.floor((far_v - v_in) / st.BAY) * st.BAY
            w, last = 0.0, -1
            while length - w >= 4 * st.BAY:
                wi = cr.choice([j for j in range(st.WALLS) if j != last])
                last = wi
                bays = min(cr.choice((5, 6, 6, 7, 8)), int((length - w) // st.BAY))
                w += st.house(cm, cf, -out, w, bays, cr.choice((5, 5, 6)), st.STYLES[cr.randrange(len(st.STYLES))], wi, cr)
            name = f"SM_Cross{tag}_{'N' if sgn < 0 else 'S'}"
            v0 = v_in if sgn > 0 else -v_in - length
            place(cm.save(name, uv_box=300.0, angle=40.0), mats, (*world(u_face, v0), 0.0), yaw=yaw + 90.0, label=name)
    cross_lamps = [(U_SQUARE - 200, v) for v in range(-8400, 8401, 2400) if abs(v) > 1500]
    props("CrossLanterns", c.sm_lantern, [c.iron, c.glass], [xf(*world(u, v), 0, yaw) for u, v in cross_lamps], cull=30000.0,
          shadow=False)

    pz = c.Mesh()
    pz.box(U_SQUARE, U_STATION + 2200, -SQUARE_HALF, SQUARE_HALF, -5, 1.0)
    place(pz.save("SM_AlexSquare", uv_box=400.0), [c.square], origin, yaw=yaw, label="AlexSquare", shadow=False)

    # --- the tower's pavilion, and the station on its viaduct behind it
    keep = (bc.TOWER_X, bc.TOWER_Y)
    bc.TOWER_X, bc.TOWER_Y = U_TOWER, 0.0
    pav_glass = mi(unreal.load_asset(c.ROOT + "/Materials/M_Window"), "MI_PavilionGlass",
                   {"CX": 270.0, "CZ": 760.0, "Z0": -10.0, "Lit": 0.7, "Shop": 0.7, "Seed": 9.0, "GlowStrength": 0.28},
                   {"Warm": (1.0, 0.66, 0.34)})
    place(bc.tv_tower_base(c), [M["light_stone"], pav_glass], origin, yaw=yaw, label="TowerPavilion")
    bc.TOWER_X, bc.TOWER_Y = keep
    for v in (-1900, 1900):
        c.point_light((*world(U_TOWER - 2500, v), 450), 160.0, 2600.0, (255, 185, 120), label="PavilionGlow")
    for v, yw in ((-1500, 8.0), (1500, -8.0)):                                  # the shaft floodlit from the square
        c.spot_light((*world(U_TOWER - 3600, v), 60), yaw + yw, 74.0, 5200.0, 22000.0, (255, 226, 196), 15.0, "TowerFlood")
    sx, sy = world(U_STATION - 60600.0, 0.0)                                    # the station mesh is built at x 60600 .. 62600
    place(bc.alex_station(c), [M["brick"], M["hall_glass"], M["steel"], M["sbahn_red"], M["sbahn_yellow"], M["lit_windows"]],
          (sx, sy, 0.0), yaw=yaw, label="AlexStation")
    c.point_light((*world(U_STATION + 1000, 0), 380), 110.0, 2600.0, (255, 175, 110), label="StationGlow")
    # Houses across the far side of the tracks, facing back at the square, close the view under the viaduct.
    bm = c.Mesh()
    bf = bc.Face(bm, "y", 0.0, 1)
    rr = random.Random(9)
    w, last = 0.0, -1
    while w < 40000:
        wi = rr.choice([k for k in range(st.WALLS) if k != last])
        last = wi
        w += st.house(bm, bf, -1, w, rr.choice((6, 7, 8)), rr.choice((5, 6, 6)), st.STYLES[rr.randrange(len(st.STYLES))], wi, rr,
                      depth=1200.0)
    place(bm.save("SM_BehindStation", uv_box=300.0, angle=40.0), mats, (*world(U_STATION + 5200, -20000), 0.0), yaw=yaw + 90.0,
          label="BehindStation")

    # --- the Christmas market
    down, up = _roll_down(), _pitch_up()
    hut_roof = mi(c.m_solid, "MI_HutRoof", {"Roughness": 0.85, "SnowAmount": 1.0, "SnowFrom": 0.35}, {"Color": (0.2, 0.05, 0.04)})
    counter = mi(c.m_solid, "MI_HutCounter", {"Roughness": 0.4, "SnowAmount": 0.0, "EmissiveStrength": 0.9},
                 {"Color": (0.12, 0.08, 0.05), "EmissiveColor": (1.0, 0.62, 0.3)})
    lamplit = mi(c.m_solid, "MI_HutLamplit", {"Roughness": 0.8, "SnowAmount": 0.0, "EmissiveStrength": 0.22},
                 {"Color": (0.2, 0.11, 0.05), "EmissiveColor": (1.0, 0.55, 0.25)})
    pine = mi(c.m_solid, "MI_HutPine", {"Roughness": 0.75, "SnowAmount": 0.0, "EmissiveStrength": 0.07},
              {"Color": (0.4, 0.22, 0.09), "EmissiveColor": (1.0, 0.6, 0.3)})
    red = mi(c.m_solid, "MI_StallRed", {"Roughness": 0.7, "SnowAmount": 0.0}, {"Color": (0.42, 0.03, 0.03)})
    cream = mi(c.m_solid, "MI_StallCream", {"Roughness": 0.7, "SnowAmount": 0.0}, {"Color": (0.72, 0.64, 0.5)})
    fir = mi(c.m_solid, "MI_Fir", {"Roughness": 0.9, "SnowAmount": 0.75, "SnowFrom": 0.72}, {"Color": (0.018, 0.055, 0.03)})
    garland = mi(c.m_solid, "MI_Garland", {"Roughness": 0.9, "SnowAmount": 0.3, "SnowFrom": 0.8}, {"Color": (0.02, 0.07, 0.035)})
    place(market(c, down, up).save("SM_AlexMarket", uv_box=150.0, angle=40.0),
          [M["wood"], counter, hut_roof, M["bulbs"], red, cream, garland, c.iron, lamplit, pine], origin, yaw=yaw, label="AlexMarket")
    tree_bulbs = mi(c.m_solid, "MI_TreeBulbs", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 45.0},
                    {"Color": (1, 0.85, 0.6), "EmissiveColor": (1.0, 0.75, 0.45)})
    b_red = mi(c.m_solid, "MI_BaubleRed", {"Roughness": 0.15, "SnowAmount": 0.0, "EmissiveStrength": 0.5},
               {"Color": (0.5, 0.02, 0.02), "EmissiveColor": (1.0, 0.06, 0.04)})
    b_gold = mi(c.m_solid, "MI_BaubleGold", {"Roughness": 0.15, "SnowAmount": 0.0, "EmissiveStrength": 1.6},
                {"Color": (0.7, 0.5, 0.12), "EmissiveColor": (1.0, 0.68, 0.2)})
    b_silver = mi(c.m_solid, "MI_BaubleSilver", {"Roughness": 0.15, "SnowAmount": 0.0, "EmissiveStrength": 0.8},
                  {"Color": (0.7, 0.72, 0.78), "EmissiveColor": (0.8, 0.86, 1.0)})
    place(christmas_tree(c, up).save("SM_ChristmasTree", uv_box=200.0, angle=50.0),
          [c.bark, fir, tree_bulbs, b_red, b_gold, b_silver, M["wood"], cream], origin, yaw=yaw, label="ChristmasTree")
    for z, d in ((2300, 900), (1300, 1300)):
        for ang in (0, 120, 240):
            c.point_light((*world(U_TREE + d * math.cos(math.radians(ang + z)), d * math.sin(math.radians(ang + z))), z), 150.0, 2200.0,
                          (255, 190, 120), label="TreeGlow")
    wheel_steel = mi(c.m_solid, "MI_WheelSteel", {"Roughness": 0.45, "SnowAmount": 0.0, "EmissiveStrength": 0.2},
                     {"Color": (0.8, 0.8, 0.8), "EmissiveColor": (1.0, 0.9, 0.8)})
    wheel_led = mi(c.m_solid, "MI_WheelLed", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 9.0},
                   {"Color": (1, 0.9, 0.75), "EmissiveColor": (1.0, 0.82, 0.55)})
    cabin_glass = mi(c.m_solid, "MI_CabinGlass", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 2.2},
                     {"Color": (0.12, 0.08, 0.05), "EmissiveColor": (1.0, 0.7, 0.38)})
    wheel_at = (U_TREE + 1500.0, -6300.0)
    w_mats = [wheel_steel, M["bulbs"], M["gondola"], cabin_glass, M["wood"], cream, c.iron, wheel_led]
    w_fixed, w_turning, w_cabin, w_hub, w_radius, w_cabins = ferris_wheel(c, *wheel_at)
    place(w_fixed.save("SM_FerrisWheel", uv_box=150.0, angle=40.0), w_mats, origin, yaw=yaw, label="FerrisWheel")
    # The turning part and the cabins are one actor, which turns them while they are on screen (AFerrisWheel).
    sm_turning = w_turning.save("SM_FerrisWheelTurning", uv_box=150.0, angle=40.0)
    sm_cabin = w_cabin.save("SM_FerrisCabin", uv_box=150.0, angle=40.0)
    cab_a = [M["gondola"], cream, cabin_glass, wheel_steel, M["bulbs"]]
    cab_b = [cream, M["gondola"], cabin_glass, wheel_steel, M["bulbs"]]
    for k, m_ in enumerate(w_mats):
        sm_turning.set_material(k, m_)
    for k, m_ in enumerate(cab_a):
        sm_cabin.set_material(k, m_)
    c.eal.save_loaded_asset(sm_turning)
    c.eal.save_loaded_asset(sm_cabin)
    wa = c.spawn(unreal.FerrisWheel, (*world(*wheel_at), w_hub), yaw=yaw, label="FerrisWheelTurning")
    wa.set_editor_property("wheel_mesh", sm_turning)
    wa.set_editor_property("wheel_materials", w_mats)
    wa.set_editor_property("cabin_mesh", sm_cabin)
    wa.set_editor_property("cabin_materials_a", cab_a)
    wa.set_editor_property("cabin_materials_b", cab_b)
    wa.set_editor_property("radius", w_radius)
    wa.set_editor_property("num_cabins", w_cabins)
    wa.set_editor_property("degrees_per_second", 3.0)
    wa.rebuild()
    c.point_light((*world(wheel_at[0] - 1400, wheel_at[1]), 500), 260.0, 3600.0, (255, 185, 120), label="WheelGlow")
    for u, v, z, it, rad in ((U_TREE - 1300, 0, 700, 300.0, 3200.0), (U_TREE + 600, 1500, 1500, 260.0, 3000.0),
                             (U_SQUARE + 1100, 0, 430, 170.0, 2400.0), (U_SQUARE + 3300, 0, 430, 170.0, 2400.0),
                             (U_SQUARE + 3500, -3000, 430, 150.0, 2600.0), (U_SQUARE + 3500, 3000, 430, 150.0, 2600.0),
                             (U_TREE + 1000, -5300, 700, 220.0, 3000.0)):
        c.point_light((*world(u, v), z), it, rad, (255, 180, 115), label="MarketGlow")
    sm_people = [bc.person_mesh(c, k) for k in range(3)]
    pr = random.Random(8)
    groups = {}
    coats, hats = M["coats"], M["hats"]
    for u, v, a in people(pr):
        key = (pr.randrange(3), pr.randrange(len(coats)))
        px, py = world(u, v)
        groups.setdefault(key, []).append(xf(px, py, 0, a + yaw, pr.uniform(0.93, 1.07)))
    for (k, j), xs in groups.items():
        props(f"MarketPeople_{k}_{j}", sm_people[k], [coats[j], hats[(j + k) % len(hats)], c.jeans, c.boots, c.scarf, M["skin"]], xs,
              cull=14000.0)
    # Lanterns round the square.
    spots = [(u, s * (SQUARE_HALF - 700)) for u in range(int(U_SQUARE) + 600, int(U_STATION), 2600) for s in (-1, 1)]
    props("SquareLanterns", c.sm_lantern, [c.iron, c.glass], [xf(*world(u, v), 0, yaw) for u, v in spots], cull=30000.0, shadow=False)
    log("alex done")
