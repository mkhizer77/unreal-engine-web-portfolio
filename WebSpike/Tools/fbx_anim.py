"""
Bone animation out of a binary FBX file, with no dependencies: enough of the format (the node tree, Models, animation
curves and their connections) to read a Mixamo clip. Used by build_walk.py to give the avatar a real walk.

read(path) returns (bones, frames, fps): bones maps a bone's name (without Mixamo's "mixamorig:" prefix) to its
parent's name, rest translation and pre-rotation; frames is a list, one entry per frame, mapping each bone to its
local translation (x, y, z) and local rotation as a quaternion (x, y, z, w). FBX space: right-handed, Y up. With cycle=N a looping clip is given as
exactly N evenly spaced frames, without the last one that repeats the first.
"""
import math
import struct
import zlib

SECOND = 46186158000


def _nodes(d, pos, end, wide):
    out = []
    head = 25 if wide else 13
    while pos < end - head + 1:
        if wide:
            stop, count, plen = struct.unpack_from("<QQQ", d, pos)
            nlen = d[pos + 24]
        else:
            stop, count, plen = struct.unpack_from("<III", d, pos)
            nlen = d[pos + 12]
        if stop == 0:
            break
        p = pos + head
        name = d[p:p + nlen].decode("ascii", "replace")
        p += nlen
        props = []
        for _ in range(count):
            t = chr(d[p])
            p += 1
            if t in "YCIFDL":
                fmt = {"Y": "<h", "C": "<b", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}[t]
                props.append(struct.unpack_from(fmt, d, p)[0])
                p += struct.calcsize(fmt)
            elif t in "fdlib":
                n, enc, clen = struct.unpack_from("<III", d, p)
                p += 12
                raw = d[p:p + clen]
                p += clen
                if enc == 1:
                    raw = zlib.decompress(raw)
                props.append(struct.unpack("<%d%s" % (n, {"f": "f", "d": "d", "l": "q", "i": "i", "b": "b"}[t]), raw))
            else:                                                             # S, R
                n = struct.unpack_from("<I", d, p)[0]
                p += 4
                raw = d[p:p + n]
                p += n
                props.append(raw.split(b"\x00")[0].decode("utf-8", "replace") if t == "S" else raw)
        out.append((name, props, _nodes(d, p, stop, wide)))
        pos = stop
    return out


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qinv(q):
    return (-q[0], -q[1], -q[2], q[3])


def qrot(q, v):
    x, y, z, _ = qmul(qmul(q, (v[0], v[1], v[2], 0.0)), qinv(q))
    return (x, y, z)


def euler(rx, ry, rz):
    """FBX's default rotation order (XYZ): turn about X, then Y, then Z. Degrees."""
    def axis(i, deg):
        h = math.radians(deg) / 2
        q = [0.0, 0.0, 0.0, math.cos(h)]
        q[i] = math.sin(h)
        return tuple(q)
    return qmul(axis(2, rz), qmul(axis(1, ry), axis(0, rx)))


def read(path, fps=30.0, cycle=None):
    d = open(path, "rb").read()
    version = struct.unpack_from("<I", d, 23)[0]
    top = {n: (p, c) for n, p, c in _nodes(d, 27, len(d), version >= 7500)}
    models, curve_nodes, curves = {}, {}, {}
    for name, props, kids in top["Objects"][1]:
        if name == "Model":
            m = {"name": props[1].split(":")[-1] if props[1].startswith("mixamorig:") else props[1], "t": (0.0, 0.0, 0.0),
                 "r": (0.0, 0.0, 0.0), "pre": (0.0, 0.0, 0.0)}
            for kn, kp, kc in kids:
                if kn == "Properties70":
                    for pn, pp, _ in kc:
                        if pp[0] == "Lcl Translation":
                            m["t"] = tuple(pp[4:7])
                        elif pp[0] == "Lcl Rotation":
                            m["r"] = tuple(pp[4:7])
                        elif pp[0] == "PreRotation":
                            m["pre"] = tuple(pp[4:7])
            models[props[0]] = m
        elif name == "AnimationCurveNode":
            curve_nodes[props[0]] = {}
        elif name == "AnimationCurve":
            kid = {kn: kp for kn, kp, _ in kids}
            curves[props[0]] = (kid["KeyTime"][0], kid["KeyValueFloat"][0])
    parent, driven = {}, {}
    for name, props, _ in top["Connections"][1]:
        kind, child, par = props[0], props[1], props[2]
        if kind == "OO" and child in models and par in models:
            parent[child] = par
        elif kind == "OP" and child in curve_nodes and par in models:
            driven[(par, props[3])] = child
        elif kind == "OP" and child in curves and par in curve_nodes:
            curve_nodes[par][props[3][-1]] = child

    def sample(cid, t, default):
        if cid is None:
            return default
        times, values = curves[cid]
        if t <= times[0]:
            return values[0]
        if t >= times[-1]:
            return values[-1]
        lo, hi = 0, len(times) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if times[mid] <= t:
                lo = mid
            else:
                hi = mid
        k = (t - times[lo]) / (times[hi] - times[lo])
        return values[lo] + (values[hi] - values[lo]) * k
    span = [c[0] for c in curves.values() if len(c[0]) > 1]
    t0, t1 = min(s[0] for s in span), max(s[-1] for s in span)
    count = int(round((t1 - t0) / SECOND * fps)) + 1
    step = SECOND / fps
    if cycle:                          # a looping clip as exactly this many frames, the last one before it comes round
        count, step = cycle, (t1 - t0) / cycle
    bones = {m["name"]: {"parent": models[parent[i]]["name"] if i in parent else None, "t": m["t"], "pre": euler(*m["pre"])}
             for i, m in models.items()}
    frames = []
    for f in range(count):
        t = t0 + f * step
        frame = {}
        for i, m in models.items():
            vals = []
            for prop, default in (("Lcl Translation", m["t"]), ("Lcl Rotation", m["r"])):
                node = curve_nodes.get(driven.get((i, prop)), {})
                vals.append(tuple(sample(node.get(a), t, default[k]) for k, a in enumerate("XYZ")))
            frame[m["name"]] = (vals[0], qmul(bones[m["name"]]["pre"], euler(*vals[1])))
        frames.append(frame)
    return bones, frames, fps


if __name__ == "__main__":
    import sys
    bones, frames, fps = read(sys.argv[1])
    print(len(bones), "bones,", len(frames), "frames at", fps)
    print("roots:", [b for b, v in bones.items() if v["parent"] is None], "pre-rotations:", sum(1 for v in bones.values() if abs(v["pre"][3]) < 0.9999))
    for b in ("Hips", "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "Spine", "LeftArm"):
        print(b, bones[b]["parent"], [round(v, 2) for v in bones[b]["t"]])
    hips = [fr["Hips"][0] for fr in frames]
    print("hips x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f" % (min(h[0] for h in hips), max(h[0] for h in hips), min(h[1] for h in hips),
                                                           max(h[1] for h in hips), min(h[2] for h in hips), max(h[2] for h in hips)))
    # where the left foot is, relative to the hips, through the clip
    def world(frame, bone):
        chain = []
        while bone:
            chain.append(bone)
            bone = bones[bone]["parent"]
        pos, rot = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)
        for b in reversed(chain):
            t, q = frame[b]
            off = qrot(rot, t)
            pos = tuple(p + o for p, o in zip(pos, off))
            rot = qmul(rot, q)
        return pos
    for f in range(0, len(frames), max(1, len(frames) // 8)):
        l, r, h = world(frames[f], "LeftFoot"), world(frames[f], "RightFoot"), world(frames[f], "Hips")
        print(f, "L foot y %.1f z %.1f | R foot y %.1f z %.1f | hips y %.1f z %.1f" % (l[1], l[2] - h[2], r[1], r[2] - h[2], h[1], h[2]))
