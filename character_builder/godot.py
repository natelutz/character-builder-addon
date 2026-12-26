"""Export to Godot: one .glb with the skin, the face shapes, the corrective shapes and a rig named as Godot's humanoid profile names its bones."""
import json
import os

import bpy
import numpy as np
from mathutils import Vector

from . import character, complexion, credits, relief

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = ("character_response.gd", "character_import.gd")


def _copies(rig, collection):
    """Copies to rename and join, so that the character in the scene stays as it is."""
    new = {o: o.copy() for o in (rig, *character.outside(rig).values())}
    for old, o in new.items():
        o.data = old.data.copy()
        o.animation_data_clear()
        if "character_builder_who" in o:
            del o["character_builder_who"]                      # not a character of its own: nothing should pose or change it
        collection.objects.link(o)
        o.hide_viewport = False                                 # with the skin switched off in the panel, the copies would be hidden and could not be joined
    r = new[rig]
    r.data.pose_position = "REST"
    r.name = "Character"
    for old, o in new.items():
        if old is not rig:
            o.parent = r
            for m in list(o.modifiers):
                if m.type == "ARMATURE":
                    m.object = r
                else:
                    o.modifiers.remove(m)                       # the finer mesh is for Blender; the game gets its shading as a normal map
            if o.data.shape_keys:
                o.data.shape_keys.animation_data_clear()
                for k in o.data.shape_keys.key_blocks[1:]:
                    k.value = 0
    return r, {old[character.PART]: o for old, o in new.items() if old is not rig}


def _shaded(skin, image):
    """Gives the copy of the skin its own material: the skin's colour, and the normal map, if there is one, in place of what only Blender can work out."""
    m = skin.active_material.copy() if skin.active_material else bpy.data.materials.new("Skin")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    for link in list(shader.inputs["Normal"].links):
        links.remove(link)
    for n in [n for n in nodes if n.type in ("BUMP", "RGBTOBW")]:
        nodes.remove(n)
    colour = nodes.get(complexion.NODE)
    if colour and colour.image:
        drawn, w, h = colour.image, *colour.image.size          # a plain copy of a drawn image is black
        pixels = np.empty(w * h * 4, np.float32)
        drawn.pixels.foreach_get(pixels)
        colour.image = bpy.data.images.new(drawn.name, w, h, alpha=False)
        colour.image.pixels.foreach_set(pixels)
        colour.image.update()
    if image:
        picture, normal = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeNormalMap")
        picture.image = image
        links.new(picture.outputs["Color"], normal.inputs["Color"])
        links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    if skin.data.materials:
        skin.data.materials[0] = m
    else:
        skin.data.materials.append(m)
    return m, colour.image if colour else None


def _face_bones(rig, eyes):
    """The three bones of Godot's profile that MPFB's rig lacks: both eyes and the jaw."""
    side = {"LeftEye": [v.index for v in eyes.data.vertices if v.co.x > 0], "RightEye": [v.index for v in eyes.data.vertices if v.co.x <= 0]}
    mid = {k: sum((eyes.data.vertices[i].co for i in v), Vector()) / len(v) for k, v in side.items()}
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    c = (mid["LeftEye"] + mid["RightEye"]) / 2
    for name, head, tail in [(k, p, p + Vector((0, -0.03, 0))) for k, p in mid.items()] + [("Jaw", c + Vector((0, 0.07, -0.03)), c + Vector((0, -0.02, -0.11)))]:
        b = bones.new(name)
        b.head, b.tail, b.parent = head, tail, bones["Head"]
    bpy.ops.object.mode_set(mode="OBJECT")
    eyes.vertex_groups.clear()
    for k, v in side.items():
        eyes.vertex_groups.new(name=k).add(v, 1.0, "REPLACE")


def _put_aside(names):
    """Frees the names that the export needs, so that the same nodes come out whatever the scene holds. Returns what to give back."""
    taken = [(o, o.name) for o in bpy.data.objects if o.name in names and not o.library]
    for o, name in taken:
        o.name = name + " (put aside)"
    return taken


def _project(folder):
    """The Godot project that holds a folder, or None."""
    while True:
        if os.path.exists(os.path.join(folder, "project.godot")):
            return folder
        up = os.path.dirname(folder)
        if up == folder:
            return None
        folder = up


def in_project(path):
    return _project(os.path.dirname(os.path.abspath(path))) is not None


def _settle_in(path, bones, skeleton):
    """What Godot needs beside the .glb to import it with no hand work: the two scripts, the bone map and the import settings.
    Godot turns the rest pose to its profile's, so that any humanoid clip fits; not at the feet, which it would tip on their heels, nor at the collarbones, which
    it would lift into a shrug, nor along the back, which it would straighten on an old body."""
    folder, name = os.path.split(path)
    root = _project(folder)
    res = "res://" + "".join(p + "/" for p in os.path.relpath(folder, root).replace("\\", "/").split("/") if p != ".") if root else "res://"
    write = lambda n, text: open(os.path.join(folder, n), "w", encoding="utf-8", newline="\n").write(text)
    for s in SCRIPTS:
        with open(os.path.join(HERE, s), encoding="utf-8") as f:
            write(s, f.read())
    write("character_bone_map.tres", '[gd_resource type="BoneMap" load_steps=2 format=3]\n\n[sub_resource type="SkeletonProfileHumanoid" id="profile"]\n\n'
          '[resource]\nprofile = SubResource("profile")\n' + "".join('bone_map/%s = &"%s"\n' % (b, b) for b in bones))
    if os.path.exists(path + ".import"):
        return                                                  # the user may have changed it; the old settings fit the new file too
    res, skeleton = (x.replace("\\", "\\\\").replace('"', '\\"') for x in (res, skeleton))        # a folder's name may hold a quotation mark
    still = ", ".join('&"%s"' % b for b in ("Spine", "Chest", "UpperChest", "Neck", "Head", *(s + b for s in ("Left", "Right") for b in ("Shoulder", "Foot", "Toes"))))
    write(name + ".import", '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[params]\n\nimport_script/path="%scharacter_import.gd"\n'
          '_subresources={\n"nodes": {\n"PATH:%s/Skeleton3D": {\n"retarget/bone_map": Resource("%scharacter_bone_map.tres"),\n'
          '"retarget/rest_fixer/fix_silhouette/enable": true,\n"retarget/rest_fixer/fix_silhouette/filter": Array[StringName]([%s])\n}\n}\n}\n' % (res, skeleton, res, still))


def export(rig, path):
    """Writes the .glb and, beside it, the script that sets the corrective shapes in the game. The last good file is replaced only when the new one is whole."""
    context = bpy.context
    chosen, active = list(context.selected_objects), context.view_layer.objects.active
    if context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    work = bpy.data.collections.new("Character Builder export")
    context.scene.collection.children.link(work)
    part = path + ".part.glb"
    image = skin_material = colour = None
    aside = _put_aside(("Character", "Body"))
    try:
        r, made = _copies(rig, work)
        if rig.character_builder.relief:
            image = relief.normal_map(rig)
        skin_material, colour = _shaded(made["skin"], image)
        with open(os.path.join(HERE, "bone_names.json"), encoding="utf-8") as f:
            names = json.load(f)
        for godot, ours in names.items():
            if ours not in r.data.bones:
                continue
            r.data.bones[ours].name = godot                     # Blender renames the vertex groups of the skin with them
            for o in made.values():
                g = o.vertex_groups.get(ours)
                if g:
                    g.name = godot
        if "eyes" in made:
            _face_bones(r, made["eyes"])
        for o in context.selected_objects:
            o.select_set(False)
        for o in made.values():
            o.select_set(True)
        context.view_layer.objects.active = made["skin"]
        if len(made) > 1:
            bpy.ops.object.join()                               # one mesh, so that one set of face shapes moves skin, lashes, brows, teeth and tongue
        made["skin"].name = "Body"
        r.select_set(True)
        context.view_layer.objects.active = r
        bpy.ops.export_scene.gltf(filepath=part, export_format="GLB", use_selection=True, export_apply=False, export_morph=True, export_skins=True, export_tangents=True,
                                  export_animations=False, export_yup=True, export_copyright=credits.SHORT)
        credits.write(path)
        ours = {*names, "LeftEye", "RightEye", "Jaw"}               # no other bone's name goes into a file that Godot reads: whoever made the scene chose it
        _settle_in(path, [x.name for x in r.data.bones if x.name in ours], r.name)
        os.replace(part, path)                                  # last, so that whatever fails before leaves the last good file
    finally:
        if os.path.exists(part):
            os.remove(part)
        for o in list(work.objects):
            data = o.data
            bpy.data.objects.remove(o)
            if data.users == 0:
                (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.armatures).remove(data)
        bpy.data.collections.remove(work)
        for o, name in aside:
            o.name = name
        if skin_material:
            bpy.data.materials.remove(skin_material)
        for im in (image, colour):
            if im:
                bpy.data.images.remove(im)
        for o in chosen:
            o.select_set(True)
        context.view_layer.objects.active = active
    return path
