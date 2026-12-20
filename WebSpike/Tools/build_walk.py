"""
A real walk for the avatar: Mixamo's Walking clip (SourceArt/anim/Walking.fbx, read by fbx_anim.py) put onto the
avatar's own skeleton as an animation asset, walking on the spot.

The two skeletons have the same bones (Avaturn uses Mixamo's names) and the same T-pose, but their bones' own axes
differ, so rotations are carried over in the figure's space: how far each bone has turned from its T-pose in the
clip is how far the avatar's bone is turned from its own T-pose. The hips keep the clip's sway from side to side;
their travel forward is left out (the game moves him); and their height is set, frame by frame, so that the lower
foot stands exactly where it stands in the T-pose: on the ground, neither sinking in nor floating.

make(c, mesh, idle) returns (clip, stride): the clip, and how far one cycle of it carries him (cm at scale 1).

The same carries over a clip that is played once, standing (loop=False): Mixamo's Waving clip
(SourceArt/anim/Waving.fbx) becomes KhizerWave, frame for frame at the idle's rate, with the hips left where they are.
"""
import json
import math
import os
import struct

import unreal

import fbx_anim as fa

APE = unreal.AnimPoseExtensions
WORLD = unreal.AnimPoseSpaces.WORLD


def _v(p):
    return (p.x, p.y, p.z)


def _q(r):
    return (r.x, r.y, r.z, r.w)


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _mul(a, k):
    return tuple(x * k for x in a)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(a):
    n = math.sqrt(_dot(a, a)) or 1.0
    return tuple(x / n for x in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _quat(m):
    """A rotation matrix (rows of columns' images) as a quaternion (x, y, z, w)."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s_ = math.sqrt(tr + 1.0) * 2
        q = ((m[2][1] - m[1][2]) / s_, (m[0][2] - m[2][0]) / s_, (m[1][0] - m[0][1]) / s_, s_ / 4)
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s_ = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        q = (s_ / 4, (m[0][1] + m[1][0]) / s_, (m[0][2] + m[2][0]) / s_, (m[2][1] - m[1][2]) / s_)
    elif m[1][1] > m[2][2]:
        s_ = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        q = ((m[0][1] + m[1][0]) / s_, s_ / 4, (m[1][2] + m[2][1]) / s_, (m[0][2] - m[2][0]) / s_)
    else:
        s_ = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        q = ((m[0][2] + m[2][0]) / s_, (m[1][2] + m[2][1]) / s_, s_ / 4, (m[1][0] - m[0][1]) / s_)
    return q


def _slerp(a, b, t):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b, d = tuple(-x for x in b), -d
    if d > 0.9995:
        q = tuple(x + (y - x) * t for x, y in zip(a, b))
    else:
        th = math.acos(d)
        ka, kb = math.sin((1 - t) * th) / math.sin(th), math.sin(t * th) / math.sin(th)
        q = tuple(x * ka + y * kb for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in q)) or 1.0
    return tuple(x / n for x in q)


def parents_from_glb(path):
    """Each bone's parent, from the avatar's source file."""
    with open(path, "rb") as f:
        f.read(12)
        n, _ = struct.unpack("<II", f.read(8))
        j = json.loads(f.read(n))
    out = {}
    for node in j["nodes"]:
        for k in node.get("children", []):
            out[j["nodes"][k].get("name")] = node.get("name")
    return out


def make(c, mesh, idle, name="KhizerWalk", src="Walking.fbx", loop=True, calm=0.0, wave=False):
    log, eal = c.log, c.eal
    AL = unreal.AnimationLibrary
    # The idle clip's frame rate is the asset's, so the walk's cycle (a little over a second) is taken as 25 frames of it.
    fps = 24.0
    source = os.path.join(c.PROJECT, "SourceArt", "anim", src)
    bones, frames, _ = fa.read(source, cycle=25) if loop else fa.read(source, fps=fps)
    skeleton = mesh.get_editor_property("skeleton")
    rest = APE.get_reference_pose(skeleton)
    have = {str(b) for b in APE.get_bone_names(rest)}
    glb = os.path.join(c.PROJECT, "SourceArt", "avatar", mesh.get_name() + ".glb")
    parent = parents_from_glb(glb)
    names = [b for b in bones if b in have]                                    # parents first, as the clip lists them

    def depth(b):
        d = 0
        while bones[b]["parent"]:
            b = bones[b]["parent"]
            d += 1
        return d
    names.sort(key=depth)
    LOCAL = unreal.AnimPoseSpaces.LOCAL
    ML = unreal.MathLibrary

    def parent_rest(b):
        """The T-pose transform of a bone's parent in the figure's space, whatever the engine calls that parent."""
        return ML.compose_transforms(ML.invert_transform(APE.get_bone_pose(rest, b, LOCAL)), APE.get_bone_pose(rest, b, WORLD))
    rest_pos = {b: _v(APE.get_bone_pose(rest, b, WORLD).translation) for b in have}
    rest_rot = {b: _q(APE.get_bone_pose(rest, b, WORLD).rotation) for b in have}

    # The avatar's own directions, from its T-pose, and the clip's (Y up, facing +Z, its left along +X).
    up = _unit(_sub(rest_pos["Head"], rest_pos["Hips"]))
    right = _sub(rest_pos["RightUpLeg"], rest_pos["LeftUpLeg"])
    right = _unit(_sub(right, _mul(up, _dot(right, up))))
    toe = _sub(rest_pos["LeftToeBase"], rest_pos["LeftFoot"])
    fwd = _unit(_sub(_sub(toe, _mul(up, _dot(toe, up))), _mul(right, _dot(toe, right))))
    left = _mul(right, -1.0)

    def to_avatar(v):
        return _add(_add(_mul(left, v[0]), _mul(up, v[1])), _mul(fwd, v[2]))
    det = _dot(_cross(left, up), fwd)                                         # -1 if the two spaces are mirror images

    def turn(q):
        """A rotation of the clip's space as the same rotation of the avatar's."""
        x, y, z = _mul(to_avatar(q[:3]), det)
        return (x, y, z, q[3])

    # Bone lengths: the clip's figure is not the avatar's size.
    def leg(pos):
        return (math.dist(pos("LeftUpLeg"), pos("LeftLeg")) + math.dist(pos("LeftLeg"), pos("LeftFoot")))
    src_rest = {}
    for b in sorted(bones, key=depth):
        p = bones[b]["parent"]
        pp, pr = (src_rest[p] if p else ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
        src_rest[b] = (_add(pp, fa.qrot(pr, bones[b]["t"])), fa.qmul(pr, bones[b]["pre"]))
    ratio = leg(lambda b: rest_pos[b]) / leg(lambda b: src_rest[b][0])
    stride = (frames[-1]["Hips"][0][2] - frames[0]["Hips"][0][2]) * len(frames) / (len(frames) - 1) * ratio
    sway_mid = sum(fr["Hips"][0][0] for fr in frames) / len(frames)

    # Each bone's place relative to its parent, in the parent's own T-pose frame.
    offset = {b: fa.qrot(fa.qinv(rest_rot[parent[b]]), _sub(rest_pos[b], rest_pos[parent[b]])) for b in names if parent.get(b) in have}
    feet = ("LeftFoot", "LeftToeBase", "RightFoot", "RightToeBase")

    def src_at(fr, bone):
        """Where a bone is in the clip's own space in this frame."""
        chain = []
        while bone:
            chain.append(bone)
            bone = bones[bone]["parent"]
        p, r = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)
        for b in reversed(chain):
            p = _add(p, fa.qrot(r, fr[b][0]))
            r = fa.qmul(r, fr[b][1])
        return p
    forearm = set()
    for b in names:                                                           # the right forearm and all that hangs from it
        if b == "RightForeArm" or parent.get(b) in forearm:
            forearm.add(b)
    swing_mid = 27.0                                                          # degrees inward: the middle of the clip's swing
    if calm:
        heights = [src_at(fr, "RightHand")[1] for fr in frames]
        hand_low, hand_high = min(heights), max(heights)
        s_ = math.sin(math.radians(10))
        tip = fa.qrot(tuple(x * s_ for x in fwd) + (math.cos(math.radians(10)),), up)
        out_sign = 1.0 if _dot(tip, right) > 0 else -1.0
    poses, lifts = [], []
    for fr in frames:
        src_w = {}
        for b in sorted(bones, key=depth):
            p = bones[b]["parent"]
            src_w[b] = fa.qmul(src_w[p], fr[b][1]) if p else fr[b][1]
        rot, pos = dict(rest_rot), dict(rest_pos)
        for b in names:
            rot[b] = fa.qmul(turn(fa.qmul(src_w[b], fa.qinv(src_rest[b][1]))), rest_rot[b])
            if b == "Hips":
                pos[b] = _add(rest_pos[b], _mul(left, (fr[b][0][0] - sway_mid) * ratio)) if loop else rest_pos[b]
            elif b in offset:
                pos[b] = _add(pos[parent[b]], fa.qrot(rot[parent[b]], offset[b]))
        if calm:
            # The clip swings the forearm from upright to flat across the face, which on him reads badly. While the
            # hand is up, the swing (the forearm's angle from upright, seen from the front) is centred on upright
            # and narrowed, and the hand goes with it.
            raised = (src_at(fr, "RightHand")[1] - hand_low) / max(hand_high - hand_low, 1.0)
            raised = max(0.0, min(1.0, (raised - 0.25) / 0.5))
            raised = raised * raised * (3 - 2 * raised)
            arm = _unit(_sub(pos["RightHand"], pos["RightForeArm"]))
            inward = max(-30.0, min(85.0, math.degrees(math.atan2(_dot(arm, left), max(_dot(arm, up), 0.05)))))
            h = math.radians((inward - calm * (inward - swing_mid)) * raised) / 2          # outward by this much
            q = tuple(x * math.sin(h) * out_sign for x in fwd) + (math.cos(h),)
            for b in names:
                if b in forearm:
                    rot[b] = fa.qmul(q, rot[b])
            for b in names:
                if b in offset and b != "Hips":
                    pos[b] = _add(pos[parent[b]], fa.qrot(rot[parent[b]], offset[b]))
        if wave:
            # The clip's own wave swings a low forearm across the chest, which on him reads as a broken arm. The
            # right arm is posed here instead while the clip has the hand up: elbow out to the side and a little
            # forward, forearm upright with the palm to the front, swinging from side to side, the hand a little
            # behind it. Everything else (the body's sway, the other arm, the raising and lowering) is the clip's.
            t = len(poses) / fps
            w = _ease((t - 0.45) / 0.5) * (1.0 - _ease((t - 2.75) / 0.55))
            if w > 0.0:
                swing = math.radians(4.0 + 19.0 * math.sin(2 * math.pi * 1.55 * (t - 0.95)))       # outward
                late = math.radians(4.0 + 27.0 * math.sin(2 * math.pi * 1.55 * (t - 0.95) - 0.6))  # the hand lags
                lean = 0.16

                def upright(angle):
                    return _unit(_add(_add(_mul(up, math.cos(angle)), _mul(right, math.sin(angle))), _mul(fwd, lean)))
                d_fore, d_hand = upright(swing), upright(late)
                d_arm = _unit(_add(_add(_mul(right, 0.74), _mul(up, -0.56)), _mul(fwd, 0.36)))
                palm = fwd

                def frame(direction, normal):
                    normal = _unit(_sub(normal, _mul(direction, _dot(normal, direction))))
                    return (direction, normal, _cross(direction, normal))

                def posed(bone, tip, direction, normal):
                    """The bone's rotation with its length along 'direction' and its palm side toward 'normal'."""
                    a0 = _unit(_sub(rest_pos[tip], rest_pos[bone]))
                    f0, f1 = frame(a0, _mul(up, -1.0)), frame(direction, normal)       # in the T-pose the palm is down
                    m = [[sum(f1[k][i] * f0[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
                    return fa.qmul(_quat(m), rest_rot[bone])
                # The elbow is a hinge: the upper arm's twist is the forearm's, turned back about the hinge.
                hinge = _unit(_cross(d_fore, d_arm))
                bend = math.acos(max(-1.0, min(1.0, _dot(d_fore, d_arm))))
                qh = tuple(x * math.sin(bend / 2) for x in hinge) + (math.cos(bend / 2),)
                goal = {"RightArm": posed("RightArm", "RightForeArm", d_arm, fa.qrot(qh, frame(d_fore, palm)[1])),
                        "RightForeArm": posed("RightForeArm", "RightHand", d_fore, palm),
                        "RightHand": posed("RightHand", "RightHandMiddle1", d_hand, palm)}
                clip_rot = dict(rot)
                arm_bones = set()
                for b in names:
                    if b == "RightArm" or parent.get(b) in arm_bones:
                        arm_bones.add(b)
                for b in names:                                               # parents first
                    if b not in arm_bones:
                        continue
                    if b == "RightArm":
                        rot[b] = _slerp(clip_rot[b], goal[b], w)
                        continue
                    pb = parent[b]
                    was = fa.qmul(fa.qinv(clip_rot[pb]), clip_rot[b])
                    if b in goal:
                        to = fa.qmul(fa.qinv(goal[pb]), goal[b])
                    else:                                                     # fingers: as in the T-pose, an open hand
                        to = fa.qmul(fa.qinv(rest_rot[pb]), rest_rot[b])
                    rot[b] = fa.qmul(rot[pb], _slerp(was, to, w))
                for b in names:
                    if b in offset and b != "Hips":
                        pos[b] = _add(pos[parent[b]], fa.qrot(rot[parent[b]], offset[b]))
        # How far the lowest foot joint is from where it stands in the T-pose.
        lifts.append(min(_dot(_sub(pos[j], rest_pos[j]), up) for j in feet))
        poses.append((rot, pos))
    n = len(poses)
    lifts = [(lifts[i - 1] + 2 * lifts[i] + lifts[(i + 1) % n]) / 4 for i in range(n)]          # a little smoothing, round the loop
    if not loop:
        lifts = [0.0] * n

    dst = f"{c.ROOT}/Anim/{name}"
    if eal.does_asset_exist(dst):
        eal.delete_asset(dst)
    clip = eal.duplicate_asset(idle.get_path_name().split(".")[0], dst)
    ctl = clip.controller
    ctl.open_bracket("Walk", False)
    ctl.set_number_of_frames(unreal.FrameNumber(n if loop else n - 1), False)
    keys = {}
    for b in names:
        base = AL.get_bone_pose_for_frame(idle, b, 0, False)
        ps, rs, ss = [], [], []
        for k in range(n + 1 if loop else n):
            rot, pos = poses[k % n]
            pr = rot[parent[b]] if parent.get(b) in names else _q(parent_rest(b).rotation)
            q = fa.qmul(fa.qinv(pr), rot[b])
            rs.append(unreal.Quat(q[0], q[1], q[2], q[3]))
            if b == "Hips":
                world = _sub(pos[b], _mul(up, lifts[k % n]))
                ps.append(ML.inverse_transform_location(parent_rest(b), unreal.Vector(*world)))
            else:
                ps.append(base.translation)
            ss.append(base.scale3d)
        keys[b] = (ps, rs, ss)
    missing = []
    for b, (ps, rs, ss) in keys.items():
        if not ctl.set_bone_track_keys(b, ps, rs, ss, False):
            ctl.add_bone_curve(b, False)
            if not ctl.set_bone_track_keys(b, ps, rs, ss, False):
                missing.append(b)
    ctl.close_bracket(False)
    eal.save_loaded_asset(clip)
    log(f"{name}: {n} frames at {fps:.0f} fps on {len(keys)} bones, size ratio {ratio:.3f}, stride {stride:.1f} cm, mirrored={det < 0}, "
        f"feet moved {min(lifts):.1f}..{max(lifts):.1f} cm, no track for {missing}")
    return clip, stride
