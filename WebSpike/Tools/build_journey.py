"""
The journey itself: where the camera goes as the visitor scrolls, and what it is told on the way.

Called from build_gate_scene.py once the level stands (and from update_journey.py, which redoes only this part in
the saved level). All text comes from journey_content.json; the only words added here are the chapters' names and
the kickers ("SKILL").

The camera's flow, west to east (street x in cm, the gate at 0):

  opening    -12437   behind the bench, as the loading screen's drawing shows it (level, low horizon)
  approach    -9600   past the bench; the view lifts to the gate and the Quadriga as it walks up to them
  gate         -800   THE HOLD. The camera stops before the middle passage, at eye height, on a longer lens.
                      Khizer walks in past its right shoulder to the middle of the gate and turns round; only
                      then do the greeting's letters and card appear, and scrolling carries on. The camera then
                      walks through the passage on his left while his head follows it.
  platz        2200   out onto Pariser Platz: the view rises and widens
  linden       5000   the ride down Unter den Linden: four skills, one every 60 m
  bridge      31000   Schlossbrücke
  island      34000   Museumsinsel, slower, looking straight down the road (no turn to the Dom): the career stop
  spree       47000   Liebknechtbrücke, still looking ahead
  street      51500   Karl-Liebknecht-Straße and the last straight at the Fernsehturm: the projects
  square              Alexanderplatz: he is waiting by the route; the camera stops and looks up at the tower

What is shown is short, and dressed like an open-world game. Each stop is a checkpoint: a glowing ring on the
ground with a column of light, and over it the stop's title as chunky letters with a thick dark outline and a
flat colour running up their faces (Letters.build_outlined, FJourneyCard.WorldMesh and WorldMarker). The overlay
names the stop at the bottom of the screen with a key prompt; the rest is in a pause-menu panel the visitor opens
(E, Enter or a click), and a project's panel opens by itself when the camera stops there. The ways to get in touch
are on a phone.

  gate      the greeting                              linden    four skills
  island    one career stop beside the Dom            street    the projects, then the others as a list
  square    the ways to get in touch, as buttons, with the Christmas market ahead
"""
import math
import os

import unreal

import build_alex as alex

HOLD_X = -800.0                     # where the camera stops before the gate
STAND = (-80.0, 0.0, 0.0)           # where he stands: the middle of the gate's middle passage
CREAM = (1.0, 0.90, 0.74)
AMBER = (1.0, 0.70, 0.40)
PINK, ORANGE, YELLOW = (0.95, 0.05, 0.30), (1.0, 0.40, 0.02), (1.0, 0.72, 0.05)


def ear_clip(poly):
    """Triangles of a simple counter-clockwise polygon."""
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    idx, out = list(range(len(poly))), []
    while len(idx) > 3:
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if cross(a, b, c) <= 1e-9:
                continue                                                      # a reflex or flat corner is no ear
            if any(cross(a, b, poly[j]) >= -1e-9 and cross(b, c, poly[j]) >= -1e-9 and cross(c, a, poly[j]) >= -1e-9
                   for j in idx if j not in (i0, i1, i2)):
                continue                                                      # another corner lies inside it
            out.append([a, b, c])
            del idx[k]
            break
        else:
            break
    if len(idx) == 3:
        out.append([poly[i] for i in idx])
    return out


class Letters:
    """Titles as solid letters: Roboto Black's outlines (glyphs.py), extruded, with the counters cut out. Each
    letter is two solids, a thin face (material slot 0) on a deeper body (slot 1), so the face can glow in the
    title's colour while the body stays darker and takes the snow on its tops. A title's mesh has its middle at the
    origin, reads along +X with +Y up, and its face at Z = 0 with the body behind it (the pawn stands it up)."""
    DEPTH, FACE = 0.24, 0.03          # of the letter height
    TRACK = 0.035                     # extra space between letters, in ems
    CAP, LINE = 0.711, 0.98           # Roboto's capital height and the line step, in ems

    def __init__(self, c, weight="Black"):
        import glyphs
        self.c = c
        ttf = unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_content_dir()) + f"/Slate/Fonts/Roboto-{weight}.ttf"
        self.font = glyphs.Font(ttf)
        self.glyphs = {}
        self.count = 0

    def solid(self, into, poly, z0, h, mat, ch):
        """Extrude one outline into the mesh, and check it by its surface: the polygon triangulation gets some
        outlines wrong as given (Roboto's H and T come out as a fan of overlapping triangles, which still holds the
        right volume but far too much surface). Such an outline is tried again from other starting corners, and if
        none comes out whole it is cut into triangles here and each is extruded on its own."""
        edges = list(zip(poly, poly[1:] + poly[:1]))
        area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in edges) / 2)
        want = 2 * area + sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in edges) * h
        n = len(poly)
        tries = [poly] + [poly[k:] + poly[:k] for k in sorted({n // 2, n // 3, 1, 2, 3, n - 1} - {0})]
        for k, t in enumerate(tries):
            one = self.c.Mesh()
            one.extrude(t, 0, 0, z0, h, mat=mat)
            surface, _ = unreal.GeometryScript_MeshQueries.get_mesh_volume_area(one.m)
            if abs(surface - want) <= 0.01 * want:
                break
        else:
            k = -1
            one = self.c.Mesh()
            for tri in ear_clip(poly):
                one.extrude(tri, 0, 0, z0, h, mat=mat)
        if k:
            self.c.log(f"letters: {ch!r} outline " + (f"taken on try {k}" if k > 0 else "cut into triangles here"))
        unreal.GeometryScript_MeshEdits.append_mesh(into.m, one.m, unreal.Transform())

    def glyph(self, ch):
        """The letter at 100 cm to the em, standing on its baseline at the origin (None for a space)."""
        if ch in self.glyphs:
            return self.glyphs[ch]
        outers, holes = self.font.contours(ch)
        g = None
        if outers:
            g = self.c.Mesh()
            d, f = self.DEPTH * 100.0, self.FACE * 100.0
            ident = unreal.Transform()
            for z0, h, mat in ((0.0, f, 0), (f, d - f, 1)):
                part = self.c.Mesh()
                for o in outers:
                    self.solid(part, [(x * 100.0, y * 100.0) for x, y in o], z0, h, mat, ch)
                if holes:
                    cut = self.c.Mesh()
                    for hole in holes:
                        self.solid(cut, [(x * 100.0, y * 100.0) for x, y in hole], z0 - 2.0, h + 4.0, mat, ch)
                    unreal.GeometryScript_MeshBooleans.apply_mesh_boolean(
                        part.m, ident, cut.m, ident, unreal.GeometryScriptBooleanOperation.SUBTRACT, unreal.GeometryScriptMeshBooleanOptions())
                unreal.GeometryScript_MeshEdits.append_mesh(g.m, part.m, ident)
        self.glyphs[ch] = g
        return g

    def body_only(self, ch):
        """The letter's body alone (slot 1), from just behind its face to its back: the stuff of its outline."""
        key = ("body", ch)
        if key not in self.glyphs:
            outers, holes = self.font.contours(ch)
            g = None
            if outers:
                g = self.c.Mesh()
                z0, h = 1.0, self.DEPTH * 100.0 - 1.0
                for o in outers:
                    self.solid(g, [(x * 100.0, y * 100.0) for x, y in o], z0, h, 1, ch)
                if holes:
                    cut = self.c.Mesh()
                    for hole in holes:
                        self.solid(cut, [(x * 100.0, y * 100.0) for x, y in hole], z0 - 2.0, h + 4.0, 1, ch)
                    unreal.GeometryScript_MeshBooleans.apply_mesh_boolean(
                        g.m, unreal.Transform(), cut.m, unreal.Transform(), unreal.GeometryScriptBooleanOperation.SUBTRACT,
                        unreal.GeometryScriptMeshBooleanOptions())
            self.glyphs[key] = g
        return self.glyphs[key]

    def build_outlined(self, text, size, face, body, name, outline=0.045, tilt=4.0):
        """A title in the manner of an arcade logo: each letter's coloured face stands on a dark body that is also
        set a little to every side of it, which reads as a thick outline round the face and round its counters,
        and the whole word leans up to the right by tilt degrees. Returns (mesh, half height of the lettering)."""
        m = self.c.Mesh()
        lines = text.split("\n")
        s = size / 100.0
        d = outline * size
        around = [(d * math.cos(a), d * math.sin(a)) for a in (math.radians(45 * k) for k in range(8))]
        for li, line in enumerate(lines):
            width = sum(self.font.advance(ch) + self.TRACK for ch in line) - self.TRACK
            x = -width / 2 * size
            y = (((len(lines) - 1) / 2 - li) * self.LINE - self.CAP / 2) * size
            for ch in line:
                g, b = self.glyph(ch), self.body_only(ch)
                if g:
                    scale = unreal.Vector(s, s, s)
                    unreal.GeometryScript_MeshEdits.append_mesh(m.m, g.m, unreal.Transform(unreal.Vector(x, y, 0), unreal.Rotator(0, 0, 0), scale))
                    for ox, oy in around:
                        unreal.GeometryScript_MeshEdits.append_mesh(m.m, b.m, unreal.Transform(unreal.Vector(x + ox, y + oy, 0), unreal.Rotator(0, 0, 0), scale))
                x += (self.font.advance(ch) + self.TRACK) * size
        leaned = self.c.Mesh()
        unreal.GeometryScript_MeshEdits.append_mesh(leaned.m, m.m, unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=tilt), unreal.Vector(1, 1, 1)))
        mesh = leaned.save(name, uv_box=100.0, angle=30.0)
        mesh.set_material(0, face)
        mesh.set_material(1, body)
        self.c.eal.save_loaded_asset(mesh)
        return mesh, (len(lines) - 1) / 2 * self.LINE * size + self.CAP * size / 2 + d

    def build(self, text, size, face, body):
        """The static mesh of a title (lines split by \\n) with letters size cm high to the em."""
        m = self.c.Mesh()
        lines = text.split("\n")
        s = size / 100.0
        for li, line in enumerate(lines):
            width = sum(self.font.advance(ch) + self.TRACK for ch in line) - self.TRACK
            x = -width / 2 * size
            y = (((len(lines) - 1) / 2 - li) * self.LINE - self.CAP / 2) * size
            for ch in line:
                g = self.glyph(ch)
                if g:
                    unreal.GeometryScript_MeshEdits.append_mesh(
                        m.m, g.m, unreal.Transform(unreal.Vector(x, y, 0), unreal.Rotator(0, 0, 0), unreal.Vector(s, s, s)))
                x += (self.font.advance(ch) + self.TRACK) * size
        self.count += 1
        mesh = m.save(f"SM_Title_{self.count:02d}", uv_box=100.0, angle=30.0)
        mesh.set_material(0, face)
        mesh.set_material(1, body)
        self.c.eal.save_loaded_asset(mesh)
        return mesh


class Neon:
    """A title as a neon sign: the outlines of its letters (Roboto Bold) bent from thin glowing tube, the way an
    outline neon letter is made. The mesh is in the letters' own frame (reading along +X, +Y up, the face toward
    -Z... the pawn stands it up like any title that faces the camera); one material slot, the tube."""
    TRACK, CAP, LINE = 0.06, 0.711, 1.05

    def __init__(self, c):
        import glyphs
        self.c = c
        ttf = unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_content_dir()) + "/Slate/Fonts/Roboto-Bold.ttf"
        self.font = glyphs.Font(ttf)

    def build(self, text, size, tube, material, name):
        m = self.c.Mesh()
        lines = text.split("\n")
        for li, line in enumerate(lines):
            width = sum(self.font.advance(ch) + self.TRACK for ch in line) - self.TRACK
            x = -width / 2 * size
            y = (((len(lines) - 1) / 2 - li) * self.LINE - self.CAP / 2) * size
            for ch in line:
                outers, holes = self.font.contours(ch, steps=3)
                for poly in outers + holes:
                    pts = [(x + px * size, y + py * size) for px, py in poly]
                    for a, b in zip(pts, pts[1:] + pts[:1]):
                        length = math.hypot(b[0] - a[0], b[1] - a[1])
                        if length < 0.01:
                            continue
                        m.obox((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, tube / 2, length, tube, tube,
                               yaw=math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
                        m.cyl(a[0], a[1], 0, tube / 2, tube, steps=8)                          # a round bend at each corner
                x += (self.font.advance(ch) + self.TRACK) * size
        mesh = m.save(name, uv_box=100.0, angle=40.0)
        mesh.set_material(0, material)
        self.c.eal.save_loaded_asset(mesh)
        return mesh


def make_gradient_material(c):
    """The face of a title: unlit, a colour that runs from Bottom to Top up the lettering (the mesh's own Y), times
    Glow, so the letters read as flat arcade colour whatever the evening's light is doing."""
    m = c.new_material("M_TitleGradient")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    lp = c.ex(m, unreal.MaterialExpressionLocalPosition, -900, 0)
    bottom = c.vector(m, -900, 150, "Bottom", (1.0, 0.25, 0.45))
    top = c.vector(m, -900, 300, "Top", (1.0, 0.62, 0.15))
    y0 = c.scalar(m, -900, 450, "MinY", -60.0)
    h = c.scalar(m, -900, 550, "Height", 120.0)
    glow = c.scalar(m, -900, 650, "Glow", 1.0)
    code = c.custom(m, -500, 100, "return lerp(B, T, saturate((P.y - Y0) / max(H, 1.0))) * G;", ["P", "B", "T", "Y0", "H", "G"],
                    unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for e, n in ((lp, "P"), (bottom, "B"), (top, "T"), (y0, "Y0"), (h, "H"), (glow, "G")):
        c.link(e, code, n)
    c.out(code, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    c.mel.recompile_material(m)
    c.eal.save_loaded_asset(m)
    return m


def make_avatar_materials(c, avatar):
    """Khizer's own materials for where he gathers out of the air (AJourneyAvatar::SetAppear): each slot's colour
    and normal as the model came with them, in M_AvatarReveal, which draws him only up to an edge that
    climbs from his feet (FeetZ) to his head (Height above them) as Reveal goes from 0 to 1. The edge is ragged
    and glows in EdgeColor; Flash lights all of him in it for a moment."""
    m = c.new_material("M_AvatarReveal")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_skeletal_mesh", True)
    white = unreal.load_asset("/InterchangeAssets/gltf/Textures/T_White_srgb")
    flat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
    base = c.texparam(m, -900, -400, "BaseColor", white, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    rough = c.scalar(m, -900, -150, "Roughness", 0.78)
    nrm = c.texparam(m, -900, 100, "Normal", flat, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wp = c.ex(m, unreal.MaterialExpressionWorldPosition, -900, 400)
    rv = c.scalar(m, -900, 500, "Reveal", 1.0)
    fz = c.scalar(m, -900, 580, "FeetZ", 0.0)
    ht = c.scalar(m, -900, 660, "Height", 180.0)
    fl = c.scalar(m, -900, 740, "Flash", 0.0)
    ec = c.vector(m, -900, 820, "EdgeColor", (1.0, 0.30, 0.62))
    gl = c.scalar(m, -900, 940, "EdgeGlow", 26.0)
    # How far below the edge this point is, in his heights (negative: above it, not drawn). The edge is broken up
    # by two sizes of grain so it reads as him still coming together.
    edge = c.custom(m, -500, 500,
                    "if (R >= 0.999) return 1.0;"
                    "float h = (P.z - Fz) / max(H, 1.0);"
                    "float a = frac(sin(dot(floor(P / 1.6), float3(12.9898, 78.233, 37.719))) * 43758.5453);"
                    "float b = frac(sin(dot(floor(P / 6.0), float3(39.346, 11.135, 83.155))) * 24634.6345);"
                    "return R * 1.45 - 0.3 - h + (a - 0.5) * 0.10 + (b - 0.5) * 0.16;", ["P", "R", "Fz", "H"])
    for e, n in ((wp, "P"), (rv, "R"), (fz, "Fz"), (ht, "H")):
        c.link(e, edge, n)
    mask = c.custom(m, -200, 500, "return E > 0.0 ? 1.0 : 0.0;", ["E"])
    c.link(edge, mask, "E")
    glow = c.custom(m, -200, 700, "float rim = R >= 0.999 ? 0.0 : saturate(1.0 - E / 0.085); return C * (G * rim * rim + 3.0 * F);",
                    ["E", "R", "C", "G", "F"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for e, n in ((edge, "E"), (rv, "R"), (ec, "C"), (gl, "G"), (fl, "F")):
        c.link(e, glow, n)
    c.out(base, unreal.MaterialProperty.MP_BASE_COLOR, "RGB")
    c.out(rough, unreal.MaterialProperty.MP_ROUGHNESS)
    c.out(nrm, unreal.MaterialProperty.MP_NORMAL, "RGB")
    c.out(mask, unreal.MaterialProperty.MP_OPACITY_MASK)
    c.out(glow, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    c.mel.recompile_material(m)
    c.eal.save_loaded_asset(m)
    mats = []
    for i, sm in enumerate(avatar.materials):
        src = sm.material_interface
        tex = {}
        for mine, theirs in (("BaseColor", "BaseColorTexture"), ("Normal", "NormalTexture")):
            t = c.mel.get_material_instance_texture_parameter_value(src, theirs) if isinstance(src, unreal.MaterialInstanceConstant) else None
            if t:
                tex[mine] = t
        mats.append(c.mi(m, f"MI_Avatar{i}", textures=tex))
        c.log(f"avatar slot {i} {sm.material_slot_name}: {sorted(tex)}")
    return mats


def make_checkpoint(c):
    """The marker a stop stands on: a glowing ring lying on the ground (slot 0), a column of light rising from it
    that thins out with height (slot 1) and a pool of light on the ground inside it, strongest at the ring
    (slot 2), as checkpoints are drawn in open-world games. Boost is the look's say: in bright looks the pawn turns
    the glow up so it still reads on white snow."""
    def glow(name, code, opacity):
        m = c.new_material(name)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("two_sided", True)
        lp = c.ex(m, unreal.MaterialExpressionLocalPosition, -900, 0)
        col = c.vector(m, -900, 150, "Color", (1.0, 0.66, 0.04))
        h = c.scalar(m, -900, 300, "Height", 260.0)
        k = c.scalar(m, -900, 400, "Opacity", opacity)
        b = c.scalar(m, -900, 500, "Boost", 1.0)
        op = c.custom(m, -500, 100, code, ["P", "H", "K", "B"])
        for e, n in ((lp, "P"), (h, "H"), (k, "K"), (b, "B")):
            c.link(e, op, n)
        c.out(col, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        c.out(op, unreal.MaterialProperty.MP_OPACITY)
        c.mel.recompile_material(m)
        c.eal.save_loaded_asset(m)
        return m
    r, n = 230.0, 56
    m = glow("M_CheckpointGlow", "float f = 1.0 - saturate(P.z / H); return saturate(f * f * K * B);", 0.42)
    pool = glow("M_CheckpointPool", f"float f = saturate(length(P.xy) / {r:.1f}); return saturate((0.12 + 0.88 * f * f * f) * K * B);", 0.5)
    ring_mat = c.mi(c.m_solid, "MI_CheckpointRing", {"Roughness": 0.4, "SnowAmount": 0.0, "EmissiveStrength": 7.0},
                    {"Color": (1.0, 0.74, 0.12), "EmissiveColor": (1.0, 0.62, 0.05)})
    g = c.Mesh()
    for i in range(n):
        a = 2 * math.pi * i / n
        g.obox(r * math.cos(a), r * math.sin(a), 8.0, 2 * math.pi * r / n + 1.5, 15.0, 12.0, mat=0, yaw=math.degrees(a) + 90.0)
    g.cyl(0, 0, 2.0, r - 5.0, 260.0, mat=1, steps=48)
    g.cyl(0, 0, 3.0, r - 4.0, 1.0, mat=2, steps=48)
    mesh = g.save("SM_Checkpoint", uv_box=100.0, angle=40.0)
    mesh.set_material(0, ring_mat)
    mesh.set_material(1, m)
    mesh.set_material(2, pool)
    c.eal.save_loaded_asset(mesh)
    return mesh


def stack(text):
    """A title as the letters in the world set it: upper case, on two lines where it is long."""
    t = text.upper()
    words = t.split(" ")
    if len(t) <= 9 or len(words) < 2:
        return t
    best = min(range(1, len(words)), key=lambda k: max(len(" ".join(words[:k])), len(" ".join(words[k:]))))
    return " ".join(words[:best]) + "\n" + " ".join(words[best:])


def linear(hex_colour):
    """#rrggbb (sRGB) as a linear colour."""
    h = hex_colour.lstrip("#")
    return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def face_colours(palette):
    """Bottom and top colour of a project's title: its two liveliest palette colours, the brighter on top."""
    def vivid(rgb):
        hi, lo = max(rgb), min(rgb)
        return hi * (0.35 + (hi - lo) / (hi + 1e-4))
    best = sorted((linear(p) for p in palette), key=vivid, reverse=True)[:2]
    best.sort(key=max)
    lift = lambda rgb: tuple(min(1.0, 0.04 + 0.95 * v) for v in rgb)
    return lift(best[0]), lift(best[-1])


def title_colour(palette):
    """The liveliest of a project's colours, lightened toward cream so its letters stay readable in the dusk."""
    def score(rgb):
        hi, lo = max(rgb), min(rgb)
        return hi * (0.4 + (hi - lo) / (hi + 1e-4))
    r, g, b = max((tuple(v ** (1 / 2.2) for v in linear(p)) for p in palette), key=score)
    return tuple(0.8 * a + 0.2 * k for a, k in zip((r, g, b), CREAM))


def setup(c, seated, avatar, idle):
    """Spawns the JourneyPath with its stages, places, chapters and cards, and the light on the gate's greeting.
    seated is the figure on the bench; avatar and idle are his skeletal mesh and standing clip."""
    CONTENT, op, log = c.CONTENT, c.op, c.log
    letters = Letters(c)
    letters.DEPTH = 0.30
    m_gradient = make_gradient_material(c)
    checkpoint = make_checkpoint(c)
    ink = c.mi(c.m_solid, "MI_TitleInk", {"Roughness": 0.6, "SnowAmount": 0.55}, {"Color": (0.006, 0.004, 0.012)})
    titles = [0]

    def title(text, size, bottom, top):
        """A stop's title: outlined letters whose faces run from bottom to top colour."""
        titles[0] += 1
        n = titles[0]
        probe = unreal.load_asset("/Engine/EngineMaterials/WorldGridMaterial")
        mesh, half = letters.build_outlined(text, size, probe, ink, f"SM_Title_{n:02d}")
        face = c.mi(m_gradient, f"MI_TitleFace{n:02d}", {"MinY": -half, "Height": 2 * half, "Glow": 0.9}, {"Bottom": bottom, "Top": top})
        mesh.set_material(0, face)
        c.eal.save_loaded_asset(mesh)
        return mesh

    # --- the route
    path = c.spawn(unreal.JourneyPath, label="JourneyPath")
    cx = op.CAM[0]
    # It sets off sideways: from behind the bench the camera slides out to the left, turning into the way ahead as
    # it goes, then walks on past the bench's end and eases back onto the gate's axis.
    pts = [(cx, 0), (cx + 12, -70), (cx + 50, -140), (cx + 130, -200), (cx + 290, -238), (op.BENCH_X + 60, -245),
           (op.BENCH_X + 900, -200), (-9600, -20), (-5200, 0), (-2000, 0)]
    P_APPROACH = 7
    P_HOLD = len(pts)
    pts += [(HOLD_X, 0), (-380, -150), (250, -165), (1100, -70)]             # past him, on his left, through the passage
    P_PLATZ = len(pts)
    pts += [(2200, 0)]
    P_LINDEN = len(pts)
    pts += [(5000, 0), (8000, 0), (13000, 0), (18000, 0), (23000, 0), (28000, 0)]
    P_BRIDGE = len(pts)
    pts += [(31000, 0), (32500, 0)]
    P_ISLAND = len(pts)
    pts += [(34000, 0), (38000, 0), (42000, 0), (46000, 0)]
    P_SPREE = len(pts)
    pts += [(47000, 0), (48500, 0), (50000, 0)]
    P_STREET = len(pts)
    pts += [(51500, 0), (53500, 0), (57000, 0), (60000, 0), (61600, 0)]
    # From there the avenue curves right and runs straight at the Fernsehturm, into the market square (build_alex).
    more, i_straight, i_square, i_last = alex.route_points()
    i_straight, i_square, i_last = (len(pts) + k for k in (i_straight, i_square, i_last))
    pts += list(more)
    path.set_points([unreal.Vector(x, y, 0) for x, y in pts])
    spline = path.get_editor_property("spline")
    WORLD = unreal.SplineCoordinateSpace.WORLD
    length = spline.get_spline_length()
    end_x = alex.BEND_X + alex.ARC + alex.U_STOP                             # the route's end, as a street x

    def dist(sx):
        """Distance along the route of street x (west of the gate: world x)."""
        wx, wy = alex.along(sx)[:2] if sx > 0 else (sx, 0.0)
        try:
            key = spline.find_input_key_closest_to_world_location(unreal.Vector(wx, wy, 0))
            return spline.get_distance_along_spline_at_spline_input_key(key)
        except Exception as e:                                               # noqa: BLE001
            log(f"spline lookup: {e}")
            return sx - cx
    hold = dist(HOLD_X)
    log(f"journey: length {length:.0f}, hold at {hold:.0f}, end x {end_x:.0f} at {dist(end_x):.0f}")

    path.set_editor_property("header_name", CONTENT["name"])
    path.set_editor_property("header_role", CONTENT["role"])
    path.set_editor_property("show_rider", False)
    path.set_editor_property("drive_lighting", False)

    # --- the camera
    def stage(start, speed, z, ahead, height, side=0.0, fov=62.0, shift=0.0, cover=0.0):
        st = unreal.JourneyStage()
        st.set_editor_property("lens_shift", shift)
        st.set_editor_property("cover_fit", cover)
        st.set_editor_property("field_of_view", fov)
        st.set_editor_property("look_side", side)
        st.set_editor_property("start_point", start)
        st.set_editor_property("mode", unreal.JourneyMode.WALK)
        st.set_editor_property("speed_scale", speed)
        st.set_editor_property("camera_offset", unreal.Vector(0, 0, z))
        st.set_editor_property("look_ahead", ahead)
        st.set_editor_property("look_height", height)
        return st

    def side_for(at, ahead, want_y):
        """The look_side that puts the look target, ahead of route distance at, on world y = want_y."""
        try:
            return want_y - spline.get_location_at_distance_along_spline(at + ahead, WORLD).y
        except Exception as e:                                               # noqa: BLE001
            log(f"spline lookup: {e}")
            return 0.0
    # The opening stage: a level camera at the drawing's height and field of view, aimed a touch left of the axis
    # (the drawing's gate sits five pixels right of the middle), with the horizon low in the frame (lens shift).
    ahead = 7000.0
    target = spline.get_location_at_distance_along_spline(ahead, WORLD)
    look_side = math.tan(math.radians(op.YAW)) * (target.x - cx) - target.y
    gate_ahead = 700.0
    path.set_editor_property("stages", [
        stage(0, 0.6, op.CAM[2], ahead, op.CAM[2], side=look_side, fov=op.FOV, shift=op.LENS_SHIFT, cover=1.0),
        stage(P_APPROACH, 1.5, 165, 5200.0, 620.0, fov=72.0),
        stage(P_HOLD, 0.45, 152, gate_ahead, 118.0, side=side_for(hold, gate_ahead, STAND[1]), fov=50.0),
        # Leaving the hold the view lets go of him at once and looks down the avenue through the passage.
        stage(P_HOLD + 1, 0.6, 160, 3200.0, 260.0, fov=58.0),
        stage(P_PLATZ, 1.5, 320, 5000.0, 700.0, fov=72.0),
        stage(P_LINDEN, 1.2, 230, 4200.0, 380.0, fov=70.0),
        stage(P_BRIDGE, 1.3, 260, 5500.0, 600.0, fov=74.0),
        stage(P_ISLAND, 1.0, 260, 5000.0, 700.0, fov=76.0),
        stage(P_SPREE, 1.3, 300, 5000.0, 500.0, fov=74.0),
        stage(P_STREET, 1.3, 230, 4200.0, 380.0, fov=70.0),
        # The last straight: the tower stands at its end, so the view lifts toward it. In the square it comes down
        # to the market, and where the ride stops it takes in the market, the tree and the foot of the tower.
        stage(i_straight, 1.3, 230, 6000.0, 1500.0, fov=76.0),
        stage(i_square, 1.0, 200, 5000.0, 900.0, fov=78.0),
        stage(i_last, 0.9, 190, 6000.0, 1500.0, fov=80.0)])

    # --- places (top right of the overlay)
    def label(at, title):
        lb = unreal.JourneyLabel()
        lb.set_editor_property("at_point", at)
        lb.set_editor_property("title", title)
        return lb
    pl = CONTENT["places"]
    path.set_editor_property("labels", [label(P_APPROACH + 1, pl["gate"]), label(P_ISLAND, pl["dom"]), label(i_square, pl["alex"])])

    # --- chapters (the rail along the bottom)
    def chapter(name, start):
        ch = unreal.JourneyChapter()
        ch.set_editor_property("name", name)
        said = CONTENT.get("chapters", {}).get(name, {})
        ch.set_editor_property("lead", said.get("lead", ""))
        ch.set_editor_property("headline", said.get("headline", ""))
        ch.set_editor_property("start", start)
        return ch
    contact_at = dist(end_x - 3300.0)                # where the road reaches the square: the market lies ahead
    path.set_editor_property("chapters", [chapter("Intro", 0.0), chapter("Skills", dist(900.0)), chapter("Career", dist(33000.0)),
                                          chapter("Projects", dist(48500.0)), chapter("Contact", contact_at - 2400.0)])

    # --- the stops: a title in the world, and a card that says one line and keeps the rest folded
    cards = []
    stops = CONTENT["stops"]

    def card(at, **kw):
        cd = unreal.JourneyCard()
        cd.set_editor_property("at", at)
        colours = kw.pop("colours", (PINK, ORANGE))
        if kw.pop("neon", False):
            glow = c.mi(c.m_solid, "MI_Neon", {"Roughness": 0.3, "SnowAmount": 0.0, "EmissiveStrength": 9.0},
                        {"Color": (1.0, 0.30, 0.56), "EmissiveColor": (1.0, 0.10, 0.36)})
            cd.set_editor_property("world_mesh", Neon(c).build(kw["world_text"], kw.pop("world_size", 150.0), 8.0, glow, "SM_NeonContact"))
        elif kw.get("world_text"):
            cd.set_editor_property("world_mesh", title(kw["world_text"], kw.pop("world_size", 165.0), *colours))
            cd.set_editor_property("world_marker", checkpoint)
            kw.setdefault("world_height", 470.0)
            kw.setdefault("world_ahead", 1700.0)
        for k, v in kw.items():
            if k == "palette":
                v = [unreal.LinearColor(*linear(p), 1.0) for p in v]
            if k == "rows":
                v = [struct(unreal.JourneyRow, label=r["label"], text=r["text"]) for r in v]
            if v is None:
                continue
            if k == "links":
                v = [struct(unreal.JourneyLink, label=r["label"], url=r["url"]) for r in v]
            cd.set_editor_property(k, v)
        cards.append(cd)

    def struct(cls, **kw):
        st = cls()
        for k, v in kw.items():
            st.set_editor_property(k, v)
        return st

    def side(i):
        return {"right_side": i % 2 == 1}

    # The greeting: he is the title here; the card bottom left waits until he has walked in.
    st = stops["intro"]
    card(hold, lead=60.0, trail=900.0, title=st["title"], summary=st["summary"], body=st["details"], waits_for_avatar=True)

    # Unter den Linden: the skills, evenly spaced (five of them are 52 m apart), the last well before the career's stop.
    sk = stops["skills"]
    step = min(6000.0, 20800.0 / max(len(sk) - 1, 1))
    for i, s in enumerate(sk):
        card(dist(7200.0 + i * step), lead=min(2600.0, step * 0.5), trail=min(2400.0, step * 0.46), kicker="Skill", title=s["title"],
             summary=s["summary"], body=s["details"], world_text=s.get("world", s["title"].upper()), **side(i))

    # Museumsinsel, with the Dom on the left: one stop for the whole career; the years are on the card, folded.
    st = stops["career"]
    card(dist(40200.0), lead=4200.0, trail=3600.0, title=st["title"], summary=st["summary"], rows=st["rows"],
         right_side=True, world_text=stack(st["title"]), colours=(ORANGE, YELLOW), world_ahead=2200.0)

    # Karl-Liebknecht-Strasse and the last straight: the projects, their banners in a deep shade of the project's
    # own colour. A project's card unfolds by itself when the camera stops at it.
    full = {p["title"]: p for p in CONTENT["projects"]}

    def cover(name):
        """A project's cover picture (SourceArt/covers) as a texture for the overlay; None if it has none."""
        src = os.path.join(c.PROJECT, "SourceArt", "covers", name) if name else ""
        if not src or not os.path.exists(src):
            return None
        tex = c.import_file(src, f"{c.ROOT}/Textures/Covers", "T_Cover_" + os.path.splitext(name)[0])[0]
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("never_stream", True)
        c.eal.save_loaded_asset(tex)
        return tex
    pr = stops["projects"]
    gap = 30000.0 / len(pr)                                                    # the stops share the same stretch, however many
    for i, s in enumerate(pr):
        src = full[s["title"]]
        # The panel has the whole story: the short version, then everything the guide says about the project.
        card(dist(52000.0 + i * gap), lead=2300.0, trail=2100.0, kicker="Project", title=s["title"],
             summary=src["company"], body=src["subtitle"], meta=f"{src['company']}  ·  {s['tech']}", tag=src["tag"],
             palette=src["palette"], opens_when_stopped=True, cover=cover(s.get("cover")), video=s.get("video", ""),
             link=s.get("link", ""), link_label=s.get("link_label", ""),
             world_text=stack(s["title"]), colours=face_colours(src["palette"]), **side(i))
    # The others share one stop: its panel shows them one at a time, with arrows to turn between them.
    st = stops["more"]
    pages = []
    for pg in st["pages"]:
        src = full[pg["title"]]
        pages.append(struct(unreal.JourneyPage, title=src["title"], meta=f"{src['company']}  ·  {pg['tech']}", body=src["subtitle"], tag=src["tag"],
                            link=pg.get("link", ""), link_label=pg.get("link_label", ""),
                            palette=[unreal.LinearColor(*linear(q), 1.0) for q in src["palette"]], cover=cover(pg.get("cover")),
                            video=pg.get("video", "")))
    card(dist(52000.0 + len(pr) * gap), lead=2300.0, trail=2300.0, kicker="Projects", title=st["title"], summary=st["summary"],
         pages=pages, opens_when_stopped=True, world_text=stack(st["title"]), **side(len(pr)))

    # Where the avenue reaches the square, the Christmas market ahead: the ways to get in touch, as buttons, under
    # a neon sign hung over the market's entrance. The card stays to the end of the ride.
    st = stops["contact"]
    card(contact_at, lead=2400.0, trail=6000.0, title=st["title"], summary=st["summary"], links=st["links"],
         world_text=stack(st["title"]), neon=True, world_size=165.0, world_ahead=4500.0, world_height=560.0, world_reveal=6500.0)
    path.set_editor_property("cards", cards)
    # Past the last project of its own stop the evening begins to go; by the square it is night.
    path.set_editor_property("night_from", dist(52000.0 + (len(pr) - 1) * gap))
    path.set_editor_property("night_to", contact_at - 600.0)

    # --- Khizer on his feet: at the gate, and by the route's end in the square
    mats = make_avatar_materials(c, avatar)
    # The sparks he gathers out of: the snowflake's little ball, glowing in the journey's pink and in a pale gold.
    path.set_editor_property("spark_mesh", unreal.load_asset(c.ROOT + "/Meshes/SM_Snowflake"))
    path.set_editor_property("spark_materials", [
        c.mi(c.m_solid, "MI_SparkPink", {"SnowAmount": 0.0, "EmissiveStrength": 60.0}, {"Color": (0, 0, 0), "EmissiveColor": (1.0, 0.22, 0.55)}),
        c.mi(c.m_solid, "MI_SparkGold", {"SnowAmount": 0.0, "EmissiveStrength": 60.0}, {"Color": (0, 0, 0), "EmissiveColor": (1.0, 0.72, 0.38)})])
    path.set_editor_property("hold_point", P_HOLD)
    path.set_editor_property("avatar_mesh", avatar)
    path.set_editor_property("avatar_idle", idle)
    import build_walk
    walk, stride = build_walk.make(c, avatar, idle)
    path.set_editor_property("avatar_walk", walk)
    path.set_editor_property("avatar_stride", stride)
    # His wave, as he greets at the gate and again where the ride ends: Mixamo's Waving Gesture on his own bones.
    wave, _ = build_walk.make(c, avatar, idle, name="KhizerWave", src="Waving.fbx", loop=False, wave=True)
    path.set_editor_property("avatar_wave", wave)
    path.set_editor_property("avatar_materials", mats)
    path.set_editor_property("avatar_scale", op.AVATAR_SCALE)
    path.set_editor_property("avatar_mesh_yaw", c.AVATAR_YAW)
    path.set_editor_property("avatar_stand", unreal.Vector(*STAND))
    path.set_editor_property("seated_avatar", seated)
    # At the end he stands a few steps ahead of where the camera stops, to the left of the way (the phone is on the right), facing it.
    e_loc = spline.get_location_at_distance_along_spline(length, WORLD)
    e_dir = spline.get_direction_at_distance_along_spline(length, WORLD)
    e_loc = unreal.Vector(e_loc.x + e_dir.x * 860.0, e_loc.y + e_dir.y * 860.0, 0.0)
    path.set_editor_property("avatar_at_end", True)
    path.set_editor_property("avatar_end", unreal.Vector(e_loc.x + e_dir.y * 150.0, e_loc.y - e_dir.x * 150.0, 1.0))
    path.set_editor_property("avatar_end_yaw", math.degrees(math.atan2(-e_dir.y, -e_dir.x)))

    # A warm key on him where he stands in the passage, from the camera's side, and a rim from behind.
    def aim(src, dst):
        d = [b - a for a, b in zip(src, dst)]
        return math.degrees(math.atan2(d[1], d[0])), math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
    chest = (STAND[0], STAND[1], 125.0)
    for src, power, colour, cone, name in (((-470.0, 250.0, 330.0), 210.0, (255, 208, 164), 26.0, "AvatarKey"),
                                           ((330.0, -230.0, 380.0), 120.0, (170, 196, 255), 30.0, "AvatarRim")):
        yaw, pitch = aim(src, chest)
        c.spot_light(src, yaw, pitch, power, 1300.0, colour, cone, name)
    c.point_light((e_loc.x - e_dir.x * 160.0, e_loc.y - e_dir.y * 160.0, 230.0), 34.0, 650.0, (255, 208, 164), label="AvatarKey")
    c.spawn(unreal.PlayerStart, (cx, 0, 100), label="PlayerStart")
    return path
