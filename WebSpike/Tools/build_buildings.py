"""
Seven Berlin building types, each modelled once in detail (with three LODs) and repeated along the streets as
instances, so the city reads as Berlin rather than as boxes with painted windows.

  altbau     Gruenderzeit tenement: shops, rusticated base, pedimented windows, balconies, mansard with dormers
  erker      tenement with two box oriels (Erker) running up the facade
  palais     Prussian classicist palace of Unter den Linden: giant pilasters, central risalit with pediment,
             balustrade
  hotel      stone hotel / office front in the style of the Adlon: French balconies, steep copper roof
  platte     WBS 70 panel block (Plattenbau): panel joints, loggias with coloured parapets
  tower      DDR modernist high-rise (Haus des Lehrers / Haus des Reisens): ribbon windows, mosaic frieze
  behrens    1930s Behrens block on Alexanderplatz: arcade on piers, a tight stone grid of windows

Each type is built in its own frame: the street facade runs along +X from x=0 to x=W at y=0, the building extends
to +Y (depth D), and anything that projects toward the street goes to -Y.
Material slots: 0 wall, 1 trim, 2 glass, 3 roof, 4 accent (iron, panels, mosaic), 5 base stone.
"""
import math
import random

import unreal

WALL, TRIM, GLASS, ROOF, ACCENT, BASE = range(6)


# ----------------------------------------------------------------------------------------------------------------
# Materials


def make_window_material(c):
    """Window glass: dark and glossy, with some windows lit warm (a few cool, like a television). Which windows are
    lit is decided per window cell in the building's own frame, and differs per instance."""
    m = c.new_material("M_Window")
    m.set_editor_property("used_with_instanced_static_meshes", True)
    lp = c.ex(m, unreal.MaterialExpressionLocalPosition, -1400, 0)
    pr = c.ex(m, unreal.MaterialExpressionPerInstanceRandom, -1400, 120)
    wp = c.ex(m, unreal.MaterialExpressionWorldPosition, -1400, 240)
    cam = c.ex(m, unreal.MaterialExpressionCameraPositionWS, -1400, 360)
    code = (
        "float shop = step(L.z, Z0);"
        "float2 cell = float2(floor(L.x / CX), shop > 0.5 ? -1.0 : floor((L.z - Z0) / CZ));"
        "float h = frac(sin(dot(float3(cell, R * 113.0 + Seed), float3(12.9898, 78.233, 37.719))) * 43758.5453);"
        "float h2 = frac(h * 91.73 + 0.37);"
        "float lit = step(h, lerp(Lit, Shop, shop));"
        "float3 col = lerp(Warm, float3(0.55, 0.7, 1.0), step(0.9, h2) * (1.0 - shop));"
        # Light falls from the ceiling: brighter at the top of the window, and each room a little different.
        "float fz = frac((L.z - Z0) / CZ);"
        "float grad = shop > 0.5 ? 1.0 : 0.6 + 0.6 * saturate(fz * 1.4);"
        "float far = 1.0 - 0.8 * saturate((length(P - C) - 14000.0) / 16000.0);"
        "return lit * col * S * (0.45 + 0.9 * h2) * grad * far;"
    )
    e = c.custom(m, -900, 0, code, ["L", "R", "P", "C", "CX", "CZ", "Z0", "Lit", "Shop", "Seed", "Warm", "S"],
                 unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for a, n in ((lp, "L"), (pr, "R"), (wp, "P"), (cam, "C")):
        c.link(a, e, n)
    for i, (n, v) in enumerate((("CX", 300.0), ("CZ", 340.0), ("Z0", 450.0), ("Lit", 0.3), ("Shop", 0.7), ("Seed", 0.0))):
        c.link(c.scalar(m, -1400, 500 + i * 70, n, v), e, n)
    c.link(c.vector(m, -1400, 950, "Warm", (1.0, 0.66, 0.36)), e, "Warm")
    c.link(c.scalar(m, -1400, 1050, "GlowStrength", 5.0), e, "S")
    c.out(c.vector(m, -600, -300, "Color", (0.012, 0.014, 0.018)), unreal.MaterialProperty.MP_BASE_COLOR)
    c.out(c.scalar(m, -600, -200, "Roughness", 0.12), unreal.MaterialProperty.MP_ROUGHNESS)
    c.out(c.scalar(m, -600, -100, "Specular", 0.7), unreal.MaterialProperty.MP_SPECULAR)
    c.out(e, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return c.compile_save(m)


def make_mosaic_material(c):
    """A tiled mosaic frieze (the DDR towers' picture bands): small tiles in a few strong colours, grouped in
    patches, in the building's own frame."""
    m = c.new_material("M_Mosaic")
    m.set_editor_property("used_with_instanced_static_meshes", True)
    lp = c.ex(m, unreal.MaterialExpressionLocalPosition, -1200, 0)
    code = (
        # Smooth colour fields (like the figures of a mural) made of 12 cm tiles, each tile a little different.
        "float2 q = float2(L.x + L.y, L.z);"
        "float2 tile = floor(q / 12.0);"
        "float2 g = tile * 12.0 / 260.0; float2 i = floor(g); float2 f = frac(g); f = f * f * (3.0 - 2.0 * f);"
        "float a = frac(sin(dot(i, float2(127.1, 311.7))) * 43758.5453);"
        "float b = frac(sin(dot(i + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);"
        "float c = frac(sin(dot(i + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);"
        "float d = frac(sin(dot(i + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);"
        "float n = lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);"
        "float ht = frac(sin(dot(tile, float2(39.346, 11.135))) * 24634.6345);"
        "float3 pal[5] = { float3(0.06, 0.13, 0.32), float3(0.42, 0.1, 0.06), float3(0.55, 0.4, 0.14),"
        " float3(0.5, 0.48, 0.44), float3(0.07, 0.22, 0.2) };"
        "int k = (int)clamp(floor(n * 5.0), 0.0, 4.0);"
        "float grout = step(0.08, frac(q.x / 12.0)) * step(0.08, frac(q.y / 12.0));"
        "return pal[k] * (0.85 + 0.3 * ht) * lerp(0.5, 1.0, grout);"
    )
    e = c.custom(m, -700, 0, code, ["L"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    c.link(lp, e, "L")
    mask = c.snow_mask(m, -200, 400)
    rough = c.ex(m, unreal.MaterialExpressionConstant, -400, 200, r=0.35)
    c.finish(m, e, rough, None, mask)
    return c.compile_save(m)


# ----------------------------------------------------------------------------------------------------------------
# Facade parts. lod 0 is full detail, 1 drops small parts, 2 keeps only walls, glass, roofs and big projections.


def pane(m, x, z, w, h, y=0.0):
    m.box(x - w / 2, x + w / 2, y - 3, y, z, z + h, mat=GLASS)


def window(m, lod, x, z, w, h, hood=None, frame=11.0, cross=True, sill=True, y=0.0, keystone=False):
    """A window on the wall plane y: glass, a moulded surround, a sill, an optional hood (cornice or pediment)
    and the cross-shaped frame of a Berlin window."""
    pane(m, x, z, w, h, y)
    if lod >= 2:
        return
    f = frame
    if f > 0:
        m.box(x - w / 2 - f, x - w / 2, y - 9, y, z, z + h, mat=TRIM)
        m.box(x + w / 2, x + w / 2 + f, y - 9, y, z, z + h, mat=TRIM)
        m.box(x - w / 2 - f, x + w / 2 + f, y - 9, y, z + h, z + h + f, mat=TRIM)
    if sill:
        m.box(x - w / 2 - f - 8, x + w / 2 + f + 8, y - 16, y, z - 10, z, mat=TRIM)
    if lod == 0 and cross:
        m.box(x - 3, x + 3, y - 6, y - 3, z, z + h, mat=TRIM)
        m.box(x - w / 2, x + w / 2, y - 6, y - 3, z + h * 0.7, z + h * 0.7 + 6, mat=TRIM)
    if keystone and lod == 0:
        m.box(x - 14, x + 14, y - 14, y, z + h - 6, z + h + f + 10, mat=TRIM)
    top = z + h + f
    if hood == "cornice":
        if lod == 0:
            m.box(x - w / 2 - f, x + w / 2 + f, y - 6, y, top, top + 22, mat=TRIM)          # frieze
        m.box(x - w / 2 - f - 14, x + w / 2 + f + 14, y - 22, y, top + 22, top + 34, mat=TRIM)
    elif hood == "pediment":
        m.box(x - w / 2 - f - 12, x + w / 2 + f + 12, y - 20, y, top, top + 9, mat=TRIM)
        half = w / 2 + f + 12
        rise = half * 0.36
        ang = math.degrees(math.atan2(rise, half))
        L = math.hypot(half, rise)
        for s in (-1, 1):
            m.obox(x + s * half / 2, y - 10, top + 9 + rise / 2, L + 4, 20, 9, mat=TRIM, pitch=-s * ang)
        if lod == 0:
            for k in range(3):                                                             # tympanum
                ww = half * 2 * (1 - (k + 0.5) / 3.4)
                m.box(x - ww / 2, x + ww / 2, y - 4, y, top + 9 + k * rise / 3.4, top + 9 + (k + 1) * rise / 3.4, mat=TRIM)


def band(m, x0, x1, z0, z1, proj, mat=TRIM, y=0.0):
    m.box(x0, x1, y - proj, y, z0, z1, mat=mat)


def cornice(m, lod, x0, x1, z, proj=60.0, h=70.0, consoles=True, returns=True):
    """A main cornice: frieze band, bed moulding, corona, and consoles beneath at lod 0. Returns round the ends."""
    e = proj if returns else 0.0
    m.box(x0, x1, -proj * 0.35, 0, z, z + h * 0.35, mat=TRIM)
    m.box(x0 - e * 0.6, x1 + e * 0.6, -proj * 0.65, 0, z + h * 0.35, z + h * 0.6, mat=TRIM)
    m.box(x0 - e, x1 + e, -proj, 0, z + h * 0.6, z + h, mat=TRIM)
    if lod == 0 and consoles:
        x = x0 + 45
        while x < x1 - 30:
            m.box(x - 8, x + 8, -proj * 0.6, -proj * 0.35, z + h * 0.15, z + h * 0.35, mat=TRIM)
            x += 90


def rustication(m, lod, x0, x1, z0, z1, course=55.0, y=0.0):
    """Banded stone base: each course a slab standing proud with a dark joint between."""
    m.box(x0, x1, y - 4, y, z0, z1, mat=BASE)
    if lod == 0:
        z = z0
        while z < z1 - 10:
            m.box(x0, x1, y - 9, y - 4, z, min(z + course - 7, z1), mat=BASE)
            z += course


def dormer(m, lod, x, yf, z, w=120.0, h=210.0, depth=170.0):
    """A dormer standing on a roof slope: cheeks and front in trim, a window, and a small pitched roof with its gable
    toward the street (ridge running back into the roof)."""
    m.box(x - w / 2 - 16, x + w / 2 + 16, yf, yf + depth, z, z + h, mat=TRIM)
    pane(m, x, z + 30, w, h - 60, yf)
    half = w / 2 + 30
    rise = half * 0.75
    ang = math.degrees(math.atan2(rise, half))
    L = math.hypot(half, rise)
    for s_ in (-1, 1):
        m.obox(x + s_ * half / 2, yf + depth / 2 - 8, z + h + rise / 2, L + 8, depth + 22, 9, mat=ROOF, pitch=-s_ * ang)
    if lod == 0:
        for k in range(3):                                                                 # gable face
            ww = half * 2 * (1 - (k + 0.5) / 3.2)
            m.box(x - ww / 2, x + ww / 2, yf - 2, yf + 6, z + h + k * rise / 3.2, z + h + (k + 1) * rise / 3.2, mat=TRIM)


def mansard(m, lod, x0, x1, z, D, h=380.0, inset=170.0, dormers=(), dw=120.0, chimneys=2, seed=1, wall=WALL):
    """Mansard roof from the cornice line: steep slopes front and back, a flat top, dormers and chimneys."""
    pts = [(0.0, 0.0), (0.0, D), (h, D - inset * 0.6), (h, inset)]
    m.m_extrude_x(pts, x0, x1, 0.0, z, 1, ROOF)
    for x in dormers:
        dormer(m, lod, x, inset * 0.25, z + 40, w=dw, h=200.0, depth=inset * 0.75 + 40)
    if lod <= 1:
        r = random.Random(seed)
        for i in range(chimneys):
            xc = x0 + (i + 0.5) * (x1 - x0) / chimneys + r.uniform(-200, 200)
            yc = D * r.uniform(0.4, 0.7)
            m.box(xc - 45, xc + 45, yc - 75, yc + 75, z + h - 20, z + h + r.uniform(140, 240), mat=wall)
            m.box(xc - 52, xc + 52, yc - 82, yc + 82, z + h + 120, z + h + 136, mat=TRIM) if lod == 0 else None


def railing(m, lod, x0, x1, y, z, h=95.0, step=14.0):
    """Wrought-iron railing along x at depth y."""
    m.box(x0, x1, y - 4, y + 4, z + h - 6, z + h, mat=ACCENT)
    if lod == 0:
        m.box(x0, x1, y - 3, y + 3, z + 10, z + 15, mat=ACCENT)
        x = x0 + step / 2
        while x < x1:
            m.box(x - 1.5, x + 1.5, y - 1.5, y + 1.5, z, z + h, mat=ACCENT)
            x += step
    elif lod == 1:
        m.box(x0, x1, y - 1, y + 1, z, z + h, mat=ACCENT)


def balustrade(m, lod, x0, x1, z, y=-10.0, h=90.0):
    """Stone balustrade: plinth, balusters, rail, with pedestals every few metres."""
    m.box(x0, x1, y - 20, y + 20, z, z + 16, mat=TRIM)
    m.box(x0 - 4, x1 + 4, y - 24, y + 24, z + h - 14, z + h, mat=TRIM)
    if lod == 0:
        x = x0 + 18
        while x < x1 - 10:
            m.cyl(x, y, z + 16, 8, h - 30, mat=TRIM, steps=6)
            x += 26
    elif lod == 1:
        m.box(x0, x1, y - 8, y + 8, z + 16, z + h - 14, mat=TRIM)
    x = x0
    while x <= x1 + 1:
        m.box(x - 24, x + 24, y - 26, y + 26, z, z + h + 10, mat=TRIM)
        x += 420


def quoins(m, lod, x, z0, z1, side, w=70.0):
    """Alternating corner stones up a building edge (side -1: left edge, +1: right edge)."""
    if lod > 0:
        return
    z = z0
    k = 0
    while z < z1 - 10:
        ww = w if k % 2 == 0 else w * 0.6
        xa, xb = (x, x + ww) if side < 0 else (x - ww, x)
        m.box(xa, xb, -5, 0, z, min(z + 48, z1), mat=TRIM)
        z += 54
        k += 1


def side_walls(m, W, D, H, mat=WALL):
    m.box(0, W, 0, D, 0, H, mat=mat)


# ----------------------------------------------------------------------------------------------------------------
# The seven types. Each returns the Mesh for the given LOD; dims() gives (W, D, cellX, cellZ, z0).


def altbau(c, lod):
    """Gruenderzeit tenement: five storeys over shops, the main floor's windows under pediments."""
    m = c.Mesh()
    W, D, G, S, N = 2200.0, 1400.0, 480.0, 360.0, 5
    bays = 6
    bay = W / bays
    H = G + N * S
    side_walls(m, W, D, H)
    rustication(m, lod, 0, W, 0, G)
    for i in range(bays):
        x = (i + 0.5) * bay
        if i == 2:
            pane(m, x, 0, 170, 330)                                                  # entrance door
            if lod <= 1:
                m.box(x - 105, x + 105, -14, 0, 330, 350, mat=TRIM)
        else:
            pane(m, x, 50, bay - 90, 330)                                            # shop window
            if lod <= 1:
                m.box(x - bay / 2 + 30, x + bay / 2 - 30, -18, 0, 385, 410, mat=ACCENT)   # shop sign board
    cornice(m, lod, 0, W, G - 28, proj=26, h=34, consoles=False)
    for k in range(N):
        z = G + k * S
        if k > 0:
            band(m, 0, W, z - 4, z + 12, 8)
        hood = "pediment" if k == 0 else "cornice" if k == 1 else None
        for i in range(bays):
            window(m, lod, (i + 0.5) * bay, z + 75, 130, 225 if k < 2 else 205, hood=hood)
    # Balconies on the middle bays of floors 1-3, on stone brackets.
    for k in range(3):
        z = G + k * S
        xa, xb = 1.5 * bay - 120, 3.5 * bay + 120
        m.box(xa, xb, -120, 0, z, z + 18, mat=TRIM)
        if lod <= 1:
            for xb_ in (xa + 40, xb - 40, (xa + xb) / 2):
                m.box(xb_ - 12, xb_ + 12, -100, 0, z - 40, z, mat=TRIM)
        railing(m, lod, xa + 4, xb - 4, -114, z + 18)
        for x_end in (xa + 4, xb - 4):
            m.box(x_end - 3, x_end + 3, -114, 0, z + 18, z + 112, mat=ACCENT)
    quoins(m, lod, 0, G, H, -1)
    quoins(m, lod, W, G, H, 1)
    cornice(m, lod, 0, W, H, proj=62, h=78)
    mansard(m, lod, 0, W, H + 78, D, dormers=[(i + 0.5) * bay for i in (0, 2, 3, 5)], seed=11)
    return m


def erker(c, lod):
    """Tenement with two box oriels rising through four floors, a balcony on each oriel's top."""
    m = c.Mesh()
    W, D, G, S, N = 2000.0, 1400.0, 450.0, 340.0, 5
    bays = 5
    bay = W / bays
    H = G + N * S
    side_walls(m, W, D, H)
    rustication(m, lod, 0, W, 0, G, course=48)
    for i in range(bays):
        x = (i + 0.5) * bay
        pane(m, x, 40 if i != 2 else 0, bay - 100, 320 if i != 2 else 340)
    band(m, 0, W, G - 24, G, 22)
    oriels = (0, 4)
    for k in range(N):
        z = G + k * S
        band(m, 0, W, z - 4, z + 10, 6)
        for i in range(bays):
            if i in oriels and k < 4:
                continue
            window(m, lod, (i + 0.5) * bay, z + 70, 125, 200, hood="cornice" if k == 0 else None, cross=True)
    for i in oriels:
        x = (i + 0.5) * bay
        xa, xb = x - 175, x + 175
        z0, z1 = G + 40, G + 4 * S
        m.box(xa, xb, -105, 0, z0, z1, mat=WALL)
        for k in range(4):                                                                     # corbel steps below
            if lod <= 1 or k == 0:
                m.box(xa + k * 30, xb - k * 30, -105 + k * 25, 0, z0 - (k + 1) * 26, z0 - k * 26, mat=TRIM)
        for k in range(4):
            z = G + k * S
            band(m, xa - 4, xb + 4, z + 2, z + 14, 6, y=-105)
            window(m, lod, x, z + 70, 200, 200, y=-105, frame=10)
            if lod <= 1:
                for sx in (xa, xb):                                                            # side lights
                    m.box(sx - 2, sx + 2, -85, -25, z + 80, z + 260, mat=GLASS)
        m.box(xa - 10, xb + 10, -115, 0, z1, z1 + 20, mat=TRIM)
        railing(m, lod, xa, xb, -110, z1 + 20)
    cornice(m, lod, 0, W, H, proj=55, h=70)
    mansard(m, lod, 0, W, H + 70, D, h=320, dormers=[(i + 0.5) * bay for i in (1, 3)], seed=23)
    return m


def palais(c, lod):
    """Prussian classicist palace: rusticated ground floor, giant pilasters over two storeys, a three-bay
    central risalit under a pediment, and a balustrade along the roof."""
    m = c.Mesh()
    W, D, G, S1, S2 = 4200.0, 1800.0, 650.0, 620.0, 500.0
    bays = 11
    bay = W / bays
    H = G + S1 + S2
    side_walls(m, W, D, H)
    xa, xb = 4 * bay, 7 * bay
    m.box(xa, xb, -70, 0, 0, H, mat=WALL)                                                     # risalit
    def face(x):
        return -70.0 if xa <= x <= xb else 0.0
    rustication(m, lod, 0, xa, 0, G, course=62)
    rustication(m, lod, xb, W, 0, G, course=62)
    rustication(m, lod, xa, xb, 0, G, course=62, y=-70)
    for i in range(bays):
        x = (i + 0.5) * bay
        y = face(x)
        if i == 5:
            pane(m, x, 0, 200, 420, y=y - 4)                                                   # portal
            if lod <= 1:
                m.box(x - 130, x + 130, y - 20, y, 420, 450, mat=TRIM)
        else:
            window(m, lod, x, 150, 150, 300, frame=0, sill=True, y=y - 4, keystone=True, cross=True)
        window(m, lod, x, G + 120, 160, 310, hood="pediment" if i % 2 == 0 else "cornice", y=y)
        window(m, lod, x, G + S1 + 80, 140, 220, y=y)
    for k, z in enumerate((G, G + S1 - 10)):
        band(m, 0, W, z - 10, z + 18 if k == 0 else z + 10, 20 if k == 0 else 10)
        band(m, xa, xb, z - 10, z + 18 if k == 0 else z + 10, 20 if k == 0 else 10, y=-70)
    # Giant pilasters between the bays, with capitals.
    for i in range(bays + 1):
        x = i * bay
        y = -70.0 if xa - 1 <= x <= xb + 1 else 0.0
        if lod <= 1:
            m.box(x - 30, x + 30, y - 14, y, G + 18, H - 40, mat=TRIM)
            m.box(x - 40, x + 40, y - 22, y, H - 60, H - 30, mat=TRIM)
        else:
            m.box(x - 30, x + 30, y - 14, y, G + 18, H - 30, mat=TRIM)
    cornice(m, lod, 0, W, H - 30, proj=70, h=90)
    m.box(xa - 40, xb + 40, -150, -60, H - 30, H + 60, mat=TRIM)                              # risalit cornice
    # Pediment over the risalit.
    half = (xb - xa) / 2 + 40
    rise = half * 0.3
    ang = math.degrees(math.atan2(rise, half))
    L = math.hypot(half, rise)
    xm = (xa + xb) / 2
    for s in (-1, 1):
        m.obox(xm + s * half / 2, -110, H + 60 + rise / 2, L + 10, 90, 30, mat=TRIM, pitch=-s * ang)
    steps = 6 if lod == 0 else 3
    for k in range(steps):
        ww = half * 2 * (1 - (k + 0.5) / (steps + 0.5))
        m.box(xm - ww / 2, xm + ww / 2, -85, -60, H + 60 + k * rise / steps, H + 60 + (k + 1) * rise / steps, mat=WALL)
    balustrade(m, lod, 0, xa - 40, H + 60, y=-30)
    balustrade(m, lod, xb + 40, W, H + 60, y=-30)
    mansard(m, lod, 0, W, H + 60, D, h=300, inset=420, dormers=(), chimneys=3, seed=31)
    return m


def hotel(c, lod):
    """Stone front in the manner of the Adlon: arched ground floor, French balconies, a steep two-tier copper
    roof with dormers."""
    m = c.Mesh()
    W, D, G, S, N = 3600.0, 1800.0, 500.0, 340.0, 5
    bays = 10
    bay = W / bays
    H = G + N * S
    side_walls(m, W, D, H)
    rustication(m, lod, 0, W, 0, G, course=50)
    for i in range(bays):
        x = (i + 0.5) * bay
        pane(m, x, 60, 190, 340, y=-9)
        if lod <= 1:
            m.cyl(x, -9, 400, 95, 9, mat=GLASS, steps=12, roll=90)                             # arch head
            m.box(x - 16, x + 16, -18, 0, 470, 500, mat=TRIM)                                  # keystone
    band(m, 0, W, G - 10, G + 20, 24)
    for k in range(N):
        z = G + k * S
        if k == 4:
            band(m, 0, W, z - 6, z + 10, 10)
        for i in range(bays):
            x = (i + 0.5) * bay
            window(m, lod, x, z + 60, 140, 220 if k < 4 else 180, hood="cornice" if k == 0 else None, frame=12)
            if k in (0, 2):
                railing(m, lod, x - 85, x + 85, -18, z + 50, h=70, step=12)                    # French balcony
    cornice(m, lod, 0, W, H, proj=70, h=80)
    # Copper mansard: a steep lower slope with a row of dormers, a flatter upper slope with smaller ones.
    pts = [(0.0, 0.0), (0.0, D), (380.0, D - 170.0), (560.0, D - 520.0), (560.0, 520.0), (380.0, 170.0)]
    m.m_extrude_x(pts, 0, W, 0.0, H + 80, 1, ROOF)
    # Fire walls close both ends of the roof: the end walls carry on up past the roof line with a coping, as on
    # Berlin blocks, instead of the roof showing its cut end over the side wall.
    for xa, xb in ((-2, 34), (W - 34, W + 2)):
        m.box(xa, xb, 0, D, H, H + 80 + 590, mat=WALL)
        m.box(xa - 6, xb + 6, -6, D + 6, H + 80 + 590, H + 80 + 606, mat=TRIM)
    for i in range(bays):
        x = (i + 0.5) * bay
        dormer(m, lod, x, 50.0, H + 120, w=110.0, h=200.0, depth=150.0)
        if i % 2 == 0 and lod <= 1:
            dormer(m, lod, x + bay / 2, 380.0, H + 470, w=70.0, h=120.0, depth=120.0)
    return m


def platte(c, lod):
    """WBS 70 panel block: eleven storeys of 2.8 m, panel joints, loggias with coloured parapet panels."""
    m = c.Mesh()
    W, D, G, S, N = 3600.0, 1200.0, 300.0, 280.0, 11
    bays = 12
    bay = W / bays
    H = G + N * S
    side_walls(m, W, D, H)
    pane(m, W / 2, 0, W - 200, 240)                                                           # ground floor glazing
    loggia_bays = (2, 3, 8, 9)
    for k in range(N):
        z = G + k * S
        if lod <= 1:
            band(m, 0, W, z - 2, z + 2, 2)                                                    # horizontal joint
        for i in range(bays):
            x = (i + 0.5) * bay
            if i in loggia_bays:
                pane(m, x, z + 20, 220, 220, y=0)
            else:
                pane(m, x, z + 90, 150, 140)
                if lod <= 1:
                    m.box(x - 80, x + 80, -6, 0, z + 82, z + 90, mat=TRIM)
    if lod <= 1:
        for i in range(bays + 1):
            band(m, i * bay - 2, i * bay + 2, G, H, 2)                                        # vertical joints
    for pair in ((2, 3), (8, 9)):
        xa, xb = pair[0] * bay, (pair[1] + 1) * bay
        m.box(xa - 8, xa + 8, -130, 0, G, H, mat=TRIM)                                         # side fins
        m.box(xb - 8, xb + 8, -130, 0, G, H, mat=TRIM)
        for k in range(N):
            z = G + k * S
            m.box(xa + 8, xb - 8, -130, 0, z, z + 14, mat=TRIM)                                # loggia slab
            m.box(xa + 8, xb - 8, -136, -124, z + 14, z + 105, mat=ACCENT)                     # parapet panel
    m.box(-10, W + 10, -12, D + 10, H, H + 70, mat=TRIM)                                       # roof edge
    m.box(W * 0.4, W * 0.6, D * 0.3, D * 0.7, H + 70, H + 330, mat=WALL)                       # lift house
    return m


def tower(c, lod, floors=15):
    """DDR modernist high-rise: glazed two-storey base, a mosaic frieze, then bands of ribbon windows."""
    m = c.Mesh()
    W, D, S = 2400.0, 1600.0, 330.0
    base = 700.0
    H = base + 2 * S + floors * S
    m.box(0, W, 0, D, base, H, mat=WALL)
    m.box(180, W - 180, 180, D - 180, 0, base, mat=WALL)                                      # set-back glass base
    pane(m, W / 2, 0, W - 400, base - 60, y=180)
    for x in range(0, int(W) + 1, 300):
        m.cyl(max(60, min(W - 60, x)), -40, 0, 32, base, steps=10, mat=TRIM)                  # pilotis
    m.box(-30, W + 30, -60, D + 30, base - 40, base, mat=TRIM)
    m.box(-2, W + 2, -6, 0, base, base + 2 * S, mat=ACCENT)                                   # mosaic frieze
    for k in range(floors):
        z = base + 2 * S + k * S
        m.box(-4, W + 4, -14, 0, z, z + 16, mat=TRIM)                                         # floor edge
        pane(m, W / 2, z + 95, W - 80, 175)
        if lod <= 1:
            x = 150.0
            while x < W - 20:
                m.box(x - 3, x + 3, -10, -3, z + 95, z + 270, mat=TRIM)                       # mullions
                x += 150 if lod == 0 else 300
    m.box(-20, W + 20, -30, D + 20, H, H + 60, mat=TRIM)
    m.box(W * 0.25, W * 0.75, D * 0.25, D * 0.75, H + 60, H + 360, mat=WALL)
    return m


def behrens(c, lod):
    """Behrens block: a two-storey arcade on square piers with shops behind, six storeys of a tight stone grid."""
    m = c.Mesh()
    W, D, S, N = 4800.0, 2000.0, 340.0, 6
    base = 760.0
    H = base + N * S
    m.box(0, W, 0, D, base, H, mat=WALL)
    m.box(0, W, 320, D, 0, base, mat=WALL)
    pane(m, W / 2, 0, W - 100, base - 120, y=320)                                             # shop fronts, set back
    x = 0.0
    while x <= W + 1:
        m.box(x - 45 if x > 0 else 0, x + 45 if x < W else W, 0, 90, 0, base, mat=BASE)       # arcade piers
        x += 400
    m.box(0, W, -20, 320, base - 60, base, mat=BASE)
    bays = 16
    bay = W / bays
    for k in range(N):
        z = base + k * S
        if lod <= 1:
            band(m, 0, W, z - 8, z + 12, 18)
        for i in range(bays):
            pane(m, (i + 0.5) * bay, z + 80, 150, 200)
    if lod <= 1:
        for i in range(bays + 1):
            band(m, i * bay - 10, i * bay + 10, base, H, 18)
    m.box(-20, W + 20, -30, D + 20, H, H + 50, mat=TRIM)
    m.box(150, W - 150, 150, D - 150, H + 50, H + 360, mat=WALL)                               # set-back top floor
    pane(m, W / 2, H + 120, W - 400, 180, y=150)
    return m


TYPES = {
    # name: (builder, W, D, cellX, cellZ, z0)
    "altbau": (altbau, 2200.0, 1400.0, 2200.0 / 6, 360.0, 480.0),
    "erker": (erker, 2000.0, 1400.0, 2000.0 / 5, 340.0, 450.0),
    "palais": (palais, 4200.0, 1800.0, 4200.0 / 11, 560.0, 650.0),
    "hotel": (hotel, 3600.0, 1800.0, 360.0, 340.0, 500.0),
    "platte": (platte, 3600.0, 1200.0, 300.0, 280.0, 300.0),
    "tower": (tower, 2400.0, 1600.0, 150.0, 330.0, 1360.0),
    "behrens": (behrens, 4800.0, 2000.0, 300.0, 340.0, 760.0),
}


def build_all(c):
    """Build every type with three LODs; returns {name: StaticMesh}."""
    out = {}
    for name, (fn, *_rest) in TYPES.items():
        lods = [fn(c, k) for k in range(3)]
        out[name] = lods[0].save_lods(f"SM_Bldg_{name}", lods[1:], [1.0, 0.35, 0.12], uv_box=300.0, angle=40.0)
    return out


def materials(c, M):
    """Materials for every building type: {"mats_by_kind": {type: [6 slots]}, "zeughaus_mats", "oper_mats"}."""
    bt = __import__("build_buildings")
    mi, tex, roof, granite, steel = M["mi"], M["tex"], M["roof"], M["granite"], M["steel"]
    m_window = bt.make_window_material(c)
    m_mosaic = bt.make_mosaic_material(c)
    def tset(aid):
        return {"BaseTex": tex[aid]["diff"], "NormalTex": tex[aid]["nor_gl"], "RoughTex": tex[aid]["arm"]}
    # Weathered render (plaster_grey_04, 1.5 m square) for walls; fine stucco (beige_wall_002, 3 m) for mouldings.
    # Tints were chosen for a white texture: scale them by white / this texture's average colour.
    stucco, k_stucco = tset("plaster_grey_04"), (1.43, 1.52, 1.83)
    fine, k_fine = tset("beige_wall_002"), (1.87, 2.65, 4.35)
    plaster2, k_p2 = tset("painted_plaster_wall"), (1.04, 1.15, 1.14)

    def wall(name, t1, t2, textures=None, grime=0.8, normal=0.9, streaks=0.5, uv=2.0):
        tx, k = (stucco, k_stucco) if textures is None else textures
        return mi(c.m_surface, name, {"UVScale": uv, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": grime,
                                      "GrimeHeight": 700.0, "NormalStrength": normal, "Streaks": streaks,
                                      "InstanceTint": 1.0, "StreetGlow": 0.22},
                  {"Tint": tuple(a * b for a, b in zip(t1, k)), "Tint2": tuple(a * b for a, b in zip(t2, k))}, textures=tx)

    def glass(name, kind, lit, shop, seed):
        _, W, D, cx, cz, z0 = bt.TYPES[kind]
        return mi(m_window, name, {"CX": cx, "CZ": cz, "Z0": z0, "Lit": lit, "Shop": shop, "Seed": seed,
                                   "GlowStrength": 1.1}, {"Warm": (1.0, 0.56, 0.24)})
    trim_white = wall("MI_TrimWhite", (0.8, 0.78, 0.73), (0.82, 0.8, 0.76), textures=(fine, k_fine), grime=0.85, streaks=0.3, uv=1.0)
    trim_grey = wall("MI_TrimGrey", (0.42, 0.42, 0.42), (0.46, 0.46, 0.45), textures=(plaster2, k_p2), grime=0.8, uv=1.5)
    base_stone = mi(c.m_surface, "MI_BaseStone", {"UVScale": 300.0 / 300.0, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": 0.7,
                                                  "GrimeHeight": 500.0, "NormalStrength": 1.0, "Streaks": 0.4},
                    {"Tint": (0.42, 0.55, 0.8)}, textures=tset("sandstone_blocks_04"))
    # Dressed stone fronts: sandstone ashlar with faint joints (sandstone_blocks_04, 3 m square).
    stone_wall = mi(c.m_surface, "MI_StoneWall", {"UVScale": 1.0, "SnowAmount": 1.0, "SnowFrom": 0.5, "Grime": 0.8,
                                                  "GrimeHeight": 900.0, "NormalStrength": 0.9, "Streaks": 0.5,
                                                  "InstanceTint": 1.0, "StreetGlow": 0.22},
                    {"Tint": (0.7, 0.88, 1.2), "Tint2": (0.64, 0.82, 1.15)}, textures=tset("sandstone_blocks_04"))
    copper_roof = mi(c.m_solid, "MI_CopperRoof", {"Roughness": 0.55, "Metallic": 0.15, "SnowAmount": 1.0, "SnowFrom": 0.35},
                     {"Color": (0.13, 0.17, 0.15)})
    panel_wall = wall("MI_PanelWall", (0.5, 0.5, 0.48), (0.46, 0.47, 0.5), textures=(plaster2, k_p2), grime=0.85, normal=0.6, uv=1.5)
    loggia = mi(c.m_solid, "MI_LoggiaPanel", {"Roughness": 0.8, "SnowAmount": 1.0, "SnowFrom": 0.6}, {"Color": (0.42, 0.24, 0.13)})
    mosaic = mi(m_mosaic, "MI_Mosaic", {"SnowAmount": 0.0})
    # Plaster colours of Berlin facades: cream, ochre, sand, salmon, pale grey-green, light grey.
    mats_by_kind = {
        "altbau": [wall("MI_WallAltbau", (0.74, 0.68, 0.54), (0.72, 0.6, 0.42)), trim_white, glass("MI_GlassAltbau", "altbau", 0.34, 0.75, 1.0),
                   roof, c.iron, base_stone],
        "erker": [wall("MI_WallErker", (0.72, 0.58, 0.46), (0.6, 0.64, 0.56)), trim_white, glass("MI_GlassErker", "erker", 0.36, 0.75, 2.0),
                  roof, c.iron, base_stone],
        "palais": [wall("MI_WallPalais", (0.78, 0.74, 0.62), (0.76, 0.68, 0.52)), trim_white, glass("MI_GlassPalais", "palais", 0.22, 0.35, 3.0),
                   roof, c.iron, base_stone],
        "hotel": [stone_wall, stone_wall, glass("MI_GlassHotel", "hotel", 0.4, 0.8, 4.0), copper_roof, c.iron, base_stone],
        "platte": [panel_wall, trim_grey, glass("MI_GlassPlatte", "platte", 0.42, 0.7, 5.0), roof, loggia, base_stone],
        "tower": [wall("MI_WallTower", (0.6, 0.6, 0.6), (0.56, 0.57, 0.6), textures=(plaster2, k_p2)), steel,
                  glass("MI_GlassTower", "tower", 0.36, 0.8, 6.0), roof, mosaic, base_stone],
        "behrens": [stone_wall, stone_wall, glass("MI_GlassBehrens", "behrens", 0.4, 0.85, 7.0), roof, c.iron, granite],
    }
    zeughaus_mats = list(mats_by_kind["palais"])
    zeughaus_mats[0] = wall("MI_WallZeughaus", (0.6, 0.42, 0.38), (0.6, 0.42, 0.38))
    oper_mats = list(mats_by_kind["palais"])
    oper_mats[0] = wall("MI_WallOper", (0.62, 0.45, 0.4), (0.62, 0.45, 0.4))
    return {"mats_by_kind": mats_by_kind, "zeughaus_mats": zeughaus_mats, "oper_mats": oper_mats}
