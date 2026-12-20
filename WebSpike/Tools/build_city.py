"""
The ride east from the Brandenburger Tor to Alexanderplatz, on a snowy evening.

Called from build_gate_scene.py, which owns the helpers (Mesh, mi, place, lights) and the shared materials.
The route runs along +X (east); -Y is north (left), +Y is south (right). Distances along the route are compressed
to about a fifth of the real city so the ride stays short, while landmarks keep believable proportions.

  x      0  Brandenburger Tor
  x   600 .. 5000   Pariser Platz
  x  5000 .. 31000  Unter den Linden (lime trees down the middle, Humboldt University, Staatsoper, Zeughaus)
  x 31000 .. 34000  Kupfergraben, crossed by the Schlossbrücke with its marble statues
  x 34000 .. 47000  Museumsinsel: Lustgarten, Altes Museum and the Berliner Dom (left), Humboldt Forum (right)
  x 47000 .. 51500  the Spree, crossed by the Liebknechtbrücke
  x 51500 .. 60500  Karl-Liebknecht-Straße: Marienkirche and the Fernsehturm (right), panel blocks (left)
  x 60500 .. 62500  Alexanderplatz station on its viaduct, over the road
  x 62500 .. 72000  Alexanderplatz: Weltzeituhr, a Ferris wheel, Park Inn tower
"""
import math
import random

import unreal

RIVERS = ((31000.0, 34000.0), (47000.0, 51500.0))  # Kupfergraben, Spree (x ranges)
WATER_Z = -300.0
TOWER_X, TOWER_Y = 57300.0, 8800.0      # keep in step with TV_TOWER_POS in build_gate_scene.py
PLAZA_X0 = 62600.0                      # Alexanderplatz begins behind the station
FORECOURT = (54800.0, 60200.0)          # the paved forecourt of the Fernsehturm, behind the south pavement (x range)
PAVILION_R = (1800.0, 2700.0)           # inner and outer radius of the pavilion around the tower's foot
CHURCH = (52700.0, 54400.0, 6700.0, 8100.0)   # Marienkirche nave: x0, x1, y0, y1 (its tower stands west of x0)


class Ctx:
    """The gate script's globals and locals, as attributes."""

    def __init__(self, g, l):
        self.__dict__.update(g)
        self.__dict__.update(l)


# ----------------------------------------------------------------------------------------------------------------
# Materials


def make_facade_material(c, plaster):
    """Plaster facades whose windows are drawn by the shader: rows of tall windows on every storey, shop windows on
    the ground floor, some of them lit warm. One material serves every building; instances set colour and rhythm."""
    m = c.new_material("M_Facade")
    wp = c.ex(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
    nrm = c.ex(m, unreal.MaterialExpressionVertexNormalWS, -1600, 120)
    obj = c.ex(m, unreal.MaterialExpressionObjectPositionWS, -1600, 240)
    uv = c.ex(m, unreal.MaterialExpressionTextureCoordinate, -1600, 360)
    base = c.texparam(m, -1200, -500, "BaseTex", plaster["diff"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    link = c.link
    link(uv, base, "UVs")
    code = (
        # Facade coordinates: along the wall (u) and up (v). Roofs and ledges get no windows.
        "float3 n = normalize(N);"
        "float roof = step(0.5, abs(n.z));"
        "float u = abs(n.x) > abs(n.y) ? P.y : P.x;"
        "float v = P.z - Z0;"
        "float bay = u / Bay; float cell = floor(bay); float fu = frac(bay);"
        "float seed = frac(sin(dot(O.xy, float2(0.0137, 0.0071))) * 1731.7);"
        "float win = 0; float lit = 0; float frame = 0; float shade = 0; float k = -1;"
        "if (v < Ground) {"
        "  float fv = v / Ground;"
        "  float inw = step(0.1, fu) * step(fu, 0.9) * step(0.08, fv) * step(fv, 0.78);"
        "  float inf = step(0.07, fu) * step(fu, 0.93) * step(0.05, fv) * step(fv, 0.82);"
        "  win = inw; frame = inf - inw; k = -1;"
        "  shade = inw * smoothstep(0.6, 0.78, fv);"
        "} else {"
        "  float s = (v - Ground) / Storey; k = floor(s); float fv = frac(s);"
        "  float ok = step(k, Floors - 1.0);"
        "  float inw = step(0.3, fu) * step(fu, 0.7) * step(0.22, fv) * step(fv, 0.84) * ok;"
        "  float inf = step(0.265, fu) * step(fu, 0.735) * step(0.19, fv) * step(fv, 0.88) * ok;"
        "  float sill = step(0.25, fu) * step(fu, 0.75) * step(0.15, fv) * step(fv, 0.19) * ok;"
        "  win = inw; frame = saturate(inf - inw + sill);"
        "  shade = inw * smoothstep(0.7, 0.84, fv);"
        "}"
        "win *= 1.0 - roof; frame *= 1.0 - roof;"
        "float h = frac(sin(dot(float3(cell, k, seed * 97.0), float3(12.9898, 78.233, 37.719))) * 43758.5453);"
        "lit = win * step(h, (k < 0 ? Shop : Lit));"
        "return float4(win, lit, frame, shade);"
    )
    w = c.custom(m, -900, 0, code, ["P", "N", "O", "Z0", "Bay", "Storey", "Ground", "Floors", "Lit", "Shop"],
                 unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    for e, n in ((wp, "P"), (nrm, "N"), (obj, "O")):
        link(e, w, n)
    params = (("Z0", 0.0), ("Bay", 360.0), ("Storey", 370.0), ("Ground", 520.0), ("Floors", 5.0), ("Lit", 0.32),
              ("Shop", 0.6))
    for i, (n, v) in enumerate(params):
        link(c.scalar(m, -1200, 100 + i * 70, n, v), w, n)
    tint = c.vector(m, -1200, -650, "Tint", (0.85, 0.8, 0.7))
    warm = c.vector(m, -1200, 650, "WindowGlow", (1.0, 0.62, 0.32))
    glow = c.scalar(m, -1200, 750, "GlowStrength", 6.0)
    col = c.custom(m, -500, -300,
                   "float3 plaster = B * T;"
                   "float3 glass = float3(0.012, 0.014, 0.018);"
                   "float3 c = lerp(plaster, plaster * 0.55, W.z);"
                   "c = lerp(c, glass, W.x);"
                   "return c;", ["B", "T", "W"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(base, col, "B", "RGB")
    link(tint, col, "T")
    link(w, col, "W")
    rough = c.custom(m, -500, 0, "return lerp(0.85, 0.08, W.x);", ["W"])
    link(w, rough, "W")
    em = c.custom(m, -500, 300, "float far = 1.0 - 0.8 * saturate((length(P - C) - 12000.0) / 14000.0);"
                                "return W.y * G * S * (1.0 - 0.6 * W.w) * far;",
                  ["W", "G", "S", "P", "C"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(w, em, "W")
    link(wp, em, "P")
    link(c.ex(m, unreal.MaterialExpressionCameraPositionWS, -800, 500), em, "C")
    link(warm, em, "G")
    link(glow, em, "S")
    mask = c.snow_mask(m, 0, 600)
    c.finish(m, col, rough, None, mask, emissive=em)
    return c.compile_save(m)


def make_water_material(c):
    """Dark river water: low roughness so it mirrors the evening sky and lamps, with wind ripples moving across it
    (a sum of travelling waves, as a world-space normal)."""
    m = c.new_material("M_Water")
    m.set_editor_property("tangent_space_normal", False)
    # Translucent over a mirrored copy of the riverside (placed below the surface), which reads as reflections.
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    wp = c.ex(m, unreal.MaterialExpressionWorldPosition, -1200, 0)
    t = c.ex(m, unreal.MaterialExpressionTime, -1200, 100)
    waves = [(0.83, 0.55, 0.0011, 0.7, 0.5), (-0.31, 0.95, 0.0019, 1.0, 0.35), (0.97, -0.24, 0.0033, 1.4, 0.22),
             (0.12, -0.99, 0.0055, 1.9, 0.14), (-0.71, -0.7, 0.009, 2.5, 0.08), (0.45, 0.89, 0.015, 3.2, 0.05)]
    body = "float2 g = float2(0, 0); float2 p = P.xy;"
    for dx, dy, f, sp, a in waves:
        body += (f"{{ float2 d = float2({dx}, {dy}); float ph = dot(d, p) * {f} * 6.2831 + T * {sp};"
                 f" g += d * cos(ph) * {a}; }}")
    body += "g *= S * (1.0 - 0.6 * saturate(length(P - C) / 15000.0)); return normalize(float3(-g.x, -g.y, 1.0));"
    n = c.custom(m, -700, 0, body, ["P", "T", "S", "C"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    c.link(c.ex(m, unreal.MaterialExpressionCameraPositionWS, -1200, 300), n, "C")
    c.link(wp, n, "P")
    c.link(t, n, "T")
    c.link(c.scalar(m, -1200, 200, "Choppiness", 0.22), n, "S")
    c.out(n, unreal.MaterialProperty.MP_NORMAL)
    c.out(c.vector(m, -700, -300, "Color", (0.012, 0.022, 0.03)), unreal.MaterialProperty.MP_BASE_COLOR)
    c.out(c.scalar(m, -700, 300, "Roughness", 0.05), unreal.MaterialProperty.MP_ROUGHNESS)
    # How much of the mirrored riverside shows through: the rest is the water's own dark colour and sky glints.
    c.out(c.scalar(m, -1200, 600, "Opacity", 0.55), unreal.MaterialProperty.MP_OPACITY)
    c.out(c.scalar(m, -700, 400, "Specular", 0.6), unreal.MaterialProperty.MP_SPECULAR)
    return c.compile_save(m)


def make_streak_material(c):
    """The broken column of light a lamp throws across rippled water: additive, soft across its width, fading
    along its length, and shimmering as the ripples move."""
    m = c.new_material("M_LightStreak")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    lp = c.ex(m, unreal.MaterialExpressionLocalPosition, -1000, 0)
    wp = c.ex(m, unreal.MaterialExpressionWorldPosition, -1000, 100)
    t = c.ex(m, unreal.MaterialExpressionTime, -1000, 200)
    col = c.vector(m, -1000, 300, "Color", (1.0, 0.62, 0.3))
    k = c.scalar(m, -1000, 400, "Strength", 3.0)
    e = c.custom(m, -600, 0,
                 "float u = L.x / 50.0; float v = L.y / 50.0;"
                 "float across = exp(-u * u * 5.0);"
                 "float along = (1.0 - smoothstep(0.15, 1.0, abs(v))) * (0.55 + 0.45 * saturate(-v));"
                 "float sh = 0.5 + 0.5 * sin(P.y * 0.045 + T * 2.6) * sin(P.y * 0.017 - T * 1.1 + P.x * 0.01);"
                 "float broken = smoothstep(0.25, 0.75, sh);"
                 "return C * K * across * along * (0.25 + 0.75 * broken);",
                 ["L", "P", "T", "C", "K"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for a, n in ((lp, "L"), (wp, "P"), (t, "T"), (col, "C"), (k, "K")):
        c.link(a, e, n)
    c.out(e, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return c.compile_save(m)


# ----------------------------------------------------------------------------------------------------------------
# Building blocks


def building(b, x0, x1, face_y, side, depth, height, mat, roof_mat, ground=520.0, cornice=True, mansard=True):
    """A city block facade from x0 to x1. side = -1 for the north (left) side, +1 for the south (right) side;
    face_y is the street face, the block extends away from the street by depth."""
    y_face = face_y
    y_back = face_y + side * depth
    y0, y1 = sorted((y_face, y_back))
    b.box(x0, x1, y0, y1, 0, height, mat=mat)
    out = -side  # direction toward the street
    # Ground-floor band and the main cornice, projecting toward the street (and around the corners).
    b.box(x0 - 8, x1 + 8, *sorted((y_face - out * 30, y_face + out * 12)), ground - 30, ground, mat=mat)
    if cornice:
        b.box(x0 - 30, x1 + 30, *sorted((y_face - out * 40, y_face + out * 45)), height - 55, height, mat=mat)
        b.box(x0 - 18, x1 + 18, *sorted((y_face - out * 40, y_face + out * 25)), height - 95, height - 55, mat=mat)
    if mansard:
        rh = 380.0
        inset = 170.0
        d = depth - 60
        # Profile in the extrude frame: local X = up, local Y = away from the street (sign handled by yaw).
        pts = [(0.0, 0.0), (0.0, d), (rh, d - inset * 0.4), (rh, inset)]
        b.m_extrude_x(pts, x0 + 15, x1 - 15, y_face + side * 30, height, side, roof_mat)
        # Chimney stacks along the ridge.
        cr = random.Random(int(x0 * 7 + face_y))
        xx = x0 + cr.uniform(300, 700)
        while xx < x1 - 300:
            yy = y_face + side * cr.uniform(d * 0.35, d * 0.75)
            b.box(xx - 45, xx + 45, yy - 70, yy + 70, height, height + rh + cr.uniform(120, 260), mat=mat)
            xx += cr.uniform(700, 1400)


def add_extrude_x(MeshCls):
    """Mesh.m_extrude_x: extrude a profile (up, away) along the X axis from x0 to x1, at street face y, base z."""
    def m_extrude_x(self, pts, x0, x1, y, z, side, mat):
        prof = [(px, py * side) for px, py in pts]
        # Extruded in both windings: one copy came out inside-out (dark, without snow, showing its far side).
        # Whichever copy faces outward is drawn and the other is back-face culled.
        for order in (prof, prof[::-1]):
            unreal.GeometryScript_Primitives.append_simple_extrude_polygon(
                self.m, self.opts(mat),
                unreal.Transform(unreal.Vector(x1, y, z), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0), unreal.Vector(1, 1, 1)),
                [unreal.Vector2D(px, py) for px, py in order], x1 - x0)
    MeshCls.m_extrude_x = m_extrude_x


def street_side(c, r, b, x0, x1, side, face, mats, roof_mat, gaps=(), skip=()):
    """Fill one side of a street with buildings of varying width, height and colour, leaving gaps for cross streets."""
    x = x0
    while x < x1 - 600:
        w = r.uniform(2400, 4600)
        xe = min(x + w, x1)
        if x1 - xe < 1500:
            xe = x1
        g = next(((ga, gb) for ga, gb in gaps if ga < xe and gb > x), None)
        if g:
            if g[0] - x > 900:
                xe = g[0]
            else:
                x = g[1]
                continue
        if not any(sa < xe and sb > x for sa, sb in skip):
            h = r.choice((2050, 2200, 2350, 2500))
            building(b, x, xe, face, side, r.uniform(2600, 3800), h, r.choice(mats), roof_mat,
                     mansard=r.random() < 0.8)
        x = xe + r.choice((0, 0, 0, 60))


def ground_cut(c):
    """Snow ground everywhere except the river channels; granite quay walls down to the water."""
    g = c.Mesh()
    xs = [-60000.0]
    for a, bb in RIVERS:
        xs += [a, bb]
    xs.append(100000.0)
    for i in range(0, len(xs), 2):
        g.box(xs[i], xs[i + 1], -60000, 60000, -30, 0)
    quay = c.Mesh()
    for a, bb in RIVERS:
        # Quay walls, continued below the water as their own mirror image (the water is see-through over the
        # mirrored riverside that makes its reflections).
        # They stop at the bridge, whose parapets take over: across the road they would show as a dark step.
        for ya, yb in ((-60000, -3555), (3555, 60000)):
            quay.box(a - 120, a, ya, yb, 2 * WATER_Z - 25, 25)
            quay.box(bb, bb + 120, ya, yb, 2 * WATER_Z - 25, 25)
    return g.save("SM_CityGround", uv_box=500.0), quay.save("SM_Quays", uv_box=250.0, angle=60.0)


def roads(c):
    """Slush lanes, snowy sidewalks with kerbs, and the central promenade of Unter den Linden."""
    lanes, walks, kerbs = c.Mesh(), c.Mesh(), c.Mesh()
    # The road ends at the station: Alexanderplatz beyond it is a pedestrian square (paved in build()).
    segs = [(800, 31000), (34000, 47000), (51500, PLAZA_X0)]
    for xa, xb in segs:
        for sgn in (-1, 1):
            ya, yb = sorted((sgn * 1000, sgn * 3600))
            lanes.box(max(xa, 800), xb, ya, yb, -5, 1.2)
            wa, wb = sorted((sgn * 3600, sgn * 5200))
            walks.box(max(xa, 5000) if xa < 5000 else xa, xb, wa, wb, -5, 9)
            ka, kb = sorted((sgn * 3582, sgn * 3618))
            kerbs.box(max(xa, 5000) if xa < 5000 else xa, xb, ka, kb, -5, 12)
            if xa <= 31000 and xb >= 5200:
                ma, mb = sorted((sgn * 985, sgn * 1015))
                kerbs.box(max(xa, 5200), min(xb, 30800), ma, mb, -5, 12)
    # Bridge decks carry the road over the water: snow with slush lanes (the bridge models add parapets and arches).
    decks = c.Mesh()
    for a, bb in RIVERS:
        decks.box(a - 130, bb + 130, -3560, 3560, -5, 0.8)
        for sgn in (-1, 1):
            lanes.box(a - 130, bb + 130, *sorted((sgn * 1200, sgn * 3000)), -5, 1.2)
    return (lanes.save("SM_CityLanes", uv_box=400.0), walks.save("SM_CityWalks", uv_box=300.0),
            kerbs.save("SM_CityKerbs", uv_box=100.0, angle=60.0), decks.save("SM_BridgeDecks", uv_box=400.0))


def bridge(c, name, a, bb, half_w, arches, statues=False):
    """A stone arch bridge over the channel from x=a to x=bb: deck, arch rings on both faces, piers and parapets."""
    m = c.Mesh()
    span = bb - a
    m.box(a - 200, bb + 200, -half_w, half_w, -140, -2)                      # deck slab, just under the ground's level
    n = arches
    pier_w = 260.0
    clear = (span - (n - 1) * pier_w) / n
    for sgn in (-1, 1):
        yf0, yf1 = sorted((sgn * half_w, sgn * (half_w - 60)))
        # Spandrel wall from the deck down to the water, pierced by the arches (built as voussoir blocks).
        for i in range(n):
            xs = a + i * (clear + pier_w)
            xe = xs + clear
            cx = (xs + xe) / 2
            rad = clear / 2
            rise = min(rad, abs(WATER_Z) - 160)
            steps = 18
            for k in range(steps):
                t0 = math.pi * k / steps
                t1 = math.pi * (k + 1) / steps
                tm = (t0 + t1) / 2
                px = cx - math.cos(tm) * rad
                pz = -140 - (abs(WATER_Z) - 140) + math.sin(tm) * rise
                seg = rad * (t1 - t0) * 1.15
                ang = math.degrees(math.atan2(math.cos(tm) * rise, math.sin(tm) * rad))
                m.obox(px, sgn * (half_w - 40), pz, seg, 100, 70, mat=0, pitch=-ang + 0.0)
            # Fill above the arch ring up to the deck.
            for k in range(8):
                xa_ = xs + clear * k / 8
                xb_ = xs + clear * (k + 1) / 8
                xm = (xa_ + xb_) / 2
                rel = (xm - cx) / rad
                top_of_arch = -140 - (abs(WATER_Z) - 140) + math.sqrt(max(0.0, 1 - rel * rel)) * rise + 35
                if top_of_arch < -140:
                    m.box(xa_, xb_, yf0, yf1, top_of_arch, -140, mat=0)
        # Piers (with cutwaters) between the arches.
        for i in range(1, n):
            px = a + i * (clear + pier_w) - pier_w
            m.box(px, px + pier_w, yf0, yf1, WATER_Z - 50, -140, mat=0)
        # Parapet: a low wall with a coping stone, and pedestals for lamps or statues.
        pa, pb = sorted((sgn * half_w, sgn * (half_w - 45)))
        m.box(a - 200, bb + 200, pa, pb, 0, 95, mat=0)
        m.box(a - 210, bb + 210, pa - 8, pb + 8, 95, 112, mat=0)
    # Piers through the full width under the deck.
    for i in range(1, n):
        px = a + i * (clear + pier_w) - pier_w
        m.box(px, px + pier_w, -half_w + 60, half_w - 60, WATER_Z - 50, -140, mat=0)
    return m.save(name, uv_box=300.0, angle=50.0)


def figure_mesh(c, seed):
    r = random.Random(seed)
    m = c.Mesh()
    m.box(-75, 75, -75, 75, 0, 260, mat=0)                                    # pedestal
    m.box(-90, 90, -90, 90, 0, 30, mat=0)
    m.box(-88, 88, -88, 88, 240, 270, mat=0)
    # Two figures on top, a standing one and a leaning one.
    for k, (dx, h, lean) in enumerate(((-20, 210, 6), (30, 175, -14))):
        m.cone(dx, 0, 270, 40, 26, h * 0.55, steps=10, mat=1, pitch=lean)       # robe / legs
        m.capsule(dx + lean * 1.5, 0, 270 + h * 0.62, 21, h * 0.22, mat=1)     # torso
        m.sphere(dx + lean * 2.0, 0, 270 + h * 0.86, 13, mat=1)                # head
        m.capsule(dx + 18, 12, 270 + h * 0.66, 6, h * 0.25, mat=1, pitch=-60 + r.uniform(-20, 20))  # arm
    m.obox(-45, 0, 270 + 160, 8, 90, 120, mat=1, roll=20)                       # wing
    m.obox(-50, 0, 270 + 180, 8, 70, 90, mat=1, roll=-25)
    return m.save(f"SM_BridgeStatue_{seed}", uv_box=120.0, angle=50.0)


def altes_museum(c):
    """Schinkel's Altes Museum: a long Ionic colonnade on a podium with a broad stair, and the rotunda block."""
    m = c.Mesh()
    x0, x1 = 34600.0, 41400.0
    yf = -11800.0                                                              # colonnade faces +Y (the Lustgarten)
    m.box(x0, x1, yf - 4200, yf, 0, 320, mat=0)                                # podium
    m.box(37000, 39000, yf, yf + 900, 0, 60, mat=0)                            # stair
    for k in range(1, 5):
        m.box(37000, 39000, yf, yf + 900 - k * 200, 0, 60 + k * 65, mat=0)
    m.box(x0 + 300, x1 - 300, yf - 4000, yf - 700, 320, 1800, mat=0)          # hall behind the columns
    m.box(x0 + 300, x1 - 300, yf - 700, yf - 680, 320, 1450, mat=1)           # dark back wall of the portico
    n = 18
    for i in range(n):
        x = x0 + 350 + i * (x1 - x0 - 700) / (n - 1)
        m.extrude(c.fluted(62, 20), x, yf - 250, 320, 1120)
        m.box(x - 85, x + 85, yf - 335, yf - 165, 1440, 1480, mat=0)            # Ionic capital (abacus)
        for s in (-1, 1):
            m.cyl(x + s * 62, yf - 250, 1415, 22, 20, steps=12, roll=90)        # volutes
    m.box(x0 + 120, x1 - 120, yf - 420, yf, 1480, 1640, mat=0)                # entablature
    m.box(x0 + 80, x1 - 80, yf - 460, yf + 40, 1640, 1760, mat=0)             # cornice
    for i in range(18):                                                         # eagles on the cornice
        x = x0 + 350 + i * (x1 - x0 - 700) / 17
        m.box(x - 25, x + 25, yf - 10, yf + 20, 1760, 1830, mat=0)
    m.box(36600, 39400, yf - 3500, yf - 1000, 1800, 2700, mat=0)              # rotunda block
    m.box(36550, 39450, yf - 3550, yf - 950, 2650, 2720, mat=0)
    return m.save("SM_AltesMuseum", uv_box=380.0, angle=40.0)


class Face:
    """One facade plane of a building: axis 'x' or 'y' is the plane's normal axis, at its coordinate, out = +1/-1
    which way is outside. Boxes are given as (along u0..u1, outward d0..d1, z0..z1)."""

    def __init__(self, m, axis, at, out):
        self.m, self.axis, self.at, self.out = m, axis, at, out

    def box(self, u0, u1, d0, d1, z0, z1, mat=0):
        a, b = sorted((self.at + self.out * d0, self.at + self.out * d1))
        if self.axis == "y":
            self.m.box(u0, u1, a, b, z0, z1, mat=mat)
        else:
            self.m.box(a, b, u0, u1, z0, z1, mat=mat)

    def pt(self, u, d):
        return (u, self.at + self.out * d) if self.axis == "y" else (self.at + self.out * d, u)

    def disc(self, u, d, z, r, h, mat=0, steps=16):
        x, y = self.pt(u, d)
        if self.axis == "y":
            self.m.cyl(x, y, z, r, h, mat=mat, steps=steps, roll=90)
        else:
            self.m.cyl(x, y, z, r, h, mat=mat, steps=steps, pitch=90)

    def column(self, u, d, z0, z1, r, mat=0):
        x, y = self.pt(u, d)
        self.m.cyl(x, y, z0, r, z1 - z0 - r * 1.1, mat=mat, steps=12)
        self.m.cone(x, y, z1 - r * 1.1, r, r * 1.35, r * 0.9, mat=mat, steps=12)        # capital
        self.m.box(x - r * 1.45, x + r * 1.45, y - r * 1.45, y + r * 1.45, z1 - r * 0.2, z1, mat=mat)
        self.m.box(x - r * 1.3, x + r * 1.3, y - r * 1.3, y + r * 1.3, z0, z0 + r * 0.5, mat=mat)

    def arched(self, u, d, z, w, h, mat_glass=2, frame=22.0):
        """Tall round-headed window: a moulded frame, the glass, a keystone."""
        r = w / 2
        self.box(u - r - frame, u + r + frame, d, d + 6, z - frame, z + h, mat=0)
        self.disc(u, d + 6, z + h, r + frame, 6, mat=0)
        self.box(u - r, u + r, d + 8, d + 14, z, z + h, mat=mat_glass)
        self.disc(u, d + 14, z + h, r, 6, mat=mat_glass)
        # Stone tracery: two mullions, a transom and a ring under the arch, so the glow reads as a church window.
        for du in (-r / 3, r / 3):
            self.box(u + du - 6, u + du + 6, d + 14, d + 20, z, z + h + r * 0.75, mat=0)
        self.box(u - r, u + r, d + 14, d + 20, z + h * 0.62, z + h * 0.62 + 12, mat=0)
        self.box(u - r, u + r, d + 14, d + 20, z + h - 6, z + h + 6, mat=0)
        self.box(u - 18, u + 18, d + 6, d + 22, z + h + r - 10, z + h + r + frame + 16, mat=0)
        self.box(u - r - frame - 10, u + r + frame + 10, d, d + 22, z - frame - 14, z - frame, mat=0)   # sill

    def statue(self, u, d, z, s=1.0, mat=0):
        x, y = self.pt(u, d)
        self.m.box(x - 30 * s, x + 30 * s, y - 30 * s, y + 30 * s, z, z + 50 * s, mat=mat)
        self.m.cone(x, y, z + 50 * s, 28 * s, 16 * s, 110 * s, mat=mat, steps=8)
        self.m.sphere(x, y, z + 175 * s, 14 * s, mat=mat, phi=4, theta=6)
        self.m.capsule(x + 14 * s, y, z + 120 * s, 6 * s, 50 * s, mat=mat, pitch=-35)


def dome_rib(m, cx, cy, ang, prof, w, t, mat):
    """A rib running up a lathed dome along its profile, as a swept rectangle."""
    ca, sa = math.cos(ang), math.sin(ang)
    path = [unreal.Vector(cx + ca * r, cy + sa * r, z) for r, z in prof]
    unreal.GeometryScript_Primitives.append_simple_swept_polygon(
        m.m, m.opts(mat), unreal.Transform(),
        [unreal.Vector2D(-t / 2, -w / 2), unreal.Vector2D(t / 2, -w / 2), unreal.Vector2D(t / 2, w / 2), unreal.Vector2D(-t / 2, w / 2)],
        path, False, True, 1.0, 1.0)


def humboldt_forum(c, b):
    """The rebuilt palace: a long baroque block (facade material) and the copper dome over the west portal."""
    building(b, 34900, 46600, 4600, +1, 6000, 2900, 4, 6, ground=700.0, mansard=False)
    d = c.Mesh()
    cx, cy = 35700.0, 7600.0
    d.box(cx - 900, cx + 900, cy - 900, cy + 900, 2900, 3400, mat=0)
    d.cyl(cx, cy, 3400, 760, 900, steps=32, mat=0)
    for i in range(12):
        a = 2 * math.pi * i / 12
        d.cyl(cx + math.cos(a) * 790, cy + math.sin(a) * 790, 3400, 45, 850, steps=8, mat=0)
    d.cyl(cx, cy, 4300, 820, 80, steps=32, mat=0)
    d.sphere(cx, cy, 4380, 760, mat=1, s=(1, 1, 1.25), phi=12, theta=32)
    d.cyl(cx, cy, 5300, 160, 350, steps=12, mat=1)
    d.sphere(cx, cy, 5680, 110, mat=1, s=(1, 1, 1.3))
    d.cyl(cx, cy, 5800, 18, 300, steps=8, mat=3)
    d.obox(cx, cy, 5990, 20, 150, 20, mat=3)
    # Portal: a triumphal arch motif on the west face.
    for k in range(4):
        y = cy - 700 + k * 466
        d.cyl(34820, y, 0, 70, 2200, steps=16, mat=0)
    d.box(34700, 34900, cy - 900, cy + 900, 2200, 2900, mat=0)
    return d.save("SM_HumboldtDome", uv_box=300.0, angle=40.0)


def zeughaus_statues(c):
    """Statues along the Zeughaus roof balustrade (small figures in silhouette)."""
    m = c.Mesh()
    for i in range(16):
        x = 27000 + i * 230
        m.box(x - 30, x + 30, -4500, -4440, 2115, 2175, mat=0)
        m.capsule(x, -4470, 2235, 18, 60, mat=0)
        m.sphere(x, -4470, 2305, 14, mat=0)
    return m.save("SM_ZeughausStatues", uv_box=100.0)


def staatsoper(c):
    """The opera's portico: six Corinthian columns and a pediment, set back from the Linden on the south side."""
    m = c.Mesh()
    x0, x1, yf = 22400.0, 26400.0, 7600.0
    cx = (x0 + x1) / 2
    for k in range(6):
        x = cx - 1250 + k * 500
        m.cyl(x, yf - 300, 350, 75, 1350, steps=18)
        m.box(x - 95, x + 95, yf - 395, yf - 205, 1700, 1760)
    m.box(cx - 1450, cx + 1450, yf - 500, yf, 0, 350)
    m.box(cx - 1450, cx + 1450, yf - 480, yf + 10, 1760, 1950)
    # Pediment: a triangular prism facing the street (roll 90 maps the profile's Y to up; it extrudes toward -Y).
    unreal.GeometryScript_Primitives.append_simple_extrude_polygon(
        m.m, m.opts(0), unreal.Transform(unreal.Vector(cx, yf + 10, 1950), unreal.Rotator(roll=90.0, pitch=0.0, yaw=0.0),
                                         unreal.Vector(1, 1, 1)),
        [unreal.Vector2D(-1450, 0), unreal.Vector2D(1450, 0), unreal.Vector2D(0, 450)], 490)
    return m.save("SM_StaatsoperPortico", uv_box=300.0, angle=40.0)


def marienkirche(c):
    """St. Mary's: brick nave with a steep roof and tall lit windows between the buttresses, and its tower with a
    green spire (slot 0 brick, 1 copper, 2 roof, 3 lit windows)."""
    m = c.Mesh()
    x0, x1, y0, y1 = CHURCH
    m.box(x0, x1, y0, y1, 0, 1300, mat=0)
    unreal.GeometryScript_Primitives.append_simple_extrude_polygon(
        m.m, m.opts(2), unreal.Transform(unreal.Vector(x1, y0, 1300), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0),
                                         unreal.Vector(1, 1, 1)),
        [unreal.Vector2D(0, 0), unreal.Vector2D(0, y1 - y0), unreal.Vector2D(900, (y1 - y0) / 2)], x1 - x0)
    tx, ty = x0 - 450, (y0 + y1) / 2
    m.box(tx - 450, tx + 450, ty - 450, ty + 450, 0, 2900, mat=0)
    m.box(tx - 470, tx + 470, ty - 470, ty + 470, 2850, 2950, mat=0)
    m.cyl(tx, ty, 2950, 330, 450, steps=8, mat=1)
    m.cone(tx, ty, 3400, 300, 10, 2300, steps=8, mat=1)
    m.cyl(tx, ty, 5650, 12, 260, steps=6, mat=1)
    n = 6
    step = (x1 - x0 - 400) / n
    for i in range(n + 1):                                                     # buttresses
        x = x0 + 200 + i * step
        for y in (y0 - 80, y1):
            m.box(x - 60, x + 60, y, y + 80, 0, 1100, mat=0)

    def lancet(x, y, z0, w, h, along_x=True):
        """A tall pointed window: the light, with a pointed head made of narrowing courses."""
        parts = [(z0, z0 + h * 0.72, w)] + [(z0 + h * (0.72 + 0.07 * k), z0 + h * (0.79 + 0.07 * k), w * (0.82 - 0.2 * k))
                                             for k in range(4)]
        for za, zb, ww in parts:
            if along_x:
                m.box(x - ww / 2, x + ww / 2, y - 5, y + 5, za, zb, mat=3)
            else:
                m.box(x - 5, x + 5, y - ww / 2, y + ww / 2, za, zb, mat=3)
    for i in range(n):                                                         # nave windows, both long walls
        x = x0 + 200 + (i + 0.5) * step
        for y in (y0, y1):
            lancet(x, y, 330, 110, 760)
    lancet(x1, (y0 + y1) / 2, 380, 220, 900, along_x=False)                    # the choir window
    for zz in (700, 1500, 2250):                                               # the tower's openings
        lancet(tx, ty - 450, zz, 90, 420)
        lancet(tx - 450, ty, zz, 90, 420, along_x=False)
    return m.save("SM_Marienkirche", uv_box=220.0, angle=40.0)


def tv_tower_base(c):
    """The folded-roof pavilion that rings the foot of the Fernsehturm."""
    m = c.Mesh()
    n = 18
    r_in, r_out = PAVILION_R
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = 2 * math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        for k, (ra, rb) in enumerate(((r_in, r_out),)):
            # Each bay: a wall of glass under a roof panel folding up toward its outer edge.
            wx, wy = math.cos(am) * r_out, math.sin(am) * r_out
            width = 2 * r_out * math.sin(math.pi / n)
            m.obox(TOWER_X + wx, TOWER_Y + wy, 380, 30, width, 760, mat=1, yaw=math.degrees(am))
            m.obox(TOWER_X + math.cos(am) * (r_in + r_out) / 2, TOWER_Y + math.sin(am) * (r_in + r_out) / 2, 900,
                   r_out - r_in + 300, width * 0.98, 40, mat=0, yaw=math.degrees(am), pitch=-9.0)
            m.obox(TOWER_X + math.cos(a0) * r_out, TOWER_Y + math.sin(a0) * r_out, 650, 60, 60, 1200, mat=0,
                   yaw=math.degrees(a0))
    return m.save("SM_TowerPavilion", uv_box=300.0, angle=40.0)


def alex_station(c):
    """Alexanderplatz station: the S-Bahn viaduct crossing the road on brick arches, the glass hall on top, and
    a yellow-and-red S-Bahn train waiting at the platform (slots: 0 brick, 1 glass, 2 steel, 3 train red,
    4 train yellow, 5 windows lit)."""
    m = c.Mesh()
    x0, x1 = 60600.0, 62600.0
    deck0, deck1 = 650.0, 860.0
    y_ext = 30000.0
    # Viaduct: piers and arches along Y, leaving the road (|y| < 1800) open under a wide arch.
    y = -y_ext
    while y < y_ext:
        ye = y + 1300
        if not (y < 1800 and ye > -1800):
            m.box(x0, x1, y, y + 260, 0, deck0, mat=0)
        y = ye
    m.box(x0 - 30, x1 + 30, -y_ext, y_ext, deck0, deck1, mat=0)
    for x in (x0 - 30, x1 + 30 - 20):
        m.box(x, x + 20, -y_ext, y_ext, deck1, deck1 + 110, mat=2)            # railings
    # Wide arch over the road.
    for k in range(14):
        t0 = math.pi * k / 14
        t1 = math.pi * (k + 1) / 14
        tm = (t0 + t1) / 2
        yy = -math.cos(tm) * 1800
        zz = math.sin(tm) * 520 + 20
        m.obox(x0 + 100, yy, zz, 200, 1800 * (t1 - t0) * 1.15, 80, mat=0, roll=-math.degrees(math.atan2(math.cos(tm) * 520, math.sin(tm) * 1800)))
        m.obox(x1 - 100, yy, zz, 200, 1800 * (t1 - t0) * 1.15, 80, mat=0, roll=-math.degrees(math.atan2(math.cos(tm) * 520, math.sin(tm) * 1800)))
    for s in (-1, 1):
        m.box(x0, x1, *sorted((s * 1800, s * 2200)), 0, deck0, mat=0)
    # The hall: a glass barrel vault on steel ribs.
    hy0, hy1 = -5200.0, 5200.0
    rad = (x1 - x0) / 2 + 300
    cxh = (x0 + x1) / 2
    m.box(x0 - 300, x1 + 300, hy0, hy1, deck1, deck1 + 40, mat=2)
    for s in (-1, 1):
        m.box(*sorted((cxh + s * rad, cxh + s * (rad - 30))), hy0, hy1, deck1, deck1 + 500, mat=1)
    steps = 16
    for k in range(steps):
        t0 = math.pi * k / steps
        t1 = math.pi * (k + 1) / steps
        tm = (t0 + t1) / 2
        px = cxh - math.cos(tm) * rad
        pz = deck1 + 500 + math.sin(tm) * rad * 0.62
        seg = rad * (t1 - t0) * 1.1
        ang = math.degrees(math.atan2(math.cos(tm) * rad * 0.62, math.sin(tm) * rad))
        m.obox(px, 0, pz, seg, hy1 - hy0, 14, mat=1, pitch=-ang)
        for yy in range(int(hy0), int(hy1) + 1, 800):
            m.obox(px, yy, pz - 10, seg, 26, 30, mat=2, pitch=-ang)
    # Gable ends: glass walls.
    for yy in (hy0, hy1):
        for k in range(steps):
            tm = math.pi * (k + 0.5) / steps
            px = cxh - math.cos(tm) * rad
            h = math.sin(tm) * rad * 0.62 + 500
            m.obox(px, yy, deck1 + h / 2, (2 * rad) / steps, 20, h, mat=1)
    # Platform and the waiting train (two cars).
    m.box(cxh - 300, cxh + 300, hy0 + 200, hy1 - 200, deck1, deck1 + 100, mat=2)
    for s in (-1, 1):
        tx = cxh + s * 650
        for car in range(2):
            ya = -4800 + car * 4700
            yb = ya + 4500
            m.box(tx - 150, tx + 150, ya, yb, deck1 + 40, deck1 + 160, mat=3)   # red lower body
            m.box(tx - 150, tx + 150, ya, yb, deck1 + 160, deck1 + 380, mat=4)  # yellow upper
            m.box(tx - 152, tx + 152, ya + 150, yb - 150, deck1 + 210, deck1 + 330, mat=5)  # window band
            m.box(tx - 140, tx + 140, ya, yb, deck1 + 380, deck1 + 400, mat=2)  # roof
    return m.save("SM_AlexStation", uv_box=250.0, angle=40.0)


def weltzeituhr(c):
    """The World Clock: a column, the drum of city names, and the orbiting planets on top (slot 0 steel,
    1 drum (lit), 2 atom model)."""
    m = c.Mesh()
    x, y = 66400.0, -1900.0
    m.cyl(x, y, 0, 300, 30, steps=24, mat=0)
    m.cyl(x, y, 30, 40, 360, steps=12, mat=0)
    m.cyl(x, y, 390, 170, 140, steps=24, mat=1)
    m.cone(x, y, 530, 170, 40, 40, steps=24, mat=0)
    m.cyl(x, y, 570, 8, 260, steps=6, mat=2)
    for k in range(3):
        m.cyl(x, y, 700 + k * 40, 100 + k * 18, 6, steps=24, mat=2, pitch=25 * (k - 1))
    for k in range(8):
        a = 2 * math.pi * k / 8
        m.sphere(x + math.cos(a) * 120, y + math.sin(a) * 120, 740 + 30 * math.sin(a * 2), 12, mat=2)
    return m.save("SM_Weltzeituhr", uv_box=120.0, angle=40.0)


def ferris_wheel(c):
    """A Christmas-market Ferris wheel lit with warm bulbs (slot 0 steel, 1 bulbs, 2 gondolas)."""
    m = c.Mesh()
    cx, cy, cz, R = 72500.0, -6200.0, 1900.0, 1650.0
    n = 32
    for side in (-120, 120):
        for i in range(n):
            a0 = 2 * math.pi * i / n
            a1 = 2 * math.pi * (i + 1) / n
            am = (a0 + a1) / 2
            m.obox(cx + side, cy + math.cos(am) * R, cz + math.sin(am) * R, 30, 2 * R * math.sin(math.pi / n) * 1.05, 30,
                   mat=0, roll=-math.degrees(am) + 90)
            m.sphere(cx + side, cy + math.cos(a0) * (R + 25), cz + math.sin(a0) * (R + 25), 22, mat=1, phi=4, theta=6)
        for i in range(16):
            a = 2 * math.pi * i / 16
            m.obox(cx + side, cy + math.cos(a) * R / 2, cz + math.sin(a) * R / 2, 18, R, 18, mat=0, roll=-math.degrees(a))
    m.obox(cx, cy, cz, 300, 120, 120, mat=0)
    for s in (-1, 1):                                                          # A-frame legs
        for t in (-1, 1):
            m.obox(cx + s * 220, cy + t * 650, cz / 2, 50, 50, cz * 1.15, mat=0, roll=t * 20)
    for i in range(16):                                                        # gondolas
        a = 2 * math.pi * i / 16
        gx, gy, gz = cx, cy + math.cos(a) * R, cz + math.sin(a) * R - 160
        m.box(gx - 110, gx + 110, gy - 90, gy + 90, gz - 70, gz + 70, mat=2)
        m.sphere(gx, gy, gz + 60, 30, mat=1, phi=4, theta=6)
    return m.save("SM_FerrisWheel", uv_box=150.0, angle=40.0)


MARKET_NEAR = [(x, 1700.0, -1) for x in range(63500, 69600, 1000)] + \
              [(x, -1700.0, 1) for x in (63500, 64500, 67900, 68900)]
MARKET_FAR = [(63000 + i * 900, 4400.0, -1) for i in range(7)] + [(66700 + i * 900, 5200.0, -1) for i in range(5)]
FESTOON_X = (63000, 70200, 800)         # masts every 8 m along the market alley
FESTOON_Y = 1300.0


def market_stalls(c):
    """Wooden Christmas-market huts with glowing fronts and strings of lights (slot 0 wood, 1 glow, 2 roof).
    Each spot is (x, y of the front, facing): facing -1 opens toward -Y, +1 toward +Y; the alley's huts face the ride."""
    m = c.Mesh()
    for x, y, f in MARKET_NEAR + MARKET_FAR:
        back = y - f * 500
        ya, yb = sorted((y, back))
        m.box(x - 380, x + 380, ya, yb, 0, 260, mat=0)
        m.box(x - 330, x + 330, *sorted((y + f * 3, y - f * 3)), 95, 215, mat=1)             # the open, lit counter
        m.box(x - 350, x + 350, *sorted((y, y + f * 45)), 82, 95, mat=0)                      # counter shelf
        unreal.GeometryScript_Primitives.append_simple_extrude_polygon(
            m.m, m.opts(2), unreal.Transform(unreal.Vector(x + 420, min(y + f * 90, back - f * 70), 260),
                                             unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0), unreal.Vector(1, 1, 1)),
            [unreal.Vector2D(0, 0), unreal.Vector2D(0, 660), unreal.Vector2D(170, 330)], 840)
        for k in range(9):
            m.sphere(x - 360 + k * 90, y + f * 88, 250 - 18 * math.sin(math.pi * k / 8), 7, mat=1, phi=4, theta=6)
    return m.save("SM_MarketStalls", uv_box=150.0, angle=40.0)


def festoon(c):
    """Strings of warm bulbs over the market alley: slender masts down both sides, a string sagging across the
    alley at every pair and along each row (slot 0 steel, 1 bulbs)."""
    m = c.Mesh()
    xs = list(range(*FESTOON_X))
    top = 540.0
    for x in xs:
        for sgn in (-1, 1):
            m.cyl(x, sgn * FESTOON_Y, 0, 7, top + 20, steps=6, mat=0)
        n = 17
        for k in range(1, n):                                                  # across the alley
            t = k / n
            m.sphere(x, -FESTOON_Y + 2 * FESTOON_Y * t, top - 95 * math.sin(math.pi * t), 5.0, mat=1, phi=4, theta=6)
    for xa, xb in zip(xs, xs[1:]):
        for sgn in (-1, 1):                                                    # along the rows
            for k in range(1, 6):
                t = k / 6
                m.sphere(xa + (xb - xa) * t, sgn * FESTOON_Y, top - 45 * math.sin(math.pi * t), 5.0, mat=1, phi=4, theta=6)
    return m.save("SM_Festoon", uv_box=150.0, angle=60.0)


def person_mesh(c, variant):
    """Someone standing in a winter coat, facing +X (slots: 0 coat, 1 hat, 2 trousers, 3 boots, 4 scarf, 5 skin).
    Variant 0 has the hands in the pockets, 1 holds a mug in front, 2 is a little shorter in a long coat."""
    p = c.Mesh()
    long_coat = variant == 2
    hip = 86.0
    for s_ in (-1, 1):
        p.capsule(0, s_ * 9.5, 9, 7.6, hip - 22, mat=2)                          # legs
        p.obox(5, s_ * 9.5, 5, 27, 10.5, 10, mat=3)                             # boots
    p.cone(-1, 0, hip - (44 if long_coat else 18), 21 if long_coat else 20, 18, 46 if long_coat else 22, mat=0, steps=16)
    p.capsule(-1, 0, hip + 8, 18.5, 40, mat=0, s=(0.86, 1.18, 1))               # torso in the coat
    p.sphere(-1, 0, hip + 55, 14, mat=0, s=(0.82, 1.95, 0.8))                   # shoulders
    p.cyl(0, 0, hip + 66, 10.8, 10, mat=4, steps=16)                            # scarf
    p.sphere(1, 0, hip + 86, 10.2, mat=5, s=(1, 0.93, 1.08))                    # head
    p.sphere(0, 0, hip + 90, 11.0, mat=1, s=(1.03, 1.0, 0.97))                  # beanie
    p.cyl(0, 0, hip + 82, 11.4, 5, mat=1, steps=16)
    for s_ in (-1, 1):
        mug = variant == 1 and s_ > 0
        if mug:
            p.capsule(0, s_ * 24.5, hip + 26, 6.6, 26, mat=0)                    # upper arm
            p.capsule(2, s_ * 23, hip + 30, 5.8, 22, mat=0, pitch=-75)           # forearm raised in front
            p.cyl(31, s_ * 21, hip + 33, 4.2, 10, mat=5, steps=10)               # the mug
        else:
            p.capsule(1, s_ * 24.5, hip + 2, 6.4, 46, mat=0)                     # arm down, hand in the pocket
    return p.save(f"SM_Person_{variant}", uv_box=60.0, angle=50.0)


def people_spots(c):
    """Where people stand, as (x, y, yaw): at the market huts, under the festoon lights, on Pariser Platz, under
    the lit limes and at the bridge parapets looking over the water. The middle of the route stays clear."""
    r = random.Random(23)
    out = []
    for x, y, f in MARKET_NEAR + MARKET_FAR:
        for k in range(r.randint(1, 3)):                                       # customers at the counter
            out.append((x + r.uniform(-300, 300), y + f * r.uniform(75, 150), -90.0 * f + r.uniform(-25, 25)))
    for i in range(16):                                                        # pairs and small groups in the alley
        gx, gy = r.uniform(63200, 70200), r.choice((-1, 1)) * r.uniform(550, 1150)
        n = r.randint(2, 3)
        for k in range(n):
            a = 2 * math.pi * k / n + r.uniform(-0.3, 0.3)
            out.append((gx + math.cos(a) * 55, gy + math.sin(a) * 55, math.degrees(a) + 180.0))
    for i in range(9):                                                         # Pariser Platz, looking at the gate
        out.append((r.uniform(1200, 4600), r.choice((-1, 1)) * r.uniform(900, 3200), 180.0 + r.uniform(-30, 30)))
    for i in range(14):                                                        # couples under the Linden's lights
        gx, sgn = r.uniform(6000, 30000), r.choice((-1, 1))
        for k in range(2):
            out.append((gx + k * 62, sgn * r.uniform(830, 930), 90.0 * sgn + 180.0 * k + r.uniform(-20, 20) - 90.0 * sgn * (1 - k)))
    for a, bb in RIVERS:                                                       # at the parapets, looking at the water
        for i in range(5):
            sgn = r.choice((-1, 1))
            gx = r.uniform(a + 300, bb - 300)
            for k in range(r.randint(1, 2)):
                out.append((gx + k * 60, sgn * 3440, 90.0 * sgn + r.uniform(-15, 15)))
    for i in range(10):                                                        # the tower's forecourt
        out.append((r.uniform(FORECOURT[0] + 400, FORECOURT[1] - 400), r.uniform(4000, 6200), r.uniform(0, 360)))
    return out


def lamp_rows(c):
    """Lamp positions along the route: both sidewalks of every street and the bridge parapets."""
    out = []
    for xa, xb, step in ((5600, 30600, 2600), (34500, 46500, 2600), (52000, 60000, 2700), (63000, 71000, 2600)):
        x = xa
        while x <= xb:
            for sgn in (-1, 1):
                out.append((x, sgn * 3900))
            x += step
    for a, bb in RIVERS:
        for x in (a + 300, (a + bb) / 2, bb - 300):
            for sgn in (-1, 1):
                out.append((x, sgn * 3450))
    return out


# ----------------------------------------------------------------------------------------------------------------


city_materials_cache = {}


def city_materials(c):
    """The city's shared materials (also used by the model lab), as a dict of name -> asset."""
    tex = c.tex
    for aid in ("white_stucco_02", "painted_plaster_wall", "granite_wall", "concrete_slab_wall_02"):
        tex[aid] = {"diff": c.import_texture(aid, "diff", "color"), "nor_gl": c.import_texture(aid, "nor_gl", "normal"),
                    "arm": c.import_texture(aid, "arm", "mask")}
    m_facade = make_facade_material(c, tex["white_stucco_02"])
    m_water = make_water_material(c)
    mi, place = c.mi, c.place

    def facade(name, tint, bay=360.0, storey=370.0, floors=5.0, lit=0.32, ground=520.0, plaster="white_stucco_02"):
        return mi(m_facade, name, {"Bay": bay, "Storey": storey, "Floors": floors, "Lit": lit, "Ground": ground,
                                   "SnowAmount": 1.0, "SnowFrom": 0.5},
                  {"Tint": tint}, textures={"BaseTex": tex[plaster]["diff"]})
    fac = [facade("MI_FacadeCream", (0.86, 0.8, 0.66)),
           facade("MI_FacadeGrey", (0.66, 0.66, 0.66), bay=330.0, plaster="painted_plaster_wall"),
           facade("MI_FacadeOchre", (0.82, 0.64, 0.4), bay=390.0),
           facade("MI_FacadeSalmon", (0.86, 0.6, 0.5), bay=380.0, floors=4.0, storey=420.0),
           facade("MI_FacadeSand", (0.8, 0.7, 0.54), bay=420.0, floors=5.0, storey=410.0, ground=700.0),
           facade("MI_FacadeWhite", (0.9, 0.89, 0.86), bay=340.0, plaster="painted_plaster_wall"),
           None,  # slot 6 is the roof
           facade("MI_FacadePanel", (0.62, 0.62, 0.6), bay=300.0, storey=290.0, floors=11.0, lit=0.4, ground=450.0,
                  plaster="concrete_slab_wall_02")]
    roof = mi(c.m_solid, "MI_ZincRoof", {"Roughness": 0.45, "Metallic": 0.5, "SnowAmount": 1.0, "SnowFrom": 0.3},
              {"Color": (0.09, 0.1, 0.11)})
    fac[6] = roof
    granite = mi(c.m_surface, "MI_Granite", {"UVScale": 1.0, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": 0.7,
                                             "GrimeHeight": 600.0, "Streaks": 0.6},
                 {"Tint": (0.55, 0.54, 0.53)},
                 textures={"BaseTex": tex["granite_wall"]["diff"], "NormalTex": tex["granite_wall"]["nor_gl"],
                           "RoughTex": tex["granite_wall"]["arm"]})
    light_stone = mi(c.m_surface, "MI_LightStone", {"UVScale": 1.0, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": 0.55,
                                                    "GrimeHeight": 1600.0, "NormalStrength": 1.2, "Streaks": 0.8},
                     {"Tint": (0.66, 0.62, 0.56)})
    copper = mi(c.m_solid, "MI_Copper", {"Roughness": 0.6, "Metallic": 0.2, "SnowAmount": 1.0, "SnowFrom": 0.62},
                {"Color": (0.24, 0.33, 0.2)})
    gold = mi(c.m_solid, "MI_Gilded", {"Roughness": 0.3, "Metallic": 1.0, "SnowAmount": 0.0}, {"Color": (0.9, 0.68, 0.3)})
    dark_glass = mi(c.m_solid, "MI_DarkWindows", {"Roughness": 0.15, "SnowAmount": 0.0, "EmissiveStrength": 0.05},
                    {"Color": (0.02, 0.022, 0.028), "EmissiveColor": (1.0, 0.7, 0.4)})
    marble = mi(c.m_solid, "MI_Marble", {"Roughness": 0.45, "SnowAmount": 1.0, "SnowFrom": 0.5}, {"Color": (0.78, 0.78, 0.76)})
    brick = mi(c.m_solid, "MI_Brick", {"Roughness": 0.85, "SnowAmount": 1.0, "SnowFrom": 0.5}, {"Color": (0.3, 0.13, 0.085)})
    church_glass = mi(c.m_solid, "MI_ChurchWindows", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 2.2},
                      {"Color": (0.08, 0.06, 0.04), "EmissiveColor": (1.0, 0.62, 0.26)})
    skin = mi(c.m_solid, "MI_Skin", {"Roughness": 0.7, "SnowAmount": 0.0}, {"Color": (0.42, 0.27, 0.2)})
    coats = [c.coat] + [mi(c.m_solid, f"MI_Coat{k}", {"Roughness": 0.85, "SnowAmount": 0.7, "SnowFrom": 0.65}, {"Color": col})
                        for k, col in enumerate(((0.16, 0.035, 0.04), (0.07, 0.085, 0.05), (0.2, 0.17, 0.13)))]
    hats = [c.beanie] + [mi(c.m_solid, f"MI_Hat{k}", {"Roughness": 0.95, "SnowAmount": 0.6, "SnowFrom": 0.7}, {"Color": col})
                         for k, col in enumerate(((0.3, 0.05, 0.04), (0.28, 0.2, 0.06), (0.25, 0.25, 0.24)))]
    steel = mi(c.m_solid, "MI_Steel", {"Roughness": 0.4, "Metallic": 0.8, "SnowAmount": 1.0, "SnowFrom": 0.6},
               {"Color": (0.2, 0.21, 0.22)})
    # The station hall is lit inside: its glass glows warm through the falling snow.
    hall_glass = mi(c.m_solid, "MI_HallGlass", {"Roughness": 0.4, "Metallic": 0.0, "SnowAmount": 0.7, "SnowFrom": 0.8,
                                                "EmissiveStrength": 0.09},
                    {"Color": (0.02, 0.022, 0.026), "EmissiveColor": (1.0, 0.7, 0.4)})
    sbahn_red = mi(c.m_solid, "MI_SBahnRed", {"Roughness": 0.35, "SnowAmount": 1.0, "SnowFrom": 0.7}, {"Color": (0.42, 0.05, 0.04)})
    sbahn_yellow = mi(c.m_solid, "MI_SBahnYellow", {"Roughness": 0.35, "SnowAmount": 1.0, "SnowFrom": 0.7},
                      {"Color": (0.85, 0.6, 0.05)})
    lit_windows = mi(c.m_solid, "MI_LitWindows", {"Roughness": 0.2, "SnowAmount": 0.0, "EmissiveStrength": 5.0},
                     {"Color": (0.1, 0.08, 0.05), "EmissiveColor": (1.0, 0.85, 0.6)})
    bulbs = mi(c.m_solid, "MI_Bulbs", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 9.0},
               {"Color": (1, 0.8, 0.5), "EmissiveColor": (1.0, 0.7, 0.35)})
    wood = mi(c.m_solid, "MI_HutWood", {"Roughness": 0.8, "SnowAmount": 1.0, "SnowFrom": 0.5}, {"Color": (0.16, 0.09, 0.05)})
    gondola = mi(c.m_solid, "MI_Gondola", {"Roughness": 0.4, "SnowAmount": 1.0}, {"Color": (0.35, 0.05, 0.05)})
    water = mi(m_water, "MI_Water", {"Choppiness": 0.16, "Roughness": 0.06, "Opacity": 0.55}, {"Color": (0.008, 0.015, 0.02)})

    out = {k: v for k, v in locals().items() if k != "c"}
    city_materials_cache.update(out)
    return out


def build(g, l):
    c = Ctx(g, l)
    add_extrude_x(c.Mesh)
    log = c.log
    log("city start")
    globals().update(city_materials(c))

    # --- ground, rivers and streets
    sm_ground, sm_quays = ground_cut(c)
    place(sm_ground, [c.ground], (0, 0, 0), label="CityGround", shadow=False)
    place(sm_quays, [granite], (0, 0, 0), label="Quays", shadow=False)
    wm = c.Mesh()
    for a, bb in RIVERS:
        wm.box(a, bb, -60000, 60000, WATER_Z - 20, WATER_Z)
    place(wm.save("SM_Water", uv_box=1000.0), [water], (0, 0, 0), label="Water", shadow=False)
    pp = c.Mesh()
    pp.box(600, 5000, -4300, 4300, -5, 0.6)                                     # Pariser Platz, paved in granite
    place(pp.save("SM_PariserPlatz", uv_box=400.0), [c.square], (0, 0, 0), label="PariserPlatz", shadow=False)
    lanes, walks, kerbs, decks = roads(c)
    place(decks, [c.ground], (0, 0, 0), label="BridgeDecks", shadow=False)
    place(lanes, [c.slush], (0, 0, 0), label="Lanes", shadow=False)
    place(walks, [c.walk], (0, 0, 0), label="Walks", shadow=False)
    place(kerbs, [c.kerb], (0, 0, 0), label="Kerbs", shadow=False)
    # Alexanderplatz and the Fernsehturm's forecourt: granite paving under trodden snow instead of road.
    pz = c.Mesh()
    pz.box(PLAZA_X0, 79500, -5200, 5200, -5, 1.0)
    pz.box(FORECOURT[0], FORECOURT[1], 5200, TOWER_Y - 1500, -5, 1.6)
    place(pz.save("SM_Plazas", uv_box=400.0), [c.square], (0, 0, 0), label="Plazas", shadow=False)

    def props(label, mesh, mats_, xforms, cull=0.0, shadow=True):
        # Also make these the mesh's own materials, so the instances render right without relying on overrides.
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
        return unreal.Transform(unreal.Vector(x, y, z), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
                                unreal.Vector(s, s, sz or s))
    # --- buildings: seven modelled Berlin types (build_buildings.py), repeated as instances along the streets.
    import build_buildings as bt
    sm_b = bt.build_all(c)
    BM = bt.materials(c, city_materials_cache)
    mats_by_kind, zeughaus_mats, oper_mats = BM["mats_by_kind"], BM["zeughaus_mats"], BM["oper_mats"]
    placed = {}

    def put(kind, x0, face, side, sx=1.0, sz=1.0, mats_key=None):
        """One building of a type, its facade from x0 along the street, on the north (-1) or south (+1) side."""
        W = bt.TYPES[kind][1] * sx
        loc = (x0, face) if side > 0 else (x0 + W, face)
        t = unreal.Transform(unreal.Vector(loc[0], loc[1], 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0 if side > 0 else 180.0),
                             unreal.Vector(sx, 1.0, sz))
        placed.setdefault((kind, mats_key), []).append(t)
        return W

    def put_facing_west(kind, x_face, y0, sx=1.0, sz=1.0):
        """A building across the end of the street, its facade facing back down it (-X), spanning y0 .. y0 + W."""
        W = bt.TYPES[kind][1] * sx
        t = unreal.Transform(unreal.Vector(x_face, y0 + W, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0),
                             unreal.Vector(sx, 1.0, sz))
        placed.setdefault((kind, None), []).append(t)
        return W

    def fill(x0, x1, face, side, kinds, seed):
        """A row of buildings from x0 to x1, chosen from kinds, each stretched a little so the row fits."""
        r = random.Random(seed)
        order = list(kinds)
        r.shuffle(order)
        x = x0
        i = 0
        while x1 - x > 1500:
            k = order[i % len(order)]
            i += 1
            W = bt.TYPES[k][1]
            sx = r.uniform(0.92, 1.1)
            rest = x1 - x
            if rest < W * sx * 1.5:
                if rest < W * 0.75:
                    k = min(kinds, key=lambda n: bt.TYPES[n][1])
                    W = bt.TYPES[k][1]
                sx = max(0.75, min(1.45, rest / W))
            x += put(k, x, face, side, sx)
    linden = ["altbau", "erker", "palais", "hotel"]
    # Pariser Platz: a stone block on the north side, the hotel (the Adlon's corner) on the south, framing the square.
    put("behrens", 1500, -4300, -1, sx=3500 / 4800, sz=0.85)
    put("hotel", 1500, 4300, 1, sx=3500 / 3600)
    # Unter den Linden, both sides from the square to the university.
    # The Linden facades stand 45 m either side of the centre line (the street is about 90 m wide).
    fill(5400, 12100, -4500, -1, linden, 11)
    fill(5400, 12100, 4500, 1, linden, 12)
    fill(12500, 16200, -4500, -1, linden, 1)
    fill(17400, 20600, -4500, -1, linden, 2)
    put("palais", 20800, -8200, -1, sx=5500 / 4200, sz=1.2)                                     # Humboldt University
    for xa in (20800, 25300):
        put("altbau", xa, -4500, -1, sx=1000 / 2200)                                            # its wings
    put("palais", 26900, -4500, -1, sx=3800 / 4200, sz=1.1, mats_key="zeughaus")              # Zeughaus
    fill(12500, 16200, 4500, 1, linden, 3)
    fill(17400, 21000, 4500, 1, linden, 4)
    put("palais", 22100, 7600, 1, sx=4600 / 4200, sz=1.15, mats_key="oper")                   # Staatsoper
    fill(26800, 31000, 4500, 1, linden, 5)
    # Karl-Liebknecht-Strasse: panel blocks, and the modernist towers toward Alexanderplatz.
    put("platte", 52000, -5600, -1, sx=3500 / 3600)
    put("platte", 56100, -5600, -1, sx=4100 / 3600)
    put("platte", 52000, 12500, 1)
    put("tower", 56000, 12500, 1, sx=1.2)
    # Alexanderplatz: the Behrens buildings, the department store, the hotel tower.
    put("behrens", 63200, 9800, 1)
    put("behrens", 68000, 9800, 1, sx=3500 / 4800)
    put("behrens", 63500, -6500, -1, sx=4500 / 4800)
    put("tower", 68600, -8000, -1, sx=1.25, sz=2.0)
    put("behrens", 73500, -8000, -1, sx=5500 / 4800)
    put("platte", 73500, 9800, 1, sx=5500 / 3600)
    # Across the end of the view.
    yy = -6500.0
    for k, sx in (("behrens", 1.0), ("platte", 1.0), ("behrens", 0.95)):
        yy += put_facing_west(k, 80000, yy, sx)
    for (kind, key), xs in placed.items():
        mats_ = zeughaus_mats if key == "zeughaus" else oper_mats if key == "oper" else mats_by_kind[kind]
        props(f"Bldg_{kind}_{key or 'std'}", sm_b[kind], mats_, xs, cull=0.0)
        log(f"buildings {kind}/{key}: {len(xs)}")
    hb = c.Mesh()
    sm_hdome = humboldt_forum(c, hb)
    facade_hf = facade("MI_FacadeHumboldt", (0.84, 0.74, 0.56), bay=420.0, storey=560.0, floors=4.0, ground=700.0, lit=0.12)
    place(hb.save("SM_HumboldtForum", uv_box=320.0, angle=40.0), [None] * 4 + [facade_hf, None, roof], (0, 0, 0),
          label="HumboldtForum")
    place(sm_hdome, [light_stone, copper, dark_glass, gold], (0, 0, 0), label="HumboldtDome")

    # --- landmarks
    place(zeughaus_statues(c), [marble], (0, 0, 0), label="ZeughausStatues")
    place(staatsoper(c), [light_stone], (0, 0, 0), label="Staatsoper")
    place(bridge(c, "SM_Schlossbruecke", RIVERS[0][0], RIVERS[0][1], 3600, 3), [light_stone], (0, 0, 0), label="Schlossbruecke")
    place(bridge(c, "SM_Liebknechtbruecke", RIVERS[1][0], RIVERS[1][1], 3600, 3), [granite], (0, 0, 0), label="Liebknechtbruecke")
    statues = [figure_mesh(c, s) for s in (1, 2)]
    for i in range(4):
        x = RIVERS[0][0] + 380 + i * (RIVERS[0][1] - RIVERS[0][0] - 760) / 3
        for sgn in (-1, 1):
            place(statues[(i + (sgn > 0)) % 2], [marble, marble], (x, sgn * 3330, 0), yaw=90.0 * sgn,
                  label=f"BridgeStatue_{i}")
    place(altes_museum(c), [light_stone, dark_glass], (0, 0, 0), label="AltesMuseum")
    # The cathedral has its own module; its floodlighting is part of its stone material (see build_dom.py).
    import build_dom
    sm_dom = build_dom.berliner_dom(c, Face, dome_rib)
    dom_stone, dom_copper, dom_windows = build_dom.dom_materials(c, city_materials_cache)
    place(sm_dom, [dom_stone, dom_copper, dom_windows, gold], (0, 0, 0), label="BerlinerDom")
    place(sm_dom, [dom_stone, dom_copper, dom_windows, gold], (0, 0, 2 * WATER_Z), label="BerlinerDomReflection",
          scale=(1, 1, -1), shadow=False)
    place(marienkirche(c), [brick, copper, roof, church_glass], (0, 0, 0), label="Marienkirche")
    x0_, x1_, y0_, y1_ = CHURCH
    for x_ in (x0_ + 400, x1_ - 400):                                          # floodlit from the forecourt
        c.spot_light((x_, y0_ - 900, 60), 90.0, 38.0, 700.0, 6000.0, (255, 190, 140), 40.0, "ChurchFloodlight")
    # The pavilion's glass walls glow from the foyer inside, bay by bay.
    pav_glass = mi(unreal.load_asset(c.ROOT + "/Materials/M_Window"), "MI_PavilionGlass",
                   {"CX": 270.0, "CZ": 760.0, "Z0": -10.0, "Lit": 0.7, "Shop": 0.7, "Seed": 9.0, "GlowStrength": 0.28},
                   {"Warm": (1.0, 0.66, 0.34)})
    place(tv_tower_base(c), [light_stone, pav_glass], (0, 0, 0), label="TowerPavilion")
    c.point_light((TOWER_X - 1900, TOWER_Y - 2500, 450), 160.0, 2600.0, (255, 185, 120), label="PavilionGlow")
    c.point_light((TOWER_X + 1900, TOWER_Y - 2500, 450), 160.0, 2600.0, (255, 185, 120), label="PavilionGlow")
    place(alex_station(c), [brick, hall_glass, steel, sbahn_red, sbahn_yellow, lit_windows], (0, 0, 0), label="AlexStation")
    place(weltzeituhr(c), [steel, lit_windows, gold], (0, 0, 0), label="Weltzeituhr")
    place(ferris_wheel(c), [steel, bulbs, gondola], (0, 0, 0), label="FerrisWheel")
    place(market_stalls(c), [wood, lit_windows, roof], (0, 0, 0), label="MarketStalls")
    place(festoon(c), [steel, bulbs], (0, 0, 0), label="Festoon", shadow=False)
    for x_ in range(63800, 70200, 1600):                                       # the alley glows under its lights
        c.point_light((x_, 0, 520), 150.0, 2400.0, (255, 180, 115), label="FestoonGlow")
    # People: three standing figures, instanced, in a handful of coat and hat colours.
    sm_people = [person_mesh(c, v) for v in range(3)]
    pr = random.Random(8)
    groups = {}
    for x_, y_, yaw_ in people_spots(c):
        key = (pr.randrange(3), pr.randrange(len(coats)))
        s_ = pr.uniform(0.93, 1.07)
        groups.setdefault(key, []).append(xf(x_, y_, 0, yaw_, s_))
    for (v, k), xs in groups.items():
        props(f"People_{v}_{k}", sm_people[v], [coats[k], hats[(k + v) % len(hats)], c.jeans, c.boots, c.scarf, skin], xs,
              cull=14000.0)
    # Lustgarten: the granite bowl.
    bowl = c.Mesh()
    bowl.cyl(37900, -8000, 0, 120, 60, steps=20)
    bowl.cone(37900, -8000, 60, 90, 340, 120, steps=32)
    place(bowl.save("SM_GraniteBowl", uv_box=200.0), [granite], (0, 0, 0), label="GraniteBowl")

    # --- trees: two rows of limes down the Linden promenade, the Lustgarten, and along the Spree.
    tr = random.Random(41)
    rows = {i: [] for i in range(len(c.sm_trees))}
    # The Linden's lime trees carry strings of warm lights in winter (from where the buildings begin).
    lit_trees = [c.build_tree(20 + i, name=f"SM_LitTree_{i}", lights=True) for i in range(3)]
    lit_rows = {i: [] for i in range(len(lit_trees))}
    x = 5600.0
    while x < 30600:
        for sgn in (-1, 1):
            s = tr.uniform(1.15, 1.4)
            t_ = xf(x + tr.uniform(-120, 120), sgn * tr.uniform(560, 760), 0, tr.uniform(0, 360), s, s * tr.uniform(1.05, 1.2))
            if x > 5400:
                lit_rows[tr.randrange(len(lit_trees))].append(t_)
            else:
                rows[tr.randrange(len(c.sm_trees))].append(t_)
        x += 950
    for i in range(26):                                                        # Lustgarten
        k = tr.randrange(len(c.sm_trees))
        s = tr.uniform(1.2, 1.6)
        x_, y_ = tr.uniform(34600, 41000), tr.uniform(-11000, -4600)
        if math.hypot(x_ - 37900, y_ - 8000 * -1) < 1300:
            continue
        rows[k].append(xf(x_, y_, 0, tr.uniform(0, 360), s))
    for i in range(30):                                                        # around the tower and the church
        k = tr.randrange(len(c.sm_trees))
        s = tr.uniform(1.1, 1.5)
        x_, y_ = tr.uniform(51800, 60000), tr.uniform(4400, 11500)
        if (math.hypot(x_ - TOWER_X, y_ - TOWER_Y) < PAVILION_R[1] + 400
                or (CHURCH[0] - 1200 < x_ < CHURCH[1] + 300 and CHURCH[2] - 400 < y_ < CHURCH[3] + 400)):
            continue
        rows[k].append(xf(x_, y_, 0, tr.uniform(0, 360), s))
    for k, xs in rows.items():
        props(f"CityTrees_{k}", c.sm_trees[k], [c.bark], xs, cull=26000.0)
    fairy = mi(c.m_solid, "MI_FairyLights", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 2.0},
               {"Color": (1, 0.8, 0.5), "EmissiveColor": (1.0, 0.62, 0.3)})
    for k, xs in lit_rows.items():
        props(f"LitTrees_{k}", lit_trees[k], [c.bark, fairy], xs, cull=30000.0)
    # Snow ploughed into low banks along the kerbs.
    banks = c.Mesh()
    br = random.Random(77)
    for xa, xb in ((5200, 31000), (34000, 47000), (51500, PLAZA_X0 - 2200)):
        for sgn in (-1, 1):
            x = xa
            while x < xb:
                seg = br.uniform(300, 900)
                if br.random() < 0.8:
                    rad = br.uniform(25, 45)
                    banks.capsule(x + seg / 2, sgn * (3640 + rad * 0.6), 2, rad, max(seg - 2 * rad, 10), pitch=-90,
                                  s=(1.0, 1.0, 0.55), hs=3, cs=8)
                x += seg + br.uniform(0, 200)
    place(banks.save("SM_SnowBanks", uv_box=200.0, angle=70.0), [c.snow_pile], (0, 0, 0), label="SnowBanks", shadow=False)
    # Alexanderplatz's Christmas tree, strung with lights.
    xt = c.Mesh()
    tx, ty = 70500.0, -2900.0
    xt.cyl(tx, ty, 0, 45, 400, steps=10, mat=0)
    trng = random.Random(3)
    for k in range(9):
        z0 = 300 + k * 260
        r0 = 620 - k * 62
        xt.cone(tx, ty, z0, r0, r0 * 0.35, 420, steps=18, mat=1)
        for j in range(int(18 + r0 / 25)):
            a = trng.uniform(0, 2 * math.pi)
            f = trng.uniform(0.2, 0.95)
            rr = r0 * (1 - f * 0.65) + 16
            xt.sphere(tx + math.cos(a) * rr, ty + math.sin(a) * rr, z0 + f * 420 * 0.9, 11, mat=2, phi=4, theta=6)
    xt.sphere(tx, ty, 300 + 9 * 260 + 120, 45, mat=2, phi=6, theta=8)
    place(xt.save("SM_ChristmasTree", uv_box=200.0, angle=50.0),
          [c.bark, mi(c.m_solid, "MI_Fir", {"Roughness": 0.9, "SnowAmount": 0.6, "SnowFrom": 0.8}, {"Color": (0.02, 0.06, 0.035)}),
           mi(c.m_solid, "MI_TreeBulbs", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 45.0},
              {"Color": (1, 0.85, 0.6), "EmissiveColor": (1.0, 0.75, 0.45)})], (0, 0, 0), label="ChristmasTree")
    c.point_light((tx, ty, 900), 260.0, 2600.0, (255, 185, 120), label="ChristmasTreeGlow")
    # Lamps (one instanced mesh) and the lights of the nearest ones.
    spots = lamp_rows(c)
    props("CityLanterns", c.sm_lantern, [c.iron, c.glass], [xf(x, y, 0, 90.0) for x, y in spots], cull=30000.0, shadow=False)
    for i, (x, y) in enumerate(spots):
        if i % 2 == 0 or abs(y) < 3500:
            c.point_light((x, y, 470), 110.0, 1700.0, (255, 208, 155), label=f"CityLampLight_{i}")
    # Lamps along both Spree quays north of the bridge, so the water carries their reflections.
    quay_spots = [(RIVERS[1][0] - 250, -y) for y in range(5500, 22000, 2200)] + [(RIVERS[1][1] + 250, -y) for y in range(5500, 22000, 2200)]
    props("QuayLanterns", c.sm_lantern, [c.iron, c.glass], [xf(x, y, 0, 0.0) for x, y in quay_spots], cull=40000.0, shadow=False)
    props("QuayLanternReflections", c.sm_lantern, [c.iron, c.glass],
          [xf(x, y, 2 * WATER_Z, 0.0, 1.0, -1.0) for x, y in quay_spots], cull=40000.0, shadow=False)
    for i, (x, y) in enumerate(quay_spots[:12]):
        c.point_light((x, y, 470), 170.0, 2600.0, (255, 208, 155), label=f"QuayLight_{i}")
    # Each quay lamp throws a shimmering streak across the water toward the bridge, where the view is.
    m_streak = make_streak_material(c)
    sk = c.Mesh()
    sk.obox(0, 0, 0, 100, 100, 1, mat=0)
    sm_streak = sk.save("SM_LightStreak", uv_box=100.0)
    eye = (50000.0, 0.0)
    streaks = []
    for x, y in quay_spots:
        wx = x + (180 if x < eye[0] else -180)
        dx, dy = eye[0] - wx, eye[1] - y
        L = math.hypot(dx, dy)
        length = min(2600.0, L * 0.35)
        ux, uy = dx / L, dy / L
        yaw = math.degrees(math.atan2(uy, ux)) - 90.0
        # The mesh's local -Y end is the bright one: put it under the lamp, extending toward the eye (+Y local).
        cxs, cys = wx + ux * length * 0.5, y + uy * length * 0.5
        streaks.append(unreal.Transform(unreal.Vector(cxs, cys, WATER_Z + 3), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
                                        unreal.Vector(1.7, length / 100.0, 1.0)))
    props("LampStreaks", sm_streak, [mi(m_streak, "MI_LampStreak", {"Strength": 2.2}, {"Color": (1.0, 0.6, 0.28)})], streaks,
          cull=40000.0, shadow=False)
    # Reflection captures over the rivers, captured when the level starts, so the water mirrors the Dom,
    # the quays and the lit windows instead of only the sky.
    for i, (x, y, rad) in enumerate(((49250, -6000, 9000), (49250, -15000, 9000), (32500, -6000, 7000), (32500, 6000, 7000))):
        rc = c.spawn(unreal.SphereReflectionCapture, (x, y, 250), label=f"RiverReflection_{i}")
        comp = rc.get_component_by_class(unreal.SphereReflectionCaptureComponent)
        comp.set_editor_property("influence_radius", rad)
        try:
            comp.set_editor_property("runtime_capture", True)
        except Exception as e:
            log(f"reflection capture runtime flag: {e}")
    # Thin ice floes drifting near the banks.
    fl = c.Mesh()
    fl.sphere(0, 0, 0, 100, mat=0, s=(1.0, 0.7, 0.06), phi=4, theta=9)
    sm_floe = fl.save("SM_IceFloe", uv_box=200.0, angle=70.0)
    fr = random.Random(12)
    floes = []
    for a, bb in RIVERS:
        for i in range(70):
            near = fr.random() < 0.7
            xq = (a + fr.uniform(60, 700)) if fr.random() < 0.5 else (bb - fr.uniform(60, 700))
            x_ = xq if near else fr.uniform(a + 200, bb - 200)
            y_ = fr.uniform(-30000, 30000)
            if abs(y_) < 3800:
                continue
            s = fr.uniform(0.6, 3.2)
            floes.append(xf(x_, y_, WATER_Z + 2, fr.uniform(0, 360), s, 1.0))
    props("IceFloes", sm_floe, [c.snow_pile], floes, cull=40000.0, shadow=False)
    # Warm light pooling under the station hall and at the market.
    for p, it, rad in (((61600, 0, 380), 110.0, 2600.0), ((72500, -5000, 600), 220.0, 3000.0), ((65500, 5200, 500), 220.0, 2500.0),
                       ((66400, -1900, 500), 120.0, 1500.0)):
        c.point_light(p, it, rad, (255, 175, 110), label="CityGlow")
    log("city done")
