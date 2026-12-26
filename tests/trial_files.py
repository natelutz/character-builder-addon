"""Tries what the add-on writes and reads, in Blender with the real MPFB, in the background:
    blender --background --python-exit-code 1 --python trial_files.py -- man C:\\out\\folder [installed]
With "installed" at the end it uses the add-on that was installed from its .zip, and not the one in this folder.
Prints one line per check, FAIL where something is wrong. A check's name begins with the requirements it is for."""
import json
import os
import sys

import bpy
import numpy as np

who, out, *rest = sys.argv[sys.argv.index("--") + 1:]
if rest:
    name = next(n for n in bpy.context.preferences.addons.keys() if n.endswith(".character_builder"))
    cb = sys.modules[name]
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import character_builder as cb
    cb.register()
character = sys.modules[cb.__name__ + ".character"]
ops = bpy.ops.character_builder
os.makedirs(out, exist_ok=True)
failed = []
DIALS = dict(fat=30, age=61, muscle=1.2, height=1.7, shoulders=1.06, fat_belly=1.5, fat_face=1.3)


def check(what, ok, more=""):
    print("%s  %s  %s" % ("ok  " if ok else "FAIL", what, more), flush=True)
    if not ok:
        failed.append(what)


def at(ob):
    bpy.context.view_layer.update()
    keys = ob.data.shape_keys
    return character.read(keys.key_blocks[0].data)


def seen(ob):
    """The points as they are drawn: rig and shapes in."""
    bpy.context.view_layer.update()
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return character.read(e.data.vertices)


def path(*n):
    p = os.path.join(out, *n)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def far(a, b):
    return 1000 * float(np.abs(a - b).max()) if len(a) == len(b) else 1e9


check("PUB-10  the panel is there", all(hasattr(bpy.types, n) for n in dir(bpy.types) if n.startswith("CHARACTER_BUILDER_PT")) and any(n.startswith("CHARACTER_BUILDER_PT") for n in dir(bpy.types)))
check("new", ops.new(who=who) == {"FINISHED"})
rig = character.rig_of(bpy.context.object)
s = rig.character_builder
for k, v in DIALS.items():
    setattr(s, k, v)
s.relief = True
want = at(character.parts(rig)["skin"])

check("save settings", ops.save_settings(filepath=path("me.json")) == {"FINISHED"})
print("      ", json.load(open(path("me.json"))))
check("BOD-17  new from settings", ops.build_from_settings(filepath=path("me.json")) == {"FINISHED"})
twin = character.rig_of(bpy.context.object)
off = far(at(character.parts(twin)["skin"]), want)
check("BOD-17  it is the same person", twin != rig and off < 0.1, "%.4f mm" % off)
good, there = json.load(open(path("me.json"))), len(bpy.data.objects)
for how, d in (("no settings at all", [1]), ("a word for a number", {**good, "fat": "lots"}), ("not a number", {**good, "fat": float("nan")}), ("a number without end", {**good, "fat": 10 ** 400}), ("an unknown skin tone", {**good, "skin_tone": "green"}),
               ("an unknown dial", {**good, "wings": 2})):
    with open(path("bad.json"), "w") as f:
        json.dump(d, f)
    try:
        ops.build_from_settings(filepath=path("bad.json"))
        said = "it was taken"
    except RuntimeError as e:
        said = str(e).strip()
    check("a broken settings file is refused: " + how, "bad.json" in said and "Traceback" not in said and len(bpy.data.objects) == there, said)

bpy.context.view_layer.objects.active = rig
check("GDT-05  export to Godot", ops.export_godot(filepath=path("godot", "me.glb")) == {"FINISHED"})
size = os.path.getsize(path("godot", "me.glb"))
NEEDED = ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/", "https://creativecommons.org/licenses/by/4.0/", "BodyParts3D", "The Database Center for Life Science", "Z-Anatomy",
          "University of Dundee", "say what you changed", "MakeHuman", "Faceunits 01", "Visemes 02")


def credited(file):
    beside = file.rsplit(".", 1)[0] + " credits.txt"
    text = open(beside, encoding="utf-8").read() if os.path.exists(beside) else ""
    return [n for n in NEEDED if n not in text]


check("PUB-05  Godot: licence and credits beside it", not credited(path("godot", "me.glb")), "missing: %s" % credited(path("godot", "me.glb")))
inside = json.loads(open(path("godot", "me.glb"), "rb").read()[20:].split(b"\0", 1)[0][:int.from_bytes(open(path("godot", "me.glb"), "rb").read()[12:16], "little")])["asset"].get("copyright", "")
check("PUB-05  Godot: and inside it", all(n in inside for n in ("BodyParts3D", "Z-Anatomy", "CC BY-SA 4.0")), inside)
s.fat = 20
check("GDT-06  export over the last one", ops.export_godot(filepath=path("godot", "me.glb")) == {"FINISHED"} and os.path.getsize(path("godot", "me.glb")) != size)
s.fat = DIALS["fat"]
check("ANI-01, GDT-05  export to a Blender file", ops.export_blender(filepath=path("blend", "me.blend")) == {"FINISHED"})
check("PUB-05  Blender: licence and credits beside it", not credited(path("blend", "me.blend")), "missing: %s" % credited(path("blend", "me.blend")))

# what must not leave with a character: where the user keeps their files, and files that are no pictures
with open(path("secret", "key.txt"), "w") as f:
    f.write("a private key " * 9)
tree = character.parts(rig)["teeth"].active_material.node_tree
planted = tree.nodes.new("ShaderNodeTexImage")
planted.image = bpy.data.images.new("planted", 4, 4)
planted.image.source, planted.image.filepath = "FILE", path("secret", "key.txt")
sly = tree.nodes.new("ShaderNodeTexImage")                      # a drawn picture has a size, whatever file it names
sly.image = bpy.data.images.new("sly", 8, 8)
sly.image.filepath_raw = path("secret", "key.txt")
group = bpy.data.node_groups.new("Group", "ShaderNodeTree")
deep, holder = group.nodes.new("ShaderNodeTexImage"), tree.nodes.new("ShaderNodeGroup")
deep.image, holder.node_tree = next(i for i in bpy.data.images if i.source == "FILE" and i != planted.image and os.path.exists(i.filepath_raw)).copy(), group
home = bpy.utils.resource_path("USER")                          # MPFB's pictures lie in it
pictures = {i.name: i.filepath_raw for i in bpy.data.images}
for how in ("as MPFB leaves them", "packed by the user"):
    if how == "packed by the user":
        for i in bpy.data.images:
            if i.source == "FILE" and i != planted.image and not i.packed_file:
                i.pack()
    bpy.context.view_layer.objects.active = rig
    done = ops.export_blender(filepath=path("blend", "private.blend")) == {"FINISHED"}
    data = open(path("blend", "private.blend"), "rb").read()
    check("ANI-01  pictures %s: the .blend names no folder of the user's" % how, done and data[:7] == b"BLENDER" and home.encode() not in data and path("secret").encode() not in data)
    check("ANI-01  pictures %s: a file that is no picture stays out" % how, b"a private key" not in data)
    check("ANI-01  pictures %s: the scene in hand keeps its own" % how, {i.name: i.filepath_raw for i in bpy.data.images} == pictures)
for i in bpy.data.images:
    if i.source == "FILE" and i.packed_file and os.path.exists(i.filepath_raw):
        i.unpack(method="REMOVE")
tree.nodes.remove(planted)
tree.nodes.remove(sly)
lost = next(i for i in bpy.data.images if i.source == "FILE" and i.users and not i.packed_file and os.path.exists(i.filepath_raw) and i != deep.image)
there, lost.filepath_raw = lost.filepath_raw, path("secret", "gone.png")
size = os.path.getsize(path("blend", "private.blend"))
try:
    said = str(ops.export_blender(filepath=path("blend", "private.blend")))
except RuntimeError as e:
    said = str(e)
check("ANI-01  a picture that is missing is named, and the last file stays", "gone.png" in said and "Traceback" not in said and os.path.getsize(path("blend", "private.blend")) == size, said)
lost.filepath_raw = there
tree.nodes.remove(holder)

# a bone somebody else added, with a name made to be read by Godot
bpy.ops.object.mode_set(mode="EDIT")
bad = rig.data.edit_bones.new('a=1\nscript=Resource("res://evil.gd");')
bad.head, bad.tail = (0, 0, 1), (0, 0, 1.1)
bad = bad.name
bpy.ops.object.mode_set(mode="OBJECT")
done = ops.export_godot(filepath=path("godot", "stranger.glb")) == {"FINISHED"}
said = "".join(open(path("godot", n), encoding="utf-8").read() for n in ("character_bone_map.tres", "stranger.glb.import"))
check("GDT-01  a stranger's bone name does not get into the files Godot reads", done and "\n" in bad and "evil" not in said and "LeftEye" in said)
bpy.ops.object.mode_set(mode="EDIT")
rig.data.edit_bones.remove(rig.data.edit_bones[bad])
bpy.ops.object.mode_set(mode="OBJECT")

# what a stranger's scene may hold
def nodes(p):
    b = open(p, "rb").read()
    return [n.get("name") for n in json.loads(b[20:20 + int.from_bytes(b[12:16], "little")])["nodes"]]


plain = nodes(path("godot", "me.glb"))
last = character.parts(rig)["skin"].data.name
size = os.path.getsize(path("godot", "me.glb"))
for n in ("Character", "Body"):
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(n, None))
bpy.context.view_layer.objects.active = rig
check("export beside objects called Character and Body", ops.export_godot(filepath=path("godot", "crowded.glb")) == {"FINISHED"} and nodes(path("godot", "crowded.glb")) == plain,
      str([n for n in nodes(path("godot", "crowded.glb")) if n not in plain]))
check("they keep their names", all(n in bpy.data.objects and bpy.data.objects[n].type == "EMPTY" for n in ("Character", "Body")))
s.show_skin = False
try:
    done = ops.export_godot(filepath=path("godot", "hidden.glb")) == {"FINISHED"}
except RuntimeError as e:
    done = print("      ", e)
check("export with the skin switched off", done and nodes(path("godot", "hidden.glb")) == plain and abs(os.path.getsize(path("godot", "hidden.glb")) - size) < 0.02 * size)
s.show_skin = True
lamp = bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "POINT"))
empty = bpy.data.objects.new("Holder", None)
for o in (lamp, empty):
    bpy.context.scene.collection.objects.link(o)
    o.parent = rig
try:
    done = ops.export_blender(filepath=path("blend", "lamp.blend")) == {"FINISHED"}
except (RuntimeError, AttributeError) as e:
    done = print("      ", e)
check("export to a Blender file with a light on the rig", done)

for link in (False, True):
    how = "linked" if link else "appended"
    bpy.ops.wm.read_homefile(use_empty=True)
    with bpy.data.libraries.load(path("blend", "me.blend"), link=link) as (a, b):
        b.collections = a.collections
    top = b.collections[0]
    if link:
        o = bpy.data.objects.new("me", None)
        o.instance_type, o.instance_collection = "COLLECTION", top
        bpy.context.scene.collection.objects.link(o)
    else:
        bpy.context.scene.collection.children.link(top)
    r = next(o for o in top.all_objects if o.type == "ARMATURE")
    skin = character.parts(r)["skin"]
    off = far(at(skin), want)
    check("ANI-01  " + how + ": the same body", off < 0.1, "%.4f mm" % off)
    check("ANI-01  " + how + ": relief and textures are inside", all(i.has_data or i.packed_file for i in bpy.data.images if i.users and i.source != "VIEWER"), str([(i.name, i.has_data) for i in bpy.data.images]))
    if not link:
        r.character_builder.fat = 20
        check("BOD-16  the dials still work on an appended person", far(at(skin), want) > 2)
        bone = r.pose.bones["lowerarm_l"]
        bone.rotation_mode, bone.rotation_euler = "XYZ", (1.2, 0, 0)
        bpy.context.view_layer.objects.active = r
        check("ANI-01, ANI-02  the pose response still works on them", ops.apply_response() == {"FINISHED"})
        still = seen(skin)
        bone.rotation_euler = (0, 0, 0)
        check("ANI-01  the rig poses the body", np.linalg.norm(seen(skin) - still, axis=1).max() > 0.1)

# a character linked into a scene and posed there; then the character is changed and exported again
scene = path("blend", "scene.blend")


def played():
    """The skin on the clip's first and last frame, and the character that plays it."""
    r = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE" and "character_builder_who" in o and not o.library and o.override_library)
    out = []
    for f in (1, 10):
        bpy.context.scene.frame_set(f)
        out.append(seen(character.parts(r)["skin"]))
    return out


bpy.ops.wm.read_homefile(use_empty=True)
ops.new(who=who)
near = character.rig_of(bpy.context.object)                      # someone made in the scene itself, beside the linked one
near.name = "Near"
with bpy.data.libraries.load(path("blend", "me.blend"), link=True) as (a, b):
    b.collections = a.collections
top = b.collections[0]
bpy.context.scene.collection.children.link(top)
mine = top.override_hierarchy_create(bpy.context.scene, bpy.context.view_layer, do_fully_editable=True)
r = next(o for o in mine.all_objects if o.type == "ARMATURE")
bone = r.pose.bones["lowerarm_l"]
bone.rotation_mode = "XYZ"
for f, a in ((1, 0), (10, 1.2)):
    bone.rotation_euler = (a, 0, 0)
    bone.keyframe_insert("rotation_euler", frame=f)
first = played()
bpy.ops.wm.save_as_mainfile(filepath=scene)
drawn = character.parts(near)["skin"].modifiers["Character relief"].texture.image
check("BOD-16  saving beside a linked character keeps the relief of the others", bool(drawn.packed_file))
bpy.ops.wm.read_homefile(use_empty=True)
ops.build_from_settings(filepath=path("me.json"))
character.rig_of(bpy.context.object).character_builder.fat = 40
check("ANI-07  a changed character exported over the last one", ops.export_blender(filepath=path("blend", "me.blend")) == {"FINISHED"})
bpy.ops.wm.open_mainfile(filepath=scene)
then = played()
check("ANI-07  the scene has the changed body", far(then[0], first[0]) > 10, "%.0f mm" % far(then[0], first[0]))
check("ANI-07  and its animation still plays", far(then[1], then[0]) > 100, "%.0f mm" % far(then[1], then[0]))

# an export that fails says so, and the last good file stays
bpy.ops.wm.read_homefile(use_empty=True)
ops.build_from_settings(filepath=path("me.json"))
rig = character.rig_of(bpy.context.object)
godot, blender_file = (sys.modules[cb.__name__ + "." + n] for n in ("godot", "blender_file"))


def broken(*_, **__):
    raise OSError("No space left on device")


for what, op, file, module in (("Godot", ops.export_godot, path("godot", "me.glb"), godot), ("Blender", ops.export_blender, path("blend", "me.blend"), blender_file)):
    before, names, scene_before = open(file, "rb").read(), sorted(os.listdir(os.path.dirname(file))), sorted(o.name for o in bpy.data.objects)
    for how, target in (("the disk is full", file), ("the credits can't be written", file), ("the folder is a file", os.path.join(path("me.json"), os.path.basename(file)))):
        real = module.os.replace, module.credits.write
        if how == "the disk is full":
            module.os.replace = broken
        elif target == file:
            module.credits.write = broken
        try:
            said = str(op(filepath=target))
        except RuntimeError as e:
            said = str(e).strip()
        finally:
            module.os.replace, module.credits.write = real
        check("GDT-07  %s export, %s: it says what failed" % (what, how), "failed" in said and "last good file was left alone" in said and "Traceback" not in said, said)
    check("GDT-07  %s: the last good file is as it was, and nothing half done beside it" % what, open(file, "rb").read() == before and sorted(os.listdir(os.path.dirname(file))) == names)
    check("GDT-07  %s: the scene is as it was" % what, sorted(o.name for o in bpy.data.objects) == scene_before)


def torn(d, f, **_):
    f.write("{")
    raise OSError("No space left on device")


before, real = open(path("me.json")).read(), blender_file.json.dump
blender_file.json.dump = torn
try:
    said = str(ops.save_settings(filepath=path("me.json")))
except RuntimeError as e:
    said = str(e).strip()
finally:
    blender_file.json.dump = real
check("the last good settings file is as it was when the disk is full", "last good file was left alone" in said and open(path("me.json")).read() == before and not os.path.exists(path("me.json.part")), said)
bpy.ops.wm.save_as_mainfile(filepath=path("open.blend"))
try:
    said = str(ops.export_blender(filepath=path("open.blend")))
except RuntimeError as e:
    said = str(e).strip()
check("it does not export over the file that is open", "the file that is open" in said, said)
check("the file window warns before it writes over a file", all(getattr(ops, n).get_rna_type().properties["check_existing"].default for n in ("export_godot", "export_blender", "save_settings")))

# the next person may get the names of the last one, as after an undo
relief, complexion = (sys.modules[cb.__name__ + "." + n] for n in ("relief", "complexion"))
bpy.ops.wm.read_homefile(use_empty=True)
other = "woman" if who == "man" else "man"
try:
    done = ops.new(who=other) == {"FINISHED"}
except (RuntimeError, IndexError) as e:
    done = print("      ", str(e)[-300:])
check("the other one, in a new file", done)
if done:
    r = character.rig_of(bpy.context.object)
    skin = character.parts(r)["skin"]
    skin.data.name = last                                       # Blender may or may not give it by itself
    drawn = skin.modifiers["Character relief"].texture.image


    def worked_out():
        relief.update(r)
        a = np.empty(len(drawn.pixels), np.float32)
        drawn.pixels.foreach_get(a)
        return [a, *complexion._kept(skin, character.library(other))]


    try:
        a = worked_out()
    except (IndexError, ValueError) as e:
        a = print("      ", e)
    relief._places.clear()
    complexion._shares.clear()
    check("with their own relief and colour, under the last one's name", skin.data.name == last and a and all(np.array_equal(x, y) for x, y in zip(a, worked_out())))
print("%d checks failed %s" % (len(failed), failed))
sys.exit(1 if failed else 0)
