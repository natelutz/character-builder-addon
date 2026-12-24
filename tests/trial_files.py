"""Tries what the add-on writes and reads, in Blender with the real MPFB, in the background:
    blender --background --python-exit-code 1 --python trial_files.py -- man C:\\out\\folder [installed]
With "installed" at the end it uses the add-on that was installed from its .zip, and not the one in this folder.
Prints one line per check, FAIL where something is wrong."""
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


def path(*n):
    p = os.path.join(out, *n)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def far(a, b):
    return 1000 * float(np.abs(a - b).max()) if len(a) == len(b) else 1e9


check("the panel is there", all(hasattr(bpy.types, n) for n in dir(bpy.types) if n.startswith("CHARACTER_BUILDER_PT")) and any(n.startswith("CHARACTER_BUILDER_PT") for n in dir(bpy.types)))
check("new", ops.new(who=who) == {"FINISHED"})
rig = character.rig_of(bpy.context.object)
s = rig.character_builder
for k, v in DIALS.items():
    setattr(s, k, v)
s.relief = True
want = at(character.parts(rig)["skin"])

check("save settings", ops.save_settings(filepath=path("me.json")) == {"FINISHED"})
print("      ", json.load(open(path("me.json"))))
check("new from settings", ops.build_from_settings(filepath=path("me.json")) == {"FINISHED"})
twin = character.rig_of(bpy.context.object)
off = far(at(character.parts(twin)["skin"]), want)
check("it is the same person", twin != rig and off < 0.1, "%.4f mm" % off)
open(path("bad.json"), "w").write("[1]")
try:
    ops.build_from_settings(filepath=path("bad.json"))
    check("a broken settings file is refused", False)
except RuntimeError as e:
    check("a broken settings file is refused", "Traceback" not in str(e), str(e).strip())

bpy.context.view_layer.objects.active = rig
check("export to Godot", ops.export_godot(filepath=path("godot", "me.glb")) == {"FINISHED"})
size = os.path.getsize(path("godot", "me.glb"))
check("credits beside it", any("credit" in n.lower() for n in os.listdir(path("godot", ""))), str(sorted(os.listdir(path("godot", "")))))
s.fat = 20
check("export over the last one", ops.export_godot(filepath=path("godot", "me.glb")) == {"FINISHED"} and os.path.getsize(path("godot", "me.glb")) != size)
s.fat = DIALS["fat"]
check("export to a Blender file", ops.export_blender(filepath=path("blend", "me.blend")) == {"FINISHED"})
check("credits beside it", any("credit" in n.lower() for n in os.listdir(path("blend", ""))), str(sorted(os.listdir(path("blend", "")))))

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
    check(how + ": the same body", off < 0.1, "%.4f mm" % off)
    check(how + ": relief and textures are inside", all(i.has_data or i.packed_file for i in bpy.data.images if i.users and i.source != "VIEWER"), str([(i.name, i.has_data) for i in bpy.data.images]))
    if not link:
        r.character_builder.fat = 20
        check("the dials still work on an appended person", far(at(skin), want) > 2)
        bone = r.pose.bones["lowerarm_l"]
        bone.rotation_mode, bone.rotation_euler = "XYZ", (1.2, 0, 0)
        bpy.context.view_layer.objects.active = r
        check("the pose response still works on them", ops.apply_response() == {"FINISHED"})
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
