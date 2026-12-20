# Developer notes: Berlin Journey (Unreal Engine 5.9, web)

How the project is put together and the commands to rebuild, review, package and deploy it. Paths are relative to
the repository root. To just play it, see the [README](../README.md).

A scroll-driven 3D portfolio on a snowy winter evening: start behind a bench facing the Brandenburger Tor, pass
through the gate and ride down Unter den Linden, over Museumsinsel and the Spree past the Berliner Dom, to the
Fernsehturm and Alexanderplatz. (The later chapters, the U-Bahn to Warschauer Straße and the East Side Gallery, are
in `build_berlin.py`'s older primitive level and not yet rebuilt.)

It runs in the browser on UE 5.9's experimental Wasm platform (WebAssembly + WebGPU, mobile renderer).

## Layout

| Path | What it is |
|---|---|
| `WebSpike/Source/WebSpike/BerlinKit.*` | `ABerlinKit`: draws a list of primitive pieces with one instanced mesh per shape; `M_Berlin` colours each instance from per-instance custom data |
| `WebSpike/Source/WebSpike/JourneyActors.*` | `AJourneyPath` (route spline, camera stages, places, chapters, cards, the gate's greeting), `AJourneyTrain`, `ABerlinCrowd`, snow, props |
| `WebSpike/Source/WebSpike/JourneyPawn.*` | Scroll/touch/keys move the camera along the route; the hold at the gate; the letters in the world; the Slate overlay |
| `WebSpike/Source/WebSpike/JourneyAvatar.*` | Khizer on his feet: his idle and walk clips blended, and a turn of the head toward the camera |
| `WebSpike/Tools/build_journey.py` | The camera's flow and everything shown on the way (stages, chapters, cards, titles as letter meshes, covers). `update_journey.py` redoes only this in the saved level |
| `WebSpike/Tools/build_walk.py`, `fbx_anim.py` | The avatar's walk: reads the Mixamo clip and retargets it onto his skeleton |
| `WebSpike/Tools/glyphs.py` | Reads letter outlines from Roboto's TrueType file for those meshes |
| `WebSpike/Tools/build_berlin.py` | Builds the older `/Game/Berlin/Journey` level from code |
| `WebSpike/Tools/journey_content.json` | All on-screen text, copied verbatim from the rebuild guide. Edit text here, not in code |

## The journey: camera, avatar, information

Scrolling moves the camera along one route, in stages that each set height, look target, lens and pace
(`build_journey.py` lists them): behind the bench as the loading drawing shows it; up to the gate with the view
lifting to the Quadriga; **a hold before the middle passage**; through the passage and out onto Pariser Platz; the
ride down Unter den Linden, over Museumsinsel looking straight down the road, along Karl-Liebknecht-Straße to
Alexanderplatz, where it stops on the Christmas market.

**The avatar.** One Khizer sits on the bench (with his beanie) and stays there. At the gate another gathers out
of the air as the camera comes to the hold: sparks drift in and settle on his limbs while his materials
(`M_AvatarReveal`) draw him in from the feet up behind a glowing edge. When he is whole the greeting appears and he
raises his right hand and waves (posed in code, `AJourneyAvatar::Pose`). As the camera walks on past him his head
follows it. At the end of the ride he is standing in the market, and waves again. `JourneyAvatar` plays his idle
clip, squares him to the camera, and stands him on his soles. (The Mixamo walk in `SourceArt/anim` is still built
by `Tools/build_walk.py` but no longer shown.)

**Weather and light.** Snow is carried steadily across the view on the wind in six sparse layers (far flakes, the body of the fall, fine specks, a few soft ones at the lens, a breeze of tiny specks blown almost level, and spindrift running along the ground; `place_snowfall`), each flake drawn out a little along its way.
Banks of mist drift across the Fernsehturm (`M_SolidMist`). Past the last project the blue hour turns to night by
the square (`night_from`/`night_to` on the path, `AJourneyPawn::UpdateNight`).

**Looks.** Five looks change the key light and its direction, the sky light, the sky's colours, the fog, the tower's mist and the grade (saturation, contrast, gain, bloom, vignette, exposure) together: Blue Hour (the level as built), Golden Dusk, Moonlit Night, Frost Morning and Neon Night. The journey opens in Blue Hour (`FirstLook`) and stays in it: the Look button and the L key are there only when the game is started with `-LookButton`. In bright looks the stops' markers turn a denser, deeper orange so they still read on white snow. The **Look** button top left (or the L key) goes on to the next, turning over about a second and a half; each still darkens toward night at the square in its own measure. They are the `Looks` table in `JourneyPawn.cpp`; `-Look=2` starts in one for review shots.

**Filming.** `?clean` in the page's address draws nothing over the view, writes nothing in the world and puts nobody past the bench (`-Clean` on the desktop). `?clean&record` also records the page's own pictures (the loading film, its giving way, the game) at 1920x1080 and takes the camera along the whole route (`shell/record.js`; `rate` sets the pace, `hold` the seconds held at each end); `Tools/record_receiver.py` writes the file. Run it in a Chrome started with `--disable-backgrounding-occluded-windows --disable-renderer-backgrounding --disable-features=CalculateNativeWinOcclusion`, or keep the window uncovered: a hidden page stops.

**What is shown** is short (`journey_content.json`, `stops`) and dressed like an open-world game's HUD:

- **In the world**: each stop is a checkpoint, a glowing ring on the ground with a column of light. Over it stands
  the stop's title as chunky letters (Roboto Black) with a thick dark outline and a flat colour running up their
  faces; project titles take their two colours from the project's palette. "Get In Touch" is an outline neon sign
  over the market.
- **In the overlay** (Slate): the name over the opening view; on entering a chapter, a line of its own and its headline (journey_content.json, "chapters")
  at the top for a moment; at a stop, bottom centre, its counter, one line and "Tap or press E for details" (the
  stop's name is not repeated where its letters stand in the world); the details as a pause-menu panel; at the
  last stop LinkedIn, GitHub, Email and Résumé as a list of slabs (each says where it leads) under a slanted heading; and, top left, **Menu** and **Music**.
- **The panel**: tabs for the five chapters (a click goes there), and under them the stop's details. A project's
  panel has its cover (`SourceArt/covers`), company and tech, the full description, its tag and colours, and
  buttons for its video and its page where it has them. The "More Projects" stop turns through the others
  with arrows (or the left and right keys).
- **Menu** opens a bar of the chapters on the left; choosing one fades to black and puts the camera at that
  chapter's first stop. While the bar is open the button reads **Home** and goes back to the opening view.

The page, not the game, plays videos and music and opens links (`Build/Wasm/Template/shell/intro.js`): the game
sends `journey-video`, `journey-music` and `journey-link` events. Videos (YouTube, Vimeo or a file) play over the
view; music is `shell/music.mp3`; a link opens in a new tab, or as a button to click if the browser blocks that.

The stops: the greeting at the gate; four skills down Unter den Linden; one career stop beside the Dom; five
projects (Hulla, Nail Salon 3D, Soulside, Novi, VR Demos), whose panels open by themselves when the camera comes to rest at one, then the other nine in one stop;
and the ways to get in touch in the market. Project links, videos and tech come from `portfolio-projects.txt`, the
project list of the earlier site.

Keys: wheel, swipe, arrows up/down, W S, Space to move; E or Enter for details; left/right to turn pages; V for a
project's video; M for the menu; Home for the opening view.

After changing `build_journey.py` or `journey_content.json`, redo just the journey (about a minute):

```bash
~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor-Cmd "$PWD/WebSpike/WebSpike.uproject" -AgentMode -AllowCommandletRendering -run=pythonscript -script="$PWD/WebSpike/Tools/update_journey.py"
```

Review frames: `-JourneyShots` takes fractions of the route or, above 1.5, centimetres along it (the hold is at
11781). Shots show Khizer already standing at the gate; add `-GateWalk=0.5` to freeze him half way through his
gathering instead, `-Wave` to hold his hand up, `-MenuOpen` for the menu, and `-CardsOpen` to render the cards
unfolded. `Tools/shots.sh <folder> <list> [flags]` runs it.

## Rebuild the level

Needs a source build of UE 5.9 (`~/UnrealEngine-5.9`) and the editor module built once:

```bash
~/UnrealEngine-5.9/Engine/Build/BatchFiles/Mac/Build.sh WebSpikeEditor Mac Development -Project="$PWD/WebSpike/WebSpike.uproject" -architecture=arm64
```

```bash
~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor-Cmd "$PWD/WebSpike/WebSpike.uproject" -AgentMode -AllowCommandletRendering -run=pythonscript -script="$PWD/WebSpike/Tools/build_berlin.py"
```

Review frames without packaging (mobile renderer, screenshots to `WebSpike/Saved/Shots`):

```bash
~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor "$PWD/WebSpike/WebSpike.uproject" /Game/Berlin/Journey -game -featureleveles31 -windowed -ResX=1280 -ResY=720 -JourneyShots=0,0.2,0.5,0.8
```

## Package for the web

Needs emscripten 6.0.10 (`WASM_EMSDK_ROOT=~/emsdk`).

```bash
WASM_EMSDK_ROOT=~/emsdk ~/UnrealEngine-5.9/Engine/Build/BatchFiles/RunUAT.sh BuildCookRun -project="$PWD/WebSpike/WebSpike.uproject" -platform=Wasm -clientconfig=Shipping -build -cook -stage -pak -iostore -package -archive -archivedirectory="$PWD/WebSpike/Packaged" -unattended
```

Serve it (the page needs cross-origin isolation headers, which `serve.py` sets):

```bash
python3 WebSpike/Packaged/serve.py --root WebSpike/Packaged/Wasm --port 8911
```

## Scene 1: the gate in winter

`WebSpike/Tools/build_gate_scene.py` builds `/Game/Gate/GateScene` (the project's default map): the Brandenburger
Tor at blue hour in snowfall, seen from behind Khizer on a park bench.

The opening view is composed to match the loading screen's line drawing (`Build/Wasm/Template/shell/intro.mp4`,
which ends on that drawing and then gives way to the game). `WebSpike/Tools/build_opening.py` holds the drawing's
camera and places everything the drawing shows from its pixel position in the drawing's 1920 x 1080 frame:

- The camera is level, 80 degrees across, 1.62 m up on the gate's axis, with the horizon low in the frame. That is a
  lens shift (`FJourneyStage::LensShift`), so upright things stay upright as drawn. `CoverFit` frames the view the
  way a 16:9 picture covers the window (CSS `object-fit: cover`), so it lines up with the drawing in any window.
- The gate's wings are small temples with their gable ends toward the viewer; long four-storey fronts stand either
  side (`build_street.platz_front`); a domed church shows behind the left one and the Fernsehturm behind the right
  wing; four lanterns, twelve trees, two paths either side of the middle strip, footprints, and the bench.
- Three things are staged for this view and change back where the camera cannot see them, behind the gate's stone:
  the Fernsehturm stands where the drawing has it (larger and further right than it really is) until the camera is
  34 m from the gate; a screen with the sky on it hides the square's houses and the avenue's roofs, where the
  drawing has open sky, until the camera is in the gate's middle passage; and the church and tower are drawn in
  front of that screen. See `M_SolidIntro` and `M_SkyScreen` in `build_gate_scene.py`.

To check the match, render the opening frame and lay the drawing over it:

```bash
~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor "$PWD/WebSpike/WebSpike.uproject" /Game/Gate/GateScene -game -featureleveles31 -windowed -ResX=1280 -ResY=720 -JourneyShots=0 -JourneyShotDir="$PWD/WebSpike/Saved/Shots"
```

- Gate, Quadriga (figure and its four standing horses), TV tower, lanterns, bench, bare trees, ledge snow and ground detail are modelled in code
  with Geometry Script.
- CC0 textures and HDRI come from Poly Haven (`WebSpike/SourceArt/polyhaven`).
- Victoria, the heads of the Quadriga's horses and the marble groups on the Schlossbrücke are public-domain scans of
  plaster casts from SMK, the National Gallery of Denmark (`WebSpike/SourceArt/smk`, see its README); the horses'
  bodies, the chariot and the wings are modelled in code.
- A slushy road with tyre tracks runs through the gate's middle passage and forks on Pariser Platz to meet the
  avenue's two carriageways (`build_opening.build_gate_road`).
- The avatar is `SourceArt/avatar/KhizerWinterRigged_v4.glb`: the winter-outfit Avaturn model with the `Sitting` and
  `Idle` clips retargeted from the avatar pack in Blender, wearing a beanie. `Tools/blender_add_beanie.py` (run with
  Blender) makes v4 from v2: it sets "Beanie" by oluwaphemi (CC-BY 4.0, `SourceArt/beanie`) on the avatar's head,
  tints it beige, removes the hair it covers and skins it to the head as a material slot called `beanie`, which the
  scene leaves as imported.
- Snow is six `ASnowfall` layers moved entirely on the GPU by `M_Snowflake` (`FallSpeed`, `WindDir`,
  `WindStrength`, `Gust`, `Turbulence`, `Streak`, `Soft`, `NearStart`/`NearRange`, `FadeFar` per material instance).
  Each flake is placed from its instance's random number; the instances themselves sit together just in front of
  the lens, because the engine culls an instance by where it stands, not by where the material draws it. Every
  flake in `count` is therefore drawn: keep the counts modest.

```bash
~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor-Cmd "$PWD/WebSpike/WebSpike.uproject" -AgentMode -AllowCommandletRendering -run=pythonscript -script="$PWD/WebSpike/Tools/build_gate_scene.py"
```

## The ride to Alexanderplatz

`WebSpike/Tools/build_city.py` is called by `build_gate_scene.py` and builds everything east of the gate in the same
level, on the same snowy blue-hour evening. Distances along the route are compressed to about a fifth of the real
city; landmarks keep believable proportions.

- Unter den Linden: lime trees with strings of warm lights down the middle, plaster facades whose windows (some lit)
  are drawn by `M_Facade`, Humboldt University, Staatsoper, Zeughaus.
- Schlossbrücke over the Kupfergraben, with its marble statues; Museumsinsel with the Lustgarten, Altes Museum,
  Berliner Dom and the Humboldt Forum dome.
- The Spree: on the Liebknechtbrücke the camera turns back across the water to the Dom. The water (`M_Water`) is
  translucent over a mirrored copy of the Dom, quay walls and lamps, which reads as reflections; lamps throw
  shimmering light streaks across it.
- Karl-Liebknecht-Straße with the Marienkirche and the Fernsehturm, the station on its viaduct, and Alexanderplatz
  with the Weltzeituhr, a Christmas tree, market huts and a Ferris wheel. At the end the camera turns round to the
  tower above the station.

Repeated props (trees, lamps, ice floes, light streaks) are `AInstancedProps` (one hierarchical instanced mesh each),
and trees have three LODs cut from the same branch structure. Stages can turn the view (`LookSide`, negative
`LookAhead` to look back) and set their own `FieldOfView`.

Review frames for the whole ride (fractions of the route; the camera pose is logged as `JOURNEY SHOT`):

```bash
~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor "$PWD/WebSpike/WebSpike.uproject" -game -featureleveles31 -windowed -ResX=1280 -ResY=720 -JourneyShots=0,0.3,0.72,1.0 -JourneyShotDir="$PWD/WebSpike/Saved/Shots"
```

## Controls

Mouse wheel or trackpad, touch swipe, or the arrow keys / W S / Space. Scrolling back goes back.

Building clips: `python3 WebSpike/Tools/film_clips.py film WebSpike/Saved/Recordings/buildings [names]` runs the native game with `-Film` and writes one 1080p, 60 fps video per camera move listed in that file (`scout` instead of `film` takes a still at each end of every move first).

Deploying: `WebSpike/Build/Deploy/upload_ionos.sh` uploads the packaged build (to `public/unreal` on the web host). `install_switch.sh` puts `unreal-switch.html` into the main site's front page, which sends desktop Chromium browsers with WebGPU to `/unreal/`; everyone else stays on the WebGL site, and `/?classic` keeps a visitor there. Both ask for the SFTP password.

The page before the film: `WebSpike/Build/Wasm/Template/index.html` is the engine's page template with one rule added (written by `python3 WebSpike/Tools/make_page_template.py`; run it again when the engine's template changes), so the page opens on the loading film's paper and never shows the engine's own cover, title, bar or start-up list. The engine's audio is off (`bDesktopEnableSound` and its siblings in `DefaultEngine.ini`): the page plays the music. Poly Haven textures are capped at 1024 except the bench and the opening snow (`CLOSE_UP` in `build_gate_scene.py`), which took the download from 364 MB to 240 MB.
