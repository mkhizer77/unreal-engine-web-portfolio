"""
Filmed moves past the buildings, for the native game's -Film flag (JourneyPawn::TickFilm):

  python3 Tools/film_clips.py scout  <dir> [names]   one still at the start and one at the end of each move (1280x720)
  python3 Tools/film_clips.py film   <dir> [names]   every frame of each move as PNGs (1920x1080, 60 a second), then <dir>/<name>.mp4

Each clip: name, camera from, camera to, aim from, aim to (cm, x east along the route, y south, z up), field of view, seconds.
"""
import math, os, subprocess, sys

CLIPS = [
    ("gate",        (4900, -1500, 200), (4900, 1500, 230),     (0, -200, 1150), (0, 200, 1150),         62, 6),
    ("storefronts", (8200, -1500, 200), (12200, -1500, 200),   (9200, -4330, 800), (13200, -4330, 800), 72, 7),
    ("neue_wache",  (21500, -3000, 210), (24700, -3000, 240),  (23100, -6000, 620), (23100, -6000, 620), 55, 6),
    ("opera",       (20600, 2300, 230), (25600, 2300, 260),    (23100, 5400, 950), (23100, 5400, 950),  60, 6),
    ("bridge",      (30600, -900, 240), (33800, -900, 300),    (32300, 1700, 520), (32900, 1700, 520),  55, 6),
    ("altes_museum", (36800, -9800, 260), (43200, -9800, 300), (40000, -17500, 1350), (40000, -17500, 1350), 60, 7),
    ("humboldt_forum", (35200, 600, 230), (38600, 900, 420),   (43500, 7200, 2700), (44200, 7200, 2900), 62, 7),
    ("dom_garden",  (36500, -7000, 700), (39500, -9000, 1000), (50000, -11600, 3600), (50000, -11600, 3900), 62, 7),
    ("dom_far",     (32500, -8000, 2700), (36500, -9300, 2300), (50000, -11600, 3600), (50000, -11600, 3800), 55, 8),
    ("dom_far_road",   (37500, -2200, 240), (40500, -2600, 300), (50400, -11600, 3800), (50400, -11600, 4100), 60, 8),
    ("dom_road",    (45200, -1300, 180), (47600, -1700, 260),  (50800, -10500, 5200), (50800, -10500, 5600), 62, 6),
    ("ferris_wheel", (97600, 8200, 700), (98900, 9400, 800),  (102495, 7597, 1500), (102495, 7597, 1600), 58, 6, 1.0),
    ("market_tree", (95800, 11300, 900), (96800, 14000, 900),  (98747, 12879, 1500), (98747, 12879, 1700), 58, 7, 1.0),
    # Wider takes, framed for the trailer's 2.39:1 bars (the middle three quarters of the height is what shows).
    ("humboldt_front",   (41500, -3800, 300), (45500, -3800, 400), (44640, 5000, 2500), (44640, 5000, 2500), 88, 6),
    ("storefronts_right", (8600, 700, 300), (11600, 700, 300),    (9300, 4330, 950), (12300, 4330, 950), 85, 6),
    ("ferris_wide",      (94000, 11000, 900), (95500, 10400, 900), (102495, 7597, 1600), (102495, 7597, 1600), 55, 6, 1.0),
    ("tree_wide",        (94000, 15800, 700), (95000, 13400, 800), (98747, 12879, 2000), (98747, 12879, 2000), 66, 6, 1.0),
]
ED = os.path.expanduser("~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pose(cam, aim):
    d = [a - c for a, c in zip(aim, cam)]
    return math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))), math.degrees(math.atan2(d[1], d[0]))


def p(v):
    return "_".join(f"{x:.0f}" for x in v)


def main():
    mode, out = sys.argv[1], os.path.abspath(sys.argv[2])
    clips = [c for c in CLIPS if not sys.argv[3:] or c[0] in sys.argv[3:]]
    os.makedirs(out, exist_ok=True)
    extra = [a for a in os.environ.get("FILM_ARGS", "").split() if a]
    if mode == "scout":
        poses = []
        for name, a, b, t0, t1, fov, *_ in clips:
            for cam, aim in ((a, t0), (b, t1)):
                pitch, yaw = pose(cam, aim)
                poses.append(f"{p(cam)}_{pitch:.2f}_{yaw:.2f}_{fov}")
        args, size = [f"-LabPoses={';'.join(poses)}"], ("1280", "720")
    else:
        size = ("1920", "1080")
    base = [ED, os.path.join(ROOT, "WebSpike.uproject"), "/Game/Gate/GateScene", "-game", "-featureleveles31", "-windowed",
            f"-ResX={size[0]}", f"-ResY={size[1]}", "-Clean", f"-JourneyShotDir={out}"]
    if mode == "scout":
        subprocess.run(base + args + extra, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600)
    if mode == "scout":
        for k, c in enumerate(clips):
            for e, tag in enumerate(("a", "b")):
                src = os.path.join(out, f"lab_{2 * k + e:02d}.png")
                if os.path.exists(src):
                    os.replace(src, os.path.join(out, f"{c[0]}_{tag}.png"))
    else:
        import shutil
        for c in clips:                                                       # one move a run: its frames are deleted once the video is made
            n, a, b, t0, t1, fov, sec = c[:7]
            film = f"-Film={n}:{p(a)}:{p(b)}:{p(t0)}:{p(t1)}:{fov}:{sec}:{c[7] if len(c) > 7 else 0}"
            subprocess.run(base + ["-ForceRes", film] + extra, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600)
            d = os.path.join(out, c[0])
            if os.path.isdir(d):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "60", "-i", os.path.join(d, "f_%04d.png"), "-c:v", "libx264",
                                "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(out, c[0] + ".mp4")])
                print(c[0], len(os.listdir(d)), "frames", flush=True)
                shutil.rmtree(d)
    print(sorted(os.listdir(out)))


main()
