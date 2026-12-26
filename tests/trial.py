"""Tries the add-on in Blender with the real MPFB, in the background. MPFB must be switched on, so no --factory-startup:
    blender --background --python-exit-code 1 --python trial.py -- man C:\\out\\folder [C:\\godot\\project\\characters]
Prints one line per check, FAIL where something is wrong, and renders pictures into the folder; without pictures, in a third of the time, when NO_PICTURES is set.
A check's name begins with the requirements it is for."""
import json
import math
import os
import sys
import time

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import character_builder as cb                                  # noqa: E402
import measure                                                  # noqa: E402

who, out, *rest = sys.argv[sys.argv.index("--") + 1:]
os.makedirs(out, exist_ok=True)
failed = []
with open(os.path.join(HERE, "face_shapes.json"), encoding="utf-8") as f:
    FACE_SHAPES = sum(json.load(f).values(), [])                 # 52 ARKit and 15 of Meta's for speech


def check(what, ok, more=""):
    print("%s  %s  %s" % ("ok  " if ok else "FAIL", what, more), flush=True)
    if not ok:
        failed.append(what)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
cb.register()
character, core = cb.character, cb.core
t = time.time()
check("BOD-01, BOD-02  new " + who, bpy.ops.character_builder.new(who=who) == {"FINISHED"}, "%.1f s" % (time.time() - t))
rig = character.rig_of(bpy.context.object)
s, lib, parts = rig.character_builder, character.library(who), character.parts(rig)
skin = parts["skin"]
keys = skin.data.shape_keys.key_blocks
s.relief = False                                                # the checks are made on the plain mesh
at = lambda o: character.read(o.data.vertices)
start = at(skin)


def seen(o):
    """The points as they are drawn: rig and shapes in."""
    bpy.context.view_layer.update()
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return character.read(e.data.vertices)


off = np.abs(start * 1000 - lib.build(who=who).skin)[lib.soft[:, lib.index["head"]] < 1e-6].max()        # the head has MPFB's face on it
check("the skin is the library's average body", off < 0.1, "%.3f mm" % off)
face = [k.name for k in keys if not k.name.startswith("fix_") and k.name != "Basis"]
check("FAC-03, FAC-04  face shapes: 52 ARKit and 15 speech, by name", set(face) == set(FACE_SHAPES), "%d, and %d corrective; odd ones %s" % (
    len(face), sum(k.name.startswith("fix_") for k in keys), sorted(set(face) ^ set(FACE_SHAPES))))
check("nothing of MPFB's helpers is left", len(start) == 13380 and all([m.type for m in o.modifiers if m.show_render] == ["ARMATURE"] for o in parts.values())
      and {g.name for g in skin.vertex_groups} == set(lib.bones), "%d points" % len(start))
check("every part has a colour", all(o.data.materials and all(o.data.materials) for o in parts.values()), str([m.name for o in parts.values() for m in o.data.materials]))
see_through = {k for k, o in parts.items() if o.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].is_linked}
check("only brows and lashes are see-through", see_through == {"eyebrows", "eyelashes"}, str(sorted(see_through)))
check("FAC-01, FAC-02  face parts", set(parts) >= {"skin", "eyes", "teeth", "tongue", "eyebrows", "eyelashes"}, str(sorted(parts)))
for n in ("jawOpen", "eyeBlinkLeft", "mouthSmileLeft"):
    k = keys.get(n)
    if k is None:
        check("shape " + n, False, "not there")
        continue
    a = seen(skin)
    k.value = 1
    d = np.linalg.norm(seen(skin) - a, axis=1) * 1000
    k.value = 0
    check("shape %s moves the face" % n, 2 < d.max() < 80 and (d > 0.5).sum() > 20, "most %.1f mm, %d points" % (d.max(), (d > 0.5).sum()))

check("no shape is on at the start", not [k.name for k in keys[1:] if k.value], str([k.name for k in keys[1:] if k.value]))
k = keys.get("jawOpen")
if k and "teeth" in parts:
    a = seen(parts["teeth"])
    k.value = 1
    d = np.linalg.norm(seen(parts["teeth"]) - a, axis=1).max() * 1000
    k.value = 0
    check("the lower teeth go with the jaw", d > 2, "most %.1f mm" % d)

for shape, part in (("eyeBlinkLeft", "eyelashes"), ("eyeLookUpLeft", "eyes"), ("browInnerUp", "eyebrows"), ("tongueOut", "tongue"), ("viseme_aa", "teeth"), ("viseme_aa", "tongue")):
    a = seen(parts[part])
    keys[shape].value = 1
    d = np.linalg.norm(seen(parts[part]) - a, axis=1).max() * 1000
    keys[shape].value = 0
    check("%s%s moves the %s" % ("HAR-03  " if part in ("eyebrows", "eyelashes") else "", shape, part), d > 1, "most %.1f mm" % d)


def beside(part):
    """How far each point of a face part lies from the skin, in mm."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    hull = BVHTree.FromPolygons(seen(skin).tolist(), [p.vertices[:] for p in skin.data.polygons])
    return np.array([hull.find_nearest(Vector(p))[3] for p in seen(parts[part]).tolist()]) * 1000


rest_at, left_behind = {n: beside(n) for n in ("eyebrows", "eyelashes")}, {}
for shape in FACE_SHAPES:
    keys[shape].value = 1
    for n in rest_at:
        left_behind[n + " in " + shape] = float(np.abs(beside(n) - rest_at[n]).max())
    keys[shape].value = 0
most = max(left_behind, key=left_behind.get)
check("HAR-03  brows and lashes keep to the skin in all %d shapes" % len(FACE_SHAPES), left_behind[most] < 3.5, "at most %.1f mm off, the %s" % (left_behind[most], most))


def eyes_fit(when):
    """The front of each eye lies where the library's own round eye has its front, and shut lids cover it."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    b, Q = lib.build(**character.settings(rig)), at(parts["eyes"]) * 1000
    shares, h = character._face_shares(s, lib), lib.index["head"]                            # where the other faces' sockets are
    Q -= sum(v * character.remembered(parts["eyes"], character.FACE + k) for k, v in shares.items()) * 1000 * b._S[h][0, 0] / lib.build(who=who)._S[h][0, 0]
    sides = [(Q[Q[:, 0] > 0], b.eyes[0]), (Q[Q[:, 0] <= 0], b.eyes[1])]
    off = max(max(abs((q[:, [0, 2]].min(0) + q[:, [0, 2]].max(0)) / 2 - e[[0, 2]]).max(), abs(q[:, 1].min() - e[1] + e[3])) for q, e in sides)
    for n in ("eyeBlinkLeft", "eyeBlinkRight"):
        keys[n].value = 1
    lids = BVHTree.FromPolygons((seen(skin) * 1000).tolist(), [p.vertices[:] for p in skin.data.polygons])
    for n in ("eyeBlinkLeft", "eyeBlinkRight"):
        keys[n].value = 0
    bare = sum(lids.ray_cast(Vector(p), Vector((0, -1, 0)))[0] is None for q, e in sides for p in q if p[1] < e[1])
    check("FAC-01, FAC-06  eyes in their sockets, " + when, off < 0.1 and bare == 0, "%.3f mm off, %d points not covered by shut lids" % (off, bare))


def mouth_shut(when):
    """No tooth and no part of the tongue lies outside the skin while the mouth is closed. One or two free ways out are a look between lips that only touch."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    hull = BVHTree.FromPolygons(seen(skin).tolist(), [p.vertices[:] for p in skin.data.polygons])
    ways = [Vector((x, -1, z)).normalized() for x in (-1.5, -0.7, 0, 0.7, 1.5) for z in (-0.4, 0, 0.4)] + [Vector((1, 0, 0)), Vector((-1, 0, 0))]
    out = {part: sum(sum(hull.ray_cast(Vector(p), w)[0] is None for w in ways) > 2 for p in seen(parts[part])) for part in ("teeth", "tongue")}
    check("FAC-02, FAC-06  teeth and tongue inside the shut mouth, " + when, not any(out.values()), str(out))


eyes_fit("average")
mouth_shut("average")
for when, d in (("large head", dict(head=1.12)), ("small head", dict(head=0.9)), ("short", dict(height=1.5)), ("tall", dict(height=2.0)), ("old", dict(age=80)), ("thin", dict(fat=12)), ("fat", dict(fat=46, fat_neck=2.0))):
    for k, v in d.items():
        setattr(s, k, v)
    eyes_fit(when)
    mouth_shut(when)
    bpy.ops.character_builder.reset()

# the face goes with fat and age, and not only the neck
bony = lib.soft[:, lib.index["head"]] > 0.98
for when, d in (("thin", dict(fat=12)), ("full", dict(fat=46)), ("old", dict(age=80))):
    for k, v in d.items():
        setattr(s, k, v)
    move = (at(skin) - start)[bony]
    move = np.linalg.norm(move - np.median(move, 0), axis=1).max() * 1000        # without the way the whole head went
    check("the face of a%s %s person" % ("n" if when == "old" else "", when), move > 3, "moves %.1f mm" % move)
    bpy.ops.character_builder.reset()

# every dial: it answers, in good time, and goes back to where it was
slow = 0
for p in s.bl_rna.properties:
    if p.type != "FLOAT" or p.is_readonly or p.identifier in ("name",):
        continue
    for v in (p.hard_min, p.hard_max):
        was, t = getattr(s, p.identifier), time.time()
        setattr(s, p.identifier, v)
        slow = max(slow, time.time() - t)
        P = at(skin)
        if not np.isfinite(P).all() or np.abs(P - start).max() < 5e-4:
            check("dial %s at %g" % (p.identifier, v), abs(was - v) < 1e-6 or p.identifier.startswith("fat_"), "moves %.2f mm" % (1000 * np.abs(P - start).max()))
        setattr(s, p.identifier, was)
off = np.abs(at(skin) - start).max() * 1000
check("all dials back", off < 0.01, "%.4f mm; slowest change %.2f s" % (off, slow))
low = seen(skin)[:, 2].min() * 1000
check("feet on the floor", abs(low) < 8, "%.1f mm" % low)


# the relief: there, and gone when it is switched off
s.relief = True
a = seen(skin)
check("the relief gives a finer mesh", len(seen(skin)) > 3 * len(start), "%d and %d points" % (len(start), len(a)))
t = time.time()
s.muscle = 1.3
print("      one dial with the relief %.2f s" % (time.time() - t))
bpy.ops.character_builder.reset()


# ---------- pictures ----------
def scene():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 32, True
    sc.render.resolution_x, sc.render.resolution_y = 700, 1100
    sc.render.image_settings.file_format = "JPEG"
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.66, 0.72, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 3.2, 0.15, (0.9, 0.0, -0.75)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.type = "ORTHO"
    for o in (sun, cam):
        sc.collection.objects.link(o)
    sc.camera = cam
    return cam


cam = scene()


def picture(name, turn=0, tall=2.15, mid=0.95):
    if os.environ.get("NO_PICTURES"):
        return
    a = math.radians(turn)
    cam.data.ortho_scale = tall
    cam.location, cam.rotation_euler = (4 * math.sin(a), -4 * math.cos(a), mid), (math.pi / 2, 0, a)
    bpy.data.objects["Sun"].rotation_euler = (0.95, 0.0, a - 0.75)     # the light goes round with the camera, from its upper left
    bpy.context.scene.render.filepath = os.path.join(out, "%s_%s.jpg" % (who, name))
    bpy.ops.render.render(write_still=True)


def dials(**d):
    bpy.ops.character_builder.reset()
    for k, v in d.items():
        setattr(s, k, v)


def bend(bone, axis, degrees):
    """Turns a bone about one of the scene's axes, on top of what is there."""
    from mathutils import Matrix, Vector
    p = rig.pose.bones[bone]
    head = p.head.copy()
    p.matrix = Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, Vector(axis)) @ Matrix.Translation(-head) @ p.matrix
    bpy.context.view_layer.update()


def straight():
    for p in rig.pose.bones:
        p.matrix_basis.identity()
    bpy.context.view_layer.update()


bpy.context.view_layer.objects.active = rig
s.show_bone = s.show_muscle = True
for name, d in (("average", {}), ("lean", dict(fat=12)), ("old and heavy", dict(age=80, fat=38)), ("lean and muscular", dict(muscle=1.5, fat=12))):
    dials(**d)
    found = measure.bare(character.parts(rig))
    check("BOD-06  bone and muscle stay under the skin: " + name, sum(n for n, _ in found.values()) <= 2 and all(far < 0.5 for _, far in found.values()), str(found))
dials()
bend("thigh_l", (1, 0, 0), -80)
character.respond(rig)
found = measure.bare(character.parts(rig), 3)
check("a lifted leg does not tear the muscles", all(n < 40 and far < 15 for n, far in found.values()), str(found))
straight()
character.respond(rig)
s.show_bone = s.show_muscle = False
picture("average", 25)
picture("average_back", 205)
picture("face", 25, 0.36, character.library(who).build().eyes[0, 2] / 1000)
s.show_skin, s.show_muscle = False, True
picture("muscle", 25)
s.show_muscle, s.show_bone = False, True
picture("bone", 25)
s.show_bone, s.show_skin = False, True
eyes = lambda: at(parts["eyes"])[:, 2].mean()
for name, d in (("muscular", dict(muscle=1.5, fat=12)), ("thin", dict(muscle=0.75, fat=12)), ("heavy", dict(fat=38)), ("old", dict(age=80)), ("small", dict(height=1.5, shoulders=0.92, proportions=-0.6))):
    dials(**d)
    picture(name, 25)
    if name == "muscular":
        picture("muscular_back", 205)
    if name == "old":
        picture("old_side", 90)
    if name in ("heavy", "old", "thin"):
        picture("face_" + name, 25, 0.36, eyes())
dials()
for name, shapes in (("jaw", ["jawOpen"]), ("tongue", ["tongueOut"]), ("blink", ["eyeBlinkLeft", "eyeBlinkRight"]), ("smile", ["mouthSmileLeft", "mouthSmileRight"])):
    for k in shapes:
        keys[k].value = 1
    picture("face_" + name, 25, 0.36, eyes())
    bpy.ops.character_builder.rest_face()

# a body away from the average, with one arm raised and one knee bent, rendered.
soft = dict(age=35, fat=float(lib.at_fat[1]) * 100 + 5, height=lib.height / 1000 - 0.05, shoulders=1.07, muscle=0.92)
dials(**soft)
bend("upperarm_l", (0, 1, 0), -95)
bend("calf_r", (1, 0, 0), 60)
bpy.context.scene.frame_start = bpy.context.scene.frame_end = 1
check("ANI-02  apply response", bpy.ops.character_builder.apply_response() == {"FINISHED"})
v = {k.name: round(k.value, 2) for k in keys if k.name.startswith("fix_") and k.value > 0.01}
check("ANI-02  the skin answers the pose", any("arm" in k for k in v) and any("knee" in k for k in v), str(v))
picture("end_test", 25, 2.4, 1.0)
bpy.ops.character_builder.remove_response()
straight()
check("shapes off when straight again", max(k.value for k in keys if k.name.startswith("fix_")) < 0.02)
bpy.ops.character_builder.reset()

# a bend over several frames, stored and played back
p = rig.pose.bones["calf_l"]
p.rotation_mode = "XYZ"
sc = bpy.context.scene
sc.frame_end = 11
for f, a in ((1, 0), (6, 2.3), (11, 0)):
    p.rotation_euler = (a, 0, 0)
    p.keyframe_insert("rotation_euler", frame=f)


def played():
    v = []
    for f in (1, 3, 6, 9, 11):
        sc.frame_set(f)
        v.append([k.value for k in keys if k.name.startswith("fix_")])
    return np.array(v)


live = played()
bpy.ops.character_builder.apply_response()
kept = {f.data_path.split('"')[1]: len(f.keyframe_points) for f in character.curves(skin.data.shape_keys)}
check("ANI-06, ANI-02  every corrective shape has a key in every frame", kept == {k.name: 11 for k in keys if k.name.startswith("fix_")}, "%d shapes, %s keys" % (len(kept), sorted(set(kept.values()))))
s.live = False                                                  # as on a computer without this add-on
stored = played()
s.live = True
check("ANI-06  a stored bend is the live one", np.abs(live - stored).max() < 0.01 and live.max() > 0.9, "largest difference %.4f" % np.abs(live - stored).max())
sc.frame_set(1)
keys["jawOpen"].keyframe_insert("value", frame=1)                # the user's own animation of the face
bpy.ops.character_builder.remove_response()
left = [f.data_path for f in character.curves(skin.data.shape_keys)]
check("ANI-06  removing the stored response takes its keys and no others", left == ['key_blocks["jawOpen"].value'] and "character_builder_stored" not in rig and character.curves(rig), str(left))
keys["jawOpen"].driver_remove("value")
skin.data.shape_keys.animation_data_clear()
rig.animation_data_clear()
straight()

# saved, opened again, and still a character that its dials can change
s.fat = 30
was = at(skin)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, who + ".blend"))
bpy.ops.wm.open_mainfile(filepath=os.path.join(out, who + ".blend"))
rig = character.characters(bpy.context.scene)[0]
s, parts = rig.character_builder, character.parts(rig)
skin = parts["skin"]
keys = skin.data.shape_keys.key_blocks
off = np.abs(at(skin) - was).max() * 1000
s.fat = 31
s.fat = 30
check("BOD-16  the same after opening again", off < 0.01 and np.abs(at(skin) - was).max() * 1000 < 0.01, "%.4f mm" % off)
bpy.context.view_layer.objects.active = rig
bpy.ops.character_builder.reset()

# a second person beside the first, and each keeps its own dials
other = "woman" if who == "man" else "man"
bpy.ops.character_builder.new(who=other)
two = character.rig_of(bpy.context.object)
check("two characters", two != rig and two["character_builder_who"] == other, "%s, %s" % (rig.name, two.name))
two.character_builder.fat = 30
off = np.abs(at(skin) - start).max() * 1000
check("the first is left alone", off < 0.01, "%.4f mm" % off)

if rest:
    bpy.context.view_layer.objects.active = rig
    os.makedirs(rest[0], exist_ok=True)
    path = os.path.join(rest[0], who + ".glb")
    t = time.time()
    check("GDT-05  export", bpy.ops.character_builder.export_godot(filepath=path) == {"FINISHED"} and os.path.exists(path), "%.1f s, %.1f MB" % (time.time() - t, os.path.getsize(path) / 1e6))
    fats = lib.at_fat * 100
    for name, d in (("soft", soft), ("old", dict(age=80)), ("muscular", dict(muscle=1.5, fat=fats[0])), ("thin", dict(muscle=core.LIMITS["muscle"][0], fat=fats[0])), ("heavy", dict(fat=fats[-1]))):
        dials(**d)
        path = os.path.join(rest[0], "%s_%s.glb" % (who, name))
        check("GDT-05  export of the %s body" % name, bpy.ops.character_builder.export_godot(filepath=path) == {"FINISHED"} and os.path.exists(path))
print("%d checks failed %s" % (len(failed), failed))
sys.exit(1 if failed else 0)
