"""Export to another Blender scene, and a character's settings as a small text file to build it again from."""
import json
import os

import bpy

from . import character, complexion, core, credits, relief

DIALS = ("age", "skin_tone", "muscle", "fat", "height", "proportions", *core.REGIONS, "fat_face", *("fat_" + p for p in core.PLACES))


def _images(rig):
    """Every picture of the character's materials, also inside node groups. Those of eyes, teeth, tongue, brows and lashes lie in MPFB's folder, which another computer does not have."""
    trees, found = [m.node_tree for o in rig.children for m in getattr(o.data, "materials", ()) if m and m.node_tree], set()
    for t in trees:                                             # grows while it is gone through
        for n in t.nodes:
            if n.type == "TEX_IMAGE" and n.image and not n.image.library:
                found.add(n.image)
            elif n.type == "GROUP" and n.node_tree and n.node_tree not in trees:
                trees.append(n.node_tree)
    return found


def _named(image, path):
    """Sets where a packed picture says it came from. The field is filled up first: Blender saves all of it, and the end of a longer old path would stay behind."""
    for text in ("x" * 1000, path):
        image.filepath_raw = text
        for p in image.packed_files:
            p.filepath = text


def export(rig, path):
    """Writes the character with its rig as one collection into a .blend of its own, pictures included. Link or append that collection in any scene."""
    if bpy.data.filepath and os.path.realpath(path) == os.path.realpath(bpy.data.filepath):
        raise ValueError("this is the file that is open. Choose another name")
    relief.keep()
    was = {im: (im.filepath_raw, bool(im.packed_file)) for im in _images(rig) if im.filepath_raw}
    for im, (old, packed) in was.items():
        if im.source == "FILE" and not packed and not os.path.exists(bpy.path.abspath(old)):
            raise ValueError("the picture %s is missing. Looked for %s" % (im.name, bpy.path.abspath(old)))
    part = path + ".part.blend"
    group = bpy.data.collections.new(rig.name)
    try:
        for im, (old, packed) in was.items():
            if not packed and im.source in ("FILE", "TILED") and im.size[0]:   # what is no picture has no size, and a drawn one can name any file: a scene from a stranger could take one of the user's along
                im.pack()
            _named(im, "//" + os.path.basename(old.replace("\\", "/")))        # not the full path: it holds the user's name, and the file is there to be given away
        for o in (rig, *rig.children):
            group.objects.link(o)
        bpy.data.libraries.write(part, {group}, fake_user=True)
        credits.write(path)
        os.replace(part, path)                                  # last, so that whatever fails before leaves the last good file
    finally:
        for im, (old, packed) in was.items():
            if packed:
                _named(im, old)
            else:
                im.filepath_raw = old
                if im.packed_file:
                    im.unpack(method="REMOVE")                  # the scene in hand goes on using the files
        bpy.data.collections.remove(group)
        if os.path.exists(part):
            os.remove(part)


def save_settings(rig, path):
    s = rig.character_builder
    part = path + ".part"
    try:
        with open(part, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"character_builder": 1, "who": rig["character_builder_who"], **{k: getattr(s, k) for k in DIALS}}, f, indent=1)
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)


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
    wrong = [k for k in DIALS if k in d and (d[k] not in tuple(complexion.TONES) if k == "skin_tone" else type(d[k]) not in (int, float) or not abs(d[k]) < 1e6)]        # not a number is not below it either
    if wrong:
        raise ValueError("%s has a value that makes no sense for: %s" % (path, ", ".join(wrong)))
    return d
