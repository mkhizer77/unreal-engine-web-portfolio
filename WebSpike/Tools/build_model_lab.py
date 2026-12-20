"""
Model lab: every hero model on its own, under the scene's blue-hour light, for reviewing models and textures before
they go into the journey. Builds /Game/Lab/ModelLab and writes the review camera poses to Saved/Lab/poses.txt.

  UnrealEditor-Cmd WebSpike.uproject -run=pythonscript -script=Tools/build_model_lab.py
  UnrealEditor WebSpike.uproject /Game/Lab/ModelLab -game -featureleveles31 -LabPoses="$(cat Saved/Lab/poses.txt)"
      -JourneyShotDir=/some/dir

LAB_ONLY=gate,dom,altbau,... limits which models get built and shot (the default is all of them).
"""
import math
import os
import sys

os.environ["GATE_LAB"] = "1"
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

import unreal  # noqa: E402

import build_buildings as BT  # noqa: E402
import build_city as C  # noqa: E402
import build_gate_scene as G  # noqa: E402

LAB_MAP = "/Game/Lab/ModelLab"
ONLY = [s for s in os.environ.get("LAB_ONLY", "").split(",") if s]
HEIGHTS = {"altbau": 2750, "erker": 2550, "palais": 2150, "hotel": 2950, "platte": 3500, "tower": 6300, "behrens": 3200}


def want(name):
    return not ONLY or name in ONLY


def pose(target, dist, yaw, pitch, fov):
    """Camera looking at target from dist away, along yaw/pitch (degrees), as the -LabPoses token."""
    y, p = math.radians(yaw), math.radians(pitch)
    d = (math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p))
    x, yy, z = (target[0] - d[0] * dist, target[1] - d[1] * dist, target[2] + d[2] * dist)
    # pitch down toward the target
    return f"{x:.0f}_{yy:.0f}_{z:.0f}_{-pitch:.1f}_{yaw:.1f}_{fov:.0f}"


def main():
    G.log("lab start")
    tex, bench_tex = G.load_textures()
    M = G.setup_materials(tex, bench_tex)
    gl = dict(vars(G))
    gl.update(M)
    c = C.Ctx(gl, {"tex": tex})
    C.add_extrude_x(G.Mesh)
    CM = C.city_materials(c)
    hdri = G.import_file(os.path.join(G.ART, "winter_evening", "winter_evening_2k.hdr"), f"{G.ROOT}/Textures", "T_WinterEvening")[0]

    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    G.setup_sky(hdri, M["m_sky"], fog_density=0.02)
    ground = G.Mesh()
    ground.box(-30000, 120000, -40000, 40000, -30, 0)
    G.place(ground.save("SM_LabGround", uv_box=500.0), [M["ground"]], (0, 0, 0), label="LabGround", shadow=False)
    poses = []

    # The Brandenburger Tor with its snow and the Quadriga, at the origin as in the scene.
    if want("gate"):
        G.place(G.build_gate(), [M["stone"], M["stone_dark"], M["column_stone"], M["stone_shade"]], (0, 0, 0), label="Gate")
        G.place(G.build_gate_snow(), [M["snow_pile"]], (0, 0, 0), label="GateSnow")
        G.place_quadriga(G.build_quadriga_figure(), G.import_fbx("horse_statue_01"), M["bronze"])
        for s in (-1, 1):
            G.spot_light((-1700, s * 1300, 40), -18.0 * s, 30.0, 1100.0, 5000.0, (235, 215, 195), 34.0, "GateWash")
            G.point_light((-380, s * 1460, 1100), 60.0, 1400.0, (255, 182, 120), label="PassageLight")
        poses += [("gate_bench", pose((0, 0, 1300), 12000, 0, 5.5, 62)),
                  ("gate_approach", pose((0, 0, 1500), 4200, 0, 8, 62)),
                  ("gate_front", pose((0, 0, 1500), 7600, 0, 4, 50)),
                  ("gate_three_quarter", pose((0, 0, 1500), 8000, 32, 6, 50)),
                  ("gate_entablature", pose((-560, 900, 1950), 1900, 22, 10, 45)),
                  ("gate_quadriga", pose((0, 0, 2950), 2400, 8, 12, 45)),
                  ("gate_wing", pose((-500, 2900, 450), 1700, 38, 8, 50)),
                  ("snow_close", pose((-3500, 600, 0), 650, 10, 35, 60)),
                  ("snow_square", pose((-5500, 0, 300), 6000, 0, 4, 62))]

    # The photogrammetry scan of the gate (CyArk / Open Heritage 3D via 3dfovea, CC BY-NC-SA 4.0), beside ours for
    # comparison: scaled to our gate's height and centred at y = SCAN_Y.
    if want("scan"):
        glb = os.path.join(G.PROJECT, "SourceArt", "scans", "brandenburg_gate_3dfovea", "brandenburg_gate.glb")
        folder = "/Game/Lab/Scans/BrandenburgGate"
        if not unreal.EditorAssetLibrary.does_directory_exist(folder) or os.environ.get("LAB_REIMPORT") == "1":
            G.import_file(glb, folder)
        meshes = [unreal.load_asset(a) for a in unreal.EditorAssetLibrary.list_assets(folder, recursive=True)]
        meshes = [m for m in meshes if isinstance(m, unreal.StaticMesh)]
        acts = [G.place(m, [], (0, 0, 0), label=f"Scan_{i}") for i, m in enumerate(meshes)]
        lo, hi = None, None
        for a in acts:
            o, e = a.get_actor_bounds(False)
            amin, amax = o - e, o + e
            lo = amin if lo is None else unreal.Vector(min(lo.x, amin.x), min(lo.y, amin.y), min(lo.z, amin.z))
            hi = amax if hi is None else unreal.Vector(max(hi.x, amax.x), max(hi.y, amax.y), max(hi.z, amax.z))
        G.log(f"scan meshes={len(meshes)} bounds lo={lo} hi={hi} tris={[m.get_num_triangles(0) for m in meshes]}")
        # The scan's gate runs along its X: turn it a quarter so it spans Y like ours, scale it to our height, then
        # centre it on (0, SCAN_Y) with its lowest point (the plaza) on the ground.
        k = (G.QUAD_Z + 600.0) / max(hi.z - lo.z, 1.0)
        SCAN_Y = 15000.0
        cx, cy = (lo.x + hi.x) / 2 * k, (lo.y + hi.y) / 2 * k
        for a in acts:
            a.set_actor_scale3d(unreal.Vector(k, k, k))
            a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0), False)
            # yaw 90 maps local (x, y) to world (-y, x)
            a.set_actor_location(unreal.Vector(cy, SCAN_Y - cx, -lo.z * k), False, False)
        G.log(f"scan scale {k:.3f}, size {(hi.x - lo.x) * k:.0f} x {(hi.y - lo.y) * k:.0f} x {(hi.z - lo.z) * k:.0f}")
        # The same views as ours: from the bench, the approach, and the far side.
        poses += [("scan_bench", pose((0, SCAN_Y, 1300), 12000, 0, 5.5, 62)),
                  ("scan_approach", pose((0, SCAN_Y, 1500), 4200, 0, 8, 62)),
                  ("scan_back", pose((0, SCAN_Y, 1500), 8500, 180, 6, 50)),
                  ("scan_three_quarter", pose((0, SCAN_Y, 1500), 8000, 32, 6, 50))]

    # The Berliner Dom, moved from its place in the city to x=20000 for review.
    if want("dom"):
        import build_dom
        sm_dom = build_dom.berliner_dom(c, C.Face, C.dome_rib)
        dom_stone, dom_copper, dom_windows = build_dom.dom_materials(c, CM)
        DX, DY = -30000.0, 40000.0                                  # out of the other models' backgrounds
        off = (DX - 44100, DY + 9500, 0)
        G.place(sm_dom, [dom_stone, dom_copper, dom_windows, CM["gold"]], off, label="Dom")
        poses += [("dom_southwest", pose((DX, DY, 3800), 17000, -40, 7, 55)),
                  ("dom_southeast", pose((DX, DY, 3800), 15000, -140, 9, 55)),
                  ("dom_dome", pose((DX, DY, 7000), 6500, -60, 16, 50)),
                  ("dom_facade", pose((DX - 700, DY + 3300, 1800), 3600, -72, 6, 50))]

    # The seven building types in a row, facades facing -Y.
    sm_b = BT.build_all(c) if any(want(k) for k in BT.TYPES) else {}
    if sm_b:
        BM = BT.materials(c, CM)
    x = 40000.0
    for kind, (_fn, W, D, *_r) in BT.TYPES.items():
        if not want(kind):
            continue
        G.place(sm_b[kind], BM["mats_by_kind"][kind], (x, 0, 0), label=f"Bldg_{kind}")
        H = HEIGHTS[kind]
        poses += [(f"{kind}_full", pose((x + W / 2, 0, H * 0.5), max(W, H) * 1.5, 62, 6, 50)),
                  (f"{kind}_roof", pose((x + W * 0.5, D * 0.3, H), max(W, H) * 0.9, 70, 22, 50)),
                  (f"{kind}_detail", pose((x + W * 0.3, 0, 1000), 1500, 76, 12, 50))]
        x += W + 4000

    spawn_at = poses[0][1].split("_") if poses else ["0", "0", "200"]
    G.spawn(unreal.PlayerStart, (float(spawn_at[0]), float(spawn_at[1]), float(spawn_at[2])), label="PlayerStart")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ok = unreal.EditorLoadingAndSavingUtils.save_map(world, LAB_MAP)
    out = os.path.join(G.PROJECT, "Saved", "Lab")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "poses.txt"), "w") as f:
        f.write(";".join(p for _, p in poses))
    with open(os.path.join(out, "names.txt"), "w") as f:
        f.write("\n".join(n for n, _ in poses))
    G.log(f"lab done, saved={ok}, {len(poses)} poses")


main()
