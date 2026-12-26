"""Bones and muscles under the skin, for showing, and the plain colour of each layer. They go through the same dials as the skin and follow the rig by the skin's own weights nearby."""
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import character, core

LOOK = {"skin": (0.60, 0.38, 0.29, 1.0), "muscle": (0.45, 0.10, 0.08, 1.0), "bone": (0.82, 0.76, 0.62, 1.0)}
_stored = {}
MIRROR = np.array([-1.0, 1, 1])
ANSWER = ("fix_knee", "fix_hip")                                 # at the elbow and the shoulder the layers fit better without
UNDER, NEAR, REACH = 0.0012, 0.012, 0.03                        # metres: how far under the skin a point is put that came out; up to where the nearest skin tells that it did; how far out it is looked for
WAYS = [Vector(v).normalized() for v in ((1, 0.13, 0.21), (-1, 0.17, 0.11), (0.1, 1, 0.23), (0.2, -1, 0.13), (0.11, 0.07, 1))]


def stored(who):
    if who not in _stored:
        path = os.path.join(character.DATA, "layers_%s.npz" % who)
        if not os.path.exists(path):
            raise FileNotFoundError("The bone and muscle layers are missing. Looked for " + path)
        z = np.load(path)
        _stored[who] = {k: z[k] for k in z.files}
    return _stored[who]


def points(rig, name, b, face):
    """Both halves of a layer on the body b, in metres. Every dial is the same on both sides, so the right half is the left one's mirror image.
    face: how far the face's dials move each point of the skin. What lies under it goes along, or a thin face would let it out."""
    z = stored(rig["character_builder_who"])
    lib = character.library(rig["character_builder_who"])
    P = z[name].astype(float)
    if name == "muscle":
        s = rig.character_builder
        P = np.einsum("m,mnk->nk", core.between(lib.muscle_at(s.muscle, s.age, rig["character_builder_who"]), lib.at_muscle), P)
    near, share = z[name + "_near"], z[name + "_share"].astype(float)
    P = b.carry(P, near, share) / 1000 + np.einsum("nk,nkc->nc", share, face[near])
    return _inside(rig, np.r_[P, P * MIRROR], b.skin / 1000 + face, np.tile(lib.w[near[:, 0], lib.index["head"]] < 0.5, 2))


def _inside(rig, P, skin, body):
    """The stored layers lie under the skin at all usual settings. Where dials at their ends take the skin in further, they are drawn in with it.
    Not on the head: there the mouth's inside is skin too, and the teeth stand out of it.
    In a crease, as at the groin, the nearest skin can be the other side's, and a point deep inside looks as if it were out. So farther off the skin is counted through."""
    tree = BVHTree.FromPolygons(skin.tolist(), [p.vertices[:] for p in character.parts(rig)["skin"].data.polygons])
    for i in np.flatnonzero(body):
        p = Vector(P[i])
        at, normal, _, far = tree.find_nearest(p)
        if far < REACH and (at - p).dot(normal) < UNDER / 2 and (far < NEAR or not _within(tree, p)):
            P[i] = at - UNDER * normal
    return P


def _within(tree, p):
    """Whether a point is inside the skin: seen from there, most ways out go through it an odd number of times."""
    odd = 0
    for way in WAYS:
        at, times = tree.ray_cast(p, way)[0], 0
        while at is not None and times < 60:
            times += 1
            at = tree.ray_cast(at + way * 1e-5, way)[0]
        odd += times % 2
    return odd > len(WAYS) / 2


def material(name):
    m = bpy.data.materials.get("Character " + name)
    if m is None:
        m = bpy.data.materials.new("Character " + name)
        m.diffuse_color = LOOK[name]
        m.use_nodes = True
        character.shader(m).inputs["Base Color"].default_value = LOOK[name]
    return m


def _other(name):
    """The same bone or shape on the other side."""
    return name[:-1] + ("r" if name.endswith("_l") else "l") if name.endswith(core.SIDES) else name


def _sides(z, name, lib):
    """The skin points a left half goes with, how much, and which of them are not on the right. The thighs and calves touch: a point in the left one may be nearest to the right one's skin.
    It then takes what that skin's mirror image does, or it would be torn off when a leg moves."""
    near = z[name + "_near"].astype(int)
    right = np.array([x.endswith("_r") for x in lib.bones])[lib.w.argmax(1)]
    return near, z[name + "_share"].astype(float), ~right[near]


def _make(rig, name, b, face):
    z, lib = stored(rig["character_builder_who"]), character.library(rig["character_builder_who"])
    P, T = points(rig, name, b, face), z[name + "_tris"]
    n = len(P) // 2
    T = np.r_[T, T[:, ::-1] + n]
    me = bpy.data.meshes.new(name.capitalize())
    me.from_pydata(P.tolist(), [], T.tolist())
    me.shade_smooth()
    me.materials.append(material(name))
    ob = bpy.data.objects.new(name.capitalize(), me)
    for c in rig.users_collection:
        c.objects.link(ob)
    ob.parent = rig
    ob[character.PART] = name
    near, share, own = _sides(z, name, lib)
    side = [lib.bones.index(_other(x)) for x in lib.bones]
    w = np.einsum("nk,nkb->nb", share * own, lib.w[near]) + np.einsum("nk,nkb->nb", share * ~own, lib.w[near][:, :, side])
    w = np.r_[w, w[:, side]]
    for j, x in enumerate(lib.bones):
        near = np.flatnonzero(w[:, j] > 0.02)
        if len(near):
            g = ob.vertex_groups.new(name=x)
            for i in near:
                g.add([int(i)], float(w[i, j]), "REPLACE")
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    ob.shape_key_add(name="Basis", from_mix=False)
    for x in b.shape_names:
        if x.startswith(ANSWER):
            ob.shape_key_add(name=x, from_mix=False).value = 0
    _answer(ob, name, b, P)
    character.lead_face(character.parts(rig)["skin"], [ob])
    return ob


def _answer(ob, name, b, P):
    """The layer goes along with the skin where that answers a bent knee or hip. The right half does what the left one does for the other side's shape."""
    who = ob.parent["character_builder_who"]
    near, share, own = _sides(stored(who), name, character.library(who))
    keys, names = ob.data.shape_keys.key_blocks, list(b.shape_names)
    character.write(keys[0].data, P)
    left = {}
    for x in keys.keys()[1:]:
        d, o = b.shapes[names.index(x)], b.shapes[names.index(_other(x))]
        left[x] = (np.einsum("nk,nkc->nc", share * own, d[near]) + np.einsum("nk,nkc->nc", share * ~own, o[near]) * MIRROR) / 1000
    for x, d in left.items():
        character.write(keys[x].data, P + np.r_[d, left[_other(x)] * MIRROR])


def show(rig, b, face):
    """Makes, moves or hides each layer as the panel says."""
    s, have = rig.character_builder, character.parts(rig)
    for name, on in (("bone", s.show_bone), ("muscle", s.show_muscle)):
        ob = have.get(name)
        if on and ob is not None and not ob.data.shape_keys:    # made before the layers answered the pose
            bpy.data.meshes.remove(ob.data)
            ob = None
        if on and ob is None:
            ob = _make(rig, name, b, face)
        elif on:
            P = points(rig, name, b, face)
            character.write(ob.data.vertices, P)
            _answer(ob, name, b, P)
            ob.data.update()
        if ob is not None:
            ob.hide_viewport = ob.hide_render = not on
    for ob in character.outside(rig).values():
        ob.hide_viewport = ob.hide_render = not s.show_skin
