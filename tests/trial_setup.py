"""Installs the add-on from its .zip into a Blender that has nothing yet, and tries what it says while something is missing. In the background:
    blender --background --python-exit-code 1 --python trial_setup.py -- character_builder-1.0.1.zip mpfb.zip packs_folder
Give it settings of its own first (the environment variable BLENDER_USER_RESOURCES, an empty folder): it installs into them, and takes a file of the add-on away for a while.
packs_folder holds MPFB's three packs, as downloaded. Prints one line per check, FAIL where something is wrong. A check's name begins with the requirements it is for."""
import os
import sys
import types

import bpy
import numpy as np

addon_zip, mpfb_zip, packs = sys.argv[sys.argv.index("--") + 1:][:3]
PACKS = (("MakeHuman system assets", "makehuman_system_assets_cc0.zip"), ("Faceunits 01", "faceunits01.zip"), ("Visemes 02", "visemes02.zip"))
failed = []


def check(what, ok, more=""):
    print("%s  %s  %s" % ("ok  " if ok else "FAIL", what, more), flush=True)
    if not ok:
        failed.append(what)


def install(path):
    return bpy.ops.extensions.package_install_files(filepath=os.path.abspath(path), repo="user_default", enable_on_install=True) == {"FINISHED"}


def new(who="man"):
    """What the user reads when it does not work, or "" when it does."""
    try:
        return "" if bpy.ops.character_builder.new(who=who) == {"FINISHED"} else "cancelled without a word"
    except RuntimeError as e:
        return str(e).strip()


if any(n.endswith((".mpfb", ".character_builder")) for n in bpy.context.preferences.addons.keys()) or os.environ.get("BLENDER_USER_RESOURCES") is None:
    sys.exit("Start this with an empty folder in BLENDER_USER_RESOURCES")
check("PUB-11  installs from its one file", install(addon_zip))
name = next((n for n in bpy.context.preferences.addons.keys() if n.endswith(".character_builder")), None)
check("PUB-11  and is switched on, with its tab", name is not None and hasattr(bpy.types, "CHARACTER_BUILDER_PT_main"), str(name))
cb = sys.modules[name]
character, core, mpfb_body = (sys.modules[name + "." + n] for n in ("character", "core", "mpfb_body"))

said = new()
check("PUB-07  without MPFB it stops and names it", "MPFB" in said and mpfb_body.MPFB_NEEDED in said and "Traceback" not in said, said)
assert install(mpfb_zip)
for title, file in PACKS:
    said = new()
    check("PUB-07  without the pack %s it stops and names it" % title, title in said and "Traceback" not in said, said)
    assert bpy.ops.mpfb.load_pack("EXEC_DEFAULT", filepath=os.path.join(os.path.abspath(packs), file)) == {"FINISHED"}
said = new()
check("PUB-11, BOD-01  with everything there it makes a man", said == "" and character.rig_of(bpy.context.object) is not None, said)



def warned():
    """What New man tells the user although it works."""
    heard = []
    done = sys.modules[name + ".panel"].CHARACTER_BUILDER_OT_new.execute(types.SimpleNamespace(who="man", report=lambda kind, text: heard.append(text)), bpy.context)
    return " ".join(heard) if done == {"FINISHED"} else "it did not go on"


# other versions
real, needed = mpfb_body._version, mpfb_body.BLENDER_NEEDED
mpfb_body._version = lambda *_: (2, 0, 17)
said = new()
check("PUB-08  an older MPFB: it says which was found and which is needed", "2.0.17" in said and "2.0.18" in said, said)
mpfb_body._version = lambda *_: (2, 1, 0)
said = warned()
check("PUB-08  a newer MPFB: it goes on and says both", "2.1.0" in said and "2.0.18" in said, said)
mpfb_body._version, mpfb_body.BLENDER_NEEDED = real, (bpy.app.version[0], bpy.app.version[1] + 1)
said = new()
check("PUB-08  an older Blender: it says which this is and which is needed", bpy.app.version_string in said and "%d.%d" % mpfb_body.BLENDER_NEEDED in said, said)
mpfb_body.BLENDER_NEEDED = (bpy.app.version[0], bpy.app.version[1] - 1)
said = warned()
check("PUB-08  a newer Blender: it goes on and says both", bpy.app.version_string in said and "%d.%d" % mpfb_body.BLENDER_NEEDED in said, said)
mpfb_body.BLENDER_NEEDED = needed

# the bodies' own files, which were worked out from the atlas
for file in ("lib_man.npz", "layers_man.npz", "relief_man.npz"):
    path, before = os.path.join(character.DATA, file), len(bpy.data.objects)
    os.rename(path, path + ".away")
    try:
        said = new()
    finally:
        os.rename(path + ".away", path)
    check("BOD-19  without %s it stops, says where it looked, and leaves nothing half made" % file, path in said and "Traceback" not in said and len(bpy.data.objects) == before, said)

# every control says what it does
words = {}
for p in character.rig_of(bpy.context.object).character_builder.bl_rna.properties:
    if p.identifier not in ("rna_type", "name"):
        words[p.identifier] = p.description
for op in dir(bpy.ops.character_builder):
    if not op.startswith("_"):
        words[op] = getattr(bpy.ops.character_builder, op).get_rna_type().description
short = sorted(k for k, v in words.items() if len(v.split()) < 4)
check("PUB-10  a sentence on every dial, switch and button", len(words) > 35 and not short, "%d of them; too short: %s" % (len(words), short))
used = {c.bl_category for c in (getattr(bpy.types, n) for n in dir(bpy.types) if n.startswith("CHARACTER_BUILDER_PT_"))}
check("PUB-10  all in one tab", used == {"Character"}, str(used))

# nothing whose licence forbids it
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "release", "tools"))
try:
    import take_out_ear_bones as ears
except ImportError:
    ears = None                                                 # the public copy does not have that script
if ears:
    for who in ears.EAR:
        z = np.load(os.path.join(character.DATA, "layers_%s.npz" % who))
        found = ears.find(z["bone"], z["bone_tris"], who)[1]
        check("PUB-12  no ear bone in the %s's skeleton" % who, not found, str(sorted(found)))
        # a kidney would be a lump of some 150 ml by itself beside the spine; the lowest rib, which lies there, has under 10
        lab, B, T = ears.pieces(len(z["bone"]), z["bone_tris"]), z["bone"].astype(float), z["bone_tris"]
        waist = character.library(who).heads[character.library(who).index["spine_01"]]
        near = [k for k in np.unique(lab) for m in [B[lab == k].mean(0)] if 25 < m[0] < 90 and abs(m[2] - waist[2] - 60) < 60]
        lumps = [int(k) for k in near for t in [T[lab[T[:, 0]] == k]] if abs(np.einsum("ni,ni->", B[t[:, 0]], np.cross(B[t[:, 1]], B[t[:, 2]]))) / 6000 > 50]
        check("PUB-12  no kidney in the %s's layers" % who, not lumps, str(lumps))
print("%d checks failed %s" % (len(failed), failed))
sys.exit(1 if failed else 0)
