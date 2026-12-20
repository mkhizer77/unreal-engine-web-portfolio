"""
The opening view, composed to match the loading screen's drawing.

The loading screen (Build/Wasm/Template/shell/intro.mp4) ends on a line drawing of this view, which then gives way
to the game. Everything the drawing shows is placed here from where it sits in that drawing: positions are given
as pixels of the drawing's 1920 x 1080 frame and turned into world positions through the opening camera (SHOT).

  - the camera: level (upright things stay upright, as drawn), 80 degrees across, with the horizon low in the frame
    (a lens shift, see FJourneyStage::LensShift), on the gate's axis behind the bench;
  - the gate's two wings: small temples with their gable ends toward the viewer;
  - the long four-storey fronts either side of the gate (build_street.platz_front), a domed church behind the left
    one and the Fernsehturm behind the right wing;
  - four lanterns, twelve bare trees, the two paths either side of the middle strip, the footprints and the bench.

Called from build_gate_scene.py with its globals as a Ctx (see build_city.Ctx). Units are centimetres; the gate
stands at the origin and the camera looks east (+X); +Y is to the right.
"""
import os
import math
import random

import unreal

GS = unreal.GeometryScript_Primitives


class Shot:
    """A level camera with a lens shift, and the 1920 x 1080 frame it draws."""

    def __init__(self, pos, fov, yaw, horizon):
        self.pos = pos
        self.f = 960.0 / math.tan(math.radians(fov / 2))
        self.horizon = horizon
        self.cy, self.sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def ray(self, u, v):
        a = (u - 960.0) / self.f
        return (self.cy - a * self.sy, self.sy + a * self.cy, -(v - self.horizon) / self.f)

    def ground(self, u, v, z=0.0):
        """Where the pixel's ray meets the ground: (x, y)."""
        d = self.ray(u, v)
        t = (z - self.pos[2]) / d[2]
        return (self.pos[0] + d[0] * t, self.pos[1] + d[1] * t)

    def at_x(self, u, v, x):
        """Where the pixel's ray meets the plane X = x: (x, y, z)."""
        d = self.ray(u, v)
        t = (x - self.pos[0]) / d[0]
        return (x, self.pos[1] + d[1] * t, self.pos[2] + d[2] * t)

    def at_y(self, u, v, y):
        d = self.ray(u, v)
        t = (y - self.pos[1]) / d[1]
        return (self.pos[0] + d[0] * t, y, self.pos[2] + d[2] * t)

    def scale(self, x):
        """Pixels per centimetre at the plane X = x."""
        return self.f / (x - self.pos[0])

    def project(self, x, y, z):
        dx, dy, dz = x - self.pos[0], y - self.pos[1], z - self.pos[2]
        fwd, right = dx * self.cy + dy * self.sy, -dx * self.sy + dy * self.cy
        return (960.0 + self.f * right / fwd, self.horizon - self.f * dz / fwd)


CAM = (-12437.0, 0.0, 162.0)
FOV = 80.0
YAW = -0.25                # the gate's middle is drawn five pixels right of the frame's
HORIZON = 700.0            # the drawing's horizon row
SHOT = Shot(CAM, FOV, YAW, HORIZON)
LENS_SHIFT = (HORIZON - 540.0) / 540.0

# The gate as drawn is a little squatter than the model: the gate, its snow and the Quadriga are scaled in height.
GATE_SZ = 0.91
QUADRIGA_FIGURE, QUADRIGA_HORSE = 1.08, 440.0     # Victoria's scale, and the horses' height (cm)

# The bench: its back is 513 cm in front of the camera, its left end on the gate's axis.
BENCH_LEN = 190.0
BENCH_X, BENCH_Y = -11894.0, 99.0
BENCH_SEAT = 41.0
AVATAR_Y = 23.0            # the figure sits a little right of the bench's middle
AVATAR_SCALE = 0.95        # and a little lower than the model sits: its feet stay on the ground, its seat on the bench

# The wings (the gate's two guardhouses): front and back X, inner and outer edge |Y| of the roof, and heights.
WING_X0, WING_X1 = -1832.0, 200.0
WING_IN, WING_OUT = 2308.0, 3643.0
WING_COL, WING_EAVE, WING_APEX = 886.0, 1070.0, 1313.0
LINK_TOP = 1185.0          # the wall joining each wing to the gate

# The fronts either side of the gate (build_street.platz_front, built at PF_H high and scaled up to the drawing).
PF_X = 600.0               # their west face
PF_H = 1500.0
PF_MODULE = 670.0          # one pair of windows
PF_MODULES = 9
PF_YC = (abs(SHOT.at_x(562, 500, PF_X)[1]) + abs(SHOT.at_x(1374, 500, PF_X)[1])) / 2     # the inner corner
PF_SCALE = (SHOT.at_x(562, 500, PF_X)[2] + SHOT.at_x(1374, 500, PF_X)[2]) / 2 / PF_H
PF_BACK = SHOT.at_y(610, 500, -PF_YC)[0]                                                 # east face
PF_DEPTH = (PF_BACK - PF_X) / PF_SCALE

# The church behind the left front: far enough east that its tower rises out of the avenue's first terrace.
DOM_X = 10330.0

# The Fernsehturm as drawn: its axis, the middle of its sphere and the model's own measures (build_tv_tower).
TOWER_AXIS_U, TOWER_SPHERE_V = 1288.0, 324.0
TOWER_SPHERE_Z = 21200.0
# The camera X at which the tower goes from where the drawing has it to where it really stands. Both places are
# hidden behind the gate's stone from there (see tower_intro).
TOWER_SWAP_X = -3400.0
TOWER_PULL_X = 1600.0

# The sky screen: where the drawing has open sky between the gate and the fronts, the square's houses and the
# avenue's roofs would show. A screen with the sky on it stands in front of them (build_sky_screen); the church and
# the tower are drawn in front of it (M_SolidIntro's IntroPull). Once the camera is in the gate's middle passage,
# where none of this can be seen, the screen drops away and the church goes back to its own place.
SCREEN_X = PF_BACK - 15.0
SCREEN_OFF_X = -650.0
SCREEN_IN, SCREEN_TOP = 1950.0, 3600.0     # its inner edge |Y| (behind the gate's ends) and its top; both fade out
CHURCH_PULL_X = 1500.0

# Trees: the foot of the trunk (u, v), the trunk's width in pixels, how high the crown reaches (cm), hero mesh?
TREES = [(64, 807, 47, 2300, True), (10, 766, 30, 1750, False), (122, 753, 17, 1500, False), (209, 753, 20, 1550, False),
         (284, 773, 28, 1560, True), (378, 760, 18, 1570, True),
         (1864, 810, 54, 2300, True), (1911, 766, 25, 1750, False), (1803, 753, 17, 1500, False), (1678, 753, 17, 1550, False),
         (1641, 775, 28, 1560, True), (1545, 762, 18, 1570, True)]
# Lanterns: the foot (u, v) and the row of the finial's tip.
TREE_YAW = {5: 95.0}       # turned so its crown leaves the church's lantern in view, as drawn
LAMPS = [(177, 829, 378), (473, 772, 528), (1449, 774, 530), (1746, 837, 378)]
LAMP_H = 574.0

# The ground, as (distance ahead of the camera, |Y|), the same on both sides: the middle strip the bench stands on
# ends in a round nose (STRIP); a path runs along each side of it, out to the lawns' edge (LAWN); beyond the
# lawns the paths open into the square before the gate.
STRIP = [(-700, 370), (950, 386), (1950, 440), (3000, 478), (3370, 486), (3700, 440), (3860, 388), (4030, 229), (4090, 0)]
LAWN = [(-700, 800), (1000, 800), (1420, 829), (1760, 872), (2313, 942), (3191, 1019), (3702, 1076), (4050, 1190),
        (4380, 1408), (4500, 1794), (4560, 2600), (4600, 7500)]
# Past the lawns the two paths join into one trodden way across the square to the gate's steps.
WAY = [(3702, 1076), (4050, 1190), (4500, 1300), (5600, 1260), (8000, 1120), (11700, 980)]
FOOTPRINTS = [(120, 438), (400, 440), (547, 445), (620, 451), (743, 476), (929, 514), (1146, 535), (1485, 564), (2062, 603),
              (2700, 655), (3400, 640), (4300, 520)]


def interp(line, d):
    """|Y| of a (distance, |Y|) line at distance d."""
    if d <= line[0][0]:
        return line[0][1]
    for (d0, y0), (d1, y1) in zip(line, line[1:]):
        if d <= d1:
            return y0 + (y1 - y0) * (d - d0) / max(d1 - d0, 1e-6)
    return line[-1][1]


# ------------------------------------------------------------------------------------------------------------------
# Meshes


def prism_x(m, x_hi, length, pts, mat=0):
    """Extrude a (z, y) outline along -X from x_hi. Both windings, so the outward copy is always drawn."""
    for order in (pts, pts[::-1]):
        GS.append_simple_extrude_polygon(
            m.m, m.opts(mat), unreal.Transform(unreal.Vector(x_hi, 0, 0), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0),
                                               unreal.Vector(1, 1, 1)),
            [unreal.Vector2D(pz, py) for pz, py in order], length)


def prism_y(m, y_lo, length, pts, mat=0):
    """Extrude an (x, z) outline along +Y from y_lo. Both windings, so the outward copy is always drawn."""
    rot = unreal.Rotator(roll=90.0, pitch=0.0, yaw=0.0)
    probe = unreal.Transform(unreal.Vector(0, 0, 0), rot, unreal.Vector(1, 1, 1))
    up = unreal.MathLibrary.transform_direction(probe, unreal.Vector(0, 1, 0)).z      # which way the outline's v axis points
    along = unreal.MathLibrary.transform_direction(probe, unreal.Vector(0, 0, 1)).y   # and the extrusion
    t = unreal.Transform(unreal.Vector(0, y_lo if along > 0 else y_lo + length, 0), rot, unreal.Vector(1, 1, 1))
    for order in (pts, pts[::-1]):
        GS.append_simple_extrude_polygon(m.m, m.opts(mat), t, [unreal.Vector2D(px, pz if up > 0 else -pz) for px, pz in order], length)


def build_wings(c):
    """The gate's two wings as the drawing has them: small Doric temples with the gable end toward the viewer,
    four columns across the front, a colonnade down the side facing the gate, and an open roofed passage joining each to the gate
    (slots: 0 stone, 1 dark stone, 2 column stone, 3 stone in shade, 4 shadow lines)."""
    g = c.Mesh()
    x0, x1, yi, yo = WING_X0, WING_X1, WING_IN, WING_OUT
    yc, hw = (yi + yo) / 2, (yo - yi) / 2
    base, col, eave, rise = 50.0, WING_COL, WING_EAVE, WING_APEX - WING_EAVE
    inset = 140.0                                                            # the columns stand in from the eaves
    for s in (-1, 1):
        def ys(a, b):
            return sorted((s * a, s * b))
        g.box(x0 - 50, x1, *ys(yi - 50, yo + 50), 0, 25)                     # two steps
        g.box(x0, x1, *ys(yi, yo), 25, base)
        # The cella, with its door and a small window between the middle columns.
        cx0 = x0 + inset + 300
        g.box(cx0, x1 - 80, *ys(yi + inset + 200, yo - 90), base, col)
        g.box(cx0 - 3, cx0, *ys(yc - 95, yc + 95), base, base + 420, mat=1)
        for a, b in ((yc - 125, yc - 95), (yc + 95, yc + 125)):
            g.box(cx0 - 10, cx0, *ys(a, b), base, base + 450)
        g.box(cx0 - 16, cx0, *ys(yc - 145, yc + 145), base + 420, base + 458)
        g.box(cx0 - 3, cx0, *ys(yc - 52, yc + 52), base + 545, base + 660, mat=1)
        g.box(cx0 - 8, cx0, *ys(yc - 66, yc + 66), base + 530, base + 545)
        for a, b, za, zb in ((yc - 3, yc + 3, base + 545, base + 660), (yc - 52, yc + 52, base + 600, base + 606),   # glazing bars
                             (yc - 60, yc - 52, base + 545, base + 668), (yc + 52, yc + 60, base + 545, base + 668),
                             (yc - 60, yc + 60, base + 660, base + 668),
                             (yc - 3, yc + 3, base, base + 420), (yc - 95, yc + 95, base + 300, base + 306),         # the door's leaves
                             (yc - 95, yc + 95, base + 150, base + 156)):
            g.box(cx0 - 7, cx0, *ys(a, b), za, zb, mat=2)
        for a, b in ((yc - 92, yc - 6), (yc + 6, yc + 92)):                   # three panels to each leaf
            for za, zb in ((base + 20, base + 138), (base + 168, base + 288), (base + 318, base + 404)):
                g.box(cx0 - 5, cx0, *ys(a + 10, b - 10), za, zb)
                g.box(cx0 - 6.5, cx0, *ys(a + 22, b - 22), za + 14, zb - 14, mat=1)
        g.box(cx0 - 22, cx0, *ys(yc - 160, yc + 160), base + 458, base + 472, mat=2)       # the door's cornice
        g.box(cx0 - 12, cx0, *ys(yc - 78, yc + 78), base + 668, base + 680, mat=2)         # and the window's
        z = base + 70.0                                                      # the cella's ashlar: a joint every course
        while z < col - 20:
            if z < base + 476:
                segs = ((yi + inset + 200, yc - 128), (yc + 128, yo - 90))
            elif base + 520 < z < base + 684:
                segs = ((yi + inset + 200, yc - 70), (yc + 70, yo - 90))
            else:
                segs = ((yi + inset + 200, yo - 90),)
            for a, b in segs:
                g.box(cx0 - 1.5, cx0, *ys(a, b), z, z + 3.5, mat=1)
            g.box(cx0, x1 - 80, *ys(yi + inset + 198.5, yi + inset + 200), z, z + 3.5, mat=1)    # and down the side
            z += 68.0
        y = yi + 60.0                                                        # dentils under the cornice, front and side
        while y < yo - 50:
            g.box(x0 + 26, x0 + 40, *ys(y - 9, y + 9), eave - 52, eave - 34, mat=2)
            y += 42.0
        x = x0 + 60.0
        while x < x1 - 50:
            g.box(x - 9, x + 9, *ys(yi + 26, yi + 40), eave - 52, eave - 34, mat=2)
            x += 42.0
        # Tall sunk doorways along the side facing the gate, one behind each gap in the colonnade.
        n = 7
        xs = [x0 + inset + i * (x1 - x0 - 2 * inset) / (n - 1) for i in range(n)]
        yw = yi + inset + 200
        for i in range(1, n - 1):
            xm = (xs[i] + xs[i + 1]) / 2
            if xm < cx0 + 80:
                continue
            g.box(xm - 70, xm + 70, *ys(yw - 3, yw), base, base + 420, mat=1)
            g.box(xm - 95, xm + 95, *ys(yw - 9, yw), base + 420, base + 450)
        # Columns: four across the front, and on down the inner side.
        for y in (yi + inset, yc - 200, yc + 200, yo - inset):
            c.column(g, x0 + inset, s * y, base, col, 44, flutes=16, taper=0.88)
        for x in xs[1:]:
            c.column(g, x, s * (yi + inset), base, col, 44, flutes=16, taper=0.88)
        # Entablature: architrave, a frieze with triglyphs, and the cornice out to the eaves.
        g.box(x0 + 85, x1 - 85, *ys(yi + 85, yo - 85), col, col + 74)
        g.box(x0 + 92, x1 - 92, *ys(yi + 92, yo - 92), col + 74, col + 124)
        y = yi + 150
        while y < yo - 120:
            for k in (-1, 0, 1):
                g.box(x0 + 82, x0 + 92, *ys(y + k * 14 - 5, y + k * 14 + 5), col + 74, col + 124, mat=2)
            y += 150
        x = x0 + 150
        while x < x1 - 120:
            for k in (-1, 0, 1):
                g.box(x + k * 14 - 5, x + k * 14 + 5, *ys(yi + 82, yi + 92), col + 74, col + 124, mat=2)
            x += 150
        # The frieze's field is in shade behind its pale triglyphs, with a shadow line over the architrave.
        g.box(x0 + 89, x0 + 92, *ys(yi + 92, yo - 92), col + 76, col + 124, mat=3)
        g.box(x0 + 92, x1 - 92, *ys(yi + 89, yi + 92), col + 76, col + 124, mat=3)
        g.box(x0 + 82, x0 + 85, *ys(yi + 85, yo - 85), col + 68, col + 76, mat=4)
        g.box(x0 + 85, x1 - 85, *ys(yi + 82, yi + 85), col + 68, col + 76, mat=4)
        g.box(x0 + 40, x1 - 40, *ys(yi + 40, yo - 40), col + 124, eave - 30)
        g.box(x0 + 37, x1 - 37, *ys(yi + 37, yo - 37), eave - 54, eave - 30, mat=4)        # the cornice's shadow, behind the dentils
        g.box(x0, x1, *ys(yi, yo), eave - 30, eave, mat=2)
        g.box(x0 - 10, x1 + 10, *ys(yi - 10, yo + 10), eave - 8, eave + 6, mat=2)          # its upper fillet
        # The roof, a gable end to the front and the back. The tympanum is a sunk field in shade, framed by the
        # pale raking cornices; each cornice is in two bands with a shadow line under it.
        prism_x(g, x1 - 40, x1 - x0 - 80, [(eave, s * yc - hw + 20), (eave, s * yc + hw - 20), (eave + rise - 8, s * yc)])
        prism_x(g, x0 + 40, 3, [(eave + 6, s * yc - hw + 96), (eave + 6, s * yc + hw - 96), (eave + rise - 56, s * yc)], mat=3)
        for xa in (x0 + 70, x1):
            for k in (-1, 1):
                edge = s * yc + k * (hw + 12)
                prism_x(g, xa, 70, [(eave - 4, edge), (eave + rise + 18, s * yc), (eave + rise - 30, s * yc), (eave - 52, edge)], mat=2)
                prism_x(g, xa + (14 if xa == x1 else 0), 84, [(eave + 6, edge - k * 8), (eave + rise + 30, s * yc), (eave + rise + 16, s * yc), (eave - 6, edge - k * 8)],
                        mat=2)                                                            # the upper band, standing farther out
        for k in (-1, 1):
            edge = s * yc + k * (hw + 12)
            prism_x(g, x0 + 40, 12, [(eave - 52, edge), (eave + rise - 30, s * yc), (eave + rise - 46, s * yc), (eave - 68, edge)], mat=4)
        for rr, h, mt in ((62, 10, 2), (46, 13, 4), (30, 15, 2), (12, 19, 4)):                # the medallion in the gable
            g.cyl(x0 + 34, s * yc, eave + rise * 0.4, rr, h, steps=24, pitch=90, mat=mt)
        g.box(x0 + 30, x0 + 40, *ys(yc - 26, yc + 26), eave + rise - 44, eave + rise + 6, mat=2)   # a block under the apex
        # Between the wing and the gate, as drawn: an open passage whose roof carries the wing's
        # entablature across to the gate's end, on a pair of columns by the gate. The sky shows through under it.
        ya, yb = 1885.0, yi + 92.0
        g.box(-345, 345, *ys(ya, yi), 0, 25)                                 # its floor, one step up
        for x in (-285, 285):
            c.column(g, x, s * (ya + 150), 25, col, 44, flutes=16, taper=0.88)
        g.box(-330, 330, *ys(ya, yb), col, col + 74)                         # architrave
        g.box(-322, 322, *ys(ya, yb), col + 74, col + 124)                   # frieze, its field in shade, with triglyphs
        for xf, o in ((-322, -1), (322, 1)):
            g.box(*sorted((xf, xf + o * 3)), *ys(ya, yb), col + 76, col + 124, mat=3)
            g.box(*sorted((xf, xf + o * 8)), *ys(ya, yb), col + 68, col + 76, mat=4)
            y = ya + 60.0
            while y < yb - 30:
                for k in (-1, 0, 1):
                    g.box(*sorted((xf, xf + o * 10)), *ys(y + k * 14 - 5, y + k * 14 + 5), col + 76, col + 124, mat=2)
                y += 150.0
        g.box(-338, 338, *ys(ya, yb), col + 124, eave - 30)
        g.box(-341, 341, *ys(ya, yb), eave - 54, eave - 30, mat=4)           # the cornice's shadow
        g.box(-372, 372, *ys(ya - 4, yb), eave - 30, eave, mat=2)            # cornice, and the flat roof behind it
        g.box(-380, 380, *ys(ya - 4, yb), eave - 8, eave + 6, mat=2)
        # Its roof, as drawn: a low pitch rising behind the cornice to a ridge along the passage, from the gate's
        # end into the slope of the wing's own roof.
        ra, rb = ys(ya - 4, yi + 400)
        prism_y(g, ra, rb - ra, [(-372, eave + 6), (372, eave + 6), (0, eave + 6 + 0.55 * rise)], mat=3)
        g.box(-9, 9, ra, rb, eave + 0.55 * rise - 2, eave + 0.55 * rise + 12, mat=2)       # the ridge
    return g.save("SM_GateWings", uv_box=400.0)


def build_lamp(c):
    """A park lantern, as drawn: a square foot, a tall drum of a base with a collar that tapers into a slim post,
    and one six-sided lantern, narrow at the cradle and wide under a steep overhanging roof with a spike on it
    (slot 0 cast iron, slot 1 glowing glass)."""
    l = c.Mesh()
    l.box(-25, 25, -25, 25, 0, 9)
    l.box(-21, 21, -21, 21, 9, 15)
    # the base: a straight drum between two mouldings, then a long taper to the post
    c.revolve(l, 0, 0, 15, [(19.5, 0), (20.5, 5), (17.5, 10), (16.2, 16), (16.2, 72), (18.6, 76), (18.6, 83), (14.5, 88), (11, 104),
                            (8.4, 128), (9.8, 132), (9.8, 138), (6.4, 143), (5.6, 158)], 0, steps=16)
    l.cyl(0, 0, 168, 5.4, 264, steps=12)
    for z, rr, h in ((250, 8.4, 6), (257, 6.8, 4), (332, 7.4, 4), (388, 7.2, 4)):
        l.cyl(0, 0, z, rr, h, steps=12)
    l.box(-1.6, 1.6, -24, 24, 396, 399)                                   # the lamplighter's bar
    for y in (-24, 24):
        l.sphere(0, y, 397.5, 3.0, phi=4, theta=6)
    l.cone(0, 0, 426, 5.4, 9.5, 8, steps=12)
    l.cyl(0, 0, 434, 11, 3, steps=12)
    l.cone(0, 0, 437, 9, 15.5, 8, steps=6)                                # the cradle under the lantern
    z0, z1, r0, r1 = 445.0, 508.0, 14.0, 33.0
    l.cone(0, 0, z0, r0, r1, z1 - z0, steps=6, mat=1)                     # the glass
    lean = math.degrees(math.atan2(r1 - r0, z1 - z0))
    for k in range(6):                                                    # its six glazing bars, stout enough to read
        a = math.radians(60.0 * k)
        ca, sa = math.cos(a), math.sin(a)
        l.cyl((r0 + 0.6) * ca, (r0 + 0.6) * sa, z0, 2.9, z1 - z0 + 3, steps=4, pitch=-lean * ca, roll=lean * sa)
        l.sphere(40.0 * ca, 40.0 * sa, 516, 3.4, phi=4, theta=6)          # a knob on each corner of the roof
    l.cyl(0, 0, z0 - 2, 16.5, 4, steps=6)
    l.cyl(0, 0, z1, 37.5, 4, steps=6)                                     # the eave, wider than the glass
    l.cyl(0, 0, z1 + 4, 41, 3, steps=6)
    l.cone(0, 0, z1 + 7, 40, 11, 31, steps=6)                             # the roof: steep, as drawn
    l.cyl(0, 0, 546, 8.5, 4, steps=8)
    l.cyl(0, 0, 550, 11.5, 2.5, steps=8)                                  # its crown
    l.sphere(0, 0, 556, 7.5, s=(1, 1, 0.8), phi=5, theta=8)
    l.cone(0, 0, 560, 2.8, 0.6, 14, steps=6)
    return l.save("SM_ParkLantern", uv_box=80.0)


def build_bench(c):
    """The bench as drawn: four broad slats close together across the back, a seat of three planks, two rear posts
    that stand a little apart at the ground and run up to the top of the back, and two front legs set the same
    way, all in pale weathered wood (slot 0; slot 1 the iron bolts). It faces +X."""
    b = c.Mesh()
    L = BENCH_LEN
    seat_z = BENCH_SEAT
    for x in (-13.5, 1.0, 15.5):
        c.plank(b, x, seat_z, L, 3.4, 13.0, flat=True)
    lean = 10.0
    k = math.tan(math.radians(lean))

    def back_x(z):
        return -25.5 - (z - 50.0) * k
    slats = (51.5, 62.0, 72.5, 83.0)
    for z in slats:
        c.plank(b, back_x(z), z, L, 3.0, 9.3, lean=lean)
    splay = 5.0                                                              # the legs stand wider at the ground
    for sgn in (-1, 1):
        y = sgn * (L / 2 - 22)
        out = sgn * math.tan(math.radians(splay))
        b.obox(back_x(45.0) - 4.2, y + out * 0.0, 45.0, 5.6, 6.6, 91.0, pitch=lean, roll=-sgn * splay)      # rear post
        b.obox(21.5, y + out * 14.0, seat_z / 2 - 1, 5.6, 6.6, seat_z - 1.5, pitch=-7.0, roll=-sgn * splay)  # front leg
        b.box(back_x(40.0) - 2, 22, y - 2.6, y + 2.6, seat_z - 6.6, seat_z - 1.8)       # rail under the seat
        b.box(back_x(16.0) - 3, 23, y + out * 20.0 - 2.0, y + out * 20.0 + 2.0, 14.0, 18.0)   # stretcher
        for x in (-13.5, 1.0, 15.5):
            b.sphere(x, y, seat_z + 1.7, 1.1, mat=1, s=(1, 1, 0.45), phi=4, theta=8)
        for z in slats:
            b.sphere(back_x(z) + 1.6, y, z, 1.0, mat=1, s=(0.45, 1, 1), phi=4, theta=8)
    return b.save("SM_ParkBench", uv_box=60.0, angle=40.0)


def build_ground(c):
    """The paths either side of the middle strip and the square before the gate, in trodden snow (slot 0), low
    banks of snow along their edges and drifts on the lawns (slot 1), and a trail of footprints (slot 2)."""
    g = c.Mesh()
    r = random.Random(31)
    z0, th = 0.4, 1.2

    def quad(pts):
        for order in (pts, pts[::-1]):
            GS.append_simple_extrude_polygon(g.m, g.opts(0), unreal.Transform(unreal.Vector(0, 0, z0), unreal.Rotator(0, 0, 0),
                                                                             unreal.Vector(1, 1, 1)),
                                             [unreal.Vector2D(px, py) for px, py in order], th)
    outer = [p for p in LAWN if p[0] < WAY[0][0]] + WAY                      # the paths' outer edge, on to the gate
    ds = sorted(set([d for d, _ in STRIP] + [d for d, _ in outer] + list(range(-600, int(WAY[-1][0]), 200))))
    for s in (-1, 1):
        for d0, d1 in zip(ds, ds[1:]):
            a0, a1 = interp(STRIP, d0), interp(STRIP, d1)
            b0, b1 = interp(outer, d0), interp(outer, d1)
            quad([(CAM[0] + d0, s * a0), (CAM[0] + d1, s * a1), (CAM[0] + d1, s * b1), (CAM[0] + d0, s * b0)])

    def bank(line, s, rad=17.0):
        """A low roll of snow along a (distance, |Y|) line."""
        for (d0, y0), (d1, y1) in zip(line, line[1:]):
            n = max(1, int(math.hypot(d1 - d0, y1 - y0) / 230.0))
            for i in range(n):
                ta, tb = i / n, (i + 1) / n
                xa, ya = CAM[0] + d0 + (d1 - d0) * ta, s * (y0 + (y1 - y0) * ta)
                xb, yb = CAM[0] + d0 + (d1 - d0) * tb, s * (y0 + (y1 - y0) * tb)
                seg = math.hypot(xb - xa, yb - ya)
                rr = rad * r.uniform(0.8, 1.15)
                g.sphere((xa + xb) / 2, (ya + yb) / 2, z0 + th - 2, rr, mat=1, s=(seg / (2 * rr) * 1.12, 1.0, 0.62), phi=5, theta=10,
                         yaw=math.degrees(math.atan2(yb - ya, xb - xa)))
    for s in (-1, 1):
        bank(LAWN[:-1] + [(4600, 3800)], s)
        bank(STRIP, s, rad=15.0)
    # Drifts: against the trees and lanterns, and scattered over the lawns.
    spots = [SHOT.ground(u, v) for u, v, *_ in TREES] + [SHOT.ground(u, v) for u, v, _ in LAMPS]
    for x, y in spots:
        g.sphere(x, y, -8, r.uniform(120, 190), mat=1, s=(1.0, r.uniform(0.7, 1.0), 0.12), phi=6, theta=12, yaw=r.uniform(0, 360))
    for i in range(46):
        d = r.uniform(-600, 4300)
        y = r.choice((-1, 1)) * (interp(LAWN, d) + r.uniform(260, 4200))
        g.sphere(CAM[0] + d, y, -12, r.uniform(200, 520), mat=1, s=(1.0, r.uniform(0.4, 0.9), r.uniform(0.05, 0.09)), phi=8, theta=14,
                 yaw=r.uniform(0, 360))
    # Footprints along the right-hand path, toward the gate.
    side = 1
    for (d0, y0), (d1, y1) in zip(FOOTPRINTS, FOOTPRINTS[1:]):
        L = math.hypot(d1 - d0, y1 - y0)
        yaw = math.degrees(math.atan2(y1 - y0, d1 - d0))
        nx, ny = -(y1 - y0) / L, (d1 - d0) / L
        steps = max(1, int(L / 68))
        for k in range(steps):
            t = (k + 0.5) / steps
            side = -side
            x = CAM[0] + d0 + (d1 - d0) * t + nx * side * 11 + r.uniform(-3, 3)
            y = y0 + (y1 - y0) * t + ny * side * 11 + r.uniform(-3, 3)
            g.sphere(x, y, z0 + th - 0.9, 16, mat=2, s=(1.0, 0.44, 0.12), phi=4, theta=8, yaw=yaw + r.uniform(-8, 8))
    return g.save("SM_OpeningGround", uv_box=300.0, angle=80.0)


# The road through the gate's middle passage, as (X, |Y|): its outer edge runs from a tapered start on the square
# before the gate, between the steps, and opens out on Pariser Platz to meet the avenue's two carriageways
# (|Y| from 1000); its inner edge is the nose of the snowy middle the two arms part around.
ROAD_OUT = [(-3100, 30), (-2950, 150), (-2750, 250), (-2450, 310), (-2000, 329), (760, 329), (1000, 375), (1300, 545),
            (1600, 790), (1900, 1000), (2600, 1000)]
ROAD_IN = [(-3100, 0), (1380, 0), (1480, 190), (1650, 470), (1900, 760), (2200, 930), (2600, 1000)]


def build_gate_road(c):
    """The slushy road through the middle passage (see ROAD_OUT), a flat slab just proud of the snow and the paving."""
    g = c.Mesh()
    z0, th = -5.0, 7.0

    def quad(pts):
        for order in (pts, pts[::-1]):
            GS.append_simple_extrude_polygon(g.m, g.opts(0), unreal.Transform(unreal.Vector(0, 0, z0), unreal.Rotator(0, 0, 0),
                                                                             unreal.Vector(1, 1, 1)),
                                             [unreal.Vector2D(px, py) for px, py in order], th)
    xs = sorted(set([x for x, _ in ROAD_OUT] + [x for x, _ in ROAD_IN] + list(range(-3000, 2600, 150))))
    for x0, x1 in zip(xs, xs[1:]):
        o0, o1, i0, i1 = interp(ROAD_OUT, x0), interp(ROAD_OUT, x1), interp(ROAD_IN, x0), interp(ROAD_IN, x1)
        if i0 == 0 and i1 == 0:
            quad([(x0, -o0), (x1, -o1), (x1, o1), (x0, o0)])
        else:
            for s in (-1, 1):
                quad([(x0, s * i0), (x1, s * i1), (x1, s * o1), (x0, s * o0)])
    return g.save("SM_GateRoad", uv_box=400.0)


def build_church(c, bc):
    """The domed church the drawing shows behind the left front: a ribbed copper dome with round windows and a
    tall lantern, on a drum of columns and tall windows, and one of its corner towers. Only what rises above the
    roofs is modelled in any detail; it stands behind the avenue's first terrace. So far away, its mouldings read
    only by tone: every cornice has a band of shaded stone under it.
    Slots: 0 stone, 1 copper, 2 gilding, 3 dark windows, 4 windows dimly lit, 5 stone in shade, 6 pale copper."""
    m = c.Mesh()
    rev = c.revolve
    SH, RIB = 5, 6
    X = DOM_X
    cy = SHOT.at_x(586, 490, X)[1]
    R = abs(SHOT.at_x(524, 490, X)[1] - cy)
    z_drum, z_spring = SHOT.at_x(586, 564, X)[2], SHOT.at_x(586, 490, X)[2]
    z_top, z_lcorn = SHOT.at_x(586, 431, X)[2], SHOT.at_x(586, 411, X)[2]
    z_lantern, z_cross = SHOT.at_x(586, 385, X)[2], SHOT.at_x(586, 366, X)[2]
    # The body under the dome.
    m.box(X - R * 0.95, X + R * 0.95, cy - R * 1.25, cy + R * 1.25, 0, z_drum - 260)
    m.box(X - R * 0.97, X + R * 0.97, cy - R * 1.28, cy + R * 1.28, z_drum - 320, z_drum - 260, mat=SH)
    m.box(X - R, X + R, cy - R * 1.33, cy + R * 1.33, z_drum - 260, z_drum - 180)
    rev(m, X, cy, z_drum - 180, [(R * 0.99, 0), (R * 0.99, 120), (R * 0.97, 180)], 0, steps=40)
    # The drum: tall round-headed windows between columns, on a pedestal course, under an entablature.
    rd = R * 0.9
    zc0, zc1 = z_drum + 150, z_spring - 240
    m.cyl(X, cy, z_drum, rd, zc1 - z_drum, steps=40)
    rev(m, X, cy, z_drum, [(rd + 84, 0), (rd + 84, 110), (rd + 70, 150)], 0, steps=40)
    n = 20
    wh = (zc1 - zc0) * 0.62
    for k in range(n):
        a = 2 * math.pi * k / n
        ca, sa = math.cos(a), math.sin(a)
        px, py = X + ca * (rd + 36), cy + sa * (rd + 36)
        m.cyl(px, py, zc0, 60, 44, steps=10)                                  # base, shaft, capital
        m.cyl(px, py, zc0 + 44, 46, zc1 - zc0 - 100, steps=10)
        m.cyl(px, py, zc1 - 56, 62, 56, steps=10)
        am = a + math.pi / n
        cm, sm_ = math.cos(am), math.sin(am)
        deg = math.degrees(am)
        lit = 4 if k % 3 == 0 else 3                                          # one in three with a dim light behind
        zw = zc0 + 150
        m.obox(X + cm * (rd + 3), cy + sm_ * (rd + 3), zw + wh / 2, 14, 150, wh, mat=lit, yaw=deg)
        m.cyl(X + cm * (rd - 6), cy + sm_ * (rd - 6), zw + wh, 75, 16, mat=lit, steps=14, pitch=-90.0, yaw=deg)
        for side in (-1, 1):                                                  # jambs, and a sill
            jx, jy = X + cm * (rd + 6) - sm_ * side * 88, cy + sm_ * (rd + 6) + cm * side * 88
            m.obox(jx, jy, zw + wh / 2, 22, 22, wh, yaw=deg)
        m.obox(X + cm * (rd + 10), cy + sm_ * (rd + 10), zw - 14, 30, 210, 28, yaw=deg)
        m.obox(X + cm * (rd + 4), cy + sm_ * (rd + 4), zw - 60, 10, 190, 60, mat=SH, yaw=deg)       # the panel under it
    rev(m, X, cy, zc1, [(rd + 104, 0), (rd + 104, 70)], 0, steps=40)                               # architrave
    rev(m, X, cy, zc1 + 70, [(rd + 92, 0), (rd + 92, 60)], SH, steps=40)                           # frieze, in shade
    rev(m, X, cy, zc1 + 130, [(rd + 100, 0), (rd + 150, 26), (rd + 150, 70), (R * 1.03, 95), (R * 1.01, 110)], 0, steps=40)
    # A parapet round the foot of the dome, with a figure standing on it at eight points.
    rev(m, X, cy, z_spring, [(rd + 128, 0), (rd + 128, 22)], SH, steps=40)
    rev(m, X, cy, z_spring + 22, [(rd + 132, 0), (rd + 132, 80), (rd + 112, 80)], 0, steps=40)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        sx, sy = X + math.cos(a) * (rd + 120), cy + math.sin(a) * (rd + 120)
        m.box(sx - 44, sx + 44, sy - 44, sy + 44, z_spring, z_spring + 150)
        m.box(sx - 52, sx + 52, sy - 52, sy + 52, z_spring + 150, z_spring + 172)
        m.add_obj(os.path.join(c.SMK, "athena_lo.obj"), 230.0 / 128.4, yaw=math.degrees(a) - 90.0, at=(sx, sy, z_spring + 172),
                  pivot=(29.0, 18.0, 0.0))                                    # the figure (a scan: see SourceArt/smk)
    # The dome rises a little steeper than a half sphere.
    hdome = z_top - z_spring

    def at(t):
        return R * math.cos(math.radians(t)) ** 0.88, hdome * math.sin(math.radians(t)) ** 0.92
    prof = [at(t) for t in range(0, 84, 4)]
    rl = R * 0.17
    prof.append((rl, hdome - 12))
    rev(m, X, cy, z_spring, prof, 1, steps=48)
    ribs = 24
    rib_prof = [(pr + 10, z_spring + pz) for pr, pz in prof]
    for k in range(ribs):
        a = 2 * math.pi * k / ribs
        bc.dome_rib(m, X, cy, a, rib_prof, 44, 30, RIB)
        # Round windows in a pale ring: a larger one low in every other bay, a smaller one higher in the bays between.
        t, rw = ((19.0, 52.0), (46.0, 36.0))[k % 2]
        am = a + math.pi / ribs
        rr, zr = at(t)
        ox, oy, oz = X + math.cos(am) * (rr - 24), cy + math.sin(am) * (rr - 24), z_spring + zr
        m.cyl(ox, oy, oz, rw + 17, 40, mat=RIB, steps=16, pitch=-(90.0 - t), yaw=math.degrees(am))
        m.cyl(ox, oy, oz, rw, 46, mat=4 if k % 4 == 0 else 3, steps=16, pitch=-(90.0 - t), yaw=math.degrees(am))
    # Gilded bands round the dome: one at its foot, one under the lantern.
    for t in (3.0, 76.0):
        rr, zr = at(t)
        rev(m, X, cy, z_spring + zr - 14, [(rr + 4, 0), (rr + 22, 8), (rr + 22, 26), (rr + 2, 34)], 2, steps=48)
    # The lantern: a ring of columns round a lit core, a cornice, a tall spire of copper, the ball and the cross.
    zl = z_top - 34
    rev(m, X, cy, zl - 28, [(rl + 64, 0), (rl + 64, 34), (rl + 26, 44)], 0, steps=20)
    m.cyl(X, cy, zl, rl - 4, z_lcorn - zl, mat=4, steps=16)
    for k in range(10):
        a = 2 * math.pi * (k + 0.5) / 10
        m.cyl(X + math.cos(a) * (rl + 10), cy + math.sin(a) * (rl + 10), zl + 10, 21, z_lcorn - zl - 10, steps=6)
    rev(m, X, cy, z_lcorn - 44, [(rl + 16, 0), (rl + 16, 30)], SH, steps=20)
    rev(m, X, cy, z_lcorn - 14, [(rl + 30, 0), (rl + 66, 16), (rl + 66, 44), (rl + 30, 56)], 0, steps=20)
    hs = z_lantern - z_lcorn - 42
    rev(m, X, cy, z_lcorn + 42, [(rl + 34, 0), (rl * 0.66, hs * 0.16), (rl * 0.4, hs * 0.4), (rl * 0.22, hs * 0.7), (11, hs)], 1,
        steps=20)
    m.sphere(X, cy, z_lantern + 24, 42, mat=2, phi=8, theta=12)
    m.cyl(X, cy, z_lantern + 50, 11, z_cross - z_lantern - 50, mat=2, steps=6)
    m.obox(X, cy, z_cross - (z_cross - z_lantern) * 0.28, 18, 170, 20, mat=2)
    # The corner tower, as drawn: a base with a dentil cornice; a low stage with a diamond medallion between
    # panels and a figure at each corner; the belfry, an arched opening between columns under a pediment, with
    # corner piers; a round drum; a ribbed copper dome; a ball and a spike.
    ty = SHOT.at_x(704, 502, X)[1]
    half = abs(SHOT.at_x(680, 502, X)[1] - SHOT.at_x(728, 502, X)[1]) / 2
    z_cup, z_ctop, z_fin = SHOT.at_x(704, 502, X)[2], SHOT.at_x(704, 477, X)[2], SHOT.at_x(704, 457, X)[2]
    zs = z_cup - 280                                                          # top of the belfry's cornice
    zb = zs - 640                                                             # the belfry's floor
    zl = zb - 420                                                             # the low stage's floor
    lo_obj = os.path.join(c.SMK, "athena_lo.obj")

    def sq(h_, z0_, z1_, mat=0):
        m.box(X - h_, X + h_, ty - h_, ty + h_, z0_, z1_, mat=mat)
    sq(half * 1.12, 0, zl - 150)
    sq(half * 1.15, zl - 220, zl - 150, SH)
    sq(half * 1.26, zl - 150, zl - 90)
    sq(half * 1.34, zl - 90, zl - 40)
    sq(half * 1.2, zl - 40, zl)
    sq(half * 1.02, zl, zb - 150)                                             # the low stage
    sq(half * 1.05, zb - 215, zb - 150, SH)
    sq(half * 1.16, zb - 150, zb - 95)
    sq(half * 1.24, zb - 95, zb - 45)
    sq(half * 1.1, zb - 45, zb)
    sq(half * 0.94, zb, zs - 190)                                             # the belfry's core
    sq(half * 0.98, zs - 190, zs - 120, SH)
    sq(half * 1.1, zs - 120, zs - 60)
    sq(half * 1.2, zs - 60, zs)
    for cxs in (-1, 1):                                                       # a figure at each corner of both stages
        for cys in (-1, 1):
            for hh, zz, sc in ((half * 1.12, zl, 150.0), (half * 1.06, zb, 120.0)):
                px, py = X + cxs * hh, ty + cys * hh
                m.box(px - 34, px + 34, py - 34, py + 34, zz, zz + 40)
                m.add_obj(lo_obj, sc / 128.4, yaw=-90.0 * cxs, at=(px, py, zz + 40), pivot=(29.0, 18.0, 0.0))
    for f, hf in ((bc.Face(m, "x", X - half, -1), half), (bc.Face(m, "x", X + half, 1), half),
                  (bc.Face(m, "y", ty - half, -1), half), (bc.Face(m, "y", ty + half, 1), half)):
        u = ty if f.axis == "x" else X
        # the dentils under the base cornice
        du = -half * 1.2
        while du < half * 1.2:
            f.box(u + du - 14, u + du + 14, half * 0.15, half * 0.22, zl - 190, zl - 150)
            du += 62.0
        # the low stage: a diamond in a ring between two sunk panels
        d2 = half * 0.02
        f.box(u - half * 0.86, u + half * 0.86, d2, d2 + 5, zl + 50, zb - 200, mat=SH)
        for sgn in (-1, 1):
            f.box(u + sgn * half * 0.56 - 40, u + sgn * half * 0.56 + 40, d2 + 5, d2 + 16, zl + 50, zb - 200)
        zm = (zl + zb - 150) / 2
        f.disc(u, d2 + 5, zm, 92, 10)
        f.disc(u, d2 + 15, zm, 68, 5, mat=SH)
        px, py = f.pt(u, d2 + 20)
        m.obox(px, py, zm, 70 if f.axis == "y" else 8, 8 if f.axis == "y" else 70, 70, roll=45.0 if f.axis == "x" else 0.0,
               pitch=45.0 if f.axis == "y" else 0.0)
        # the belfry: a shaded field between pale corner piers, the opening dark, columns either side of it
        d1 = -half * 0.06
        f.box(u - half * 0.9, u + half * 0.9, d1, d1 + 6, zb, zs - 190, mat=SH)
        ow = half * 0.22
        z0, z1 = zb + 40, zs - 240 - ow
        f.box(u - ow, u + ow, d1 + 6, d1 + 12, z0, z1, mat=3)
        f.disc(u, d1 + 6, z1, ow, 6, mat=3)
        f.disc(u, d1, z1, ow + 46, 12)                                        # the archivolt
        f.disc(u, d1 + 12, z1, ow, 4, mat=3)
        for sgn in (-1, 1):
            f.box(u + sgn * (ow + 23) - 23, u + sgn * (ow + 23) + 23, d1, d1 + 14, zb, z1)            # jambs
            f.column(u + sgn * half * 0.52, d1 + 60, zb, zs - 190, 44)
            f.box(u + sgn * half * 0.84 - 62, u + sgn * half * 0.84 + 62, d1, d1 + 40, zb, zs - 190)  # corner piers
        f.box(u - ow, u + ow, d1 + 12, d1 + 20, z0, z0 + 12)                  # a rail across the foot of the opening
        f.box(u - ow, u + ow, d1 + 12, d1 + 20, z0 + 90, z0 + 104)
        for k in range(5):
            f.box(u - ow + (k + 0.5) * ow * 0.4 - 5, u - ow + (k + 0.5) * ow * 0.4 + 5, d1 + 12, d1 + 18, z0, z0 + 90)
        # a pediment on the cornice, over the opening, its field in shade
        pw = half * 0.66
        for i in range(8):
            hw = pw * (1 - i / 8)
            f.box(u - hw, u + hw, half * 0.06, half * 0.2 + 14, zs + i * 25, zs + (i + 1) * 25)
        for i in range(5):
            hw = pw * 0.62 * (1 - i / 5)
            f.box(u - hw, u + hw, half * 0.2 + 14, half * 0.2 + 18, zs + 26 + i * 25, zs + 26 + (i + 1) * 25, mat=SH)
    rc = half * 0.74
    rev(m, X, ty, zs, [(half * 0.8, 0), (half * 0.8, 150)], 0, steps=20)                           # the drum
    rev(m, X, ty, zs + 150, [(half * 0.78, 0), (half * 0.78, 45)], SH, steps=20)
    rev(m, X, ty, zs + 195, [(half * 0.84, 0), (half * 0.95, 22), (half * 0.95, 62), (rc, 85)], 0, steps=20)
    hc = z_ctop - z_cup
    cup = [(rc, 0), (rc * 1.01, hc * 0.14), (rc * 0.95, hc * 0.38), (rc * 0.82, hc * 0.62), (rc * 0.58, hc * 0.84),
           (rc * 0.28, hc * 0.97), (rc * 0.16, hc)]
    rev(m, X, ty, z_cup, cup, 1, steps=24)
    for k in range(8):
        bc.dome_rib(m, X, ty, 2 * math.pi * (k + 0.5) / 8, [(pr + 7, z_cup + pz) for pr, pz in cup], 30, 22, RIB)
    hf = z_fin - z_ctop
    rev(m, X, ty, z_ctop - 8, [(rc * 0.22, 0), (rc * 0.22, 20), (rc * 0.1, 50), (9, hf * 0.3)], 1, steps=12)
    m.sphere(X, ty, z_ctop + hf * 0.42, 30, mat=2, phi=6, theta=10)
    m.cyl(X, ty, z_ctop + hf * 0.42, 6, hf * 0.58, mat=2, steps=6)
    # The nave between the two, so the church is one building from the street behind.
    m.box(X - R * 0.8, X + R * 0.8, min(cy, ty), max(cy, ty), 0, z_drum - 700)
    return m.save("SM_Church", uv_box=400.0, angle=40.0), (X, cy, 0.0)


def build_sky_screen(c):
    """Two upright panels with the sky on them, between the gate's ends and the fronts' inner corners, just in
    front of the square's houses: from the west they hide the houses and the avenue's roofs, so the gate, the
    wings, the church and the tower stand against open sky as drawn."""
    m = c.Mesh()
    for s in (-1, 1):
        y0, y1 = sorted((s * SCREEN_IN, s * (PF_YC + 60.0)))
        m.box(SCREEN_X - 4, SCREEN_X, y0, y1, 900, SCREEN_TOP)
    return m.save("SM_SkyScreen", uv_box=1000.0)


def tower_intro(pos, actor_scale):
    """How the Fernsehturm has to be moved and scaled, about its foot, to stand where the drawing has it, for the
    M_SolidIntro material: (shift, scale). It stays there while the camera is west of TOWER_SWAP_X. At that point
    both the drawn place (17 degrees right of the axis) and the true one (8 degrees) are behind the gate's piers,
    whatever shows through the passages, so the change is never seen."""
    dist = math.hypot(pos[0] - CAM[0], pos[1] - CAM[1])
    d = SHOT.ray(TOWER_AXIS_U, TOWER_SPHERE_V)
    t = dist / math.hypot(d[0], d[1])
    target = (CAM[0] + d[0] * t, CAM[1] + d[1] * t, CAM[2] + d[2] * t)
    return (target[0] - pos[0], target[1] - pos[1], 0.0), target[2] / (TOWER_SPHERE_Z * actor_scale)


# ------------------------------------------------------------------------------------------------------------------
# The figure's pose

# Where the left arm lies, in the figure's own frame (X to its left, Y ahead, Z up): the upper arm out to the side
# and a little back and down, the forearm along the top of the bench's back.
ARM_UPPER = (0.8, -0.5, -0.36)
ARM_FORE = (0.9, -0.2, -0.26)


def _qmul(a, b):
    """Hamilton product of quaternions (x, y, z, w): b's turn first, then a's."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def _qinv(q):
    return (-q[0], -q[1], -q[2], q[3])


def _qrot(q, v):
    x, y, z, _ = _qmul(_qmul(q, (v[0], v[1], v[2], 0.0)), _qinv(q))
    return (x, y, z)


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _arc(a, b):
    """The shortest turn that takes unit vector a to unit vector b."""
    q = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0], 1.0 + sum(x * y for x, y in zip(a, b)))
    return _unit(q) if q[3] > 1e-6 else (1.0, 0.0, 0.0, 0.0)


def arm_on_bench(c, sitting):
    """A copy of the Sitting clip with the left arm laid along the top of the bench's back, as in the drawing.
    In every frame the upper arm and forearm are turned to fixed directions in the figure's frame (each bone runs
    along its own Z to its child), so the arm rests still while the body goes on moving. Returns the new clip."""
    AL = unreal.AnimationLibrary
    eal = c.eal
    dst = c.ROOT + "/Anim/KhizerSittingArmOnBench"       # outside the rig's folder, which is searched for "Sitting"
    if eal.does_asset_exist(dst):
        eal.delete_asset(dst)
    anim = eal.duplicate_asset(sitting.get_path_name().split(".")[0], dst)
    chain = ["Hips", "Spine", "Spine1", "Spine2", "LeftShoulder"]
    n = AL.get_num_frames(anim) + 1
    keys = {"LeftArm": ([], [], []), "LeftForeArm": ([], [], [])}
    for f in range(n):
        frame = min(f, AL.get_num_frames(anim))

        def local(bone):
            t = AL.get_bone_pose_for_frame(anim, bone, frame, False)
            return t, (t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w)
        parent = (0.0, 0.0, 0.0, 1.0)
        for bone in chain:
            parent = _qmul(parent, local(bone)[1])
        prev = parent
        for bone, want in (("LeftArm", ARM_UPPER), ("LeftForeArm", ARM_FORE)):
            t, q = local(bone)
            now = _qmul(prev, q)
            turned = _qmul(_arc(_unit(_qrot(now, (0.0, 0.0, 1.0))), _unit(want)), now)
            lq = _unit(_qmul(_qinv(prev), turned))
            keys[bone][0].append(t.translation)
            keys[bone][1].append(unreal.Quat(lq[0], lq[1], lq[2], lq[3]))
            keys[bone][2].append(t.scale3d)
            prev = turned
    ctl = anim.controller
    ctl.open_bracket("Arm on the bench", False)
    for bone, (pos, rot, scl) in keys.items():
        ctl.set_bone_track_keys(bone, pos, rot, scl, False)
    ctl.close_bracket(False)
    eal.save_loaded_asset(anim)
    c.log(f"arm on bench: {n} keys on {list(keys)}")
    return anim


# ------------------------------------------------------------------------------------------------------------------
# Placement


def place_park(c):
    """The bench and the four lanterns of the opening view, with their light."""
    place, mi = c.place, c.mi
    # The bench, in pale weathered wood, a little snow on its top edges.
    wood = mi(c.m_solid, "MI_BenchWood", {"Roughness": 0.75, "SnowAmount": 1.0, "SnowFrom": 0.72}, {"Color": (0.30, 0.19, 0.115)})
    iron = mi(c.m_solid, "MI_BenchIron", {"Roughness": 0.5, "Metallic": 0.5, "SnowAmount": 0.0}, {"Color": (0.03, 0.03, 0.035)})
    place(build_bench(c), [wood, iron], (BENCH_X, BENCH_Y, 0), yaw=0.0, label="ParkBench")
    # The lamps' light reaches him: a warm edge on the bench and his shoulders from ahead and to the left, where
    # the nearer lantern stands, so he is a figure and not a cut-out against the snow.
    c.spot_light((BENCH_X + 430.0, BENCH_Y - 420.0, 400.0), 134.0, -27.0, 150.0, 1300.0, (255, 196, 140), 30.0, "BenchRim")

    # Lanterns, each with its light. Seen this close the street lamps' glass burns out: these glow softly, so the
    # lantern keeps its shape, its bars and its roof; the pool of light on the snow under it does the shining.
    sm_lamp = build_lamp(c)
    glass = mi(c.m_solid, "MI_ParkLanternGlass", {"Roughness": 0.2, "EmissiveStrength": 0.34, "SnowAmount": 0.0},
               {"Color": (0.3, 0.23, 0.15), "EmissiveColor": (1.0, 0.68, 0.36)})
    for i, (u, v, v_top) in enumerate(LAMPS):
        x, y = SHOT.ground(u, v)
        k = (SHOT.at_x(u, v_top, x)[2]) / LAMP_H
        place(sm_lamp, [c.iron, glass], (x, y, 0), yaw=30.0, label=f"ParkLantern_{i}", scale=(k, k, k))
        c.point_light((x, y, 430 * k), 78.0, 2300.0, (255, 196, 138), label=f"ParkLanternLight_{i}")


def place_scene(c, sm_trees, sm_hero_trees):
    """Everything of the opening view west of the gate, and the wings. Called with the level open."""
    place, mi = c.place, c.mi
    place(build_wings(c), [c.stone, c.stone_dark, c.column_stone, c.stone_shade, c.stone_line], (0, 0, 0), label="GateWings")
    # The paths: snow trodden firm, a shade darker than the lawns' fresh snow, and the footprints pressed into them.
    paths = c.cover("MI_PathSnow", "snow_03", "snow_02", {"PaveTile": 260.0, "SnowTile": 230.0, "Cover": 0.4, "Trample": 0.5,
                                                          "PaveNormalStrength": 0.6, "SnowNormalStrength": 0.6},
                    pave_tint=(1.28, 1.35, 1.5))
    prints = c.cover("MI_Footprints", "snow_03", "snow_02", {"PaveTile": 200.0, "SnowTile": 230.0, "Cover": 0.0,
                                                             "PaveNormalStrength": 0.4},
                     pave_tint=(0.4, 0.46, 0.62))
    place(build_ground(c), [paths, c.snow_pile, prints], (0, 0, 0), label="OpeningGround", shadow=False)
    place(build_gate_road(c), [c.slush], (0, 0, 0), label="GateRoad", shadow=False)

    place_park(c)

    # Trees: each as wide as its trunk is drawn and as tall as its crown reaches.
    for i, (u, v, w, top, hero) in enumerate(TREES):
        x, y = SHOT.ground(u, v)
        mesh = sm_hero_trees[i % len(sm_hero_trees)] if hero else sm_trees[i % len(sm_trees)]
        b = mesh.get_bounding_box()
        trunk = w / SHOT.scale(x)                                         # the trunk's width in cm
        sxy = min(max(trunk / 60.0, 0.9), 1.6)
        sz = top / max(b.max.z, 1.0)
        place(mesh, [c.bark], (x, y, 0), yaw=TREE_YAW.get(i, (i * 67.0) % 360.0), label=f"OpeningTree_{i}", scale=(sxy, sxy, sz))


def place_church(c, bc):
    """The church and the sky screen it is drawn in front of (see SCREEN_X)."""
    mi = c.mi
    mesh, pivot = build_church(c, bc)
    pull = {"IntroX": SCREEN_OFF_X, "IntroPull": 1.0, "IntroPullX": CHURCH_PULL_X, "SnowAmount": 1.0, "SnowFrom": 0.5,
            "Haze": 0.6, "IntroHaze": 0.12, "HazeStart": 12000.0, "CutX": -380.0, "CutZ": WING_EAVE - 20.0}

    def intro(name, color, **scalars):
        inst = mi(c.m_solid_intro, name, dict(pull, **scalars), {"Color": color, "IntroPivot": pivot})
        return inst
    # The stone is faintly floodlit from below, as the tower is. Snow lies only on the dome's crown, so the copper
    # keeps its colour; the ribs and the window rings are a paler verdigris.
    mats = [intro("MI_ChurchStone", (0.3, 0.26, 0.21), Roughness=0.85, UpLight=0.22, UpLightTop=9000.0),
            intro("MI_ChurchCopper", (0.06, 0.22, 0.09), Roughness=0.6, SnowAmount=0.7, SnowFrom=0.8),
            intro("MI_ChurchGilding", (0.9, 0.68, 0.3), Roughness=0.3, Metallic=1.0, SnowAmount=0.0),
            intro("MI_ChurchWindows", (0.02, 0.022, 0.028), Roughness=0.15, SnowAmount=0.0),
            intro("MI_ChurchLitWindows", (0.05, 0.04, 0.03), Roughness=0.3, SnowAmount=0.0, EmissiveStrength=0.26),
            intro("MI_ChurchShade", (0.15, 0.14, 0.135), Roughness=0.9, SnowAmount=0.0),
            intro("MI_ChurchRib", (0.36, 0.58, 0.34), Roughness=0.6, SnowAmount=0.7, SnowFrom=0.8)]
    a = c.place(mesh, mats, (0, 0, 0), label="Church", shadow=False)
    a.static_mesh_component.set_editor_property("bounds_scale", 8.0)
    screen = mi(c.m_sky_screen, "MI_SkyScreen", {"HideX": SCREEN_OFF_X, "FadeFrom": SCREEN_TOP - 1000.0, "FadeTo": SCREEN_TOP,
                                                 "EdgeFrom": SCREEN_IN, "EdgeTo": SCREEN_IN + 480.0,
                                                 # nothing of it below the passages' cornice, as the camera sees it: under
                                                 # their roofs the square's houses show, not a sky that cuts them off
                                                 "CutX": -380.0, "CutZ": WING_EAVE - 20.0})
    c.place(build_sky_screen(c), [screen], (0, 0, 0), label="SkyScreen", shadow=False)
