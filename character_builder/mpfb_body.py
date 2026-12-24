"""The one place that calls MPFB: it makes MPFB's person with face parts, face shapes and rig, and puts our body in its place."""
import importlib
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import character, complexion

MPFB_NEEDED = "2.0.18"
BLENDER_NEEDED = (5, 3)
MACROS = {"man": {"gender": 1.0, "muscle": 0.62, "weight": 0.42}, "woman": {"gender": 0.0, "muscle": 0.5, "weight": 0.5}}
PARTS = (("eyes", "low-poly/low-poly.mhclo"), ("eyebrows", "eyebrow001/eyebrow001.mhclo"), ("eyelashes", "eyelashes01/eyelashes01.mhclo"),
         ("teeth", "teeth_base/teeth_base.mhclo"), ("tongue", "tongue01/tongue01.mhclo"))
EYE_COLOUR = "materials/brownlight.mhmat"                       # MPFB's usual brown is a dark red that hides the pupil and reads as a black block from a few steps away
LOW_POLY_EYES = "1cc97a30-85a1-42e6-a9f7-b3e753732baa"          # how MPFB names the eyes in PARTS when it is asked for another colour
PACK, ASSETS = "MakeHuman system assets", (*PARTS, ("eyes", EYE_COLOUR))
FACE_PACKS = {"Faceunits 01": "jawOpen", "Visemes 02": "viseme_aa"}        # one shape of each, to see whether the pack is there


class Missing(Exception):
    """Something the build needs is not there. The text goes to the user as it is."""


def _mpfb():
    """The name under which MPFB is switched on: it differs with the place it was installed from."""
    names = [k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "mpfb"]
    if not names:
        raise Missing("MPFB is not switched on. Install MPFB %s or newer from Blender's extensions and switch it on." % MPFB_NEEDED)
    return names[0]


def _service(module, name):
    where = _mpfb()
    try:
        return getattr(importlib.import_module("%s.services.%s" % (where, module)), name)
    except (ImportError, AttributeError):
        raise Missing("The MPFB that is switched on has no %s, which this add-on uses. It was made with MPFB %s." % (name, MPFB_NEEDED)) from None


def _version(where):
    """MPFB's version as numbers, or None if it does not say."""
    module = importlib.import_module(where)
    found = getattr(module, "VERSION", None) or getattr(module, "bl_info", {}).get("version")
    if not found:
        try:
            with open(os.path.join(os.path.dirname(module.__file__), "blender_manifest.toml"), encoding="utf-8") as f:
                found = next((line.split('"')[1] for line in f if line.startswith("version")), None)
        except OSError:
            return None
    found = found.split(".") if isinstance(found, str) else found
    numbers = tuple(int("".join(c for c in str(v) if c.isdigit()) or 0) for v in found or ())
    return numbers or None


def check(who=None):
    """Raises Missing with a sentence that says what to do. Returns a sentence about newer programs than this add-on was made with, or "". """
    if bpy.app.version[:2] < BLENDER_NEEDED:
        raise Missing("This is Blender %s. This add-on needs Blender %d.%d or newer." % (bpy.app.version_string, *BLENDER_NEEDED))
    newer = []
    if bpy.app.version[:2] > BLENDER_NEEDED:
        newer.append("This is Blender %s; the add-on was made with %d.%d." % (bpy.app.version_string, *BLENDER_NEEDED))
    found, needed = _version(_mpfb()), tuple(int(v) for v in MPFB_NEEDED.split("."))
    if found and found[:3] < needed:
        raise Missing("Found MPFB %s. This add-on needs %s or newer." % (".".join(map(str, found)), MPFB_NEEDED))
    if found and found[:3] > needed:
        newer.append("Found MPFB %s; the add-on was made with %s." % (".".join(map(str, found)), MPFB_NEEDED))
    for sub, path in ASSETS:
        asset(sub, path)
    for person in [who] if who else ("man", "woman"):
        for tone in complexion.TONES:
            for path, picture in complexion.files(person, tone):
                if not os.path.exists(os.path.join(os.path.dirname(asset("skins", path)), picture)):
                    raise Missing("MPFB's pack \"%s\" is missing a picture: %s. Load it in MPFB under Apply assets, Library settings." % (PACK, picture))
    target = _service("targetservice", "TargetService")
    for pack, shape in FACE_PACKS.items():
        if not target.target_full_path(shape):
            raise Missing("MPFB's pack \"%s\" is missing: no %s. Load it in MPFB under Apply assets, Library settings." % (pack, shape))
    return " ".join(newer)


def asset(sub, path):
    """Where one of the pack's files lies."""
    found = _service("assetservice", "AssetService").find_asset_absolute_path(path, asset_subdir=sub)
    if not found:
        raise Missing("MPFB's pack \"%s\" is missing: no %s. Load it in MPFB under Apply assets, Library settings." % (PACK, path))
    return found


SOFTEN = [n + s for n in ("mouthSmile", "mouthDimple", "mouthStretch", "mouthFrown", "cheekSquint", "noseSneer") for s in ("Left", "Right")]      # shapes that crease the cheek
# Each face: MPFB's settings, and the shapes of its own put on top. Its ages 0.5 and 1 stand for 25 and 90 years. Its weight setting leaves the face as it is, so a thin and a full one are made with shapes.
FACES = {"plain": ({}, {}), "old": ({"age": 1.0}, {}),
         "thin": ({}, {"head-fat-decr": 0.7, "l-cheek-volume-decr": 0.3, "r-cheek-volume-decr": 0.3}),
         "full": ({}, {"head-fat-incr": 1.0, "l-cheek-volume-incr": 0.3, "r-cheek-volume-incr": 0.3, "neck-double-incr": 0.6})}
_faces = {}                                                     # who: they are the same for every character


def faces(who):
    """The points of MPFB's body with each of the faces the dials mix, in the scene's axes."""
    if who not in _faces:
        human, target = _service("humanservice", "HumanService"), _service("targetservice", "TargetService")
        found = {}
        for name, (change, shapes) in FACES.items():
            macros = target.get_default_macro_info_dict()
            macros.update(MACROS[who])
            macros.update(change)
            body = human.create_human(mask_helpers=False, detailed_helpers=False, extra_vertex_groups=False, feet_on_ground=True, scale=0.1, macro_detail_dict=macros)
            for shape, share in shapes.items():
                target.load_target(body, target.target_full_path(shape), weight=share)
            target.bake_targets(body)
            found[name] = _world(body, character.read(body.data.vertices))
            mesh = body.data
            bpy.data.objects.remove(body)
            bpy.data.meshes.remove(mesh)
        _faces[who] = found
    return _faces[who]


def _make(who):
    human, target = _service("humanservice", "HumanService"), _service("targetservice", "TargetService")
    assets, face, export = _service("assetservice", "AssetService"), _service("faceservice", "FaceService"), _service("exportservice", "ExportService")
    macros = target.get_default_macro_info_dict()
    macros.update(MACROS[who])
    body = human.create_human(mask_helpers=True, detailed_helpers=True, extra_vertex_groups=True, feet_on_ground=True, scale=0.1, macro_detail_dict=macros)
    rig = human.add_builtin_rig(body, "game_engine", import_weights=True)
    made = {sub: human.add_mhclo_asset(assets.find_asset_absolute_path(path, asset_subdir=sub), body, asset_type=sub, subdiv_levels=0, material_type="MAKESKIN",
                                      alternative_materials={LOW_POLY_EYES: EYE_COLOUR})
            for sub, path in PARTS}
    target.bake_targets(body)
    face.load_targets(body, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
    face.interpolate_targets(body)                              # while the helpers are there: tongue and eyes hang on them
    export.bake_modifiers_remove_helpers(body, bake_masks=False, bake_subdiv=False, remove_helpers=True, also_proxy=False)
    return body, rig, made


def _world(ob, a):
    m = np.array(ob.matrix_world)
    return a @ m[:3, :3].T + m[:3, 3]


def _carrier(old, new):
    """The way the head's points went: one map for the whole head, plus what is left over at the eight nearest points."""
    M = np.linalg.lstsq(np.c_[old, np.ones(len(old))], new, rcond=None)[0]
    left = new - old @ M[:3] - M[3]

    def carried(q):
        out = q @ M[:3] + M[3]
        for i in range(0, len(q), 2000):
            d = ((q[i:i + 2000, None] - old[None]) ** 2).sum(2)
            k = np.argpartition(d, 8, 1)[:, :8]
            w = 1 / (np.take_along_axis(d, k, 1) + 1e-6)
            out[i:i + 2000] += (left[k] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
        return out
    return carried, M[:3]


def _settle(ob, P, turn):
    """Puts a mesh at P, in the scene's own axes, and gives every face shape its move, turned and scaled as the head was."""
    keys = ob.data.shape_keys.key_blocks if ob.data.shape_keys else []
    old = _world(ob, character.read(keys[0].data if keys else ob.data.vertices))
    moves = [_world(ob, character.read(k.data)) - old for k in keys]
    ob.matrix_world.identity()
    for k, d in zip(keys, moves):
        character.write(k.data, P + d @ turn)
    character.write(ob.data.vertices, P)
    character.remember(ob, P)


def create(who):
    """A new character at the default settings. Returns its rig."""
    check(who)
    lib = character.library(who)
    body, rig, made = _make(who)
    return assemble(who, lib, body, rig, made, faces(who))


def _head_move(lib, plain, other, turn, P):
    """The way of every point of the skin from the plain face to another: without what the whole head moved or grew, and fading out down the neck."""
    share = lib.soft[:, lib.index["head"]]
    crown = (share > 0.98) & (P[:, 2] > np.quantile(P[share > 0.98, 2], 0.6))
    a, b = plain[:len(P)], other[:len(P)]
    ma, mb = a[crown].mean(0), b[crown].mean(0)
    grown = np.sqrt(((b[crown] - mb) ** 2).sum() / ((a[crown] - ma) ** 2).sum())
    return ((b - mb) / grown + ma - a) @ turn * share[:, None]


JAW, TONGUE_JAW, PRESS, SHUT = 0.6, 0.35, 0.75, 0.80          # SHUT: the lids meet at 0.7 of MPFB's blink; a little more hides the lower one's rim, all of it runs far over
HAIR = (0.05, 0.035, 0.03, 1.0)                                 # brows and lashes in the Solid view: MPFB's own colour there is as red as a muscle
LASHES_DOWN = np.radians(35)                                    # how far the upper lashes turn down as the eye shuts
# The face at rest, as shares of its own shapes: eyes a little wider, lids a little lower, lips together. The upper lid then stands 3.6 to 3.8 mm above the middle of the pupil and the lower
# one 4 to 5 mm below, as in adults (3.5 and 5.0 to 5.5: Royal Adelaide Hospital, 380 people, PMC10371930), and no dark gap is left between the lips.
REST = {"man": {"eyeWide": 0.35, "mouthClose": 0.08}, "woman": {"eyeBlink": 0.09, "mouthClose": 0.10}}
PUPILS, IRIS, WET = ((0.292, 0.291), (0.707, 0.703)), 1.14, 0.12        # where the picture has both pupils; how much of it the eye shows, against MPFB; roughness


def _redraw(ob, change, size=None):
    """Gives a part a changed copy of MPFB's picture. change: gets and returns (height, width, 4) floats."""
    node = next(n for n in ob.active_material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
    old = node.image
    new = old.copy()
    if size:
        new.scale(size, size)
    w, h = new.size
    a = np.empty(w * h * 4, np.float32)
    new.pixels.foreach_get(a)
    bpy.data.images.remove(new)
    im = bpy.data.images.new(ob.name, w, h, alpha=True)
    im.pixels.foreach_set(np.clip(change(a.reshape(h, w, 4)), 0, 1).astype(np.float32).ravel())
    im.update()
    im.pack()
    node.image = im
    if old.users == 0:
        bpy.data.images.remove(old)


def _brown(a):
    """MPFB's light brown iris is amber, almost yellow. A deeper brown, and a white that is not quite white."""
    h, w = a.shape[:2]
    y, x = np.mgrid[:h, :w]
    away = np.min([np.hypot((x + 0.5) / w - u, (y + 0.5) / h - v) for u, v in PUPILS], 0)
    iris = np.clip((0.118 - away) / 0.006, 0, 1)[..., None]
    a[..., :3] *= iris * np.array([0.72, 0.55, 0.62]) + (1 - iris) * np.array([0.94, 0.90, 0.88])
    ring = np.median(a[(away > 0.17) & (away < 0.21)][:, :3], 0)            # the back of the eye is grey in the picture and shows when the eye looks far aside
    back = np.clip((away - 0.20) / 0.05, 0, 1)[..., None]
    a[..., :3] += back * (0.9 * ring - a[..., :3])
    return a


def _ivory(a):
    """Teeth less blue, and gums as dark as the inside of a mouth: a game has no shadow there of its own."""
    pink = np.clip((a[..., :1] - a[..., 1:2]) / (a[..., :1] + 0.01) / 0.25 - 0.4, 0, 1)
    a[..., :3] *= (1 - pink) * np.array([1.12, 1.04, 0.93]) + pink * 0.6
    return a


def _shade(a):
    a[..., :3] *= np.array([0.62, 0.46, 0.48])
    return a


def _mend_eyes(ob):
    """MPFB's iris is 13.4 mm wide, where a real one has 11.7, and its eyes are dull. The picture is drawn smaller about each pupil, and the eye shines."""
    layer = ob.data.uv_layers.active.data
    uv = np.empty(2 * len(layer), np.float32)
    layer.foreach_get("uv", uv)
    uv, at = uv.reshape(-1, 2), np.array(PUPILS)
    c = at[((uv[:, None] - at) ** 2).sum(2).argmin(1)]
    layer.foreach_set("uv", (c + (uv - c) * IRIS).astype(np.float32).ravel())
    character.shader(ob.active_material).inputs["Roughness"].default_value = WET
    _redraw(ob, _brown)


def _soften(ob, P, keys):
    """A smile folds MPFB's cheek into a hard crease, because the move ends within one or two faces. Away from the lips and the lids the move is spread out."""
    # the lips are what rolls in; what a pucker moves takes in the cheek beside the mouth, where the crease is
    def moves(name, share):
        d = np.linalg.norm(character.read(keys[name].data) - P, axis=1) if name in keys else np.zeros(len(P))
        return d > share * max(d.max(), 1e-9)
    firm = np.flatnonzero(moves("mouthRollUpper", 0.4) | moves("mouthRollLower", 0.4) | moves("eyeBlinkLeft", 0.3) | moves("eyeBlinkRight", 0.3))
    if not len(firm):
        return
    e = np.empty(2 * len(ob.data.edges), np.int32)
    ob.data.edges.foreach_get("vertices", e)
    a, b = np.r_[e[::2], e[1::2]], np.r_[e[1::2], e[::2]]
    n = np.maximum(np.bincount(a, minlength=len(P)), 1)[:, None]
    for name in SOFTEN:
        if name not in keys:
            continue
        d = character.read(keys[name].data) - P
        at = np.flatnonzero(np.linalg.norm(d, axis=1) > 1e-5)
        far = np.zeros(len(P))
        far[at] = [np.linalg.norm(P[firm] - p, axis=1).min() for p in P[at]]
        w = np.clip(far / 0.008, 0, 1)[:, None]
        for _ in range(15):
            d += 0.6 * w * (np.stack([np.bincount(a, d[b, k], len(P)) for k in range(3)], 1) / n - d)
        character.write(keys[name].data, P + d)


def _lash_roots(ob, P, eyes):
    """For every point of the lashes the point of the same hair that sits on the lid. Each strip of lashes is a grid: its long side nearest the eye is the lid's, and the hairs go across."""
    near, faces, root = {}, {}, np.arange(len(P))
    for p in ob.data.polygons:
        v = list(p.vertices)
        for i, a in enumerate(v):
            b = v[i - 1]
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
            faces.setdefault(frozenset((a, b)), set()).add(p.index)
    middle = [(eyes[lr].max(0) + eyes[lr].min(0)) / 2 for lr in (eyes[:, 0] > 0, eyes[:, 0] <= 0)]
    left = {v for v in near if len(near[v]) == 2}               # the grids' corners
    while left:
        start, sides = left.pop(), []
        for v in near[start]:                                   # along the edge from corner to corner, all the way round
            if not sides:
                side = [start, v]
                while True:
                    while len(near[side[-1]]) > 2:
                        side.append(next(n for n in near[side[-1]] if n != side[-2] and len(faces[frozenset((side[-1], n))]) == 1))
                    sides.append(side)
                    if side[-1] == start:
                        break
                    side = [side[-1], next(n for n in near[side[-1]] if n != side[-2])]
        left -= {side[0] for side in sides}
        c = middle[0 if P[start, 0] > 0 else 1]
        lid = min(sorted(sides, key=len)[-2:], key=lambda side: np.linalg.norm(P[side] - c, axis=1).mean())
        for r in lid:
            last, now = r, next((n for n in near[r] if n not in lid), None)
            while now is not None:
                root[now] = r
                gone = faces[frozenset((last, now))]
                last, now = now, next((n for n in near[now] if n != last and not faces[frozenset((now, n))] & gone), None)
    return root


def _mend_face(ob, who, brows, lashes, eyes, lids):
    """MPFB's face at rest and some of its shapes are off: the jaw opens far too wide, the tongue comes out through shut lips, a pressed mouth loses its upper lip, and a blink
    pulls the brows down with it. Returns how far the face at rest moves each point. brows, lashes, eyes: where those are. lids: the skin leaves its points and their way in a blink here,
    and the lashes, which come later, take it."""
    keys = ob.data.shape_keys.key_blocks if ob.data.shape_keys else {}
    P = character.read(ob.data.vertices)
    eyelid = [n + s for n in ("eyeBlink", "eyeWide") for s in ("Left", "Right")]
    move = {k: character.read(keys[k].data) - P for k in ("jawOpen", "tongueOut", "mouthClose", "viseme_PP", *eyelid) if k in keys}
    if "jawOpen" in move:
        move["jawOpen"] *= JAW
        if "tongueOut" in move:
            move["tongueOut"] += TONGUE_JAW * move["jawOpen"]
    if "viseme_PP" in move:
        move["viseme_PP"] *= PRESS
    for k in ("eyeBlinkLeft", "eyeBlinkRight"):
        if k in move:
            move[k] *= SHUT
    if ob[character.PART] in ("skin", "eyebrows"):              # the lid moves, the brow above it stays
        brow, lash = (np.array([np.sqrt(((q - p) ** 2).sum(1).min()) for p in P]) for q in (brows, lashes))
        still = np.clip(brow / (0.6 * (brow + lash)), 0, 1)[:, None]        # 0 on the brow, 1 from a little above the lashes down
        still = still * still * (3 - 2 * still) if ob[character.PART] == "skin" else 0 * still
        for k in ("eyeBlinkLeft", "eyeBlinkRight"):
            if k in move:
                move[k] *= 0.1 + 0.9 * still
    if ob[character.PART] == "skin":
        lids.update(at=P, **{k: move[k] for k in ("eyeBlinkLeft", "eyeBlinkRight") if k in move})
        shut = P + sum(lids[k] for k in ("eyeBlinkLeft", "eyeBlinkRight") if k in lids)
        lids["shut"] = BVHTree.FromPolygons(shut.tolist(), [p.vertices[:] for p in ob.data.polygons])
    if ob[character.PART] == "eyelashes" and "eyeBlinkLeft" in lids:                       # MPFB's upper lashes stay turned up on a shut eye and sink into the lid
        root = _lash_roots(ob, P, eyes)
        by = [((lids["at"] - p) ** 2).sum(1).argsort()[:3] for p in P[root]]
        for k in ("eyeBlinkLeft", "eyeBlinkRight"):
            if k in move:
                a = LASHES_DOWN * np.clip(-move[k][root, 2] / 0.008, 0, 1)
                lid = np.where(a[:, None] > 0, lids[k][by].mean(1), 0)            # with the lid they sit on: MPFB's own way leaves them hanging under it
                x, y, z = (P - P[root]).T
                move[k] = lid + np.stack([x, y * np.cos(a) - z * np.sin(a), y * np.sin(a) + z * np.cos(a)], 1) - (P - P[root])
                for i in np.flatnonzero(a > 0):                 # a full lower lid would swallow them: they stay a hair in front of the shut skin
                    x, y, z = P[i] + move[k][i]
                    hit = lids["shut"].ray_cast(Vector((x, y - 0.03, z)), Vector((0, 1, 0)))[0]
                    if hit and hit.y - 0.0004 < y:
                        move[k][i, 1] += hit.y - 0.0004 - y
    rest = np.zeros_like(P)
    for shape, share in REST[who].items():
        part = [k for k in move if k.startswith(shape)]
        for k in part:
            d = share * move[k]
            rest += d
            for other in eyelid if k in eyelid else part:           # what was shut stays as shut, what was wide as wide
                if other in move and other.endswith(k[-4:]):
                    move[other] = move[other] - d
    for k, d in move.items():
        character.write(keys[k].data, P + d)
    _soften(ob, P, keys)
    return rest


def assemble(who, lib, body, rig, made, other_faces):
    b = lib.build()
    P = b.skin / 1000
    if len(body.data.vertices) != len(P):
        raise Missing("MPFB's body has %d points and this add-on expects %d. This add-on was made with MPFB %s." % (len(body.data.vertices), len(P), MPFB_NEEDED))
    head = lib.w[:, lib.index["head"]] > 0.98
    old = _world(body, character.read(body.data.vertices))
    carried, turn = _carrier(old[head], P[head])
    places = {}
    for sub, ob in made.items():
        q = _world(ob, character.read(ob.data.vertices))
        places[sub] = carried(q)
        if sub == "eyes":
            for lr, e in ((q[:, 0] > 0, b.eyes[0]), (q[:, 0] <= 0, b.eyes[1])):
                low, high = places[sub][lr].min(0), places[sub][lr].max(0)
                now = (low + high) / 2
                now[1] = low[1] + e[3] / 1000                   # MPFB's eyeball is flat at the front: its front goes where a round one has its own, or a gap shows at the lids
                places[sub][lr] += e[:3] / 1000 - now
    for ob in (body, *made.values()):
        for m in list(ob.modifiers):
            if m.type != "ARMATURE":
                ob.modifiers.remove(m)
        ob.parent = rig
        ob.matrix_parent_inverse.identity()
        ob.matrix_basis.identity()
    rig.matrix_world.identity()
    bpy.context.view_layer.update()
    for sub, ob in made.items():
        _settle(ob, places[sub], turn)
        ob[character.PART] = sub
    _settle(body, P, turn)
    body[character.PART] = "skin"
    lids = {}
    for ob in (body, *made.values()):
        character.remember(ob, _mend_face(ob, who, places["eyebrows"], places["eyelashes"], places["eyes"], lids), character.FACE + "open")
    near = {sub: np.array([((v - P) ** 2).sum(1).argmin() for v in places[sub]]) for sub in made}
    for name in ("old", "thin", "full"):
        move = _head_move(lib, other_faces["plain"], other_faces[name], turn, P)
        character.remember(body, move, character.FACE + name)
        for sub, ob in made.items():                            # the parts go with the skin next to them; each eye goes whole, with its lids
            q = move[near[sub]]
            if sub == "eyes":
                for lr in (places[sub][:, 0] > 0, places[sub][:, 0] <= 0):
                    q[lr] = q[lr].mean(0)
            character.remember(ob, q, character.FACE + name)
    if not body.data.shape_keys:
        body.shape_key_add(name="Basis", from_mix=False)
    for name, d in zip(b.shape_names, b.shapes):
        character.write(body.shape_key_add(name=name, from_mix=False).data, P + d / 1000)
    for ob in (body, *made.values()):
        for k in ob.data.shape_keys.key_blocks[1:] if ob.data.shape_keys else ():
            k.value = 0                                         # Blender 5.3 makes new shapes switched on
    character.lead_face(body, made.values())
    body.data.materials.clear()
    body.data.materials.append(complexion.material(who.capitalize() + " skin"))
    for sub in ("eyes", "teeth", "tongue"):                     # solid, though MPFB makes them see-through, which costs them depth and shadow in Godot
        tree = made[sub].active_material.node_tree
        for link in list(character.shader(made[sub].active_material).inputs["Alpha"].links):
            tree.links.remove(link)
    _mend_eyes(made["eyes"])
    _redraw(made["teeth"], _ivory, 1024)
    _redraw(made["tongue"], _shade, 512)
    for sub in ("eyebrows", "eyelashes"):                       # MPFB feeds the brows' colour picture in as a normal map too
        if sub in made:
            made[sub].active_material.diffuse_color = HAIR
            tree = made[sub].active_material.node_tree
            for link in list(character.shader(made[sub].active_material).inputs["Normal"].links):
                tree.links.remove(link)
    rig["character_builder_who"] = who
    rig.name = who.capitalize()
    for ob in (body, *made.values()):
        ob.name = "%s %s" % (rig.name, ob[character.PART])
    character.set_joints(rig, b)
    weights(rig, lib, body, made)
    rig.character_builder.reset(lib)
    character.update(rig)
    return rig


def weights(rig, lib, body, made):
    for ob in (body, *made.values()):
        ob.vertex_groups.clear()
    for ob in made.values():
        ob.vertex_groups.new(name="head").add(range(len(ob.data.vertices)), 1.0, "REPLACE")
    for j, n in enumerate(lib.bones):
        g = body.vertex_groups.new(name=n)
        for i in np.flatnonzero(lib.w[:, j]):
            g.add([int(i)], float(lib.w[i, j]), "REPLACE")
    for ob in (body, *made.values()):
        m = next((m for m in ob.modifiers if m.type == "ARMATURE"), None) or ob.modifiers.new("Armature", "ARMATURE")
        m.object = rig
