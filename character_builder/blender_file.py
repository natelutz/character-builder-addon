"""Export to another Blender scene, and a character's settings as a small text file to build it again from."""
import json
import os

import bpy

from . import character, core, credits, relief

DIALS = ("age", "skin_tone", "muscle", "fat", "height", "proportions", *core.REGIONS, "fat_face", *("fat_" + p for p in core.PLACES))


def _loose_images(rig):
    """The pictures of eyes, teeth, tongue, brows and lashes. They lie in MPFB's folder, which another computer does not have."""
    trees = [m.node_tree for o in rig.children for m in getattr(o.data, "materials", ()) if m and m.node_tree]
    return {n.image for t in trees for n in t.nodes if n.type == "TEX_IMAGE" and n.image and not n.image.packed_file}


def _named(image, path):
    """Sets where a packed picture says it came from. The field is filled up first: Blender saves all of it, and the end of a longer old path would stay behind."""
    for text in ("x" * 1000, path):
        image.filepath_raw = text
        for p in image.packed_files:
            p.filepath = text


def export(rig, path):
    """Writes the character with its rig as one collection into a .blend of its own, pictures included. Link or append that collection in any scene."""
    relief.keep()
    loose = {im: im.filepath_raw for im in _loose_images(rig)}
    part = path + ".part.blend"
    group = bpy.data.collections.new(rig.name)
    try:
        for im in loose:
            im.pack()
            _named(im, "//" + os.path.basename(loose[im]))      # not the full path: it holds the user's name, and the file is there to be given away
        for o in (rig, *rig.children):
            group.objects.link(o)
        bpy.data.libraries.write(part, {group}, fake_user=True)
        os.replace(part, path)
        credits.write(path)
    finally:
        for im, old in loose.items():
            im.filepath_raw = old
            if im.packed_file:
                im.unpack(method="REMOVE")                      # the scene in hand goes on using the files
        bpy.data.collections.remove(group)
        if os.path.exists(part):
            os.remove(part)


def save_settings(rig, path):
    s = rig.character_builder
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"character_builder": 1, "who": rig["character_builder_who"], **{k: getattr(s, k) for k in DIALS}}, f, indent=1)


def read_settings(path):
    """{"who": ..., dial: value}; says what is wrong with a file that this add-on did not write."""
    with open(path, encoding="utf-8") as f:
        try:
            d = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError("%s is not a settings file: %s" % (path, e)) from None
    if not isinstance(d, dict) or d.get("who") not in ("man", "woman"):
        raise ValueError("%s is not a settings file of Character Builder" % path)
    odd = [k for k in d if k not in DIALS and k not in ("character_builder", "who")]
    if odd:
        raise ValueError("%s has settings this version does not know: %s" % (path, ", ".join(odd)))
    return d
