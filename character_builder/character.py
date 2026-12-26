"""A character in the scene: the rig holds the settings, the skin and the face parts follow. Nothing here needs MPFB; mpfb_body.py makes the first version of each object."""
import os

import bpy
import numpy as np
from mathutils import Vector

from . import core, response

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
FACE = "character_builder_face_"                                # + what it does: how far each point goes in an old, a thin, a full face, and with the lids a little further open
FACE_YOUNG, FACE_OLD = 25, 90                                   # the ages of MPFB's two faces
PART, BASE, SCALE = "character_builder_part", "character_builder_base", "character_builder_scale"
_libraries = {}


def library(who):
    if who not in _libraries:
        path = os.path.join(DATA, "lib_%s.npz" % who)
        if not os.path.exists(path):
            raise FileNotFoundError("The body library is missing. Looked for " + path)
        _libraries[who] = core.Library(path, core.HEAD[who])
    return _libraries[who]


def complete(who):
    """Raises FileNotFoundError if one of the three files of this person's body is gone, so that nothing is built halfway."""
    for kind in ("lib", "layers", "relief"):
        path = os.path.join(DATA, "%s_%s.npz" % (kind, who))
        if not os.path.exists(path):
            raise FileNotFoundError("A file of the add-on is missing, so install it again. Looked for " + path)


def parts(rig):
    """{part: object}; "skin" is the body, the others are eyes, teeth, tongue, brows and lashes."""
    return {o[PART]: o for o in rig.children if PART in o}


def outside(rig):
    """The parts that are seen on a finished character: all but the layers under the skin."""
    return {k: o for k, o in parts(rig).items() if k not in ("bone", "muscle")}


def shader(material):
    """The material's Principled BSDF. By its type, because its name is translated where Blender speaks another language."""
    return next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def rig_of(ob):
    while ob is not None:
        if ob.type == "ARMATURE" and "character_builder_who" in ob:
            return ob
        ob = ob.parent
    return None


def read(points):
    a = np.empty(len(points) * 3, np.float32)
    points.foreach_get("co", a)
    return a.reshape(-1, 3).astype(float)


def write(points, P):
    points.foreach_set("co", np.ascontiguousarray(P, np.float32).ravel())


def remember(ob, P, name=BASE):
    """Keeps where the part's points lie on the default body, so that every change starts from there and nothing adds up. Under FACE: how far another face moves them."""
    a = ob.data.attributes.get(name) or ob.data.attributes.new(name, "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.ascontiguousarray(P, np.float32).ravel())


def remembered(ob, name=BASE):
    a = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.attributes[name].data.foreach_get("vector", a)
    return a.reshape(-1, 3).astype(float)


def settings(rig):
    """The dials as Library.build() wants them."""
    s = rig.character_builder
    d = {k: getattr(s, k) for k in ("muscle", "proportions", "age", *core.REGIONS)}
    d.update(who=rig["character_builder_who"], fat=s.fat / 100, height=s.height / library(rig["character_builder_who"]).height * 1000)
    d["fat_places"] = {k: getattr(s, "fat_" + k) for k in core.PLACES}
    return d


def _face_shares(s, lib):
    """How much of each other face there is, for the dials. The face fills out with body fat, and its own dial adds to that."""
    fill = np.interp(s.fat / 100, lib.at_fat, (-1, 0, 1, 1.3)[:len(lib.at_fat)]) + s.fat_face - 1
    return {"old": np.interp(s.age, (FACE_YOUNG, FACE_OLD), (0, 1)), "thin": min(max(-fill, 0), 1.3), "full": max(fill, 0), "open": 1.0}        # thinner still, and the cheek folds over itself


def _reshape(ob, P, scale):
    """New points for one mesh. Face shapes keep their move, scaled as the head is."""
    grow = scale / ob.get(SCALE, 1.0)
    keys = ob.data.shape_keys.key_blocks if ob.data.shape_keys else []
    if keys:
        old = read(keys[0].data)
        for k in keys[1:]:
            if not k.name.startswith("fix_"):
                write(k.data, P + (read(k.data) - old) * grow)
        write(keys[0].data, P)
    write(ob.data.vertices, P)
    ob[SCALE] = scale
    ob.data.update()


def update(rig):
    """Builds the body from the rig's settings and puts it into the scene."""
    lib = library(rig["character_builder_who"])
    b = lib.build(**settings(rig))
    first = lib.build()
    h = lib.index["head"]
    scale = b._S[h][0, 0] / first._S[h][0, 0]
    shares = _face_shares(rig.character_builder, lib)
    for name, ob in outside(rig).items():
        face = sum(v * remembered(ob, FACE + k) for k, v in shares.items()) * scale
        if name == "skin":
            under = face
            P = b.skin / 1000 + face
            _reshape(ob, P, scale)
            keys = ob.data.shape_keys
            for k, d in zip(b.shape_names, b.shapes):
                key = keys.key_blocks.get(k) if keys else None
                if key:
                    write(key.data, P + d / 1000)
        else:
            _reshape(ob, ((remembered(ob) * 1000 - first.heads[h]) * scale + b.heads[h]) / 1000 + face, scale)
    set_joints(rig, b)
    layers.show(rig, b, under)
    relief.update(rig)
    try:
        complexion.update(rig, mpfb_body.asset)
    except mpfb_body.Missing:
        pass                                                    # a saved character on a computer without MPFB: its skin keeps the picture it has
    respond(rig)
    return b


def set_joints(rig, b):
    view = bpy.context.view_layer
    active, mode = view.objects.active, bpy.context.mode
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    view.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    for e in bones:
        e.use_connect = False
    for n, head, tail in zip(b.bones, b.heads, b.tails):
        bones[n].head, bones[n].tail = Vector(head / 1000), Vector(tail / 1000)
    bpy.ops.object.mode_set(mode="OBJECT")
    view.objects.active = active
    if active is not None and mode == "POSE" and active.type == "ARMATURE":
        bpy.ops.object.mode_set(mode="POSE")


# ---------- the skin answers the pose ----------
def pose_shares(rig):
    pose = rig.pose.bones
    head = {p.name: np.array(p.head) for p in pose}
    rest = {p.name: np.array(p.bone.head_local) for p in pose}
    turn = {n: np.array(pose[n].matrix.to_3x3() @ pose[n].bone.matrix_local.to_3x3().inverted()) for n in ("pelvis", "spine_03", "thigh_l", "thigh_r", "upperarm_l", "upperarm_r")}
    return response.shares(head, rest, turn)


def respond(rig, frame=None):
    """Sets the corrective shapes for the pose as it stands; with a frame, also stores them as keys there."""
    skin = parts(rig).get("skin")
    keys = skin.data.shape_keys if skin else None
    if keys is None:
        return
    for name, v in pose_shares(rig).items():
        k = keys.key_blocks.get(name)
        if k is None:
            continue
        if abs(k.value - v) > 1e-4:
            k.value = v
        if frame is not None:
            k.keyframe_insert("value", frame=frame)


def face_shapes(rig):
    """The skin's face shapes; the corrective ones are not the user's to set."""
    keys = parts(rig)["skin"].data.shape_keys
    return [k for k in keys.key_blocks[1:] if not k.name.startswith("fix_")] if keys else []


def lead_face(skin, others):
    """The skin's face shapes lead: teeth, tongue, lashes, brows and eyes take the same value, so that one slider or key moves the whole face."""
    keys = skin.data.shape_keys
    for ob in others:
        for k in ob.data.shape_keys.key_blocks[1:] if ob.data.shape_keys else ():
            if k.name in keys.key_blocks:
                d = k.driver_add("value").driver
                d.type = "AVERAGE"
                v = d.variables.new()
                v.targets[0].id = skin
                v.targets[0].data_path = 'data.shape_keys.key_blocks["%s"].value' % k.name


def characters(scene):
    """In a scene, or in the whole file when bpy.data is given."""
    return [o for o in scene.objects if o.type == "ARMATURE" and "character_builder_who" in o]


@bpy.app.handlers.persistent
def follow_pose(scene, depsgraph=None):
    """While posing and on every change of frame. Characters whose response is stored in keys are left to their keys."""
    for rig in characters(scene):
        if rig.character_builder.live and not rig.get("character_builder_stored"):
            respond(rig)


def curves(owner):
    """The animation curves of a data-block, in Blender's layered actions."""
    ad = owner.animation_data
    if ad is None or ad.action is None:
        return []
    return [f for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags if bag.slot == ad.action_slot for f in bag.fcurves]


def drop_curve(owner, curve):
    ad = owner.animation_data
    for layer in ad.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                if bag.slot == ad.action_slot:
                    bag.fcurves.remove(curve)


from . import complexion, layers, mpfb_body, relief  # noqa: E402  (they need this module's functions)
