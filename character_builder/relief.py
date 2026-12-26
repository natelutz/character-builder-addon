"""The fine relief of muscles and bones on the skin. MPFB's mesh has a point every 25 mm, too few to show a chest or a shoulder on a lean body.
In Blender the skin is subdivided and pushed in and out by a height image. For Godot the same relief becomes a normal map on the plain mesh.
Heights are stored for five by five places on each four-sided face, at every solved muscle and fat setting."""
import os

import bpy
import numpy as np

from . import character, complexion, core

SIZE, STEPS = 1024, 4                                           # the image's side in pixels; steps along a face's edge
SUBDIVIDE, PUSH = "Character relief, finer mesh", "Character relief"
REACH = 0.016                                                   # metres from the image's 0 to its 1
_stored, _places = {}, {}


def stored(who):
    if who not in _stored:
        path = os.path.join(character.DATA, "relief_%s.npz" % who)
        if not os.path.exists(path):
            raise FileNotFoundError("The relief is missing. Looked for " + path)
        z = np.load(path)
        _stored[who] = z["quads"].astype(int), z["height"].astype(np.float32) * float(z["top"]) / 127000
    return _stored[who]


def _faces(mesh):
    """(face, 4) points and (face, 4, 2) places in the image; every face of MPFB's body has four sides."""
    n = len(mesh.loops)
    v, uv = np.empty(n, np.int32), np.empty(2 * n, np.float32)
    mesh.loops.foreach_get("vertex_index", v)
    mesh.uv_layers.active.data.foreach_get("uv", uv)
    return v.reshape(-1, 4), uv.reshape(-1, 4, 2).astype(float)


def _match(quads, mesh):
    """For each stored face: the mesh's face, its corners in the image in the stored order, and which of the mesh's corners comes first in it."""
    v, uv = _faces(mesh)
    at = {tuple(sorted(f)): i for i, f in enumerate(v.tolist())}
    face = np.array([at.get(tuple(sorted(q)), -1) for q in quads.tolist()])
    if (face < 0).any():
        raise ValueError("%d faces of the skin are not where this add-on expects them. The mesh was changed." % (face < 0).sum())
    order = np.array([[f.index(c) for c in q] for f, q in zip(v[face].tolist(), quads.tolist())])
    return face, np.take_along_axis(uv[face], order[..., None], 1), order[:, 0]


def places(uv, size):
    """For every pixel that a face covers: the pixel, the face, and where in the face it lies (0 to 1 along both sides)."""
    corner = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], float)
    found = []
    for i, q in enumerate(uv * size - 0.5):
        for t in ((0, 1, 2), (0, 2, 3)):
            a, b, c = q[list(t)]
            x0, y0 = np.floor(q[list(t)].min(0)).astype(int) - 1
            x1, y1 = np.ceil(q[list(t)].max(0)).astype(int) + 2
            x, y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
            m = np.array([b - a, c - a]).T
            if abs(np.linalg.det(m)) < 1e-9:
                continue
            k = np.linalg.inv(m)
            s = k @ np.stack([x.ravel() - a[0], y.ravel() - a[1]])
            w = np.stack([1 - s.sum(0), s[0], s[1]], 1)
            off = np.max(-w / np.linalg.norm([k.sum(0), k[0], k[1]], axis=1), axis=1)    # pixels past the nearest edge
            inside = off < 2                                    # a little further, so that a seam finds its value
            w = np.clip(w[inside], 0, None)
            w /= w.sum(1, keepdims=True)
            st = w @ corner[list(t)]
            found.append(np.c_[(y.ravel()[inside] % size) * size + x.ravel()[inside] % size, np.full(inside.sum(), i), st, off[inside]])
    f = np.concatenate(found)
    f = f[np.argsort(-f[:, 4], kind="stable")]                  # where two faces reach a pixel, the one that covers it is written last
    return f[:, 0].astype(int), f[:, 1].astype(int), f[:, 2:4]


def _between(face, st):
    """Which four of the five by five places each pixel lies between, and how much it has of each."""
    g = np.clip(st * STEPS, 0, STEPS - 1e-6)
    i = g.astype(int)
    (x, y), (u, v) = i.T, (g - i).T
    n = STEPS + 1
    first = (face * n + y) * n + x
    return np.stack([first, first + 1, first + n, first + n + 1]), np.stack([(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v]).astype(np.float32)


def _seen(skin, who, size):
    key = (who, skin.data.name, len(skin.data.polygons), size)
    if key not in _places:
        pixel, face, st = places(_match(stored(who)[0], skin.data)[1], size)
        _places[key] = pixel, face, st, *_between(face, st)
    return _places[key]


def heights(rig):
    """(face, 5, 5) in metres, for the dials as they stand."""
    s, who = rig.character_builder, rig["character_builder_who"]
    lib = character.library(who)
    m = core.between(lib.muscle_at(s.muscle, s.age, who), lib.at_muscle)
    f = core.between(s.fat / 100, lib.at_fat)
    slack = np.interp(s.age, (core.MIDDLE_AGE, core.LIMITS["age"][1]), (1, 0.5))        # old skin lies looser over the muscles
    return slack * np.einsum("m,f,mfqij->qij", m, f, stored(who)[1])


def _image(name, size):
    return bpy.data.images.new(name, size, size, alpha=False, is_data=True)    # not a float image: Blender 5.3's Displace modifier misreads those


def update(rig):
    """Draws the height image anew, or switches the relief off."""
    skin = character.parts(rig)["skin"]
    on = rig.character_builder.relief
    push = skin.modifiers.get(PUSH)
    if on and push is None:
        fine = skin.modifiers.new(SUBDIVIDE, "SUBSURF")
        fine.levels, fine.render_levels = 1, 2
        push = skin.modifiers.new(PUSH, "DISPLACE")
        push.texture = bpy.data.textures.new(rig.name + " relief", "IMAGE")
        push.texture.image = _image(rig.name + " relief", SIZE)
        push.texture_coords, push.uv_layer = "UV", skin.data.uv_layers.active.name
        push.mid_level, push.strength = 0.5, REACH
    if push is None:
        return
    for n in (SUBDIVIDE, PUSH):
        skin.modifiers[n].show_viewport = skin.modifiers[n].show_render = on
    if on:
        pixel, _, _, four, share = _seen(skin, rig["character_builder_who"], SIZE)
        a = np.full(SIZE * SIZE, 0.5, np.float32)
        h = heights(rig).astype(np.float32).ravel()
        a[pixel] = 0.5 + sum(h[k] * w for k, w in zip(four, share)) / REACH
        im = push.texture.image
        im.pixels.foreach_set(np.repeat(a[:, None], 4, 1).ravel())
        im.update()


@bpy.app.handlers.persistent
def keep(*_):
    """Before the scene is saved: a drawn image is only saved when it is packed, and packing takes too long to do at every turn of a dial."""
    for rig in character.characters(bpy.data):
        if rig.library:
            continue
        skin = character.parts(rig).get("skin")
        push = skin.modifiers.get(PUSH) if skin else None
        if push and not push.texture.image.library:             # of a linked character, the picture lies in its own file
            push.texture.image.pack()
        complexion.keep(rig)


def _fine(skin):
    """The skin as it is drawn, at rest and finest: positions and normals on the five by five places of every face."""
    ob = skin.copy()
    ob.data = skin.data.copy()
    try:
        bpy.context.scene.collection.objects.link(ob)
        ob.hide_viewport = False                                # a hidden mesh is not worked out
        for m in ob.modifiers:
            if m.type == "ARMATURE":
                m.show_viewport = False
        ob.shape_key_clear()
        ob.modifiers[SUBDIVIDE].levels, ob.modifiers[SUBDIVIDE].uv_smooth = STEPS // 2, "NONE"
        n = len(ob.data.polygons)
        side = int(np.ceil(np.sqrt(n)))                         # a second map, in which every face has a square of its own, tells which point is which
        square = np.stack([np.arange(n) % side, np.arange(n) // side], 1)
        mark = ob.data.uv_layers.new(name="place", do_init=False)
        mark.data.foreach_set("uv", (square[:, None] + np.array([(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)])).astype(np.float32).ravel())
        e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        P, N, v, q = np.empty(3 * len(e.vertices), np.float32), np.empty(3 * len(e.vertices), np.float32), np.empty(len(e.loops), np.int32), np.empty(2 * len(e.loops), np.float32)
        e.vertices.foreach_get("co", P)
        e.vertices.foreach_get("normal", N)
        e.loops.foreach_get("vertex_index", v)
        e.uv_layers["place"].data.foreach_get("uv", q)
        q = q.reshape(-1, 2)
        k = np.floor(q).astype(int)
        i = np.rint((q - k - 0.1) / 0.8 * STEPS).astype(int)
        at = np.empty((n, STEPS + 1, STEPS + 1), int)
        at[k[:, 1] * side + k[:, 0], i[:, 1], i[:, 0]] = v
        return N.reshape(-1, 3).astype(float)[at]
    finally:
        data = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(data)


def normal_map(rig, size=2048):
    """An image that gives the plain mesh the fine one's shading, for games. Where there is no relief it is flat."""
    skin = character.parts(rig)["skin"]
    quads, _ = stored(rig["character_builder_who"])
    face, uv, first = _match(quads, skin.data)
    v, _ = _faces(skin.data)
    P = character.read(skin.data.shape_keys.key_blocks[0].data)
    tris = np.r_[v[:, [0, 1, 2]], v[:, [0, 2, 3]]]
    N = np.zeros_like(P)
    flat = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
    for k in range(3):
        np.add.at(N, tris[:, k], flat)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    # each face's own direction of the image's x
    c = P[quads]
    a, b, s, t = c[:, 1] - c[:, 0], c[:, 3] - c[:, 0], uv[:, 1] - uv[:, 0], uv[:, 3] - uv[:, 0]
    area = s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0]
    T = (a * t[:, 1:] - b * s[:, 1:]) * np.sign(area)[:, None]
    pixel, i, st, four, share = _seen(skin, rig["character_builder_who"], size)
    fine = _fine(skin)[face]
    for r in range(1, 4):
        k = first == r
        fine[k] = np.rot90(fine[k], r, (1, 2))
    fine = fine.reshape(-1, 3)
    high = sum(fine[k] * w[:, None] for k, w in zip(four, share))
    w = np.stack([(1 - st[:, 0]) * (1 - st[:, 1]), st[:, 0] * (1 - st[:, 1]), st[:, 0] * st[:, 1], (1 - st[:, 0]) * st[:, 1]], 1)
    n = (w[..., None] * N[quads[i]]).sum(1)
    unit = lambda q: q / (np.linalg.norm(q, axis=1, keepdims=True) + 1e-12)
    n = unit(n)
    x = unit(T[i] - (T[i] * n).sum(1, keepdims=True) * n)
    y = np.cross(n, x) * np.sign(area)[i, None]
    high = unit(high)
    out = np.tile(np.array([0.5, 0.5, 1, 1], np.float32), (size * size, 1))
    slope = np.zeros((len(pixel), 2))
    lines = complexion.lines(rig)
    if lines is not None and lines.shape == (size, size):       # the skin's own fine lines, as steep as they are on this face
        metres = np.sqrt(np.linalg.norm(np.cross(a, b), axis=1) / (np.abs(area) + 1e-12))[i] / size
        for k, axis in enumerate((1, 0)):
            slope[:, k] = ((np.roll(lines, -1, axis) - np.roll(lines, 1, axis)) / 2).ravel()[pixel] / metres
        slope = np.clip(slope, -0.7, 0.7)
    out[pixel, :3] = unit(np.stack([(high * x).sum(1) - slope[:, 0], (high * y).sum(1) - slope[:, 1], (high * n).sum(1)], 1)) * 0.5 + 0.5
    im = bpy.data.images.new(rig.name + " normals", size, size, alpha=False, is_data=True)
    im.pixels.foreach_set(out.ravel())
    im.update()
    im.pack()
    return im
