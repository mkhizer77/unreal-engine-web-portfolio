"""Puts a knitted beanie on the rigged avatar. Run with Blender, not Unreal:

    /Applications/Blender.app/Contents/MacOS/Blender -b --python WebSpike/Tools/blender_add_beanie.py -- \
        WebSpike/SourceArt/avatar/KhizerWinterRigged_v2.glb \
        WebSpike/SourceArt/beanie/beanie_oluwaphemi.glb \
        WebSpike/SourceArt/avatar/KhizerWinterRigged_v4.glb

The beanie is "Beanie" by oluwaphemi (CC-BY 4.0): a cloth-simulated 2x2 rib knit with a turned-up cuff, two layers
thick, with colour, roughness and normal maps. It is set on the head whole (lengthened front to back, tilted back, rim just above the
eyebrows) so its folds stay as they were made; then, direction by direction from the middle of the head, all its
layers are moved in or out together by the little it takes for the cuff to sit on the head and for nothing of the
head to come through. Its grey yarn is tinted beige. The hair it covers is removed, the hair just below its rim is
pressed flat so it tucks under the cuff, and the hat is skinned to the Head bone as a fifth material slot called
"beanie", which build_gate_scene.py leaves as imported.
"""
import math
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

AVATAR_SRC, HAT_SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:3]

# The avatar's rest pose is in metres, Z up, face towards -Y.
CENTRE = Vector((0.0, 0.017, 1.700))      # inside the head; directions are measured from here
RIM_FRONT_Z = 1.720                        # the rim at the forehead: just above the eyebrows
RIM_MID_Y = 0.010                          # the middle of the rim, front to back
TILT = math.radians(25)                    # the rim's slope down towards the nape, so the cuff crosses the ears
SCALE = (1.0, 1.10, 1.0)                   # the hat was made for a head as wide as this one, but shorter front to back
CLEAR = 0.003                              # the hat's inside stays this far off the head
SNUG_BAND = 0.035                          # this far up from the rim the hat is drawn in to the head, not only let out
HAIR_BAND = 0.030                          # hair this far below the rim is pressed towards the scalp
COLOR = (0.78, 0.69, 0.54)                 # beige, as sRGB: what the yarn's mean grey becomes

SIDE, ALONG, UP = Vector((1.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), Vector((0.0, 0.0, 1.0))
N_TH, N_EL, EL_MIN = 240, 110, math.radians(-75)


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


def direction(th, e):
    """th is 90 degrees at the face, 0 and 180 at the ears, -90 at the back; e is the elevation."""
    return (SIDE * math.cos(th) + ALONG * math.sin(th)) * math.cos(e) + UP * math.sin(e)


def polar(p):
    rel = p - CENTRE
    return math.atan2(rel.dot(ALONG), rel.dot(SIDE)), math.asin(max(-1.0, min(1.0, rel.dot(UP) / rel.length))), rel.length


def outer(tree, d):
    """How far out from the centre the surface is in direction d, seen from outside (so ears count), or None."""
    hit = tree.ray_cast(CENTRE + d * 0.5, -d, 0.5)
    return None if hit[0] is None else (hit[0] - CENTRE).length


def inner(tree, d):
    """How far out from the centre the surface first is in direction d, or None."""
    hit = tree.ray_cast(CENTRE, d, 0.5)
    return None if hit[0] is None else (hit[0] - CENTRE).length


def load_avatar():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=AVATAR_SRC)
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and not o.parent:         # the importer's bone-shape helper
            bpy.data.objects.remove(o)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    body = next(o for o in bpy.data.objects if o.type == 'MESH')
    return arm, body


def scalp_tree(body):
    """A BVH of the skin (body material only), in world space."""
    me = body.data
    bi = next(i for i, m in enumerate(me.materials) if "body" in m.name)
    verts = [body.matrix_world @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons if p.material_index == bi]
    return BVHTree.FromPolygons(verts, polys)


def load_hat():
    """The hat as one welded, smooth-shaded mesh in world space, with its material and first UV map."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=HAT_SRC)
    new = set(bpy.data.objects) - before
    src = next(o for o in new if o.type == 'MESH')
    mat = src.data.materials[0]
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bm.transform(src.matrix_world)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)      # the file splits vertices along UV seams
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("beanie")
    bm.to_mesh(me)
    bm.free()
    for o in new:
        bpy.data.objects.remove(o)
    for name in [a.name for a in me.attributes if a.name in ("custom_normal", "sharp_edge", "sharp_face")]:
        me.attributes.remove(me.attributes[name])
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    me.uv_layers[0].name = "UVMap"
    me.materials.clear()
    me.materials.append(mat)
    hat = bpy.data.objects.new("beanie", me)
    bpy.context.scene.collection.objects.link(hat)
    return hat, mat


def seat_hat(hat):
    """Scales the hat, tilts it back and sets it on the head, whole."""
    me = hat.data
    pts = [v.co.copy() for v in me.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    mid = (lo + hi) / 2

    def rim_point(sign):
        """The lowest point of the rim at the front (sign -1) or the back (+1) of the hat as made."""
        near = [p for p in pts if abs(p.x - mid.x) < 0.03 and (p.y - mid.y) * sign > 0]
        return min(near, key=lambda p: p.z)

    front, back = rim_point(-1), rim_point(1)
    made = math.atan2(front.z - back.z, back.y - front.y)
    turn = Matrix.Rotation(-(TILT - made), 4, 'X')               # the back of the rim goes down
    m = turn @ Matrix.Diagonal((*SCALE, 1.0)) @ Matrix.Translation(-mid)
    f2, b2 = m @ front, m @ back
    move = Vector((0.0, RIM_MID_Y - (f2.y + b2.y) / 2, RIM_FRONT_Z - f2.z))
    me.transform(Matrix.Translation(move) @ m)
    print(f"BEANIE seated: rim made at {math.degrees(made):.1f} deg, turned to {math.degrees(TILT):.1f}")


class Rim:
    """The hat's rim: the lowest elevation, seen from the centre, at which the hat is found, round the head."""

    def __init__(self, tree):
        self.table = []
        for i in range(N_TH):
            th = -math.pi + 2 * math.pi * i / N_TH
            lo, hi = EL_MIN, math.radians(30)
            for _ in range(22):
                mid = (lo + hi) / 2
                if inner(tree, direction(th, mid)) is None:
                    lo = mid
                else:
                    hi = mid
            self.table.append(hi)
        # one ray can slip between two folds: even the table out
        t = np.array(self.table)
        self.table = list((np.roll(t, 1) + 2 * t + np.roll(t, -1)) / 4)

    def __call__(self, th):
        x = (th + math.pi) / (2 * math.pi) * N_TH
        i = int(math.floor(x))
        f = x - i
        return self.table[i % N_TH] * (1 - f) + self.table[(i + 1) % N_TH] * f


def covered_hull(body, rim):
    """The convex hull of the skin the hat covers. A knit stretches straight from the skull over the ears; the hat
    is kept off this hull instead of off the skin itself."""
    me = body.data
    bi = next(i for i, m in enumerate(me.materials) if "body" in m.name)
    idx = {v for p in me.polygons if p.material_index == bi for v in p.vertices}
    bm = bmesh.new()
    for i in idx:
        p = body.matrix_world @ me.vertices[i].co
        if (p - CENTRE).length < 0.17:
            th, e, _ = polar(p)
            if e > rim(th) + math.radians(1.0):
                bm.verts.new(p)
    out = bmesh.ops.convex_hull(bm, input=bm.verts)
    junk = list({g for g in out["geom_interior"] + out["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    bmesh.ops.delete(bm, geom=junk, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def blur(field, weight, passes=3):
    """Evens a field out over its neighbours (round the head it wraps), counting only cells that have a value."""
    k = np.array([1.0, 2.0, 1.0])
    for _ in range(passes):
        for axis, wrap in ((0, True), (1, False)):
            num, den = np.zeros_like(field), np.zeros_like(field)
            for off, kw in zip((-1, 0, 1), k):
                if wrap:
                    f, w = np.roll(field * weight, off, axis), np.roll(weight, off, axis)
                else:
                    pad = [(1, 1) if a == axis else (0, 0) for a in range(2)]
                    sl = [slice(None)] * 2
                    sl[axis] = slice(1 + off, 1 + off + field.shape[axis])
                    f = np.pad(field * weight, pad, mode='edge')[tuple(sl)]
                    w = np.pad(weight, pad, mode='edge')[tuple(sl)]
                num += f * kw
                den += w * kw
            field = np.where(den > 1e-9, num / np.maximum(den, 1e-9), 0.0)
            weight = np.minimum(1.0, den)
    return field


def fit_hat(hat, body):
    """Moves the hat's layers in or out, together, until its inside sits just off the head. Returns its rim."""
    me = hat.data
    bm = bmesh.new()
    bm.from_mesh(me)
    tree = BVHTree.FromBMesh(bm)
    rim = Rim(tree)
    hull = covered_hull(body, rim)
    move = np.zeros((N_TH, N_EL))
    known = np.zeros((N_TH, N_EL))
    for i in range(N_TH):
        th = -math.pi + 2 * math.pi * i / N_TH
        for j in range(N_EL):
            e = EL_MIN + (math.pi / 2 - EL_MIN) * j / (N_EL - 1)
            d = direction(th, e)
            r_hat, r_head = inner(tree, d), outer(hull, d)
            if r_hat is None or r_head is None:
                continue
            want = r_head + CLEAR - r_hat                        # > 0: the head would come through here
            above = (e - rim(th)) * r_hat                        # how far up the hat from its rim
            snug = 1.0 - smoothstep((above - SNUG_BAND) / 0.03)
            move[i, j] = max(want, 0.0) if want > 0 else max(want, -0.03) * snug
            known[i, j] = 1.0
    let_out = np.where(known > 0, np.maximum(move, 0.0), 0.0)
    move = blur(move, known)
    move = np.maximum(move, let_out)                             # evened out, but never less than is needed
    moved, most = 0, 0.0
    for v in bm.verts:
        th, e, r = polar(v.co)
        x = (th + math.pi) / (2 * math.pi) * N_TH
        y = min(max((e - EL_MIN) / (math.pi / 2 - EL_MIN) * (N_EL - 1), 0.0), N_EL - 1.001)
        i, j = int(math.floor(x)), int(math.floor(y))
        fx, fy = x - i, y - j
        i0, i1 = i % N_TH, (i + 1) % N_TH
        dr = (move[i0, j] * (1 - fx) + move[i1, j] * fx) * (1 - fy) + (move[i0, j + 1] * (1 - fx) + move[i1, j + 1] * fx) * fy
        if abs(dr) > 1e-5:
            v.co = CENTRE + (v.co - CENTRE) * ((r + dr) / r)
            moved += 1
            most = max(most, abs(dr))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # report what still comes through
    tree = BVHTree.FromBMesh(bm)
    through = 0
    for i in range(0, N_TH, 2):
        for j in range(0, N_EL, 2):
            d = direction(-math.pi + 2 * math.pi * i / N_TH, EL_MIN + (math.pi / 2 - EL_MIN) * j / (N_EL - 1))
            r_hat, r_head = inner(tree, d), outer(hull, d)
            if r_hat is not None and r_head is not None and r_hat < r_head:
                through += 1
    bm.to_mesh(me)
    bm.free()
    print(f"BEANIE fitted: {len(me.vertices)} verts, {len(me.polygons)} faces; moved {moved} verts by up to "
          f"{most * 1000:.1f} mm; head still through in {through} directions")
    return Rim(tree)


def tint(mat):
    """Turns the hat's grey yarn beige, and names its textures."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    base = bsdf.inputs["Base Color"].links[0].from_node.image
    n = base.size[0] * base.size[1]
    px = np.empty(n * 4, dtype=np.float32)
    base.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    yarn = px[:, :3].max(1) > 0.08                               # the rest of the sheet is empty and black
    grey = px[yarn, :3].mean()
    px[:, :3] = np.clip(px[:, :3] / grey * np.array(COLOR, dtype=np.float32), 0.0, 1.0)
    px[~yarn, :3] = np.array(COLOR, dtype=np.float32) * 0.9      # so the seams do not bleed black
    base.pixels.foreach_set(px.ravel())
    base.name = "beanie_color"
    base.pack()
    for node in nt.nodes:
        if node.type == 'TEX_IMAGE' and node.image and node.image is not base:
            node.image.name = "beanie_normal" if node.outputs["Color"].links[0].to_node.type == 'NORMAL_MAP' else "beanie_orm"
    mat.name = "beanie"
    mat.use_backface_culling = False
    print(f"BEANIE tinted: yarn's mean grey {grey:.3f} -> {COLOR}")


def tuck_hair(body, tree, rim):
    """Removes the hair the hat covers, and presses the hair just below the rim towards the scalp."""
    me = body.data
    hi = next(i for i, m in enumerate(me.materials) if "hair" in m.name)
    mw, inv = body.matrix_world, body.matrix_world.inverted()
    bm = bmesh.new()
    bm.from_mesh(me)
    hair_faces = [f for f in bm.faces if f.material_index == hi]
    height = {}
    for f in hair_faces:
        for v in f.verts:
            th, e, r = polar(mw @ v.co)
            height[v] = (e - rim(th)) * r                       # how far above the rim, along the head
    gone = [f for f in hair_faces if all(height[v] > 0.004 for v in f.verts)]
    bmesh.ops.delete(bm, geom=gone, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    pressed = 0
    for v, h in height.items():
        if not v.is_valid or h < -HAIR_BAND:
            continue
        p = mw @ v.co
        q, n, _, d = tree.find_nearest(p)
        if q is None:
            continue
        want = 0.0015 + (d - 0.0015) * smoothstep(-h / HAIR_BAND) if h < 0 else 0.0015
        if want < d:
            out = (p - q).normalized() if (p - q).dot(n) > 0 else n
            v.co = inv @ (q + out * want)
            pressed += 1
    bm.to_mesh(me)
    bm.free()
    print(f"HAIR: removed {len(gone)} faces under the hat, pressed {pressed} verts below the rim")


def main():
    arm, body = load_avatar()
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    skin = scalp_tree(body)
    hat, mat = load_hat()
    seat_hat(hat)
    rim = fit_hat(hat, body)
    tint(mat)
    tuck_hair(body, skin, rim)
    # skinned wholly to the head, and joined to the avatar's mesh
    hat.data.transform(body.matrix_world.inverted())
    hat.matrix_world = body.matrix_world
    hat.vertex_groups.new(name="Head").add(range(len(hat.data.vertices)), 1.0, 'REPLACE')
    for o in bpy.context.selected_objects:
        o.select_set(False)
    hat.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    arm.data.pose_position = 'POSE'
    print("SLOTS", [m.name for m in body.data.materials], "verts", len(body.data.vertices), "faces", len(body.data.polygons),
          "uv", [u.name for u in body.data.uv_layers])
    bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_animations=True,
                              export_animation_mode='ACTIONS', export_nla_strips=True, export_force_sampling=True,
                              export_skins=True, export_yup=True, export_apply=False, export_image_format='AUTO')
    print("WROTE", OUT)


main()
