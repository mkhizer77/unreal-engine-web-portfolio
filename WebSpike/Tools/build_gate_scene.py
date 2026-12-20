"""
Scene 1: the Brandenburger Tor on a snowy winter evening (blue hour), seen from behind a figure on a bench.

Builds /Game/Gate/GateScene: imports the CC0 Poly Haven assets in SourceArt/polyhaven, creates the materials,
models the gate, Quadriga figure, TV tower, lanterns, bare trees and the seated figure with Geometry Script,
and sets up fog, light, snowfall and the scroll camera.

Run headless (needs a renderer for material compiles):
  UnrealEditor-Cmd WebSpike.uproject -AgentMode -AllowCommandletRendering -run=pythonscript -script=Tools/build_gate_scene.py
Units are centimetres. The gate stands at the origin; the camera looks east (+X) toward it.
"""
import json
import math
import os
import random
import sys

import unreal

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import build_opening as op  # noqa: E402  (the opening view, composed to the loading screen's drawing)

PROJECT = os.path.dirname(TOOLS)
ART = os.path.join(PROJECT, "SourceArt", "polyhaven")
# Public-domain scans of plaster casts from the Royal Cast Collection, SMK (National Gallery of Denmark), open.smk.dk:
# decimated copies (.obj) of KAS255 Athena Giustiniani, KAS2126 and KAS2124 warriors from Aphaia, KAS1133/2 the horse's
# head from the Marcus Aurelius statue. See SourceArt/smk/README.txt.
SMK = os.path.join(PROJECT, "SourceArt", "smk")
CONTENT = json.load(open(os.path.join(TOOLS, "journey_content.json"), encoding="utf-8"))

ROOT = "/Game/Gate"
MAP_PATH = ROOT + "/GateScene"
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
GS = unreal.GeometryScript_Primitives
rng = random.Random(1791)  # the year the gate was finished
# Where the seated avatar goes relative to the bench centre, and which way it faces (tuned from renders).
AVATAR_X, AVATAR_Y, AVATAR_Z, AVATAR_YAW = 0.0, op.AVATAR_Y, -57.0 * op.AVATAR_SCALE, -90.0
BENCH_X, BENCH_Y = op.BENCH_X, op.BENCH_Y


def log(msg):
    unreal.log("GATE " + msg)


# ------------------------------------------------------------------------------------------------------------------
# Import


def import_file(src, dest, name=None, options=None):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", src)
    task.set_editor_property("destination_path", dest)
    if name:
        task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    if options:
        task.set_editor_property("options", options)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = list(task.get_editor_property("imported_object_paths"))
    return [unreal.load_asset(p) for p in paths]


CLOSE_UP = ("painted_wooden_bench", "snow_floor")


def import_texture(aid, suffix, kind):
    """kind: color | normal | mask."""
    fname = next(f for f in os.listdir(os.path.join(ART, aid)) if f.startswith(f"{aid}_{suffix}_"))
    tex = import_file(os.path.join(ART, aid, fname), f"{ROOT}/Textures", f"T_{aid}_{suffix}")[0]
    if kind == "normal":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    elif kind == "mask":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    # The download is mostly these textures: only what the opening view shows close up keeps 2048.
    tex.set_editor_property("max_texture_size", 2048 if aid in CLOSE_UP else 1024)
    eal.save_loaded_asset(tex)
    return tex


def import_fbx(aid):
    fbx = os.path.join(ART, aid, f"{aid}_2k.fbx")
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_as_skeletal", False)
    ui.static_mesh_import_data.set_editor_property("combine_meshes", True)
    ui.static_mesh_import_data.set_editor_property("generate_lightmap_u_vs", False)
    objs = import_file(fbx, f"{ROOT}/Models/{aid}", options=ui)
    meshes = [o for o in objs if isinstance(o, unreal.StaticMesh)]
    if not meshes:  # Interchange may name things differently: find any static mesh it wrote
        for p in eal.list_assets(f"{ROOT}/Models/{aid}", recursive=True):
            a = unreal.load_asset(p)
            if isinstance(a, unreal.StaticMesh):
                meshes.append(a)
    mesh = meshes[0]
    b = mesh.get_bounding_box()
    log(f"fbx {aid}: {mesh.get_path_name()} bounds min={b.min} max={b.max} slots={mesh.get_num_sections(0)}")
    return mesh


# ------------------------------------------------------------------------------------------------------------------
# Materials


def new_material(name, folder=ROOT + "/Materials"):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def ex(m, cls, x, y, **props):
    e = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, b, b_in, a_out=""):
    mel.connect_material_expressions(a, a_out, b, b_in)


def out(e, prop, a_out=""):
    mel.connect_material_property(e, a_out, prop)


def custom(m, x, y, code, inputs, otype=unreal.CustomMaterialOutputType.CMOT_FLOAT1):
    c = ex(m, unreal.MaterialExpressionCustom, x, y, code=code, output_type=otype)
    ins = []
    for n in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    return c


def scalar(m, x, y, name, v):
    return ex(m, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=v)


def vector(m, x, y, name, rgb):
    return ex(m, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
              default_value=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def texparam(m, x, y, name, tex, stype):
    return ex(m, unreal.MaterialExpressionTextureSampleParameter2D, x, y, parameter_name=name, texture=tex, sampler_type=stype)


def snow_mask(m, x, y):
    """Snow settles on upward-facing surfaces: mask from the world normal."""
    n = ex(m, unreal.MaterialExpressionVertexNormalWS, x - 300, y)
    amt = scalar(m, x - 300, y + 80, "SnowAmount", 1.0)
    lo = scalar(m, x - 300, y + 160, "SnowFrom", 0.45)
    c = custom(m, x, y, "return saturate((N.z - L) * 6.0) * A;", ["N", "A", "L"])
    link(n, c, "N")
    link(amt, c, "A")
    link(lo, c, "L")
    return c


SNOW_RGB = (0.80, 0.84, 0.92)


def finish(m, base, rough, normal, mask, metal=None, emissive=None):
    snow_col = vector(m, 200, -500, "SnowColor", SNOW_RGB)
    lb = ex(m, unreal.MaterialExpressionLinearInterpolate, 500, -300)
    link(base, lb, "A")
    link(snow_col, lb, "B")
    link(mask, lb, "Alpha")
    out(lb, unreal.MaterialProperty.MP_BASE_COLOR)
    snow_r = ex(m, unreal.MaterialExpressionConstant, 200, -150, r=0.62)
    lr = ex(m, unreal.MaterialExpressionLinearInterpolate, 500, -100)
    link(rough, lr, "A")
    link(snow_r, lr, "B")
    link(mask, lr, "Alpha")
    out(lr, unreal.MaterialProperty.MP_ROUGHNESS)
    if normal is not None:
        flat = ex(m, unreal.MaterialExpressionConstant3Vector, 200, 100, constant=unreal.LinearColor(0, 0, 1, 1))
        ln = ex(m, unreal.MaterialExpressionLinearInterpolate, 500, 100)
        link(normal, ln, "A")
        link(flat, ln, "B")
        link(mask, ln, "Alpha")
        out(ln, unreal.MaterialProperty.MP_NORMAL)
    if metal is not None:
        out(metal, unreal.MaterialProperty.MP_METALLIC)
    if emissive is not None:
        out(emissive, unreal.MaterialProperty.MP_EMISSIVE_COLOR)


def compile_save(m):
    # Props are drawn as instanced meshes (AInstancedProps), so every material must allow that usage.
    m.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def make_surface_material(tex_base, tex_normal, tex_rough):
    """Mesh-UV PBR surface with a snow layer. Roughness is read from the G channel (ARM maps and grey maps alike)."""
    m = new_material("M_Surface")
    uv = ex(m, unreal.MaterialExpressionTextureCoordinate, -1300, 0)
    sc = scalar(m, -1300, 80, "UVScale", 1.0)
    # VScale stretches V for non-square textures (the ashlar set is 2:1 but covers 4 m by 2.4 m of wall).
    uvm = custom(m, -1100, 0, "return UV * S * float2(1.0, V);", ["UV", "S", "V"], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    link(uv, uvm, "UV")
    link(sc, uvm, "S")
    link(scalar(m, -1300, 160, "VScale", 1.0), uvm, "V")
    b = texparam(m, -900, -400, "BaseTex", tex_base, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    n = texparam(m, -900, 0, "NormalTex", tex_normal, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    r = texparam(m, -900, 300, "RoughTex", tex_rough, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    for t in (b, n, r):
        link(uvm, t, "UVs")
    tint = vector(m, -600, -500, "Tint", (1, 1, 1))
    # Instanced buildings vary their colour between Tint and Tint2 per instance (InstanceTint 0 turns this off).
    bt = custom(m, -400, -400, "return B * lerp(T, T2, saturate(R * K));", ["B", "T", "T2", "R", "K"],
                unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    # Detile: the same texture sampled again larger and offset, mixed in by a broad world-space noise, so a wall
    # many tiles long never shows the same patch twice (Detile = 0 leaves the plain sample).
    uv2 = custom(m, -1100, -300, "return UV * 0.37 + float2(0.31, 0.67);", ["UV"], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    link(uvm, uv2, "UV")
    b2 = texparam(m, -900, -620, "BaseTex", tex_base, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    link(uv2, b2, "UVs")
    dmix = custom(m, -650, -420,
                  "float2 q = (P.xy + P.z * float2(0.7, 0.3)) * 0.0019; float2 i = floor(q); float2 f = frac(q);"
                  "f = f * f * (3.0 - 2.0 * f);"
                  "float a = frac(sin(dot(i, float2(91.7, 213.3))) * 24634.63);"
                  "float b = frac(sin(dot(i + float2(1, 0), float2(91.7, 213.3))) * 24634.63);"
                  "float c = frac(sin(dot(i + float2(0, 1), float2(91.7, 213.3))) * 24634.63);"
                  "float d = frac(sin(dot(i + float2(1, 1), float2(91.7, 213.3))) * 24634.63);"
                  "float n = lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);"
                  "return lerp(A, B, smoothstep(0.25, 0.75, n) * K);",
                  ["A", "B", "P", "K"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(b, dmix, "A", "RGB")
    link(b2, dmix, "B", "RGB")
    link(ex(m, unreal.MaterialExpressionWorldPosition, -900, -760), dmix, "P")
    link(scalar(m, -900, -820, "Detile", 0.0), dmix, "K")
    link(dmix, bt, "B")
    link(tint, bt, "T")
    link(vector(m, -600, -560, "Tint2", (1, 1, 1)), bt, "T2")
    link(ex(m, unreal.MaterialExpressionPerInstanceRandom, -600, -620), bt, "R")
    link(scalar(m, -600, -680, "InstanceTint", 0.0), bt, "K")
    rm = scalar(m, -600, 400, "RoughMul", 1.0)
    rr = ex(m, unreal.MaterialExpressionMultiply, -400, 300)
    link(r, rr, "A", "G")
    link(rm, rr, "B")
    met = scalar(m, -400, 500, "Metallic", 0.0)
    mask = snow_mask(m, 0, 600)
    nrm = ex(m, unreal.MaterialExpressionMultiply, -400, 0)  # pass-through so lerp gets a float3
    one = ex(m, unreal.MaterialExpressionConstant, -600, 120, r=1.0)
    link(n, nrm, "A", "RGB")
    link(one, nrm, "B")
    wpos = ex(m, unreal.MaterialExpressionWorldPosition, -600, -650)
    # Weathering: soot near the ground fading with height, rain streaks running down (noise stretched vertically),
    # and broad blotches so big flat faces never look like one repeated texture.
    grime = custom(m, -250, -450,
                   "float h = saturate(P.z / H);"
                   "float2 q = float2((P.x + P.y) * 0.031, P.z * 0.0021);"
                   "float2 i = floor(q); float2 f = frac(q); f = f * f * (3.0 - 2.0 * f);"
                   "float a = frac(sin(dot(i, float2(127.1, 311.7))) * 43758.5453);"
                   "float b = frac(sin(dot(i + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);"
                   "float c = frac(sin(dot(i + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);"
                   "float d = frac(sin(dot(i + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);"
                   "float streak = lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);"
                   "float2 r = (P.xy + P.z) * 0.0023; float2 j = floor(r); float2 g = frac(r); g = g * g * (3.0 - 2.0 * g);"
                   "float e0 = frac(sin(dot(j, float2(41.3, 289.1))) * 15731.743);"
                   "float e1 = frac(sin(dot(j + float2(1, 0), float2(41.3, 289.1))) * 15731.743);"
                   "float e2 = frac(sin(dot(j + float2(0, 1), float2(41.3, 289.1))) * 15731.743);"
                   "float e3 = frac(sin(dot(j + float2(1, 1), float2(41.3, 289.1))) * 15731.743);"
                   "float blot = lerp(lerp(e0, e1, g.x), lerp(e2, e3, g.x), g.y);"
                   "float3 col = B * lerp(G, 1.0, sqrt(h));"
                   "col *= lerp(1.0, 0.68, smoothstep(0.55, 0.95, streak) * S);"
                   "col *= 0.86 + 0.24 * blot;"
                   "return col;",
                   ["B", "P", "G", "H", "S"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(scalar(m, -600, -950, "Streaks", 1.0), grime, "S")
    link(bt, grime, "B")
    link(wpos, grime, "P")
    link(scalar(m, -600, -750, "Grime", 0.62), grime, "G")
    link(scalar(m, -600, -850, "GrimeHeight", 900.0), grime, "H")
    nst = custom(m, -250, 0, "return normalize(float3(N.xy * S, N.z));", ["N", "S"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(nrm, nst, "N")
    link(scalar(m, -600, 150, "NormalStrength", 1.6), nst, "S")
    # Optional ashlar joints for jointless stone textures: thin dark lines between courses (JV per UV unit) and
    # staggered vertical joints (JU per UV unit), each block a shade different. Joints = 0 turns them off.
    joint = custom(m, -100, -450,
                   "float2 q = UV * float2(JU, JV);"
                   "float row = floor(q.y); q.x += 0.5 * fmod(row, 2.0);"
                   "float2 f = frac(q); float2 id = float2(floor(q.x), row);"
                   "float w = Wd;"
                   "float jl = max(1.0 - smoothstep(0.0, w * JV, min(f.y, 1.0 - f.y)),"
                   "                 1.0 - smoothstep(0.0, w * JU, min(f.x, 1.0 - f.x)));"
                   "float shade = 0.92 + 0.16 * frac(sin(dot(id, float2(12.9898, 78.233))) * 43758.5453);"
                   "return C * lerp(1.0, shade * (1.0 - 0.55 * jl), J);",
                   ["C", "UV", "JU", "JV", "Wd", "J"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(grime, joint, "C")
    link(uvm, joint, "UV")
    link(scalar(m, -300, -560, "JointsU", 2.0), joint, "JU")
    link(scalar(m, -300, -620, "JointsV", 6.0), joint, "JV")
    link(scalar(m, -300, -680, "JointWidth", 0.0035), joint, "Wd")
    link(scalar(m, -300, -740, "Joints", 0.0), joint, "J")
    # Street-level glow: warm light from lamps and shop windows washing the lower storeys of a facade, fading with
    # height (StreetGlow = 0 turns it off; the gate and other monuments leave it off).
    glow = custom(m, 100, -650, "return C * G * K * (1.0 - smoothstep(0.0, H, P.z));", ["C", "G", "K", "H", "P"],
                  unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(joint, glow, "C")
    link(vector(m, -300, -800, "GlowColor", (1.0, 0.7, 0.42)), glow, "G")
    link(scalar(m, -300, -860, "StreetGlow", 0.0), glow, "K")
    link(scalar(m, -300, -920, "GlowHeight", 1000.0), glow, "H")
    link(wpos, glow, "P")
    finish(m, joint, rr, nst, mask, metal=met, emissive=glow)
    return compile_save(m)


def value_noise_expr(q):
    """Inline value noise of the float2 expression q (custom nodes cannot declare functions)."""
    return (f"lerp(lerp(frac(sin(dot(floor({q}), float2(127.1, 311.7))) * 43758.5453),"
            f" frac(sin(dot(floor({q}) + float2(1, 0), float2(127.1, 311.7))) * 43758.5453), smoothstep(0, 1, frac({q}).x)),"
            f" lerp(frac(sin(dot(floor({q}) + float2(0, 1), float2(127.1, 311.7))) * 43758.5453),"
            f" frac(sin(dot(floor({q}) + float2(1, 1), float2(127.1, 311.7))) * 43758.5453), smoothstep(0, 1, frac({q}).x)),"
            f" smoothstep(0, 1, frac({q}).y))")


def make_ground_material(snow1, snow2):
    """World-aligned snow. The texture is sampled twice, at different scales and rotations, and the two are mixed
    by a broad noise so the footprints never line up into a visible grid; snow_02 adds large-scale variation."""
    m = new_material("M_Ground")
    wp = ex(m, unreal.MaterialExpressionWorldPosition, -1500, 0)
    tile = scalar(m, -1500, 100, "Tile", 260.0)
    uv = custom(m, -1300, 0, "return P.xy / T;", ["P", "T"], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    uvb = custom(m, -1300, 120, "float2 r = float2(P.x * 0.799 - P.y * 0.602, P.x * 0.602 + P.y * 0.799);"
                                "return r / (T * 1.37) + float2(0.31, 0.77);", ["P", "T"], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    uv2 = custom(m, -1300, 200, "return P.xy / (T * 4.7) + float2(0.37, 0.11);", ["P", "T"],
                 unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    for e in (uv, uvb, uv2):
        link(wp, e, "P")
        link(tile, e, "T")
    q = "(P.xy / (T * 2.3))"
    blend = custom(m, -1300, 300, f"float n = {value_noise_expr(q)}; return smoothstep(0.3, 0.7, n);", ["P", "T"])
    link(wp, blend, "P")
    link(tile, blend, "T")
    C, N, M = (unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
               unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    b = texparam(m, -900, -500, "BaseTex", snow1["diff"], C)
    bb = texparam(m, -900, -350, "BaseTex", snow1["diff"], C)
    n = texparam(m, -900, -100, "NormalTex", snow1["nor_gl"], N)
    nb = texparam(m, -900, 50, "NormalTex", snow1["nor_gl"], N)
    r = texparam(m, -900, 300, "ARMTex", snow1["arm"], M)
    rb = texparam(m, -900, 450, "ARMTex", snow1["arm"], M)
    b2 = texparam(m, -900, 650, "MacroTex", snow2["diff"], C)
    for t in (b, n, r):
        link(uv, t, "UVs")
    for t in (bb, nb, rb):
        link(uvb, t, "UVs")
    link(uv2, b2, "UVs")
    def mixer(x, y, a, bnode, kind):
        c = ex(m, unreal.MaterialExpressionLinearInterpolate, x, y)
        link(a, c, "A", "RGB")
        link(bnode, c, "B", "RGB")
        link(blend, c, "Alpha")
        return c
    bm = mixer(-650, -450, b, bb, "c")
    nm = mixer(-650, -50, n, nb, "n")
    rm_ = mixer(-650, 350, r, rb, "r")
    tint = vector(m, -700, -600, "Tint", (0.93, 0.96, 1.0))
    # Desaturate the photo texture a little (Sat), then tint, with the macro texture breaking up the tiling.
    mix = custom(m, -500, -400, "float l = dot(A, float3(0.3, 0.59, 0.11)); float3 c = lerp(float3(l, l, l), A, S);"
                                "float k = lerp(K, K * 0.35, saturate(length(P.xy - C.xy) / 2500.0));"
                                "c = lerp(float3(0.6, 0.6, 0.6), c, k);"
                                "return c * T * (0.78 + 0.32 * M.r);", ["A", "T", "M", "S", "K", "P", "C"],
                 unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(scalar(m, -700, -800, "Contrast", 1.0), mix, "K")
    link(wp, mix, "P")
    link(ex(m, unreal.MaterialExpressionCameraPositionWS, -700, -900), mix, "C")
    link(bm, mix, "A")
    link(tint, mix, "T")
    link(b2, mix, "M", "RGB")
    link(scalar(m, -700, -700, "Saturation", 1.0), mix, "S")
    # Trampled snow: oval footprints (about 28 by 12 cm) scattered in patches, darker where pressed, fading out with
    # distance before they could shimmer. Trample = 0 turns them off.
    patch = value_noise_expr("(P.xy / 650.0 + float2(3.1, 7.7))")
    tramp = custom(m, -500, -650,
                   f"float dens = D * smoothstep(0.2, 0.7, {patch});"
                   "float F = 0;"
                   "for (int k = 0; k < 2; k++) {"
                   "  float2 q = P.xy / Sc + k * 17.3;"
                   "  float2 c = floor(q); float2 f = frac(q) - 0.5;"
                   "  float h1 = frac(sin(dot(c, float2(127.1, 311.7))) * 43758.5453);"
                   "  float h2 = frac(sin(dot(c, float2(269.5, 183.3))) * 43758.5453);"
                   "  float a = h1 * 6.2831;"
                   "  float2 d = f - float2(h2 - 0.5, frac(h1 * 7.13) - 0.5) * 0.4;"
                   "  float2 rd = float2(d.x * cos(a) + d.y * sin(a), -d.x * sin(a) + d.y * cos(a));"
                   "  float e = length(rd / float2(0.31, 0.13));"
                   "  F = max(F, step(h2, dens) * (1.0 - smoothstep(0.7, 1.0, e)));"
                   "}"
                   "return F * (1.0 - smoothstep(2500.0, 4500.0, length(P.xy - C.xy)));",
                   ["P", "C", "D", "Sc"])
    link(wp, tramp, "P")
    link(ex(m, unreal.MaterialExpressionCameraPositionWS, -700, -980), tramp, "C")
    link(scalar(m, -700, -1040, "Trample", 0.0), tramp, "D")
    link(scalar(m, -700, -1100, "PrintSize", 45.0), tramp, "Sc")
    col = custom(m, -300, -450, "return A * lerp(1.0, 0.84, F) * lerp(float3(1, 1, 1), float3(0.92, 0.96, 1.05), F);", ["A", "F"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(mix, col, "A")
    link(tramp, col, "F")
    out(col, unreal.MaterialProperty.MP_BASE_COLOR)
    # Sparkle: rare tiny glints near the camera that change as it moves.
    spark = custom(m, -300, -800,
                   "float2 cell = floor(P.xy / 1.6);"
                   "float h = frac(sin(dot(cell + floor(C.xy / 35.0), float2(12.9898, 78.233))) * 43758.5453);"
                   "float near = 1.0 - saturate(length(P.xy - C.xy) / 1800.0);"
                   "return float3(0.8, 0.9, 1.0) * step(0.9985, h) * near * G;",
                   ["P", "C", "G"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(wp, spark, "P")
    link(ex(m, unreal.MaterialExpressionCameraPositionWS, -700, -1160), spark, "C")
    link(scalar(m, -700, -1220, "Sparkle", 0.0), spark, "G")
    out(spark, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    rr = custom(m, -500, 300, "return saturate(R.g * K);", ["R", "K"])
    link(rm_, rr, "R")
    link(scalar(m, -700, 400, "RoughMul", 0.9), rr, "K")
    out(rr, unreal.MaterialProperty.MP_ROUGHNESS)
    # Soft drifts: a broad noise bends the normal so the surface undulates (Drifts = 0 turns it off).
    h0 = value_noise_expr("(P.xy / 380.0)")
    hx = value_noise_expr("((P.xy + float2(6.0, 0.0)) / 380.0)")
    hy = value_noise_expr("((P.xy + float2(0.0, 6.0)) / 380.0)")
    ns = custom(m, -500, 0, f"float h0 = {h0}; float hx = {hx}; float hy = {hy};"
                            "float2 g = float2(hx - h0, hy - h0) * U * 12.0;"
                            "return normalize(float3(N.xy * S - g, N.z));", ["N", "S", "P", "U"],
                unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(nm, ns, "N")
    link(wp, ns, "P")
    link(scalar(m, -700, 100, "NormalStrength", 1.4), ns, "S")
    link(scalar(m, -700, 160, "Drifts", 0.0), ns, "U")
    out(ns, unreal.MaterialProperty.MP_NORMAL)
    sp = ex(m, unreal.MaterialExpressionConstant, -300, 200, r=0.5)
    out(sp, unreal.MaterialProperty.MP_SPECULAR)
    return compile_save(m)


def make_snow_cover_material(pave, snow):
    """A surface under winter snow: a paving layer (granite slabs, asphalt, or trampled snow) with a snow layer over
    it in patches. Snow lingers in the paving joints; where the paving shows it is wet and glossy, so lamps reflect
    in it. Roads get bare tyre tracks along X (Tracks, lane width LaneW); open snow gets footprints (Trample), soft
    drifts (Drifts) and a few glints near the camera (Sparkle)."""
    m = new_material("M_SnowCover")
    wp = ex(m, unreal.MaterialExpressionWorldPosition, -1700, 0)
    cam = ex(m, unreal.MaterialExpressionCameraPositionWS, -1700, 120)
    C, N, M = (unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
               unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    uvp = custom(m, -1400, -300, "return P.xy / T;", ["P", "T"], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    uvs = custom(m, -1400, 300, "float2 r = float2(P.x * 0.799 - P.y * 0.602, P.x * 0.602 + P.y * 0.799);"
                                "return r / T + float2(0.31, 0.77);", ["P", "T"], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    link(wp, uvp, "P")
    link(scalar(m, -1700, -300, "PaveTile", 200.0), uvp, "T")
    link(wp, uvs, "P")
    link(scalar(m, -1700, 300, "SnowTile", 200.0), uvs, "T")
    pb = texparam(m, -1100, -700, "PaveTex", pave["diff"], C)
    pn = texparam(m, -1100, -500, "PaveNormal", pave["nor_gl"], N)
    pr = texparam(m, -1100, -300, "PaveARM", pave["arm"], M)
    sb = texparam(m, -1100, 100, "SnowTex", snow["diff"], C)
    sn = texparam(m, -1100, 300, "SnowNormal", snow["nor_gl"], N)
    sr = texparam(m, -1100, 500, "SnowARM", snow["arm"], M)
    for t in (pb, pn, pr):
        link(uvp, t, "UVs")
    for t in (sb, sn, sr):
        link(uvs, t, "UVs")
    big = value_noise_expr("(P.xy / 140.0)")
    small = value_noise_expr("(P.xy / 33.0 + float2(5.3, 1.7))")
    wig = value_noise_expr("float2(P.x / 900.0, 3.7)")
    # How much snow covers each point.
    mask = custom(m, -800, -100,
                  f"float n = {big} * 0.65 + {small} * 0.35;"
                  "float snow = smoothstep(1.0 - Cv - 0.09, 1.0 - Cv + 0.09, n);"
                  "snow = saturate(snow + (1.0 - AO) * J);"                      # snow left in the joints
                  f"float u = fmod(abs(P.y + ({wig} - 0.5) * 60.0), LW);"
                  "float d = min(abs(u - LW * 0.26), abs(u - LW * 0.74));"
                  "snow *= 1.0 - Tr * (1.0 - smoothstep(14.0, 36.0, d));"        # tyre tracks worn to the surface
                  "return snow;",
                  ["P", "Cv", "AO", "J", "LW", "Tr"])
    link(wp, mask, "P")
    link(pr, mask, "AO", "R")
    for i, (n_, v) in enumerate((("Cover", 0.6), ("JointSnow", 0.0), ("LaneW", 350.0), ("Tracks", 0.0))):
        link(scalar(m, -1100, 700 + i * 60, n_, v), mask, {"Cover": "Cv", "JointSnow": "J", "LaneW": "LW", "Tracks": "Tr"}[n_])
    patch = value_noise_expr("(P.xy / 650.0 + float2(3.1, 7.7))")
    prints = custom(m, -800, -400,
                    f"float dens = D * smoothstep(0.2, 0.7, {patch});"
                    "float F = 0;"
                    "for (int k = 0; k < 2; k++) {"
                    "  float2 q = P.xy / 45.0 + k * 17.3;"
                    "  float2 c = floor(q); float2 f = frac(q) - 0.5;"
                    "  float h1 = frac(sin(dot(c, float2(127.1, 311.7))) * 43758.5453);"
                    "  float h2 = frac(sin(dot(c, float2(269.5, 183.3))) * 43758.5453);"
                    "  float a = h1 * 6.2831;"
                    "  float2 d = f - float2(h2 - 0.5, frac(h1 * 7.13) - 0.5) * 0.4;"
                    "  float2 rd = float2(d.x * cos(a) + d.y * sin(a), -d.x * sin(a) + d.y * cos(a));"
                    "  F = max(F, step(h2, dens) * (1.0 - smoothstep(0.7, 1.0, length(rd / float2(0.31, 0.13)))));"
                    "}"
                    "return F * (1.0 - smoothstep(2500.0, 4500.0, length(P.xy - C.xy)));",
                    ["P", "C", "D"])
    link(wp, prints, "P")
    link(cam, prints, "C")
    link(scalar(m, -1100, 950, "Trample", 0.0), prints, "D")
    col = custom(m, -500, -500,
                 "float3 pave = PB * PT * lerp(1.0, 0.55, W);"
                 "float l = dot(SB, float3(0.3, 0.59, 0.11));"
                 "float3 s = lerp(float3(l, l, l), SB, 0.15) * ST;"
                 "s *= lerp(1.0, 0.84, F) * lerp(float3(1, 1, 1), float3(0.92, 0.96, 1.05), F);"
                 "return lerp(pave, s, Mk);",
                 ["PB", "SB", "PT", "ST", "W", "Mk", "F"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(pb, col, "PB", "RGB")
    link(sb, col, "SB", "RGB")
    link(vector(m, -1100, -900, "PaveTint", (1, 1, 1)), col, "PT")
    link(vector(m, -1100, -1000, "SnowTint", (2.0, 2.05, 2.15)), col, "ST")
    wet = scalar(m, -1100, -1100, "Wet", 0.0)
    link(wet, col, "W")
    link(mask, col, "Mk")
    link(prints, col, "F")
    out(col, unreal.MaterialProperty.MP_BASE_COLOR)
    rough = custom(m, -500, 100, "return lerp(PR * lerp(1.0, 0.22, W), saturate(SR * 1.3), Mk);", ["PR", "SR", "W", "Mk"])
    link(pr, rough, "PR", "G")
    link(sr, rough, "SR", "G")
    link(wet, rough, "W")
    link(mask, rough, "Mk")
    out(rough, unreal.MaterialProperty.MP_ROUGHNESS)
    h0 = value_noise_expr("(P.xy / 380.0)")
    hx = value_noise_expr("((P.xy + float2(6.0, 0.0)) / 380.0)")
    hy = value_noise_expr("((P.xy + float2(0.0, 6.0)) / 380.0)")
    nrm = custom(m, -500, 400,
                 f"float h0 = {h0}; float hx = {hx}; float hy = {hy};"
                 "float2 g = float2(hx - h0, hy - h0) * U * 12.0 * Mk;"
                 "float3 n = lerp(float3(PN.xy * PS, PN.z), float3(SN.xy * SS, SN.z), Mk);"
                 "return normalize(float3(n.xy - g, n.z));",
                 ["PN", "SN", "PS", "SS", "U", "Mk", "P"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(pn, nrm, "PN", "RGB")
    link(sn, nrm, "SN", "RGB")
    link(scalar(m, -1100, 1100, "PaveNormalStrength", 1.0), nrm, "PS")
    link(scalar(m, -1100, 1160, "SnowNormalStrength", 0.7), nrm, "SS")
    link(scalar(m, -1100, 1220, "Drifts", 0.0), nrm, "U")
    link(mask, nrm, "Mk")
    link(wp, nrm, "P")
    out(nrm, unreal.MaterialProperty.MP_NORMAL)
    spark = custom(m, -500, 700,
                   "float2 cell = floor(P.xy / 1.6);"
                   "float h = frac(sin(dot(cell + floor(C.xy / 35.0), float2(12.9898, 78.233))) * 43758.5453);"
                   "float near = 1.0 - saturate(length(P.xy - C.xy) / 1800.0);"
                   "return float3(0.8, 0.9, 1.0) * step(0.9985, h) * near * G * Mk;",
                   ["P", "C", "G", "Mk"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(wp, spark, "P")
    link(cam, spark, "C")
    link(scalar(m, -1100, 1300, "Sparkle", 0.0), spark, "G")
    link(mask, spark, "Mk")
    out(spark, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    out(ex(m, unreal.MaterialExpressionConstant, -300, 900, r=0.5), unreal.MaterialProperty.MP_SPECULAR)
    return compile_save(m)


def make_solid_material(name="M_Solid", intro=False, mist=False):
    """Flat colour with roughness/metal, an optional glow, and the snow layer.
    With intro, the material can also stand its mesh somewhere else, at another size, while the camera is west of
    IntroX: moved by IntroShift and scaled by IntroScale about IntroPivot. The Fernsehturm uses it to stand where
    the loading screen's drawing has it (see build_opening.tower_intro).
    IntroPull = 1 also draws the mesh nearer while the camera is west of IntroX, shrunk toward the camera until
    its pivot lies in the plane X = IntroPullX. From wherever the camera is the picture is the same, but the mesh
    now stands in front of whatever lies between: this is how the landmarks behind the opening view's sky screen
    stay in view (see build_opening.build_sky_screen).
    With mist (and intro), banks of mist lie across the mesh at several heights and drift: where one lies the mesh
    fades into MistColor, lit parts as well. The Fernsehturm stands in them (M_SolidMist)."""
    m = new_material(name)
    c = vector(m, -600, -400, "Color", (0.5, 0.5, 0.5))
    r = scalar(m, -600, -200, "Roughness", 0.7)
    met = scalar(m, -600, -100, "Metallic", 0.0)
    ec = vector(m, -600, 0, "EmissiveColor", (1.0, 0.75, 0.45))
    es = scalar(m, -600, 120, "EmissiveStrength", 0.0)
    em0 = ex(m, unreal.MaterialExpressionMultiply, -450, 0)
    link(ec, em0, "A")
    link(es, em0, "B")
    # Haze: fade a distant landmark into the sky colour, independent of the height fog near the ground.
    hz = scalar(m, -600, 220, "Haze", 0.0)
    hc = vector(m, -600, 320, "HazeColor", (0.27, 0.35, 0.47))
    # Fades in with distance (HazeStart..+HazeRange) so a landmark is misty far away but solid up close.
    if intro:
        # While the mesh is drawn nearer for the opening view (IntroPull) it keeps a share of its haze: IntroHaze.
        hzd = custom(m, -450, 260, "float k = step(C.x, X);"
                                   "return H * max(saturate((length(P - C) - S) / R), F * k);", ["H", "P", "C", "S", "R", "X", "F"])
        link(scalar(m, -600, 1480, "IntroX", -1.0e9), hzd, "X")
        link(scalar(m, -600, 1720, "IntroHaze", 0.0), hzd, "F")
    else:
        hzd = custom(m, -450, 260, "return H * saturate((length(P - C) - S) / R);", ["H", "P", "C", "S", "R"])
    link(hz, hzd, "H")
    link(ex(m, unreal.MaterialExpressionWorldPosition, -600, 420), hzd, "P")
    link(ex(m, unreal.MaterialExpressionCameraPositionWS, -600, 480), hzd, "C")
    link(scalar(m, -600, 540, "HazeStart", 12000.0), hzd, "S")
    link(scalar(m, -600, 600, "HazeRange", 50000.0), hzd, "R")
    lit = None
    if mist:
        # The banks are laid out on the mesh where it really stands (its position without the intro's shift), so they
        # cross it at the same places in the opening view as later.
        true_p = ex(m, unreal.MaterialExpressionWorldPosition, -900, 2100,
                    world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        bank = custom(m, -450, 2100,
                      "float z = P.z * Ms;"
                      # broad and soft, by height alone: no edge anywhere, only more of the tower gone and less
                      "float a = 0.5 + 0.5 * sin(z * 6.2832 + T * 0.03 + Ph);"
                      "return Mi * smoothstep(0.15, 0.95, a) * saturate(P.z / 4000.0);",
                      ["P", "T", "Ms", "Mi", "Ph"])
        link(true_p, bank, "P")
        link(ex(m, unreal.MaterialExpressionTime, -900, 2200), bank, "T")
        link(scalar(m, -900, 2300, "MistScale", 1.0 / 15000.0), bank, "Ms")
        link(scalar(m, -900, 2380, "Mist", 0.0), bank, "Mi")
        link(scalar(m, -900, 2460, "MistPhase", 0.0), bank, "Ph")
        both = custom(m, -300, 2100, "return max(H, B);", ["H", "B"])
        link(hzd, both, "H")
        link(bank, both, "B")
        tint = custom(m, -300, 2250, "return lerp(Hc, Mc, saturate(B / max(max(H, B), 0.001)));", ["Hc", "Mc", "H", "B"],
                      unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        link(hc, tint, "Hc")
        link(vector(m, -900, 2540, "MistColor", (0.29, 0.37, 0.49)), tint, "Mc")
        link(hzd, tint, "H")
        link(bank, tint, "B")
        lit = custom(m, -300, 2400, "return E * (1.0 - 0.92 * B);", ["E", "B"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        link(em0, lit, "E")
        link(bank, lit, "B")
        hzd, hc = both, tint
    # UpLight: a landmark floodlit from the ground, brightest at its foot and fading out by UpLightTop.
    em = custom(m, -300, 0, "float up = 1.0 - saturate(P.z / Ut); return E + Hc * H + Col * Uc * (U * up * up * (1.0 - H));",
                ["E", "Hc", "H", "Col", "Uc", "U", "Ut", "P"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(lit if lit is not None else em0, em, "E")
    link(hc, em, "Hc")
    link(hzd, em, "H")
    link(c, em, "Col")
    link(vector(m, -600, 700, "UpLightColor", (1.0, 0.86, 0.68)), em, "Uc")
    link(scalar(m, -600, 800, "UpLight", 0.0), em, "U")
    link(scalar(m, -600, 880, "UpLightTop", 12000.0), em, "Ut")
    link(ex(m, unreal.MaterialExpressionWorldPosition, -600, 960), em, "P")
    # A little large-scale variation so flat colours do not look plastic.
    wp = ex(m, unreal.MaterialExpressionWorldPosition, -900, -300)
    var = custom(m, -300, -400, "float n = frac(sin(dot(floor(P.xyz / 37.0), float3(12.9898, 78.233, 37.719))) * 43758.5453);"
                               "return C * (0.92 + 0.12 * n) * (1.0 - H);", ["P", "C", "H"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(wp, var, "P")
    link(c, var, "C")
    link(hzd, var, "H")
    mask = snow_mask(m, 0, 600)
    finish(m, var, r, None, mask, metal=met, emissive=em)
    if intro:
        wpo = custom(m, -300, 1100, "float k = step(C.x, X);"
                                    "float3 Q = P + k * (Sh + (S - 1.0) * (P - Pv));"
                                    "float3 Pq = Pv + k * Sh;"
                                    "float t = lerp(1.0, saturate((PullX - C.x) / max(Pq.x - C.x, 1.0)), k * Pull);"
                                    "return C + t * (Q - C) - P;", ["P", "C", "Sh", "S", "Pv", "X", "PullX", "Pull"],
                     unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        link(scalar(m, -600, 1560, "IntroPullX", 0.0), wpo, "PullX")
        link(scalar(m, -600, 1640, "IntroPull", 0.0), wpo, "Pull")
        link(ex(m, unreal.MaterialExpressionWorldPosition, -600, 1100), wpo, "P")
        link(ex(m, unreal.MaterialExpressionCameraPositionWS, -600, 1160), wpo, "C")
        link(vector(m, -600, 1220, "IntroShift", (0, 0, 0)), wpo, "Sh")
        link(scalar(m, -600, 1320, "IntroScale", 1.0), wpo, "S")
        link(vector(m, -600, 1380, "IntroPivot", (0, 0, 0)), wpo, "Pv")
        link(scalar(m, -600, 1480, "IntroX", -1.0e9), wpo, "X")
        out(wpo, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
        # Drawn nearer, the mesh also stands in front of what should hide its foot. So while it is pulled, nothing of
        # it is drawn below the line from the eye over (CutX, CutZ): the cornice of the wings' passages.
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        msk = custom(m, -300, 1800, "float cut = (P.z - C.z) / max(P.x - C.x, 1.0) - (Cz - C.z) / max(Cx - C.x, 1.0);"
                                    "return (step(C.x, X) * Pull > 0.5 && cut < 0.0) ? 0.0 : 1.0;", ["P", "C", "X", "Pull", "Cx", "Cz"])
        link(ex(m, unreal.MaterialExpressionWorldPosition, -600, 1800), msk, "P")
        link(ex(m, unreal.MaterialExpressionCameraPositionWS, -600, 1860), msk, "C")
        link(scalar(m, -600, 1480, "IntroX", -1.0e9), msk, "X")
        link(scalar(m, -600, 1640, "IntroPull", 0.0), msk, "Pull")
        link(scalar(m, -600, 1920, "CutX", 0.0), msk, "Cx")
        link(scalar(m, -600, 1990, "CutZ", -1.0e7), msk, "Cz")
        out(msk, unreal.MaterialProperty.MP_OPACITY_MASK)
    return compile_save(m)


# The winter fog (ExponentialHeightFog), and the sky dome's radius. The sky screen's material repeats the fog on the
# dome from these, so keep them in one place.
FOG_DENSITY, FOG_FALLOFF, FOG_HEIGHT, FOG_START, FOG_MAX = 0.03, 0.1, -100.0, 600.0, 0.96
FOG_COLOR = (0.18, 0.25, 0.34)
SKY_RADIUS = 250000.0


def make_sky_material(name="M_SkyGradient", screen=False):
    """The sky. With screen, the same sky on a mesh that stands in front of things (build_opening.build_sky_screen):
    it is drawn over whatever is behind it, and since the sky dome itself is seen through the height fog, the
    screen works out that fog for the dome (the engine's own line integral) rather than for where it stands. Its
    top and inner edges fade out, and it drops out of sight once the camera is east of HideX."""
    m = new_material(name)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    if screen:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("use_translucency_vertex_fog", False)
    else:
        m.set_editor_property("is_sky", True)
        m.set_editor_property("two_sided", True)
    wp = ex(m, unreal.MaterialExpressionWorldPosition, -900, 0)
    cam = ex(m, unreal.MaterialExpressionCameraPositionWS, -900, 100)
    hz = vector(m, -900, 250, "Horizon", (0.27, 0.35, 0.47))
    zn = vector(m, -900, 400, "Zenith", (0.13, 0.17, 0.28))
    sky = "float3 d = normalize(P - C); float t = saturate(d.z * 2.4); t = sqrt(t); float3 sky = lerp(H, Z, t);"
    if not screen:
        c = custom(m, -500, 0, sky + "return sky;", ["P", "C", "H", "Z"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    else:
        c = custom(m, -500, 0, sky +
                   "float b = dot(C, d);"
                   "float L = -b + sqrt(max(b * b - dot(C, C) + R * R, 0.0));"          # how far the dome is along this ray
                   "float e = saturate(St / L);"                                        # the fog starts St out
                   "float o = Dn * exp2(-max(-127.0, Fo * (C.z + d.z * St - Fz)));"
                   "float fall = max(-127.0, Fo * d.z * L * (1.0 - e));"
                   "float li = o * (abs(fall) > 0.001 ? (1.0 - exp2(-fall)) / fall : 0.6931 - 0.2402 * fall) * L * (1.0 - e);"
                   "float f = max(saturate(exp2(-li)), 1.0 - Mx);"
                   "return lerp(Fc, sky, f);",
                   ["P", "C", "H", "Z", "R", "St", "Dn", "Fo", "Fz", "Mx", "Fc"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        for i, (n, pname, v) in enumerate((("R", "DomeRadius", SKY_RADIUS), ("St", "FogStart", FOG_START),
                                           ("Dn", "FogDensity", FOG_DENSITY / 1000.0), ("Fo", "FogFalloff", FOG_FALLOFF / 1000.0),
                                           ("Fz", "FogHeight", FOG_HEIGHT), ("Mx", "FogMax", FOG_MAX))):
            link(scalar(m, -900, 700 + i * 70, pname, v), c, n)
        link(vector(m, -900, 1150, "FogColor", FOG_COLOR), c, "Fc")
        fade = custom(m, -500, 500, "float cut = (P.z - C.z) / max(P.x - C.x, 1.0) - (Cz - C.z) / max(Cx - C.x, 1.0);"   # above the line from the eye over (CutX, CutZ)
                             "return (1.0 - smoothstep(Z0, Z1, P.z)) * smoothstep(Y0, Y1, abs(P.y)) * smoothstep(0.0, 0.004, cut);",
                      ["P", "Z0", "Z1", "Y0", "Y1", "C", "Cx", "Cz"])
        link(wp, fade, "P")
        link(cam, fade, "C")
        link(scalar(m, -900, 1600, "CutX", 0.0), fade, "Cx")
        link(scalar(m, -900, 1670, "CutZ", -1.0e7), fade, "Cz")
        for i, (n, pname, v) in enumerate((("Z0", "FadeFrom", 2600.0), ("Z1", "FadeTo", 3600.0), ("Y0", "EdgeFrom", 0.0),
                                           ("Y1", "EdgeTo", 1.0))):
            link(scalar(m, -900, 1300 + i * 70, pname, v), fade, n)
        out(fade, unreal.MaterialProperty.MP_OPACITY)
        hide = custom(m, -500, 300, "float k = smoothstep(X - 60.0, X + 60.0, C.x); return float3(0.0, 0.0, -30000.0 * k);",
                      ["C", "X"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        link(cam, hide, "C")
        link(scalar(m, -900, 550, "HideX", 1.0e9), hide, "X")
        out(hide, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    for e, n in ((wp, "P"), (cam, "C"), (hz, "H"), (zn, "Z")):
        link(e, c, n)
    out(c, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return compile_save(m)


def make_snowflake_material():
    """Snow carried steadily on the wind: small soft flakes, each drawn out a little along its way (as a camera
    blurs it), no two alike in size, shape, strength, speed or the line they take. Each flake is wrapped as a whole around the camera on the GPU; its
    edge fades with the view angle so it reads as a soft fleck, and it fades out right at the lens and far away."""
    m = new_material("M_Snowflake")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    wp = ex(m, unreal.MaterialExpressionWorldPosition, -1400, 0)
    cam = ex(m, unreal.MaterialExpressionCameraPositionWS, -1400, 100)
    t = ex(m, unreal.MaterialExpressionTime, -1400, 200)
    box = vector(m, -1400, 300, "Box", (3400, 3400, 2000))
    lp = ex(m, unreal.MaterialExpressionLocalPosition, -1400, 450)
    lw = ex(m, unreal.MaterialExpressionTransform, -1200, 450,
            transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
            transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    link(lp, lw, "Input")
    fs = scalar(m, -1400, 1200, "FallSpeed", 50.0)
    wd = vector(m, -1400, 1300, "WindDir", (0.8, 0.6, 0.0))
    wsp = scalar(m, -1400, 1400, "WindStrength", 30.0)
    gu = scalar(m, -1400, 1500, "Gust", 0.5)
    tb = scalar(m, -1400, 1600, "Turbulence", 18.0)
    stk = scalar(m, -1400, 1700, "Streak", 0.0)
    smax = scalar(m, -1400, 1750, "StreakMax", 1.45)        # how long a flake may be drawn out, in its own widths
    ground = scalar(m, -1400, 2000, "Ground", 0.0)          # 1: the layer lies along the ground, Box.z deep
    ground_z = scalar(m, -1400, 2100, "GroundZ", 4.0)
    lens = ex(m, unreal.MaterialExpressionViewProperty, -1400, 1800, property_=unreal.MaterialExposedViewProperty.MEVP_TAN_HALF_FIELD_OF_VIEW)
    rnd = ex(m, unreal.MaterialExpressionPerInstanceRandom, -1400, 1900)
    # What makes one flake unlike the next, all from the instance's random number: how big it is (h), how fast it
    # falls (h2), how hard the wind takes it and when its own flutter comes (h3), how far off the wind's line it
    # drifts (h4), how flat a fleck it is (h5) and about which axis (ax). Both shaders work these out alike.
    each = ("float h = frac(sin(R * 91.7 + 0.5) * 24634.6345);"
            "float h2 = frac(sin(R * 37.9 + 1.7) * 15731.743);"
            "float h3 = frac(sin(R * 71.3 + 4.2) * 9283.133);"
            "float h4 = frac(sin(R * 113.1 + 0.9) * 31337.71);"
            "float h5 = frac(sin(R * 19.3 + 3.3) * 7919.37);"
            "float3 ax = normalize(frac(sin(R * float3(53.1, 97.3, 29.9) + float3(0.7, 5.1, 2.3)) * 12345.678) - 0.5 + 0.0001);"
            "float flat = lerp(0.62, 1.0, h5);"
            "float speed = FS * lerp(0.55, 1.6, h2);"
            "float ca = cos((h4 - 0.5) * 0.9); float sa = sin((h4 - 0.5) * 0.9);"
            "float2 wdir = float2(WD.x * ca - WD.y * sa, WD.x * sa + WD.y * ca) * WS * lerp(0.65, 1.4, h3);"
            "float3 vel = float3(wdir, -speed);"
            "float3 dir = normalize(vel + float3(0, 0, -0.001));"
            "float stretch = min(1.0 + St * (0.3 + 0.7 * h4) * length(vel) * 0.01, SM);")
    code = ("float3 B = Box;"
            # Om: the flake's place inside its box, from the instance's own random number. Where the instance itself
            # stands does not matter: the actor keeps them all just in front of the lens so that none is ever
            # culled, and the flake is drawn where its path through the world has taken it.
            "float3 Om = (frac(sin(R * float3(127.1, 311.7, 74.7) + float3(1.3, 2.7, 4.1)) * 43758.5453) - 0.5) * B;"
            + each +
            # Gusts come through as fronts some 25 m apart along the wind, so flakes near one another surge together.
            "float ph = dot(Om.xy, WD.xy) * 0.0025 + h3 * 0.6;"
            "float g = T + G * (sin(0.43 * T + ph) / 0.43 * 0.7 + sin(1.13 * T + ph * 2.0) / 1.13 * 0.3);"
            "float3 wind = float3(wdir, 0) * g;"
            # Its own flutter: each at its own pace and moment, some hardly at all, some a good deal.
            "float own = 6.2832 * h3; float pace = 0.6 + 1.1 * h2;"
            "float3 turb = Tb * (0.4 + 1.3 * h5) * float3(sin(T * 0.9 * pace + own + Om.y * 0.01), cos(T * 0.7 * pace + own * 1.7 + Om.x * 0.012),"
            " 0.5 * sin(T * 1.3 * pace + own * 2.3));"
            "float3 Q = Om + wind + float3(0, 0, -speed * T) + turb;"
            "float3 H = float3(0, 0, B.z * 0.15);"
            "float3 W = C + H + (frac((Q - C - H) / B + 0.5) - 0.5) * B;"
            # A layer that lies along the ground (Gr 1) keeps its height above it, whatever the camera's.
            "W.z = lerp(W.z, GZ + frac(Q.z / B.z) * B.z, step(0.5, Gr));"
            # Most flakes are small, a few large; each is a flattened fleck and is drawn out along the way it is going.
            "float size = lerp(0.5, 2.3, h * h * h) * clamp(TF.x / 0.62, 0.3, 1.2);"   # a long lens does not make them boulders
            # Right at the lens a flake is out of focus: larger, and (in the opacity) fainter.
            "size *= 1.0 + 1.5 * saturate(1.0 - length(W - C) / 260.0);"
            "float3 fleck = L - ax * dot(L, ax) * (1.0 - flat);"
            "float3 body = (fleck + dir * dot(fleck, dir) * (stretch - 1.0)) * size;"
            "return W + body - P;")
    c = custom(m, -700, 0, code, ["P", "C", "T", "Box", "L", "FS", "WD", "WS", "G", "Tb", "St", "TF", "R", "SM", "Gr", "GZ"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    for e, n in ((fs, "FS"), (wd, "WD"), (wsp, "WS"), (gu, "G"), (tb, "Tb"), (stk, "St"), (lens, "TF"), (rnd, "R"), (smax, "SM"),
                 (ground, "Gr"), (ground_z, "GZ")):
        link(e, c, n)
    for e, n in ((wp, "P"), (cam, "C"), (t, "T"), (box, "Box"), (lw, "L")):
        link(e, c, n)
    out(c, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    n = ex(m, unreal.MaterialExpressionVertexNormalWS, -1000, 800)
    cv = ex(m, unreal.MaterialExpressionCameraVectorWS, -1000, 900)
    k = scalar(m, -1000, 1000, "Opacity", 0.8)
    soft = scalar(m, -1000, 1100, "Soft", 3.0)
    far = scalar(m, -1000, 1200, "FadeFar", 1.0e6)
    near_s = scalar(m, -1000, 1300, "NearStart", 40.0)      # nothing is drawn nearer the eye than this
    near_r = scalar(m, -1000, 1400, "NearRange", 160.0)     # and it comes in over this distance
    # The flake is a ball drawn out along its way, so its outline is no longer where the ball's normals turn away
    # from the eye: the normal is put right for the drawn-out shape first, or the ends would show a hard edge.
    op = custom(m, -700, 800, each +
                              "float3 n = normalize(N);"
                              "n = normalize(n + ax * dot(n, ax) * (1.0 / flat - 1.0));"
                              "n = normalize(n - dir * dot(n, dir) * (1.0 - 1.0 / stretch));"
                              "float f = pow(saturate(dot(n, normalize(V))), S);"
                              "float d = length(P - C);"
                              "float near = saturate((d - NS) / NR);"
                              # Some are bright, some barely there; and each glints a little as it turns.
                              "float glint = 0.8 + 0.2 * sin(T * (2.0 + 5.0 * h2) + h3 * 40.0);"
                              "float blur = saturate(1.0 - d / 260.0);"
                              "return f * near * K * lerp(0.3, 1.0, h5 * 0.5 + h * 0.5) * glint * (1.0 - 0.4 * saturate(d / F)) * (1.0 - 0.55 * blur);",
                ["N", "V", "P", "C", "K", "S", "F", "R", "FS", "WD", "WS", "St", "NS", "NR", "T", "SM"])
    for e, nn in ((n, "N"), (cv, "V"), (wp, "P"), (cam, "C"), (k, "K"), (soft, "S"), (far, "F"), (rnd, "R"),
                  (fs, "FS"), (wd, "WD"), (wsp, "WS"), (stk, "St"), (near_s, "NS"), (near_r, "NR"), (t, "T"), (smax, "SM")):
        link(e, op, nn)
    out(op, unreal.MaterialProperty.MP_OPACITY)
    glow = vector(m, -700, 1000, "Glow", (0.85, 0.89, 0.97))
    out(glow, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    return compile_save(m)


def mi(parent, name, scalars=None, vectors=None, textures=None):
    path = f"{ROOT}/Materials/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    inst = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, f"{ROOT}/Materials", unreal.MaterialInstanceConstant,
                                                                   unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(inst, parent)
    for k, v in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(inst, k, v)
    for k, v in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(inst, k, unreal.LinearColor(v[0], v[1], v[2], 1.0))
    for k, v in (textures or {}).items():
        mel.set_material_instance_texture_parameter_value(inst, k, v)
    eal.save_loaded_asset(inst)
    return inst


# ------------------------------------------------------------------------------------------------------------------
# Geometry helpers (Geometry Script)


class Mesh:
    def __init__(self):
        self.m = unreal.DynamicMesh()

    def opts(self, mat):
        o = unreal.GeometryScriptPrimitiveOptions()
        o.set_editor_property("material_id", mat)
        return o

    @staticmethod
    def xf(x, y, z, pitch=0.0, yaw=0.0, roll=0.0, s=(1, 1, 1)):
        return unreal.Transform(unreal.Vector(x, y, z), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(*s))

    def box(self, x0, x1, y0, y1, z0, z1, mat=0, yaw=0.0, pitch=0.0, roll=0.0):
        GS.append_box(self.m, self.opts(mat), self.xf((x0 + x1) / 2, (y0 + y1) / 2, z0, pitch, yaw, roll),
                      x1 - x0, y1 - y0, z1 - z0)

    def obox(self, cx, cy, cz, sx, sy, sz, mat=0, yaw=0.0, pitch=0.0, roll=0.0):
        """Box centred at (cx, cy, cz)."""
        GS.append_box(self.m, self.opts(mat), self.xf(cx, cy, cz, pitch, yaw, roll), sx, sy, sz,
                      origin=unreal.GeometryScriptPrimitiveOriginMode.CENTER)

    def cyl(self, x, y, z0, r, h, mat=0, steps=24, pitch=0.0, yaw=0.0, roll=0.0):
        GS.append_cylinder(self.m, self.opts(mat), self.xf(x, y, z0, pitch, yaw, roll), r, h, steps)

    def cone(self, x, y, z0, r0, r1, h, mat=0, steps=24, pitch=0.0, yaw=0.0, roll=0.0, hsteps=1):
        GS.append_cone(self.m, self.opts(mat), self.xf(x, y, z0, pitch, yaw, roll), r0, r1, h, steps, hsteps)

    def sphere(self, x, y, z, r, mat=0, s=(1, 1, 1), phi=12, theta=20, pitch=0.0, yaw=0.0):
        GS.append_sphere_lat_long(self.m, self.opts(mat), self.xf(x, y, z, pitch, yaw, 0, s), r, phi, theta)

    def capsule(self, x, y, z, r, length, mat=0, pitch=0.0, yaw=0.0, roll=0.0, s=(1, 1, 1), hs=6, cs=14):
        GS.append_capsule(self.m, self.opts(mat), self.xf(x, y, z, pitch, yaw, roll, s), r, length, hs, cs)

    def extrude(self, pts, x, y, z0, h, mat=0, yaw=0.0):
        GS.append_simple_extrude_polygon(self.m, self.opts(mat), self.xf(x, y, z0, 0, yaw, 0),
                                         [unreal.Vector2D(px, py) for px, py in pts], h)

    def tube(self, secs, n=14, sub=3, flutes=0, loop=False):
        """A smooth skin over a row of elliptical sections, for limbs and bodies. Each section is
        (x, y, z, half width, half thickness[, flute depth]): the width lies across the path (level where it can be),
        the thickness at right angles to both. The sections are joined by a spline, sub steps to each; with flutes,
        the skin is gathered into that many folds, as deep as each section's flute depth. Material slot 0."""
        P = [tuple(q) + (0.0,) * (6 - len(q)) for q in secs]

        def cr(a, b, c, d, t):
            return tuple(0.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t
                                + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t * t * t) for i in range(6))
        pts = []
        for i in range(len(P) - 1):
            a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
            for k in range(sub):
                pts.append(cr(a, b, c, d, k / sub))
        pts.append(P[-1])
        rings = []
        for i, q in enumerate(pts):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            t = [b[j] - a[j] for j in range(3)]
            tl = math.sqrt(sum(v * v for v in t)) or 1.0
            t = [v / tl for v in t]
            u = (0.0, 1.0, 0.0) if abs(t[1]) < 0.9 else (1.0, 0.0, 0.0)
            dot = sum(u[j] * t[j] for j in range(3))
            w = [u[j] - dot * t[j] for j in range(3)]
            wl = math.sqrt(sum(v * v for v in w)) or 1.0
            w = [v / wl for v in w]
            nn = (t[1] * w[2] - t[2] * w[1], t[2] * w[0] - t[0] * w[2], t[0] * w[1] - t[1] * w[0])
            ring = []
            for j in range(n):
                ang = 2 * math.pi * j / n
                f = 1.0 + (q[5] * math.cos(flutes * ang) if flutes else 0.0)
                ca, sa = math.cos(ang) * max(q[3], 0.01) * f, math.sin(ang) * max(q[4], 0.01) * f
                ring.append(unreal.Vector(q[0] + ca * w[0] + sa * nn[0], q[1] + ca * w[1] + sa * nn[1], q[2] + ca * w[2] + sa * nn[2]))
            rings.append(ring)
        verts = [v for ring in rings for v in ring]
        ends = (unreal.Vector(*pts[0][:3]), unreal.Vector(*pts[-1][:3]))
        verts += list(ends)
        GL, ME = unreal.GeometryScript_List, unreal.GeometryScript_MeshEdits
        res = ME.add_vertices_to_mesh(self.m, GL.convert_array_to_vector_list(verts))
        idl = next(r for r in (res if isinstance(res, tuple) else (res,)) if isinstance(r, unreal.GeometryScriptIndexList))
        ids = list(GL.convert_index_list_to_array(idl))
        m = len(rings)
        tris = []
        for i in range(m - 1):
            for j in range(n):
                a, b = ids[i * n + j], ids[i * n + (j + 1) % n]
                c, d = ids[(i + 1) * n + j], ids[(i + 1) * n + (j + 1) % n]
                tris += [unreal.IntVector(a, d, b), unreal.IntVector(a, c, d)]
        if not loop:
            e0, e1 = ids[m * n], ids[m * n + 1]
            for j in range(n):
                tris.append(unreal.IntVector(e0, ids[j], ids[(j + 1) % n]))
                tris.append(unreal.IntVector(e1, ids[(m - 1) * n + (j + 1) % n], ids[(m - 1) * n + j]))
        ME.add_triangles_to_mesh(self.m, GL.convert_array_to_triangle_list(tris))

    def add_obj(self, path, scale, yaw=0.0, at=(0.0, 0.0, 0.0), pivot=(0.0, 0.0, 0.0), mat=0):
        """Add a triangle mesh from a Wavefront .obj (Z up, right-handed, as Blender writes it): its point pivot goes
        to at, scaled, then turned yaw degrees about the vertical. Y is mirrored on the way in, since this engine's
        axes are left-handed: the model keeps its handedness (a spear stays in the right hand)."""
        V, F = [], []
        for line in open(path):
            if line.startswith("v "):
                V.append(tuple(float(t) for t in line.split()[1:4]))
            elif line.startswith("f "):
                ids = [int(t.split("/")[0]) - 1 for t in line.split()[1:]]
                for k in range(1, len(ids) - 1):
                    F.append((ids[0], ids[k], ids[k + 1]))
        ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        verts = []
        for x, y, z in V:
            x, y, z = (x - pivot[0]) * scale, -(y - pivot[1]) * scale, (z - pivot[2]) * scale
            verts.append(unreal.Vector(at[0] + x * ca - y * sa, at[1] + x * sa + y * ca, at[2] + z))
        GL, ME = unreal.GeometryScript_List, unreal.GeometryScript_MeshEdits
        tmp = unreal.DynamicMesh()
        res = ME.add_vertices_to_mesh(tmp, GL.convert_array_to_vector_list(verts))
        idl = next(r for r in (res if isinstance(res, tuple) else (res,)) if isinstance(r, unreal.GeometryScriptIndexList))
        ids = list(GL.convert_index_list_to_array(idl))
        ME.add_triangles_to_mesh(tmp, GL.convert_array_to_triangle_list([unreal.IntVector(ids[a], ids[b], ids[c]) for a, b, c in F]))
        unreal.GeometryScript_Materials.clear_material_i_ds(tmp, mat)
        ME.append_mesh(self.m, tmp, unreal.Transform())

    def finalize(self, uv_box=200.0, angle=35.0):
        unreal.GeometryScript_UVs.set_mesh_u_vs_from_box_projection(
            self.m, 0, unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0), unreal.Vector(uv_box, uv_box, uv_box)),
            unreal.GeometryScriptMeshSelection())
        so = unreal.GeometryScriptSplitNormalsOptions()
        so.set_editor_property("split_by_opening_angle", True)
        so.set_editor_property("opening_angle_deg", angle)
        unreal.GeometryScript_Normals.compute_split_normals(self.m, so, unreal.GeometryScriptCalculateNormalsOptions())

    def save_lods(self, name, lods, screen_sizes, uv_box=200.0, angle=35.0):
        """Save this mesh as LOD0 and each Mesh in lods as the following LODs."""
        mesh = self.save(name, uv_box, angle)
        for k, lm in enumerate(lods):
            lm.finalize(uv_box, angle)
            o = unreal.GeometryScriptCopyMeshToAssetOptions()
            o.set_editor_property("enable_recompute_normals", False)
            o.set_editor_property("enable_recompute_tangents", True)
            w = unreal.GeometryScriptMeshWriteLOD()
            w.set_editor_property("lod_index", k + 1)
            unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(lm.m, mesh, o, w)
        sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.StaticMeshEditorSubsystem.get_default_object()
        if not sub.set_lod_screen_sizes(mesh, screen_sizes):
            log(f"lods {name}: could not set screen sizes; using auto")
            mesh.set_editor_property("auto_compute_lod_screen_size", True)
        eal.save_loaded_asset(mesh)
        log(f"lods {name}: {[unreal.GeometryScript_MeshQueries.get_num_triangle_i_ds(m.m) for m in [self] + list(lods)]}")
        return mesh

    def save(self, name, uv_box=200.0, angle=35.0):
        unreal.GeometryScript_UVs.set_mesh_u_vs_from_box_projection(
            self.m, 0, unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0), unreal.Vector(uv_box, uv_box, uv_box)),
            unreal.GeometryScriptMeshSelection())
        so = unreal.GeometryScriptSplitNormalsOptions()
        so.set_editor_property("split_by_opening_angle", True)
        so.set_editor_property("opening_angle_deg", angle)
        unreal.GeometryScript_Normals.compute_split_normals(self.m, so, unreal.GeometryScriptCalculateNormalsOptions())
        path = f"{ROOT}/Meshes/{name}"
        if eal.does_asset_exist(path):
            eal.delete_asset(path)
        o = unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
        o.set_editor_property("enable_recompute_normals", False)
        o.set_editor_property("enable_recompute_tangents", True)
        o.set_editor_property("enable_collision", False)
        o.set_editor_property("enable_nanite", False)
        mesh, outcome = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(self.m, path, o)
        eal.save_loaded_asset(mesh)
        log(f"mesh {name}: {unreal.GeometryScript_MeshQueries.get_num_triangle_i_ds(self.m)} tris")
        return mesh


def fluted(r, flutes=20, depth=0.075, samples=8):
    pts = []
    n = flutes * samples
    for i in range(n):
        a = 2 * math.pi * i / n
        f = (i % samples) / samples
        rr = r * (1 - depth * math.sin(math.pi * f))
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    return pts


# ------------------------------------------------------------------------------------------------------------------
# The gate (material slots: 0 stone, 1 dark stone for deep recesses, 2 column stone, 3 stone in shade)

# Dimensions (cm), from the reference photo's proportions: x is depth (the square is at -x), y across, z up.
COL_Y = [440, 1070, 1720]          # column centres across the front (the middle passage is the widest)
COL_X = (-470, 470)                # front and back rows
COL_R = 96.0
SHAFT0 = 140.0                     # top of the stylobate
CAP0 = 1615.0                      # top of the shaft, where the capital starts
ENT0 = 1700.0                      # underside of the architrave
FRIEZE0, FRIEZE1, CORN1 = 1855.0, 2010.0, 2110.0
ENT_Y = 1880.0                     # half length of the entablature
ATT0, STEP_H, ATT_TOP = 2220.0, 34.0, 2480.0
STEP_OUT = [1500 - k * 165 for k in range(6)]   # outer end of each attic step (they rise toward the centre)
CENTRE_Y = 575.0                   # half width of the central relief block
QUAD_Z = 2590.0                    # top of the Quadriga plinth
HORSE_SINK = 48.0                  # depth of the horse scan's round base, hidden in the plinth
WING_Y0, WING_Y1 = 1900.0, 3800.0  # the two guardhouse wings: six columns on each face


def revolve(g, x, y, z, prof, mat, steps=24):
    """Lathe a (radius, height) profile around the vertical axis at (x, y, z)."""
    ro = unreal.GeometryScriptRevolveOptions()          # bottom-to-top (radius, height) profiles face outward
    # The revolve ignores the material id in its options: build it apart, set the id, then merge it in.
    tmp = unreal.DynamicMesh()
    GS.append_revolve_path(tmp, g.opts(mat), g.xf(x, y, z), [unreal.Vector2D(a, b) for a, b in prof], ro, steps, True)
    unreal.GeometryScript_Materials.clear_material_i_ds(tmp, mat)
    unreal.GeometryScript_MeshEdits.append_mesh(g.m, tmp, unreal.Transform())


def column(g, x, y, z0, z1, r, mat=2, flutes=20, taper=0.86, base=True):
    """A fluted Doric column with entasis: Attic base, tapering shaft, annulets, echinus and a square abacus.
    z1 is the top of the abacus."""
    zb = z0
    if base:
        g.box(x - r * 1.18, x + r * 1.18, y - r * 1.18, y + r * 1.18, z0, z0 + r * 0.22, mat=mat)
        revolve(g, x, y, z0 + r * 0.22, [(r * 1.12, 0), (r * 1.15, r * 0.08), (r * 1.1, r * 0.16), (r * 0.98, r * 0.2),
                                         (r * 0.95, r * 0.26), (r * 1.04, r * 0.3), (r * 1.03, r * 0.36), (r, r * 0.4)], mat)
        zb = z0 + r * 0.62
    ab = r * 0.4                            # abacus height
    ech = r * 0.5                           # echinus and annulets
    zs = z1 - ab - ech                      # top of the shaft
    GS.append_simple_swept_polygon(g.m, g.opts(mat), g.xf(x, y, zb),
                                   [unreal.Vector2D(px, py) for px, py in fluted(r, flutes)],
                                   [unreal.Vector(0, 0, 0), unreal.Vector(0, 0, zs - zb)], False, True, 1.0, taper)
    rt = r * taper
    revolve(g, x, y, zs, [(rt, 0), (rt * 1.04, ech * 0.1), (rt, ech * 0.18), (rt * 1.04, ech * 0.28), (rt * 1.02, ech * 0.36),
                          (rt * 1.18, ech * 0.7), (r * 1.22, ech)], mat)
    g.box(x - r * 1.28, x + r * 1.28, y - r * 1.28, y + r * 1.28, z1 - ab, z1, mat=mat)


def triglyph(g, x_face, out, y, z0, z1, mat=0):
    """Three upright bars standing proud of a frieze face (out = +1/-1 along x)."""
    g.box(*sorted((x_face - out * 2, x_face + out * 6)), y - 41, y + 41, z0, z1 - 14, mat=1)      # the grooves, in shadow
    for k in (-1, 0, 1):
        g.box(*sorted((x_face - out * 2, x_face + out * 22)), y + k * 30 - 10, y + k * 30 + 10, z0, z1, mat=mat)
    g.box(*sorted((x_face - out * 2, x_face + out * 26)), y - 45, y + 45, z1 - 14, z1, mat=mat)    # capital band


def relief(g, r, x_face, out, y0, y1, z0, z1, n, mat=0):
    """Low relief on a panel: a procession of figures, some on horseback, standing proud of the face."""
    hgt = z1 - z0
    for i in range(n):
        y = y0 + (i + 0.5) * (y1 - y0) / n + r.uniform(-8, 8)
        h = hgt * r.uniform(0.74, 0.92)
        x = x_face + out * 2
        if i % 4 == 2:                                                     # a horse and rider
            g.sphere(x, y, z0 + h * 0.5, h * 0.2, mat=mat, s=(0.2, 1.9, 1.0), phi=4, theta=8)
            g.sphere(x, y + h * 0.36, z0 + h * 0.72, h * 0.12, mat=mat, s=(0.25, 1.0, 1.5), phi=4, theta=6)
            for dy in (-0.3, -0.18, 0.2, 0.32):
                g.box(*sorted((x, x + out * 5)), y + dy * h - 3, y + dy * h + 3, z0, z0 + h * 0.4, mat=mat)
            g.sphere(x, y - h * 0.05, z0 + h * 0.82, h * 0.13, mat=mat, s=(0.25, 0.8, 1.6), phi=4, theta=6)
            g.sphere(x, y - h * 0.05, z0 + h * 1.04, h * 0.07, mat=mat, s=(0.4, 1.0, 1.0), phi=4, theta=6)
            continue
        lean = r.uniform(-0.08, 0.08) * h
        g.sphere(x, y, z0 + h * 0.3, h * 0.3, mat=mat, s=(0.16, r.uniform(0.34, 0.46), 1.0), phi=4, theta=8)       # skirt
        g.sphere(x, y + lean * 0.5, z0 + h * 0.66, h * 0.17, mat=mat, s=(0.2, r.uniform(0.75, 0.95), 1.0), phi=4, theta=8)
        g.sphere(x, y + lean, z0 + h * 0.91, h * 0.075, mat=mat, s=(0.45, 1.0, 1.05), phi=4, theta=6)               # head
        arm = r.choice((-1, 1))
        g.box(*sorted((x, x + out * 5)), *sorted((y + lean, y + lean + arm * h * 0.3)), z0 + h * 0.68, z0 + h * 0.74, mat=mat,
              roll=arm * r.uniform(-35, 25))


def build_gate(wings=True):
    """wings=False leaves out the two flat-roofed wings; the scene has its own (build_opening.build_wings)."""
    g = Mesh()
    r = random.Random(1791)
    # Stylobate: three steps, open in the middle where the road runs through.
    for dx, dy, z0, z1 in ((760, 1990, 0, 50), (700, 1935, 50, 95), (640, 1880, 95, SHAFT0)):
        for sgn in (-1, 1):
            g.box(-dx, dx, *sorted((sgn * 330, sgn * dy)), z0, z1)
    # Twelve fluted columns, six on each face.
    for x in COL_X:
        for y in COL_Y + [-v for v in COL_Y]:
            column(g, x, y, SHAFT0, ENT0, COL_R)
    # Walls between the passages, running from the front columns to the back ones. As on the real gate (see the
    # scan), each face carries a round relief medallion high up, a rectangular relief panel below it, and two tall
    # sunk panels at the bottom.
    for y in COL_Y + [-v for v in COL_Y]:
        g.box(-445, 445, y - 66, y + 66, SHAFT0, ENT0)
        g.box(-445, 445, y - 74, y + 74, SHAFT0, SHAFT0 + 90)                      # plinth course
        g.box(-445, 445, y - 74, y + 74, ENT0 - 70, ENT0)                          # impost course
        for sy in (-1, 1):
            yf = y + sy * 66
            def out(d0, d1):
                return sorted((yf + sy * d0, yf + sy * d1))
            for xc in (-175, 175):                                                     # sunk panels: frames only
                for xa, xb, za, zb in ((xc - 140, xc + 140, 230, 250), (xc - 140, xc + 140, 790, 810),
                                       (xc - 140, xc - 120, 250, 790), (xc + 120, xc + 140, 250, 790)):
                    g.box(xa, xb, *out(0, 6), za, zb)
            for xa, xb, za, zb in ((-200, 200, 930, 948), (-200, 200, 1132, 1150), (-200, -182, 948, 1132), (182, 200, 948, 1132)):
                g.box(xa, xb, *out(0, 8), za, zb)                                       # relief panel frame
            for i in range(5):                                                          # figures in the panel
                xr = -140 + i * 70 + r.uniform(-8, 8)
                g.sphere(xr, yf + sy * 2, 1040, 46, s=(0.42, 0.1, 1.0), phi=4, theta=8)
                g.sphere(xr + r.uniform(-6, 6), yf + sy * 2, 1100, 13, s=(1.0, 0.3, 1.0), phi=4, theta=6)
            g.cyl(0, yf + sy * 5, 1340, 125, 10, steps=24, roll=90)                     # medallion
            g.cyl(0, yf + sy * 11, 1340, 104, 6, steps=24, roll=90, mat=1)
            g.sphere(0, yf + sy * 14, 1330, 60, s=(0.6, 0.12, 1.1), phi=4, theta=8)    # its figure
    # Coffered ceilings over the passages.
    for ya, yb in ((-1654, -1136), (-1004, -506), (-374, 374), (506, 1004), (1136, 1654)):
        n = max(2, int((yb - ya) / 160))
        for i in range(n):
            for j in range(5):
                yc = ya + (i + 0.5) * (yb - ya) / n
                xc = -360 + j * 180
                g.box(xc - 62, xc + 62, yc - (yb - ya) / n / 2 + 18, yc + (yb - ya) / n / 2 - 18, ENT0 - 1, ENT0, mat=1)
    # Architrave in two fasciae with a taenia, the regulae under each triglyph.
    g.box(-556, 556, -ENT_Y, ENT_Y, ENT0, ENT0 + 75)
    g.box(-566, 566, -ENT_Y - 10, ENT_Y + 10, ENT0 + 75, FRIEZE0 - 15)
    g.box(-578, 578, -ENT_Y - 22, ENT_Y + 22, FRIEZE0 - 15, FRIEZE0, mat=2)
    g.box(-568, 568, -ENT_Y - 12, ENT_Y + 12, FRIEZE0 - 24, FRIEZE0 - 15, mat=1)     # the taenia's shadow
    g.box(-558, 558, -ENT_Y - 2, ENT_Y + 2, ENT0 + 70, ENT0 + 76, mat=1)             # the line between the fasciae
    # Frieze: triglyphs over every column and between them, metopes with low relief.
    g.box(-550, 550, -ENT_Y, ENT_Y, FRIEZE0, FRIEZE1)                                # metope field
    tys = []
    spans = [(-1720, -1070, 3), (-1070, -440, 3), (-440, 440, 4), (440, 1070, 3), (1070, 1720, 3)]
    for a, b, n in spans:
        tys += [a + (b - a) * k / n for k in range(n)]
    tys += [1720, -ENT_Y + 46, ENT_Y - 46]
    for y in tys:
        for x_face, out in ((-556, -1), (556, 1)):
            triglyph(g, x_face, out, y, FRIEZE0, FRIEZE1, mat=3)
            g.box(*sorted((x_face, x_face + out * 5)), y - 40, y + 40, FRIEZE0 - 28, FRIEZE0 - 15)   # regula
    st = sorted(tys)
    for i in range(len(st) - 1):
        if st[i + 1] - st[i] > 120:
            for x_face, out in ((-556, -1), (556, 1)):
                # a round medallion in each metope, as drawn: a raised ring round a sunk field with a boss
                yc, zc = (st[i] + st[i + 1]) / 2, (FRIEZE0 + FRIEZE1 - 14) / 2
                rad = min(50.0, (st[i + 1] - st[i]) / 2 - 56)
                if rad > 18:
                    for rr, h, mt in ((rad, 12, 2), (rad * 0.72, 14, 1), (rad * 0.3, 18, 2)):
                        g.cyl(x_face - out * 2, yc, zc, rr, h + 2, steps=16, pitch=-90.0 * out, mat=mt)
    for x in (-470, 0, 470):                                                          # triglyphs on the end faces
        for sgn in (-1, 1):
            for k in (-1, 0, 1):
                g.box(x + k * 30 - 11, x + k * 30 + 11, *sorted((sgn * ENT_Y, sgn * (ENT_Y + 7))), FRIEZE0, FRIEZE1)
    # Cornice: mutule course, corona with mutules beneath, and the sima.
    g.box(-592, 592, -ENT_Y - 36, ENT_Y + 36, FRIEZE1, FRIEZE1 + 25, mat=1)          # the corona's shadow
    g.box(-640, 640, -ENT_Y - 90, ENT_Y + 90, FRIEZE1 + 25, FRIEZE1 + 75, mat=2)
    g.box(-652, 652, -ENT_Y - 102, ENT_Y + 102, FRIEZE1 + 75, FRIEZE1 + 90)
    g.box(-646, 646, -ENT_Y - 96, ENT_Y + 96, FRIEZE1 + 90, CORN1)
    # Attic, as on the real gate: a plain full-width base wall over the cornice, then low steps rising from the
    # ends toward the middle (a stepped pyramid along the length), and the central block with the relief.
    # Attic, as the loading screen's drawing has it: a plain wall the full width of the gate, flat on top under a
    # capping course with a row of small blocks below it; the low steps that rise toward the middle are courses
    # standing a little proud of its face, and the central block carries the relief.
    g.box(-600, 600, -1930, 1930, CORN1, ATT_TOP)
    g.box(-612, 612, -1942, 1942, ATT0 - 22, ATT0)                                    # the course the steps start from
    for k, yo in enumerate(STEP_OUT):
        zt = ATT0 + (k + 1) * STEP_H
        g.box(-668 + k * 9, 668 - k * 9, -yo, yo, ATT0, zt, mat=2)
        g.box(-670 + k * 9, 670 - k * 9, -yo, yo, zt - 23, zt - 8, mat=1)             # the shadow under each nosing
    g.box(-618, 618, -1948, 1948, ATT_TOP - 26, ATT_TOP, mat=2)                       # capping course
    g.box(-632, 632, -1962, 1962, ATT_TOP, ATT_TOP + 22, mat=2)
    g.box(-614, 614, -1944, 1944, ATT_TOP - 40, ATT_TOP - 26, mat=1)                  # its shadow
    y = -1885.0
    while y <= 1885.0:                                                                # the blocks under it
        if abs(y) > CENTRE_Y + 40:
            for xa, xb in ((-630, -612), (612, 630)):
                g.box(xa, xb, y - 20, y + 20, ATT_TOP - 70, ATT_TOP - 30, mat=2)
        y += 130.0
    g.box(-646, 646, -CENTRE_Y, CENTRE_Y, ATT0, ATT_TOP + 22)
    g.box(-664, 664, -CENTRE_Y - 16, CENTRE_Y + 16, ATT_TOP + 22, ATT_TOP + 40, mat=2)    # its cap, on a row of dentils
    g.box(-676, 676, -CENTRE_Y - 28, CENTRE_Y + 28, ATT_TOP + 40, ATT_TOP + 56, mat=2)
    y = -CENTRE_Y + 20.0
    while y <= CENTRE_Y - 19.0:
        for xa, xb in ((-660, -646), (646, 660)):
            g.box(xa, xb, y - 11, y + 11, ATT_TOP + 2, ATT_TOP + 22, mat=2)
        y += 46.0
    g.box(-652, 652, -CENTRE_Y - 6, CENTRE_Y + 6, ATT0, ATT0 + 26, mat=2)                 # and its base course
    for xf, out in ((-642, -1), (642, 1)):                                            # the relief panel and its frame
        g.box(*sorted((xf + out * 4, xf + out * 7)), -CENTRE_Y + 50, CENTRE_Y - 50, ATT0 + 50, ATT_TOP - 20, mat=3)
        for za, zb in ((ATT0 + 34, ATT0 + 50), (ATT_TOP - 20, ATT_TOP - 4)):
            g.box(*sorted((xf, xf + out * 16)), -CENTRE_Y + 34, CENTRE_Y - 34, za, zb, mat=2)
        for ys in (-1, 1):
            g.box(*sorted((xf, xf + out * 16)), *sorted((ys * (CENTRE_Y - 50), ys * (CENTRE_Y - 34))), ATT0 + 34, ATT_TOP - 4, mat=2)
        for za, zb in ((ATT0 + 50, ATT0 + 60), (ATT_TOP - 30, ATT_TOP - 20)):          # a dark line inside the frame
            g.box(*sorted((xf + out * 7, xf + out * 9)), -CENTRE_Y + 50, CENTRE_Y - 50, za, zb, mat=1)
        for ys in (-1, 1):
            g.box(*sorted((xf + out * 7, xf + out * 9)), *sorted((ys * (CENTRE_Y - 60), ys * (CENTRE_Y - 50))), ATT0 + 50, ATT_TOP - 20, mat=1)
        relief(g, r, xf + out * 7, out, -CENTRE_Y + 70, CENTRE_Y - 70, ATT0 + 62, ATT_TOP - 30, 17, mat=2)
    g.box(-480, 480, -600, 600, ATT_TOP + 56, QUAD_Z - 25)                            # Quadriga plinth
    g.box(-500, 500, -620, 620, QUAD_Z - 25, QUAD_Z, mat=2)
    # The guardhouse wings: small Doric temples with a colonnade on the front and back, in line with the gate.
    for s in ((-1, 1) if wings else ()):
        y0, y1 = sorted((s * WING_Y0, s * WING_Y1))
        g.box(-580, 580, y0, y1, 0, 30)
        g.box(-550, 550, y0, y1, 30, 60)
        # The cella behind the columns, with tall dark doorways.
        g.box(-280, 280, y0 + 120, y1 - 120, 60, 625)
        n = 6
        ys = [y0 + 170 + i * (y1 - y0 - 340) / (n - 1) for i in range(n)]
        for i in range(n - 1):
            ym = (ys[i] + ys[i + 1]) / 2
            for xf, out in ((-280, -1), (280, 1)):
                g.box(*sorted((xf, xf + out * 2)), ym - 70, ym + 70, 60, 420, mat=1)
                g.box(*sorted((xf, xf + out * 8)), ym - 95, ym + 95, 420, 450)
        for yy in ys:
            for xc in (-440, 440):
                column(g, xc, yy, 60, 625, 42, flutes=16, taper=0.88)
        for xc in (-150, 150):                                                        # end faces
            yy = y1 - 170 if s > 0 else y0 + 170
            column(g, xc, yy, 60, 625, 42, flutes=16, taper=0.88)
        g.box(-520, 520, *sorted((s * WING_Y0, s * (WING_Y0 + 110))), 60, 625)        # end wall against the gate
        # Entablature with a small triglyph frieze, cornice and a flat roof.
        g.box(-482, 482, y0, y1, 625, 690)
        g.box(-478, 478, y0, y1, 690, 760)
        yy = y0 + 60
        while yy < y1 - 40:
            for x_face, out in ((-478, -1), (478, 1)):
                for k in (-1, 0, 1):
                    g.box(*sorted((x_face, x_face + out * 4)), yy + k * 14 - 5, yy + k * 14 + 5, 690, 760)
            yy += 160
        g.box(-512, 512, y0 - (30 if s < 0 else 0), y1 + (30 if s > 0 else 0), 760, 800)
        g.box(-482, 482, y0, y1, 800, 840)
    return g.save("SM_Gate", uv_box=400.0)


class Snow:
    """Snow lying on a ledge: a thin slab plus lumpy rolls along its exposed edges."""

    def __init__(self, seed=5):
        self.m = Mesh()
        self.r = random.Random(seed)

    def slab(self, x0, x1, y0, y1, z, th=12.0, edges="xy"):
        r = self.r
        self.m.box(x0, x1, y0, y1, z, z + th)
        # Lumpy rolls along the long edges so the snow bulges over the rim.
        if "x" in edges:
            for x in (x0, x1):
                y = y0
                while y < y1:
                    seg = min(r.uniform(160, 380), y1 - y)
                    rad = r.uniform(0.55, 1.0) * th
                    xi = x + (rad * 0.45 if x == x0 else -rad * 0.45)
                    self.m.sphere(xi, y + seg / 2, z + th * 0.55, rad, s=(1.25, max(seg / (2 * rad), 1.0), 0.55), phi=5, theta=8)
                    y += seg
        if "y" in edges:
            for y in (y0, y1):
                x = x0
                while x < x1:
                    seg = min(r.uniform(160, 380), x1 - x)
                    rad = r.uniform(0.55, 1.0) * th
                    yi = y + (rad * 0.45 if y == y0 else -rad * 0.45)
                    self.m.sphere(x + seg / 2, yi, z + th * 0.55, rad, s=(max(seg / (2 * rad), 1.0), 1.25, 0.55), phi=5, theta=8)
                    x += seg

    def ring(self, x0, x1, y0, y1, ix0, ix1, iy0, iy1, z, th=12.0):
        """Snow on the frame between an outer rectangle and an inner one (where something stands on the ledge)."""
        self.slab(x0, ix0, y0, y1, z, th, "x")
        self.slab(ix1, x1, y0, y1, z, th, "x")
        self.slab(ix0, ix1, y0, iy0, z, th, "y")
        self.slab(ix0, ix1, iy1, y1, z, th, "y")


def build_gate_snow(wings=True):
    sn = Snow(17)
    for sgn in (-1, 1):                                                               # stylobate treads
        for side in (-1, 1):
            sn.slab(*sorted((sgn * 760, sgn * 700)), *sorted((side * 330, side * 1990)), 50, 10, "")
            sn.slab(*sorted((sgn * 700, sgn * 640)), *sorted((side * 330, side * 1935)), 95, 10, "")
    sn.ring(-652, 652, -ENT_Y - 102, ENT_Y + 102, -600, 600, -1930, 1930, CORN1, 30)  # main cornice
    sn.ring(-628, 628, -1958, 1958, -676, 676, -CENTRE_Y - 28, CENTRE_Y + 28, ATT_TOP + 22, 24)
    for k, yo in enumerate(STEP_OUT):                                                 # a lip of snow on every attic step
        yi = STEP_OUT[k + 1] if k + 1 < len(STEP_OUT) else CENTRE_Y
        for side in (-1, 1):
            for xa, xb in ((-668 + k * 9, -602), (602, 668 - k * 9)):
                sn.slab(xa, xb, *sorted((side * yi, side * yo)), ATT0 + (k + 1) * STEP_H, 9, "")
    sn.ring(-676, 676, -CENTRE_Y - 28, CENTRE_Y + 28, -480, 480, -600, 600, ATT_TOP + 56, 18)          # the attic's flat top
    sn.ring(-500, 500, -620, 620, -420, 320, -560, 560, QUAD_Z, 16)
    for sgn in ((-1, 1) if wings else ()):                                            # wing roofs and cornices
        y0, y1 = sorted((sgn * WING_Y0, sgn * WING_Y1))
        sn.slab(-482, 482, y0, y1, 840, 40, "xy")
        for xa, xb in ((-512, -482), (482, 512)):
            sn.slab(xa, xb, y0, y1, 800, 14, "")
    return sn.m.save("SM_GateSnow", uv_box=200.0, angle=70.0)


def build_quadriga_figure():
    """Victoria in her chariot, as the loading screen's drawing has her: a tall robed figure with raised wings,
    one hand on the staff that carries the oak wreath, the iron cross and the eagle (bronze, slot 0).
    She faces +x and stands on z = 0."""
    q = Mesh()
    # Skinned parts first (see Mesh.tube). The chariot's tub, flaring to its rim.
    q.tube([(0, 0, 28, 84, 62), (0, 0, 60, 118, 84), (0, 0, 112, 134, 96), (0, 0, 150, 140, 100), (0, 0, 160, 132, 94)], n=20)
    # Victoria herself: the Athena Giustiniani (a cast scanned by SMK, public domain), robed and helmeted, a spear in
    # her right hand that serves as the staff. Its tip comes to (20, 75, 559).
    q.add_obj(os.path.join(SMK, "athena_giustiniani.obj"), 460.0 / 128.4, yaw=-90.0, at=(-8, 0, 150), pivot=(29.0, 18.0, 0.0))
    GS.append_torus(q.m, q.opts(0), q.xf(20, 75, 742, pitch=90.0), unreal.GeometryScriptRevolveOptions(), 44, 9, 20, 8,
                    unreal.GeometryScriptPrimitiveOriginMode.CENTER)         # the oak wreath
    for y in (-158, 158):                                                 # wheels: rim, hub and spokes
        q.cyl(-10, y, 80, 80, 12, steps=28, roll=90)
        q.cyl(-10, y + (8 if y > 0 else -8), 80, 16, 14, steps=12, roll=90)
    q.box(-16, -4, -150, 150, 74, 86)                                     # axle
    q.box(90, 330, -7, 7, 88, 100)                                        # the pole between the middle horses
    q.cyl(20, 75, 540, 6.0, 160, steps=10)                                # the staff, carried on above the spear
    q.obox(20, 75, 742, 9, 60, 15)                                        # iron cross, its arms widening to the ends
    q.obox(20, 75, 742, 9, 15, 60)
    for dy, dz, sy, sz in ((26, 0, 9, 26), (-26, 0, 9, 26), (0, 26, 26, 9), (0, -26, 26, 9)):
        q.obox(20, 75 + dy, 742 + dz, 9, sy, sz)
    q.sphere(20, 75, 806, 16, s=(0.9, 0.8, 1.35), phi=8, theta=10)        # eagle: body, head, spread wings
    q.sphere(28, 75, 832, 9, s=(1.3, 0.9, 1.0), phi=6, theta=8)
    eagle = [(0, 0), (20, 30), (55, 52), (88, 58), (80, 40), (60, 30), (62, 14), (40, 10), (36, -8), (14, -6)]
    # Victoria's wings: thin plates cut to a raised wing's outline, the trailing edge scalloped into feathers.
    wing = [(0, 20), (25, 92), (70, 152), (120, 182), (156, 180), (150, 152), (128, 132), (140, 106), (112, 90), (122, 62),
            (94, 44), (102, 14), (76, -2), (82, -36), (58, -50), (62, -86), (40, -98), (40, -135), (20, -150), (8, -60), (0, -20)]
    wing = [(u * 1.18, v * 1.12) for u, v in wing]
    for sgn in (-1, 1):
        for outline, x, y, z, th in ((wing, -62, sgn * 22, 490, 10), (eagle, 16, 75 + sgn * 8, 800, 7)):
            pts = [(sgn * u, v) for u, v in outline]
            if sgn < 0:
                pts = list(reversed(pts))
            # roll 90 then yaw 90: the outline's X runs across (world Y), its Y runs up, and it is extruded along +X.
            GS.append_simple_extrude_polygon(q.m, q.opts(0), unreal.Transform(unreal.Vector(x, y, z),
                                             unreal.Rotator(roll=90.0, pitch=0.0, yaw=90.0), unreal.Vector(1, 1, 1)),
                                             [unreal.Vector2D(u, v) for u, v in pts], th)
    return q.save("SM_QuadrigaFigure", uv_box=120.0, angle=50.0)


HORSE_BUILT_H = 277.0              # height of build_quadriga_horse's horse, to the tips of its ears


def build_quadriga_horse():
    """One of the Quadriga's horses, standing as the loading screen's drawing has them: head high on an arched neck,
    one foreleg lifted (bronze, slot 0). Body, neck, head, legs and tail are skinned over elliptical sections
    (Mesh.tube). It faces +x and stands on z = 0."""
    h = Mesh()
    # Trunk, from the croup to the breast.
    h.tube([(-118, 0, 150, 7, 11), (-112, 0, 152, 24, 31), (-95, 0, 156, 35, 45), (-70, 0, 156, 40, 50), (-40, 0, 152, 39, 47),
            (-10, 0, 148, 38, 45), (20, 0, 148, 39, 47), (48, 0, 152, 40, 51), (68, 0, 156, 35, 49), (84, 0, 158, 26, 41),
            (93, 0, 158, 10, 21)], n=16)
    # Head and neck: the horse of the Marcus Aurelius statue (a cast scanned by SMK, public domain), bridled, its
    # mane cut short. The bust ends at the breast, which is built up round its foot.
    h.add_obj(os.path.join(SMK, "horse_head.obj"), 0.85, yaw=-90.0, at=(92, 0, 277), pivot=(31.0, 47.5, 118.6))
    h.sphere(76, 0, 162, 27, s=(1.0, 1.05, 1.2), phi=10, theta=14)         # the breast, under the foot of the neck
    h.sphere(34, 0, 184, 32, s=(1.1, 0.95, 0.8), phi=8, theta=12)         # withers, closing the bust's back
    # Legs: three standing, the near foreleg lifted with the knee forward.
    fore = [(0, 150, 13, 20), (0, 120, 11, 15), (1, 95, 8.5, 10.5), (2, 76, 7.5, 8.5), (2.5, 68, 8, 9), (2, 60, 6, 6.5),
            (1.5, 30, 5.2, 5.5), (1, 20, 6.5, 7), (4, 10, 6, 6.5), (7, 5, 8.5, 10), (8, 0, 9.5, 11)]
    hind = [(4, 150, 17, 30), (8, 120, 14, 24), (10, 98, 11, 16), (2, 78, 8, 11), (-6, 66, 7.5, 9.5), (-6, 56, 6, 7),
            (-2, 28, 5.4, 6), (-1, 19, 6.8, 7.4), (2, 10, 6.2, 6.8), (5, 5, 8.5, 10), (6, 0, 9.5, 11)]
    lifted = [(0, 150, 13, 20), (6, 128, 11, 15), (18, 112, 8.5, 10.5), (29, 104, 8, 9), (32, 96, 6.5, 7), (29, 76, 5.4, 5.8),
              (25, 64, 6.6, 7), (22, 56, 6.2, 6.6), (19, 50, 8.5, 9.5), (18, 45, 9, 10)]
    for x0, y, leg in ((66, -23, fore), (66, 23, lifted), (-82, -25, hind), (-76, 25, hind)):
        h.tube([(x0 + dx, y, z, rw * 1.2, rd * 1.2) for dx, z, rw, rd in leg], n=10)
    # The tail, carried out and falling.
    h.tube([(-112, 0, 166, 8, 8), (-127, 0, 168, 9.5, 9.5), (-138, 0, 150, 11, 11), (-141, 0, 120, 11, 12), (-137, 0, 90, 8, 9),
            (-133, 0, 68, 2.5, 3.5)], n=8)
    return h.save("SM_QuadrigaHorse", uv_box=120.0, angle=60.0)


def build_lantern():
    """A Berlin double lantern (slot 0 cast iron, slot 1 glowing glass)."""
    l = Mesh()
    l.cyl(0, 0, 0, 26, 22, steps=20)
    l.cone(0, 0, 22, 22, 9, 70, steps=20)
    l.cyl(0, 0, 92, 9, 300, steps=16)
    l.cyl(0, 0, 250, 13, 14, steps=16)
    l.cone(0, 0, 392, 9, 12, 20, steps=16)
    l.box(-6, 6, -70, 70, 410, 422)                                       # cross arm
    for s in (-1, 1):
        l.cyl(0, s * 65, 380, 3, 42, steps=8)
        l.cone(0, s * 65, 422, 8, 15, 12, steps=12)                       # lantern seat
        l.cone(0, s * 65, 434, 13, 21, 52, steps=4, mat=1, yaw=45)        # glass (square, flaring)
        l.cone(0, s * 65, 486, 25, 4, 26, steps=4, yaw=45)                # roof
        l.sphere(0, s * 65, 514, 4, phi=6, theta=8)
    return l.save("SM_Lantern", uv_box=80.0)


TV_TOWER_POS = (104000.0, 15000.0)     # keep in step with TOWER_X, TOWER_Y in build_city.py
TV_TOWER_SCALE = 1.1


def build_tv_tower():
    """The Fernsehturm, in the proportions of the loading screen's drawing (slots: 0 concrete, 1 steel sphere,
    2 lit window band, 3 red antenna sections, 4 red lights, 5 white antenna sections): a slim concrete shaft, two
    rings under the faceted steel sphere with its bands, a ringed drum above it, and a thin mast with two collars."""
    t = Mesh()
    t.cone(0, 0, 0, 1250, 800, 900, steps=48)                             # the foot
    t.cone(0, 0, 900, 800, 560, 18300, steps=48, hsteps=8)                # the shaft
    for z, r0 in ((19050, 690), (19330, 720)):                            # two rings under the sphere
        revolve(t, 0, 0, z, [(560, 0), (r0, 40), (r0, 150), (560, 190)], 0, steps=36)
    t.cyl(0, 0, 19200, 560, 600, steps=36)
    R = 1650.0
    t.sphere(0, 0, 21200, R, mat=1, phi=24, theta=40)
    for z, h in ((21080, 110), (21290, 110)):                             # two rows of windows round the equator
        rr = math.sqrt(max(R * R - (z + h / 2 - 21200) ** 2, 0.0)) + 14
        t.cyl(0, 0, z, rr, h, mat=2, steps=48)
    for dz in (-1150, -700, 760, 1180):                                   # ribs round the sphere
        rr = math.sqrt(max(R * R - dz * dz, 0.0)) + 10
        t.cyl(0, 0, 21200 + dz - 20, rr, 40, mat=1, steps=48)
    # The ringed drum above the sphere, and the neck up to the mast.
    t.cyl(0, 0, 22700, 760, 2150, steps=32)
    z = 22820.0
    while z < 24800:
        t.cyl(0, 0, z, 810, 70, steps=32)
        z += 230.0
    revolve(t, 0, 0, 24850, [(760, 0), (880, 40), (880, 150), (620, 230), (300, 620), (300, 760)], 0, steps=28)
    # The mast: three lengths, each thinner, with a collar where they meet, in red and white.
    tip = 35900.0                                                         # as tall above the sphere as it is drawn
    for (z0, z1, r0) in ((25610.0, 28450.0, 205.0), (28450.0, 30950.0, 150.0), (30950.0, tip, 100.0)):
        n = max(2, int(round((z1 - z0) / 900.0)))
        for i in range(n):
            t.cyl(0, 0, z0 + i * (z1 - z0) / n, r0, (z1 - z0) / n, mat=3 if i % 2 == 0 else 5, steps=12)
    for z in (25480.0, 28350.0, 30850.0):
        revolve(t, 0, 0, z, [(150, 0), (300, 40), (300, 200), (150, 260)], 0, steps=16)
    t.sphere(0, 0, tip + 30, 70, mat=4, phi=6, theta=8)
    for k in range(6):                                                    # red obstruction lights
        a = math.pi * k / 3
        t.sphere(math.cos(a) * 900, math.sin(a) * 900, 25020, 60, mat=4, phi=4, theta=6)
        t.sphere(math.cos(a) * 1180, math.sin(a) * 1180, 22380, 55, mat=4, phi=4, theta=6)
    return t.save("SM_TVTower", uv_box=2000.0)


def grow_branch(segs, base, d, length, radius, depth, r, gen=0):
    """Record the branches of a tree as (base, dir, length, radius, generation) so LODs share one shape."""
    if depth == 0 or radius < 0.7:
        return
    segs.append((base, d, length, radius, gen))
    tip = (base[0] + d[0] * length, base[1] + d[1] * length, base[2] + d[2] * length)
    kids = r.randint(2, 3) if depth > 2 else r.randint(2, 4)
    for k in range(kids):
        spread = math.radians(r.uniform(22, 48))
        az = r.uniform(0, 2 * math.pi)
        # Perpendicular frame around d
        up = (0, 0, 1) if abs(d[2]) < 0.95 else (1, 0, 0)
        ax = (d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0])
        ln = math.sqrt(sum(c * c for c in ax)) or 1
        ax = tuple(c / ln for c in ax)
        ay = (d[1] * ax[2] - d[2] * ax[1], d[2] * ax[0] - d[0] * ax[2], d[0] * ax[1] - d[1] * ax[0])
        nd = tuple(math.cos(spread) * d[i] + math.sin(spread) * (math.cos(az) * ax[i] + math.sin(az) * ay[i]) for i in range(3))
        nd = (nd[0], nd[1], nd[2] + 0.12)  # trees reach up
        n = math.sqrt(sum(c * c for c in nd))
        nd = tuple(c / n for c in nd)
        start_t = r.uniform(0.55, 1.0)
        sb = (base[0] + d[0] * length * start_t, base[1] + d[1] * length * start_t, base[2] + d[2] * length * start_t)
        grow_branch(segs, sb, nd, length * r.uniform(0.62, 0.8), radius * r.uniform(0.55, 0.68), depth - 1, r, gen + 1)
    grow_branch(segs, tip, d, length * 0.7, radius * 0.7, depth - 1, r, gen + 1)


def tree_mesh(segs, max_gen, coarse=False, bulbs=None):
    """bulbs: (min generation, keep fraction, radius) strings warm lights along the twigs (material slot 1)."""
    t = Mesh()
    t.cone(0, 0, -20, 34, 28, 40, steps=8 if coarse else 12)
    br = random.Random(len(segs))
    for base, d, length, radius, gen in segs:
        if bulbs and gen >= bulbs[0] and br.random() < bulbs[1]:
            tip = (base[0] + d[0] * length, base[1] + d[1] * length, base[2] + d[2] * length)
            t.sphere(tip[0], tip[1], tip[2], bulbs[2], mat=1, phi=4, theta=6)
        if gen > max_gen:
            continue
        phi = math.degrees(math.acos(max(-1, min(1, d[2]))))
        psi = math.degrees(math.atan2(d[1], d[0]))
        steps = max(3, int(radius / 2.2) + 3) if not coarse else max(3, int(radius / 4.0) + 3)
        if radius > 4.0:                    # an odd or very low side count makes a limb look offset from the one below
            steps = max(8, steps + steps % 2)
        # Each piece tapers to exactly the radius its continuation starts with (0.7, see grow_branch), and the
        # thicker joints get a ball, so the trunk and limbs run on without a step or a gap where pieces meet.
        t.cone(base[0], base[1], base[2], radius, radius * 0.7, length, steps=steps, pitch=-phi, yaw=psi)
        if radius > 4.0:
            t.sphere(base[0] + d[0] * length, base[1] + d[1] * length, base[2] + d[2] * length, radius * 0.7,
                     phi=5 if coarse else 6, theta=steps)
    return t


def build_tree(i, depth=6, name=None, lights=False):
    """A bare winter tree with three LODs cut from the same branch structure (fewer, coarser twigs further away).
    With lights, strings of warm bulbs hang in the crown, as on Unter den Linden in winter."""
    r = random.Random(400 + i)
    segs = []
    lean = (r.uniform(-0.05, 0.05), r.uniform(-0.05, 0.05), 1.0)
    ln = math.sqrt(sum(v * v for v in lean))
    lean = tuple(v / ln for v in lean)             # a unit vector: the trunk is drawn along the same line its limbs start from
    grow_branch(segs, (0, 0, 0), lean, r.uniform(320, 420), r.uniform(26, 34), depth, r)
    full = tree_mesh(segs, depth, bulbs=(3, 0.5, 7.0) if lights else None)
    mid = tree_mesh(segs, depth - 2, coarse=True, bulbs=(3, 0.3, 11.0) if lights else None)
    low = tree_mesh(segs, max(depth - 4, 2), coarse=True, bulbs=(3, 0.15, 16.0) if lights else None)
    return full.save_lods(name or f"SM_BareTree_{i}", [mid, low], [1.0, 0.4, 0.1], uv_box=150.0, angle=60.0)


def build_person():
    """Someone in a winter coat and beanie, seated, facing +X (slots: 0 coat, 1 beanie, 2 trousers, 3 boots, 4 scarf)."""
    p = Mesh()
    seat = 47.0
    p.capsule(-4, 0, seat + 4, 20, 40, mat=0, pitch=-8, s=(0.92, 1.22, 1))      # torso in the coat
    p.capsule(-1, 0, seat + 61, 12.5, 30, mat=0, roll=90)                      # shoulders
    p.cone(-3, 0, seat - 4, 25, 22, 16, mat=0, steps=24)                       # coat skirt over the seat
    p.capsule(1, 0, seat + 73, 9, 12, mat=4, roll=90, s=(1.15, 1, 1))           # scarf
    p.sphere(2, 0, seat + 91, 10.2, mat=0, s=(1, 0.93, 1.08))                   # head
    p.sphere(1, 0, seat + 95, 11.0, mat=1, s=(1.03, 1.0, 0.97))                 # beanie
    p.cyl(1, 0, seat + 87, 11.4, 5, mat=1, steps=24)                            # beanie rib
    for s_ in (-1, 1):
        p.capsule(10, s_ * 25, seat + 26, 7.2, 24, mat=0, pitch=20)               # upper arms (elbow -> shoulder)
        p.capsule(10, s_ * 21, seat + 26, 6.2, 24, mat=0, pitch=-80, yaw=-s_ * 12)  # forearms toward the knees
        p.capsule(0, s_ * 10.5, seat + 6, 9.2, 34, mat=2, pitch=-90)              # thighs
        p.capsule(46, s_ * 11, 7, 7.4, 33, mat=2)                                 # shins
        p.obox(52, s_ * 11, 5, 28, 11, 10, mat=3)                                 # boots
    return p.save("SM_SeatedFigure", uv_box=60.0, angle=50.0)


def rounded_rect(w, h, r=0.8, n=4):
    """Outline of a w x h rectangle with rounded corners, counter-clockwise, centred on the origin."""
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def plank(g, x, z, length, thick, wide, mat=0, lean=0.0, flat=False):
    """A plank with eased edges lying along Y, centred at (x, 0, z). Upright planks (the backrest) are 'wide' tall
    and lean back by 'lean' degrees; flat ones (the seat) are 'wide' deep."""
    tmp = unreal.DynamicMesh()
    sec = rounded_rect(wide, thick) if flat else rounded_rect(thick, wide)
    GS.append_simple_swept_polygon(tmp, g.opts(mat), unreal.Transform(), [unreal.Vector2D(px, py) for px, py in sec],
                                   [unreal.Vector(0, 0, -length / 2), unreal.Vector(0, 0, length / 2)], False, True, 1.0, 1.0)
    unreal.GeometryScript_Materials.clear_material_i_ds(tmp, mat)
    # Lay it down along Y (roll), then lean it back (pitch).
    unreal.GeometryScript_MeshEdits.append_mesh(g.m, tmp, unreal.Transform(unreal.Vector(x, 0, z),
                                                                           unreal.Rotator(roll=90.0, pitch=lean, yaw=0.0),
                                                                           unreal.Vector(1, 1, 1)))


def build_flake():
    f = Mesh()
    f.sphere(0, 0, 0, 2.6, phi=6, theta=8)
    return f.save("SM_Snowflake", uv_box=10.0, angle=90.0)


# ------------------------------------------------------------------------------------------------------------------
# Level


def spawn(cls, loc=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, label=None, scale=None):
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw))
    if label:
        a.set_actor_label(label)
    if scale:
        a.set_actor_scale3d(unreal.Vector(*scale))
    return a


def place(mesh, mats, loc, yaw=0.0, label=None, scale=None, shadow=True, pitch=0.0, roll=0.0):
    a = spawn(unreal.StaticMeshActor, loc, yaw, pitch, roll, label, scale)
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    for i, m in enumerate(mats):
        if m:
            c.set_material(i, m)
    c.set_cast_shadow(shadow)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return a


def point_light(loc, intensity, radius, color, label=None):
    a = spawn(unreal.PointLight, loc, label=label)
    lc = a.light_component
    lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    lc.set_editor_property("intensity", intensity)
    lc.set_editor_property("attenuation_radius", radius)
    lc.set_editor_property("light_color", unreal.Color(r=color[0], g=color[1], b=color[2], a=255))
    lc.set_editor_property("cast_shadows", False)
    lc.set_editor_property("source_radius", 12.0)
    return a


def spot_light(loc, yaw, pitch, intensity, radius, color, cone=40.0, label=None):
    a = spawn(unreal.SpotLight, loc, yaw, pitch, label=label)
    lc = a.light_component
    lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    lc.set_editor_property("intensity", intensity)
    lc.set_editor_property("attenuation_radius", radius)
    lc.set_editor_property("outer_cone_angle", cone)
    lc.set_editor_property("inner_cone_angle", cone * 0.6)
    lc.set_editor_property("light_color", unreal.Color(r=color[0], g=color[1], b=color[2], a=255))
    lc.set_editor_property("cast_shadows", False)
    return a


def load_textures():
    tex = {}
    for aid in ("snow_01", "snow_02", "snow_03", "snow_05", "snow_floor", "sandstone_blocks_08", "gate_ashlar", "white_stucco_02",
                "seaworn_sandstone_brick", "sandstone_blocks_04", "medieval_blocks_03", "beige_wall_002", "plaster_grey_04",
                "asphalt_snow", "asphalt_02", "granite_tile_04"):
        tex[aid] = {"diff": import_texture(aid, "diff", "color"), "nor_gl": import_texture(aid, "nor_gl", "normal"),
                    "arm": import_texture(aid, "arm", "mask")}
    bench_tex = {"diff": import_texture("painted_wooden_bench", "diff", "color"),
                 "nor_gl": import_texture("painted_wooden_bench", "nor_gl", "normal"),
                 "rough": import_texture("painted_wooden_bench", "rough", "mask")}
    return tex, bench_tex


def make_tower_materials():
    """The Fernsehturm's six materials, in its mesh's slot order. They are M_SolidMist: in the opening view the tower
    stands where the drawing has it, and banks of mist lie across it all along the way."""
    m_solid_intro = make_solid_material("M_SolidMist", intro=True, mist=True)
    # The tower at dusk: pale concrete only faintly lit near its foot, a dark steel sphere catching the sky, a warm
    # band of windows, and the red-and-white antenna. Far away it sinks into the haze.
    # The tower's materials are M_SolidIntro: during the opening view it stands where the drawing has it.
    t_shift, t_scale = op.tower_intro(TV_TOWER_POS, TV_TOWER_SCALE)
    t_scalars = {"IntroScale": t_scale, "IntroX": op.TOWER_SWAP_X, "IntroPull": 1.0, "IntroPullX": op.TOWER_PULL_X,
                 "IntroHaze": 0.5, "CutX": -380.0, "CutZ": op.WING_EAVE - 20.0}
    t_vectors = {"IntroShift": t_shift, "IntroPivot": (TV_TOWER_POS[0], TV_TOWER_POS[1], 0.0)}
    log(f"tower intro shift {t_shift} scale {t_scale:.3f}")
    concrete = mi(m_solid_intro, "MI_TowerConcrete", {"Haze": 0.84, "HazeStart": 20000.0, "Roughness": 0.85, "SnowAmount": 0.0,
                                                "UpLight": 0.35, "UpLightTop": 11000.0},
                  {"Color": (0.5, 0.46, 0.4)})
    # The sphere is dull in this weather: no mirror of the sky on it, only its shape.
    tower_ball = mi(m_solid_intro, "MI_TowerSphere", {"Haze": 0.62, "Roughness": 0.82, "Metallic": 0.1, "SnowAmount": 0.0,
                                                "EmissiveStrength": 0.02}, {"Color": (0.42, 0.44, 0.47), "EmissiveColor": (0.9, 0.85, 0.8)})
    tower_band = mi(m_solid_intro, "MI_TowerBand", {"Haze": 0.25, "Roughness": 0.2, "EmissiveStrength": 4.0, "SnowAmount": 0.0},
                    {"Color": (0.05, 0.05, 0.06), "EmissiveColor": (1.0, 0.8, 0.55)})
    tower_red = mi(m_solid_intro, "MI_TowerRed", {"Haze": 0.72, "Roughness": 0.6, "SnowAmount": 0.0}, {"Color": (0.5, 0.07, 0.05)})
    tower_white = mi(m_solid_intro, "MI_TowerWhite", {"Haze": 0.72, "Roughness": 0.6, "SnowAmount": 0.0}, {"Color": (0.62, 0.62, 0.62)})
    red_light = mi(m_solid_intro, "MI_RedLight", {"EmissiveStrength": 70.0, "SnowAmount": 0.0},
                   {"Color": (1, 0.1, 0.05), "EmissiveColor": (1, 0.08, 0.04)})
    # Mist: a soft veil that comes and goes with height (the cloud banks round the tower do the hiding, see
    # place_tower_clouds); thinner over the lit band so it still glows through.
    for inst, amount in ((concrete, 0.6), (tower_ball, 0.5), (tower_band, 0.35), (tower_red, 0.6), (tower_white, 0.6), (red_light, 0.2)):
        mel.set_material_instance_scalar_parameter_value(inst, "Mist", amount)
    for inst in (concrete, tower_ball, tower_band, tower_red, tower_white, red_light):
        for k, v in t_scalars.items():
            mel.set_material_instance_scalar_parameter_value(inst, k, v)
        for k, v in t_vectors.items():
            mel.set_material_instance_vector_parameter_value(inst, k, unreal.LinearColor(v[0], v[1], v[2], 1.0))
        eal.save_loaded_asset(inst)
    return [concrete, tower_ball, tower_band, tower_red, red_light, tower_white]


def place_tower_clouds():
    """Fog round the Fernsehturm: it stands in it to the waist, its foot nearly gone, its sphere and mast clear.
    The fog is a few very large, very faint balls lying over one another, each drawn only where it faces the eye
    and fading to nothing at its rim (M_Cloud), so there is no edge and no shape, only a thickening of the air. In the opening view the puffs are moved with the tower (the same Intro values as its materials) and
    drawn after the sky screen they stand behind."""
    m = new_material("M_Cloud")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("use_translucency_vertex_fog", False)
    wp = ex(m, unreal.MaterialExpressionWorldPosition, -900, 0)
    cam = ex(m, unreal.MaterialExpressionCameraPositionWS, -900, 100)
    wpo = custom(m, -300, 0, "float k = step(C.x, X);"
                             "float3 Q = P + k * (Sh + (S - 1.0) * (P - Pv));"
                             "float3 Pq = Pv + k * Sh;"
                             "float t = lerp(1.0, saturate((PullX - C.x) / max(Pq.x - C.x, 1.0)), k);"
                             "return C + t * (Q - C) - P;", ["P", "C", "Sh", "S", "Pv", "X", "PullX"],
                 unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(wp, wpo, "P")
    link(cam, wpo, "C")
    link(vector(m, -900, 200, "IntroShift", (0, 0, 0)), wpo, "Sh")
    link(scalar(m, -900, 320, "IntroScale", 1.0), wpo, "S")
    link(vector(m, -900, 400, "IntroPivot", (0, 0, 0)), wpo, "Pv")
    link(scalar(m, -900, 520, "IntroX", -1.0e9), wpo, "X")
    link(scalar(m, -900, 600, "IntroPullX", 0.0), wpo, "PullX")
    out(wpo, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    soft = custom(m, -300, 500, "float f = saturate(dot(normalize(N), normalize(V))); return K * f * f * f;", ["N", "V", "K"])
    link(ex(m, unreal.MaterialExpressionVertexNormalWS, -900, 700), soft, "N")
    link(ex(m, unreal.MaterialExpressionCameraVectorWS, -900, 800), soft, "V")
    link(scalar(m, -900, 900, "Opacity", 0.8), soft, "K")
    out(soft, unreal.MaterialProperty.MP_OPACITY)
    # Fog is the sky's own colour at the horizon with only a breath of light in it, so it melts into the sky
    # instead of standing in front of it as a cloud does. The pawn sets both colours, and darkens them at night.
    tint = custom(m, -300, 1000, "return lerp(Hc, Mc, 0.22);", ["Hc", "Mc"], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    link(vector(m, -900, 1000, "HazeColor", (0.27, 0.35, 0.47)), tint, "Hc")
    link(vector(m, -900, 1120, "MistColor", (0.31, 0.39, 0.51)), tint, "Mc")
    out(tint, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    compile_save(m)
    t_shift, t_scale = op.tower_intro(TV_TOWER_POS, TV_TOWER_SCALE)
    inst = mi(m, "MI_TowerCloud", {"IntroScale": t_scale, "IntroX": op.TOWER_SWAP_X, "IntroPullX": op.TOWER_PULL_X, "Opacity": 0.2},
              {"IntroShift": t_shift, "IntroPivot": (TV_TOWER_POS[0], TV_TOWER_POS[1], 0.0)})
    ball = unreal.load_asset("/Engine/BasicShapes/Sphere")
    r = random.Random(23)
    n = 0
    # (height, how far it reaches, how deep it is, veils): fog lying round the foot of the tower and thinning up
    # the shaft, and a fainter veil below the sphere; the sphere and the mast stand clear of it. Each veil is very
    # large and very faint, and they lie over one another, so there is no shape to be seen in it, only a thickening.
    for z, reach, thick, count in ((5200.0, 9000.0, 11000.0, 8), (15500.0, 6500.0, 7000.0, 4)):
        for i in range(count):
            a = r.uniform(0.0, 2.0 * math.pi)
            d = r.uniform(0.0, 0.15) * reach if i < 3 else r.uniform(0.25, 1.0) * reach
            w = reach * r.uniform(1.5, 2.4)
            loc = (TV_TOWER_POS[0] + d * math.cos(a) * 0.5, TV_TOWER_POS[1] + d * math.sin(a), z + r.uniform(-0.25, 0.25) * thick)
            puff = place(ball, [inst], loc, yaw=r.uniform(0, 180), label=f"TowerCloud_{n}", shadow=False,
                         scale=(w / 100.0, w * r.uniform(0.85, 1.2) / 100.0, thick * r.uniform(0.9, 1.3) / 100.0))
            puff.tags = ["Tower"]                                        # the pawn darkens it with the night
            comp = puff.static_mesh_component
            comp.set_editor_property("bounds_scale", 8.0)
            comp.set_editor_property("translucency_sort_priority", 20)
            n += 1


def setup_materials(tex, bench_tex):
    """Every material the gate scene uses; returned as a dict of name -> asset."""
    m_surface = make_surface_material(tex["sandstone_blocks_08"]["diff"], tex["sandstone_blocks_08"]["nor_gl"],
                                      tex["sandstone_blocks_08"]["arm"])
    m_ground = make_ground_material(tex["snow_01"], tex["snow_02"])
    m_solid = make_solid_material()
    m_solid_intro = make_solid_material("M_SolidIntro", intro=True)
    m_sky = make_sky_material()
    m_sky_screen = make_sky_material("M_SkyScreen", screen=True)
    m_flake = make_snowflake_material()

    # Weathered grey-beige sandstone: soot at the base, rain streaks, blotches (see M_Surface).
    # Dressed sandstone ashlar (Poly Haven seaworn_sandstone_brick, 1.69 m square, shown at 3.4 m so the courses are
    # about half a metre) in the pale warm grey of the gate's Elbe sandstone; the meshes are box-mapped at 4 m.
    def tset(aid):
        return {"BaseTex": tex[aid]["diff"], "NormalTex": tex[aid]["nor_gl"], "RoughTex": tex[aid]["arm"]}
    # sandstone_blocks_04 (3 m square) is dressed ashlar with faint joints, about 65 cm courses: the gate's own stone.
    stone = mi(m_surface, "MI_GateStone", {"UVScale": 400.0 / 300.0, "SnowAmount": 1.0, "SnowFrom": 0.5,
                                           "Grime": 0.8, "GrimeHeight": 700.0, "NormalStrength": 1.3, "Streaks": 0.7,
                                           "RoughMul": 1.0},
               {"Tint": (0.7, 0.86, 1.08)}, textures=tset("sandstone_blocks_04"))
    stone_dark = mi(m_surface, "MI_GateStoneDark", {"UVScale": 400.0 / 300.0, "SnowAmount": 0.0, "Grime": 0.8,
                                                    "GrimeHeight": 700.0, "Streaks": 0.3},
                    {"Tint": (0.22, 0.29, 0.42)}, textures=tset("sandstone_blocks_04"))
    # The gate's own recesses and shadow lines are darker still: seen from the bench they are a pixel wide, and
    # under the floodlights anything paler washes out.
    stone_line = mi(m_surface, "MI_GateStoneLine", {"UVScale": 400.0 / 300.0, "SnowAmount": 0.0, "Grime": 0.8,
                                                     "GrimeHeight": 700.0, "Streaks": 0.3},
                    {"Tint": (0.08, 0.1, 0.15)}, textures=tset("sandstone_blocks_04"))
    # The same stone a tone down, for sunk fields that should read as shaded rather than black.
    stone_shade = mi(m_surface, "MI_GateStoneShade", {"UVScale": 400.0 / 300.0, "SnowAmount": 0.0, "Grime": 0.8,
                                                      "GrimeHeight": 700.0, "Streaks": 0.3},
                     {"Tint": (0.4, 0.5, 0.66)}, textures=tset("sandstone_blocks_04"))
    # Column drums and mouldings: the same stone without joints (sandstone_blocks_04, 3 m square).
    column_stone = mi(m_surface, "MI_GateColumn", {"UVScale": 400.0 / 300.0, "SnowAmount": 1.0, "SnowFrom": 0.55, "Grime": 0.8,
                                                   "GrimeHeight": 700.0, "NormalStrength": 1.0, "Streaks": 0.7, "RoughMul": 1.0},
                      {"Tint": (0.64, 0.85, 1.2)}, textures=tset("sandstone_blocks_04"))
    m_cover = make_snow_cover_material(tex["granite_tile_04"], tex["snow_02"])

    def cover(name, pave, snow_aid, scalars, pave_tint=(1, 1, 1), snow_tint=(2.0, 2.05, 2.15)):
        t = {"PaveTex": tex[pave]["diff"], "PaveNormal": tex[pave]["nor_gl"], "PaveARM": tex[pave]["arm"],
             "SnowTex": tex[snow_aid]["diff"], "SnowNormal": tex[snow_aid]["nor_gl"], "SnowARM": tex[snow_aid]["arm"]}
        return mi(m_cover, name, scalars, {"PaveTint": pave_tint, "SnowTint": snow_tint}, textures=t)
    # Open snow: smooth fresh snow (snow_02, 2 m) over trampled snow (snow_03) in patches, with footprints and drifts.
    ground = cover("MI_GroundSnow", "snow_03", "snow_02", {"PaveTile": 260.0, "SnowTile": 230.0, "Cover": 0.62, "Trample": 0.35,
                                                           "Drifts": 1.0, "Sparkle": 1.6, "PaveNormalStrength": 0.7,
                                                           "SnowNormalStrength": 0.6},
                   pave_tint=(1.55, 1.62, 1.75))
    # Tyre tracks across the square: mostly trampled snow.
    tracks = cover("MI_GroundTracks", "snow_03", "snow_02", {"PaveTile": 200.0, "SnowTile": 230.0, "Cover": 0.2},
                   pave_tint=(1.05, 1.1, 1.2))
    # Roads: slush (asphalt_snow, 2 m) over wet dark asphalt (asphalt_02, 3 m), worn to the asphalt in the tyre tracks.
    slush = cover("MI_RoadSlush", "asphalt_02", "asphalt_snow", {"PaveTile": 300.0, "SnowTile": 200.0, "Cover": 0.6, "Tracks": 1.0,
                                                                 "LaneW": 350.0, "Wet": 1.0, "SnowNormalStrength": 1.0},
                  pave_tint=(0.8, 0.8, 0.82), snow_tint=(1.25, 1.3, 1.4))
    # Pavements and the square past the gate: granite slabs (granite_tile_04, 2 m) under patchy, trodden snow.
    walk = cover("MI_SidewalkSnow", "granite_tile_04", "snow_02", {"PaveTile": 200.0, "SnowTile": 230.0, "Cover": 0.62,
                                                                   "JointSnow": 0.9, "Wet": 0.35, "Trample": 0.6, "Drifts": 0.3},
                 pave_tint=(0.72, 0.78, 0.9))
    square = cover("MI_SquareSnow", "granite_tile_04", "snow_02", {"PaveTile": 200.0, "SnowTile": 230.0, "Cover": 0.8,
                                                                   "JointSnow": 0.9, "Wet": 0.3, "Trample": 0.5, "Drifts": 0.6,
                                                                   "Sparkle": 1.0},
                   pave_tint=(0.72, 0.78, 0.9))
    # Verdigris bronze, rough enough to read in the dim light rather than mirror the dark sky.
    bronze = mi(m_solid, "MI_Bronze", {"Roughness": 0.55, "Metallic": 0.3, "SnowAmount": 1.0, "SnowFrom": 0.55},
                {"Color": (0.13, 0.25, 0.215)})
    iron = mi(m_solid, "MI_CastIron", {"Roughness": 0.45, "Metallic": 0.6, "SnowAmount": 1.0, "SnowFrom": 0.6},
              {"Color": (0.035, 0.04, 0.045)})
    glass = mi(m_solid, "MI_LanternGlass", {"Roughness": 0.2, "EmissiveStrength": 32.0, "SnowAmount": 0.0},
               {"Color": (1.0, 0.8, 0.55), "EmissiveColor": (1.0, 0.68, 0.36)})
    bark = mi(m_solid, "MI_Bark", {"Roughness": 0.9, "SnowAmount": 1.0, "SnowFrom": 0.35}, {"Color": (0.05, 0.045, 0.045)})
    coat = mi(m_solid, "MI_Coat", {"Roughness": 0.85, "SnowAmount": 0.85, "SnowFrom": 0.6}, {"Color": (0.025, 0.03, 0.045)})
    beanie = mi(m_solid, "MI_Beanie", {"Roughness": 0.95, "SnowAmount": 0.7, "SnowFrom": 0.7}, {"Color": (0.03, 0.032, 0.036)})
    jeans = mi(m_solid, "MI_Jeans", {"Roughness": 0.85, "SnowAmount": 0.0}, {"Color": (0.035, 0.05, 0.085)})
    boots = mi(m_solid, "MI_Boots", {"Roughness": 0.55, "SnowAmount": 0.5}, {"Color": (0.09, 0.055, 0.035)})
    scarf = mi(m_solid, "MI_Scarf", {"Roughness": 0.95, "SnowAmount": 0.0}, {"Color": (0.05, 0.05, 0.055)})
    concrete, tower_ball, tower_band, tower_red, red_light, tower_white = make_tower_materials()
    far_glow = mi(m_solid, "MI_FarLamp", {"EmissiveStrength": 22.0, "SnowAmount": 0.0},
                  {"Color": (1, 0.7, 0.4), "EmissiveColor": (1.0, 0.62, 0.3)})
    bench_mat = mi(m_surface, "MI_Bench", {"UVScale": 1.0, "SnowAmount": 1.0, "SnowFrom": 0.75},
                   textures={"BaseTex": bench_tex["diff"], "NormalTex": bench_tex["nor_gl"], "RoughTex": bench_tex["rough"]})

    kerb = mi(m_solid, "MI_Kerb", {"Roughness": 0.8, "SnowAmount": 1.0, "SnowFrom": 0.6}, {"Color": (0.07, 0.07, 0.075)})
    # Snow lying on ledges and in drifts: the fresh-snow texture, bright and slightly blue.
    snow_pile = mi(m_surface, "MI_SnowPile", {"SnowAmount": 0.0, "Grime": 1.0, "Streaks": 0.0, "NormalStrength": 1.0,
                                              "RoughMul": 0.8},
                   {"Tint": (1.08, 1.1, 1.16)},
                   textures={"BaseTex": tex["snow_02"]["diff"], "NormalTex": tex["snow_02"]["nor_gl"], "RoughTex": tex["snow_02"]["arm"]})
    return dict(locals())


def place_quadriga(sm_figure, horse, bronze, gate_sz=1.0, figure=1.55, horse_h=600.0):
    """Victoria and the four horses on the gate's plinth, all facing the square; the outer pair of horses is turned
    a little outward, as drawn, and the chariot stands behind them. gate_sz is the gate's own height scale."""
    top = QUAD_Z * gate_sz
    k = horse_h / 620.0                     # the group was laid out for horses 6.2 m tall: it keeps its spacing at any size
    place(sm_figure, [bronze], (40 * k, 0, top), yaw=180.0, label="Victoria", scale=(figure, figure, figure))
    hscale = horse_h / HORSE_BUILT_H
    for i, (y, splay) in enumerate(((-440, -24.0), (-175, -9.0), (175, 9.0), (440, 24.0))):
        place(horse, [bronze], ((-330 - abs(y) * 0.12) * k, y * k, top), yaw=180.0 + splay, label=f"QuadrigaHorse_{i}",
              scale=(hscale, hscale, hscale))


def place_snowfall(sm_flake, m_flake):
    """Snow around the camera, carried steadily across the view on the wind, in six layers: flakes far off; the body
    of the snowfall; fine specks; a few flakes right at the lens, large and soft, out of focus; a breeze of tiny
    specks blown almost level; and spindrift running along the ground. All but those use a ball of a few triangles: at their size nothing more
    can be seen."""
    low = Mesh()
    low.sphere(0, 0, 0, 2.6, phi=4, theta=6)
    sm_low = low.save("SM_SnowflakeLow", uv_box=10.0, angle=90.0)
    wind = (0.3, 0.95, 0.0)                 # across the avenue, so it crosses the view
    # Every flake counted here is drawn (none is culled), so the counts are modest. The coarse ball is only good
    # small: those layers are not drawn close to the eye, where their corners would show.
    layers = (("SnowFar", sm_flake, {"FallSpeed": 120.0, "WindStrength": 115.0, "Gust": 0.18, "Turbulence": 14.0, "Opacity": 0.8,
                                   "Streak": 0.27, "Soft": 2.0, "FadeFar": 9000.0, "NearStart": 500.0, "NearRange": 700.0}, 2240,
               (1.1, 2.3), (9000, 9000, 3800), (1.45, 1.52, 1.68)),
              ("SnowSoft", sm_flake, {"FallSpeed": 105.0, "WindStrength": 100.0, "Gust": 0.18, "Turbulence": 10.0, "Opacity": 0.9,
                                      "Streak": 0.30, "Soft": 2.0, "FadeFar": 3000.0, "NearStart": 60.0, "NearRange": 200.0}, 1260,
               (0.4, 0.85), (2400, 2400, 1500), (1.6, 1.68, 1.86)),
              ("SnowFine", sm_low, {"FallSpeed": 90.0, "WindStrength": 110.0, "Gust": 0.25, "Turbulence": 12.0, "Opacity": 0.9,
                                    "Streak": 0.36, "Soft": 1.6, "FadeFar": 2200.0, "NearStart": 180.0, "NearRange": 300.0}, 2520,
               (0.2, 0.42), (1800, 1800, 1100), (1.6, 1.68, 1.86)),
              ("SnowNear", sm_flake, {"FallSpeed": 100.0, "WindStrength": 100.0, "Gust": 0.18, "Turbulence": 6.0, "Opacity": 0.35,
                                      "Streak": 0.30, "Soft": 2.0, "FadeFar": 1.0e6, "NearStart": 40.0, "NearRange": 120.0}, 25,
               (0.45, 0.9), (700, 700, 500), (1.4, 1.47, 1.6)),
              # The breeze: tiny specks that barely fall, carried almost level in gusts and eddies.
              ("SnowBreeze", sm_low, {"FallSpeed": 22.0, "WindStrength": 190.0, "Gust": 0.9, "Turbulence": 55.0, "Opacity": 0.85,
                                      "Streak": 0.21, "Soft": 1.4, "FadeFar": 1800.0, "NearStart": 110.0, "NearRange": 220.0}, 3000,
               (0.13, 0.24), (1600, 1600, 900), (1.6, 1.68, 1.86)),
              # Spindrift: snow the wind lifts off the ground and runs along it in long streaks, ankle high.
              ("SnowDrift", sm_low, {"FallSpeed": 5.0, "WindStrength": 430.0, "Gust": 1.4, "Turbulence": 10.0, "Opacity": 0.6,
                                     "Streak": 1.0, "StreakMax": 4.0, "Soft": 1.3, "FadeFar": 2600.0, "NearStart": 120.0, "NearRange": 260.0,
                                     "Ground": 1.0, "GroundZ": 3.0}, 2600,
               (0.14, 0.26), (2800, 2800, 48), (1.55, 1.63, 1.8)))
    if eal.does_asset_exist(f"{ROOT}/Materials/MI_SnowDust"):
        eal.delete_asset(f"{ROOT}/Materials/MI_SnowDust")
    for label, mesh, scalars, count, scale, box, glow in layers:
        mat = mi(m_flake, "MI_" + label, scalars, {"Box": box, "WindDir": wind, "Glow": glow})
        sf = spawn(unreal.Snowfall, (0, 0, 0), label=label)
        sf.set_editor_property("flake_mesh", mesh)
        sf.set_editor_property("flake_material", mat)
        sf.set_editor_property("count", count)
        sf.set_editor_property("box_size", unreal.Vector(*box))
        sf.set_editor_property("flake_scale", unreal.Vector2D(*scale))


def setup_sky(hdri, m_sky, fog_density=FOG_DENSITY):
    # Sky, fog and light: blue hour, overcast, snowing.
    sky = place(unreal.load_asset("/Engine/BasicShapes/Sphere"), [m_sky], (0, 0, 0), label="SkyDome", shadow=False,
                scale=(5000, 5000, 5000))
    sky.tags = ["SkyDome"]                  # the pawn darkens it toward night (AJourneyPawn::UpdateNight)
    moon = spawn(unreal.DirectionalLight, (0, 0, 3000), yaw=25.0, pitch=-28.0, label="BlueHourKey")
    lc = moon.light_component
    lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", 1.6)
    lc.set_editor_property("light_color", unreal.Color(r=135, g=170, b=225, a=255))
    lc.set_editor_property("dynamic_shadow_distance_movable_light", 15000.0)
    lc.set_editor_property("dynamic_shadow_cascades", 4)
    skyl = spawn(unreal.SkyLight, (0, 0, 2000), label="SkyLight")
    sc = skyl.light_component
    sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", hdri)
    sc.set_editor_property("intensity", 1.75)
    # Snow in shadow should read blue: the HDRI's warm horizon turned shadows pink, so the sky light is bluer and
    # the cubemap is desaturated (below).
    sc.set_editor_property("light_color", unreal.Color(r=110, g=135, b=205, a=255))
    try:
        hdri.set_editor_property("adjust_saturation", 0.35)
        eal.save_loaded_asset(hdri)
    except Exception as e:
        log(f"hdri saturation: {e}")
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, FOG_HEIGHT), label="WinterFog")
    fc = fog.component
    fc.set_editor_property("fog_density", fog_density)
    fc.set_editor_property("fog_height_falloff", FOG_FALLOFF)
    fc.set_editor_property("fog_max_opacity", FOG_MAX)
    fc.set_editor_property("start_distance", FOG_START)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(*FOG_COLOR, 1.0))
    pp = spawn(unreal.PostProcessVolume, label="Grade")
    pp.set_editor_property("unbound", True)
    s = pp.settings
    for prop, val in (("override_auto_exposure_method", True), ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                      ("override_auto_exposure_bias", True), ("auto_exposure_bias", 0.7),
                      ("override_auto_exposure_apply_physical_camera_exposure", True),
                      ("auto_exposure_apply_physical_camera_exposure", False),
                      ("override_bloom_intensity", True), ("bloom_intensity", 1.2),
                      ("override_bloom_threshold", True), ("bloom_threshold", 1.0),
                      ("override_vignette_intensity", True), ("vignette_intensity", 0.45),
                      ("override_color_saturation", True), ("color_saturation", unreal.Vector4(0.82, 0.88, 0.95, 1.0)),
                      ("override_color_contrast", True), ("color_contrast", unreal.Vector4(1.06, 1.06, 1.06, 1.0)),
                      ("override_color_gain_shadows", True), ("color_gain_shadows", unreal.Vector4(0.92, 0.97, 1.1, 1.0)),
                      ("override_film_grain_intensity", True), ("film_grain_intensity", 0.15),
                      ("override_color_gain", True), ("color_gain", unreal.Vector4(0.9, 0.95, 1.08, 1.0))):
        try:
            s.set_editor_property(prop, val)
        except Exception as e:
            log(f"post process {prop}: {e}")
    pp.set_editor_property("settings", s)


def find_idle(avatar):
    """The standing Idle clip imported with the avatar's rig (the walk at the gate is laid over it in code)."""
    folder = avatar.get_path_name().rsplit("/", 1)[0]
    for pth in eal.list_assets(folder, recursive=True):
        a = unreal.load_asset(pth)
        if isinstance(a, unreal.AnimSequence) and a.get_name().lower().endswith("idle"):
            return a
    log("no Idle clip beside the avatar")
    return None


def find_standing():
    """The avatar as he walks and stands: the rig without the beanie (v2). The seated figure keeps his (v4)."""
    folder = f"{ROOT}/Models/KhizerRig/KhizerWinterRigged_v2"
    if not eal.does_directory_exist(folder):
        import_file(os.path.join(PROJECT, "SourceArt", "avatar", "KhizerWinterRigged_v2.glb"), f"{ROOT}/Models/KhizerRig")
    for pth in eal.list_assets(folder, recursive=True):
        a = unreal.load_asset(pth)
        if isinstance(a, unreal.SkeletalMesh):
            return a
    log("no standing avatar (KhizerWinterRigged_v2)")
    return None


def main():
    log("build start")
    # --- textures and models
    tex, bench_tex = load_textures()
    hdri = import_file(os.path.join(ART, "winter_evening", "winter_evening_2k.hdr"), f"{ROOT}/Textures", "T_WinterEvening")[0]
    log(f"hdri class {hdri.get_class().get_name()}")
    # Khizer's rigged avatar (from the avatar pack) with winter clothes skinned on in Blender, and its six clips.
    rig_dir = f"{ROOT}/Models/KhizerRig"
    # v4 is v2 wearing a beanie (Tools/blender_add_beanie.py). A rig that is already imported is never imported again,
    # so a changed avatar needs a new name; the assets of the older ones stay beside it, unused.
    rig_name = "KhizerWinterRigged_v4"
    rig_src = os.path.join(PROJECT, "SourceArt", "avatar", rig_name + ".glb")
    have = [p for p in eal.list_assets(rig_dir, recursive=True)] if eal.does_directory_exist(rig_dir) else []
    if not any(rig_name in p for p in have):
        import_file(rig_src, rig_dir)  # re-importing over an existing skeleton crashes; set FORCE_AVATAR to refresh
    avatar, sitting = None, None
    for pth in eal.list_assets(rig_dir, recursive=True):
        if rig_name not in pth:
            continue
        a = unreal.load_asset(pth)
        if isinstance(a, unreal.SkeletalMesh) and avatar is None:
            avatar = a
        if isinstance(a, unreal.AnimSequence) and "sitting" in a.get_name().lower():
            sitting = a
    log(f"avatar {avatar.get_path_name() if avatar else None} sitting={sitting.get_path_name() if sitting else None} "
        f"slots={[str(m.material_slot_name) for m in avatar.materials] if avatar else []}")
    horse = build_quadriga_horse()

    # --- materials (shared with the model lab)
    globals().update(setup_materials(tex, bench_tex))

    # --- meshes
    sm_gate = build_gate(wings=False)
    sm_figure = build_quadriga_figure()
    sm_lantern = build_lantern()
    sm_tower = build_tv_tower()
    sm_trees = [build_tree(i) for i in range(4)]
    sm_hero_trees = [build_tree(10 + i, depth=7, name=f"SM_BareTreeHero_{i}") for i in range(3)]
    sm_person = build_person()
    sm_flake = build_flake()

    # --- level
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    # The gate, a little squatter than modelled, as the loading screen's drawing has it (see build_opening).
    sz = op.GATE_SZ
    place(build_gate_snow(wings=False), [snow_pile], (0, 0, 0), label="GateSnow", scale=(1, 1, sz))
    place(sm_gate, [stone, stone_line, column_stone, stone_shade], (0, 0, 0), label="BrandenburgerTor", scale=(1, 1, sz))
    place_quadriga(sm_figure, horse, bronze, gate_sz=sz, figure=op.QUADRIGA_FIGURE, horse_h=op.QUADRIGA_HORSE)
    tower = place(sm_tower, [concrete, tower_ball, tower_band, tower_red, red_light, tower_white], (*TV_TOWER_POS, 0),
                  label="Fernsehturm", shadow=False, scale=(TV_TOWER_SCALE,) * 3)
    # In the opening view its material stands it well away from here (M_SolidIntro): keep it from being culled.
    tower.static_mesh_component.set_editor_property("bounds_scale", 8.0)
    tower.tags = ["Tower"]
    place_tower_clouds()

    # The opening view west of the gate: wings, paths, bench, lanterns and trees, placed from the drawing.
    import build_city as bc_
    op.place_scene(bc_.Ctx(globals(), locals()), sm_trees, sm_hero_trees)

    # Khizer on the bench, playing the Sitting clip on a loop, as it is.
    av = spawn(unreal.SkeletalMeshActor, (BENCH_X + AVATAR_X, BENCH_Y + AVATAR_Y, AVATAR_Z), yaw=AVATAR_YAW, label="Khizer",
               scale=(op.AVATAR_SCALE,) * 3)
    sk = av.skeletal_mesh_component
    sk.set_skeletal_mesh_asset(avatar)
    for i, sm in enumerate(avatar.materials):
        n = str(sm.material_slot_name).lower()
        # His beanie keeps the beige knit it was imported with (Tools/blender_add_beanie.py), not the scene's MI_Beanie.
        m = coat if "coat" in n else scarf if "scarf" in n else None
        if m:
            sk.set_material(i, m)
    sk.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    pd = unreal.SingleAnimationPlayData()
    pd.set_editor_property("anim_to_play", sitting)
    pd.set_editor_property("saved_looping", True)
    pd.set_editor_property("saved_playing", True)
    sk.set_editor_property("animation_data", pd)
    sk.set_editor_property("bounds_scale", 2.0)

    # Light inside the wings' porches and on the gate.
    for s in (-1, 1):
        yw = s * (op.WING_IN + op.WING_OUT) / 2
        point_light((op.WING_X0 + 260, yw, 520), 46.0, 1200.0, (255, 176, 110), label="WingLight")
        # each wing's front washed from the ground before it, and a lamp down its colonnade
        spot_light((op.WING_X0 - 620, yw, 30), 0.0, 38.0, 300.0, 2600.0, (255, 214, 176), 46.0, "WingWash")
        point_light((op.WING_X0 + 1100, s * (op.WING_IN + 250), 560), 26.0, 1000.0, (255, 176, 110), label="WingSideLight")
        point_light((-380, s * 1460, 1100 * sz), 60.0, 1400.0, (255, 182, 120), label="PassageLight")
    # The gate floodlit warm against the blue hour: a row of floods close before the columns, and two farther out
    # that reach the entablature, the attic and the Quadriga.
    for y in (-1500, -900, -300, 300, 900, 1500):
        spot_light((-1750, y, 30), 0.0, 52.0, 450.0, 4600.0, (255, 190, 128), 48.0, "GateFlood")
    for y, yaw in ((-750, 6.0), (750, -6.0)):
        spot_light((-3200, y, 30), yaw, 38.0, 1450.0, 7500.0, (255, 198, 140), 18.0, "AtticFlood")

    # The city east of the gate, all the way to Alexanderplatz.
    import build_street
    build_street.build(globals(), locals())
    op.place_church(bc_.Ctx(globals(), locals()), bc_)

    place_snowfall(sm_flake, m_flake)

    setup_sky(hdri, m_sky)

    # The scroll camera, what is shown on the way, and Khizer walking in at the gate: see build_journey.py.
    import build_journey
    standing = find_standing() or avatar
    build_journey.setup(bc_.Ctx(globals(), locals()), av, standing, find_idle(standing))

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ok = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH)
    log(f"build done, saved={ok}")


# The model lab (build_model_lab.py) imports this file for its builders without building the level.
if os.environ.get("GATE_LAB") != "1":
    main()
