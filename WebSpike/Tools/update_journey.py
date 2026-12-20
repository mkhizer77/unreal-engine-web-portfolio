"""
Redo the journey (camera stages, cards, letters in the world, the gate's greeting) in the saved level, and with it
the things that are cheap to redo: the snowfall, the park's bench and lanterns, the tower's misty materials. The
city is not rebuilt. Use it after editing build_journey.py, journey_content.json, or those parts of the scripts:

  UnrealEditor-Cmd WebSpike.uproject -AgentMode -AllowCommandletRendering -run=pythonscript -script=Tools/update_journey.py
"""
import os
import sys

os.environ["GATE_LAB"] = "1"        # import the gate script for its helpers, without building the level
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

import unreal  # noqa: E402

import build_city as bc  # noqa: E402
import build_gate_scene as G  # noqa: E402
import build_journey  # noqa: E402


def main():
    G.log("journey update start")
    unreal.EditorLoadingAndSavingUtils.load_map(G.MAP_PATH)
    actors = unreal.EditorLevelLibrary.get_all_level_actors()
    seated, tower = None, None
    for a in actors:
        name = a.get_actor_label()
        if (isinstance(a, (unreal.JourneyPath, unreal.PlayerStart, unreal.Snowfall)) or name in ("AvatarKey", "AvatarRim", "ParkBench", "BenchRim")
                or name.startswith("ParkLantern") or name.startswith("TowerCloud")):
            unreal.EditorLevelLibrary.destroy_actor(a)
        elif name in ("SkyDome", "SkyScreen"):      # the sky, and the screen with the sky on it in the opening view
            a.tags = ["SkyDome"]
        elif name == "Fernsehturm":
            tower = a
        elif isinstance(a, unreal.SkeletalMeshActor) and name == "Khizer":
            seated = a
    avatar = seated.skeletal_mesh_component.get_skeletal_mesh_asset()
    G.m_solid = unreal.load_asset(G.ROOT + "/Materials/M_Solid")
    G.coat = unreal.load_asset(G.ROOT + "/Materials/MI_Coat")
    G.scarf = unreal.load_asset(G.ROOT + "/Materials/MI_Scarf")
    G.iron = unreal.load_asset(G.ROOT + "/Materials/MI_CastIron")
    c = bc.Ctx(vars(G), {})
    G.op.place_park(c)
    G.place_snowfall(unreal.load_asset(G.ROOT + "/Meshes/SM_Snowflake"), G.make_snowflake_material())
    if tower:
        tower.tags = ["Tower"]
        for i, m in enumerate(G.make_tower_materials()):
            tower.static_mesh_component.set_material(i, m)
        G.place_tower_clouds()
    standing = G.find_standing() or avatar
    build_journey.setup(bc.Ctx(vars(G), {}), seated, standing, G.find_idle(standing))
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ok = unreal.EditorLoadingAndSavingUtils.save_map(world, G.MAP_PATH)
    G.log(f"journey update done, saved={ok}")


main()
