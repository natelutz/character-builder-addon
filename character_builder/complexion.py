"""The colour of the skin: lips, cheeks, ears, pores, and the lines that come with age. MPFB's asset pack has photographs of skins for three ages and three complexions.
They are mixed by age. The face, neck, hands and feet keep the photograph; the rest of the body gets its tone alone, so that what shows there is the anatomy under it."""
import os

import bpy
import numpy as np

from . import character

SIZE = 2048
AGES = (25, 50, 78)                                             # the ages of MPFB's young, middle-aged and old skins
TONES = {"light": ("caucasian", ("young_lightskinned_%s_diffuse", "middleage_lightskinned_%s_diffuse", "old_lightskinned_%s_diffuse")),
         "tan": ("asian", ("young_lightskinned_%s_diffuse3", "middleage_lightskinned_%s_diffuse2", "old_lightskinned_%s_diffuse2")),
         "dark": ("african", ("young_darkskinned_%s_diffuse", "middleage_darkskinned_%s_diffuse", "old_darkskinned_%s_diffuse"))}
STAGES = ("young", "middleage", "old")
KEPT = ("head", "neck_01", "hand", "thumb", "index", "middle", "ring", "pinky", "foot", "ball")
SOFT = 128                                                      # the side of the small picture that holds the body's tone
NODE, PORES = "Skin colour", 0.5                                # the picture in the material; how deep its fine lines are
CALM, STUBBLE = 0.65, 0.45                                                  # how much of the photograph the temples lose; how much of its colour the shaved hair on the head loses
CHEEK_BROW = ((0.78, 0.50, 0.80, 0.53), (0.87, 0.43, 0.89, 0.46))   # two clear patches of the face in the pictures: left, top, right, bottom
REDDEST = (2.2, 1.9)                                            # most red to green and green to blue in the light of a face
LIGHTNESS = {"tan": 0.22}                                       # how much light a face sends back; the light pictures have 0.42 to 0.55, the dark ones 0.05
MADE = "character_builder_skin"                                 # on the image: what it was drawn for
_pictures, _shares = {}, {}


def files(who, tone):
    """MPFB's names for the three pictures of a person's skin: (folder/material, picture)."""
    people, names = TONES[tone]
    sex = {"man": "male", "woman": "female"}[who]
    return [("%s_%s_%s/%s_%s_%s.mhmat" % (stage, people, sex, stage, people, sex), name % sex + ".png") for stage, name in zip(STAGES, names)]


def _read(path):
    im = bpy.data.images.load(path)
    try:
        im.colorspace_settings.name = "Non-Color"               # the numbers as they are in the file
        if tuple(im.size) != (SIZE, SIZE):
            im.scale(SIZE, SIZE)
        a = np.empty(SIZE * SIZE * 4, np.float32)
        im.pixels.foreach_get(a)
        return np.rint(a.reshape(SIZE, SIZE, 4)[..., :3] * 255).astype(np.uint8)
    finally:
        bpy.data.images.remove(im)


def _blur(a, times, step=1):
    for _ in range(times):
        for axis in (0, 1):
            a = (np.roll(a, step, axis) + 2 * a + np.roll(a, -step, axis)) / 4
    return a


def _large(a):
    """A small picture made as large as the skin's, with straight lines in between."""
    n = SIZE // len(a)
    at = (np.arange(SIZE) + 0.5) / n - 0.5
    i, f = np.floor(at).astype(int), (at % 1).astype(np.float32)
    j, k = np.clip(i, 0, len(a) - 1), np.clip(i + 1, 0, len(a) - 1)
    f = f.reshape(-1, *[1] * (a.ndim - 1))
    a = a[j] * (1 - f) + a[k] * f
    a = np.moveaxis(a, 1, 0)
    return np.moveaxis(a[j] * (1 - f) + a[k] * f, 0, 1)


def _kept(skin, lib):
    """How much of the photograph each pixel keeps, which pixels lie on the head behind the hairline, and which of the small picture lie on the skin at all."""
    from . import relief
    key = lib.height, skin.data.name, len(skin.data.polygons)   # the height tells man and woman apart: after an undo the next one may get the name of the last
    if key not in _shares:
        w = lib.w[:, [i for i, n in enumerate(lib.bones) if n.startswith(KEPT)]].sum(1)
        P, eye, head = lib.skin[1, 1], lib.eyes[0], lib.w[:, lib.index["head"]]
        back = np.clip(((P[:, 2] - eye[2]) / 85 + (P[:, 1] - eye[1]) / 75 - 0.6) / 0.5, 0, 1) * head
        side = np.clip((np.abs(P[:, 0]) - 46) / 12, 0, 1) * np.clip((eye[1] + 75 - P[:, 1]) / 10, 0, 1) * np.clip((P[:, 2] - eye[2] + 30) / 15, 0, 1) * head
        w = w * (1 - CALM * side)                               # the temples are seen edge-on from the front, and the photograph's blotches turn into lines
        v, uv = relief._faces(skin.data)
        n = 512
        pixel, face, st = relief.places(uv, n)
        s, t = st.T
        corner = np.stack([(1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t], 1)
        a, b, on = np.zeros((3, n * n), np.float32)
        a[pixel], b[pixel], on[pixel] = (w[v[face]] * corner).sum(1), (back[v[face]] * corner).sum(1), 1
        q = n // SOFT
        _shares[key] = _large(a.reshape(n, n)), _large(b.reshape(n, n)), on.reshape(SOFT, q, SOFT, q).mean((1, 3))
    return _shares[key]


def _linear(c):
    return np.where(c > 0.04, ((np.maximum(c, 0.04) + 0.055) / 1.055) ** 2.4, c / 12.92)


def _patch(a, corners):
    x0, y0, x1, y1 = corners
    return a[int((1 - y1) * SIZE):int((1 - y0) * SIZE), int(x0 * SIZE):int(x1 * SIZE)].mean((0, 1))


def _natural(a, tone):
    """Gives a tone of its own lightness what MPFB's pictures lack: its "asian" ones are as light as the light ones. And takes the excess of red out of a photograph: some of the dark and old ones are far redder than people are (up to 5.7 times as much red as green in the light; dark brown skin has about 2.2)."""
    face = np.mean([_patch(a, p) for p in CHEEK_BROW], 0) / 255
    r, g, b = _linear(face)
    red, green = min(r / g, REDDEST[0]), min(g / b, REDDEST[1])
    light = LIGHTNESS.get(tone, 0.21 * r + 0.72 * g + 0.07 * b)
    g2 = light / (0.21 * red + 0.72 + 0.07 / green)
    gain = (np.array([g2 * red, g2, g2 / green]) / (r, g, b)) ** (1 / 2.4)
    return np.clip(a * gain.astype(np.float32), 0, 255).astype(np.uint8)


def picture(who, tone, find):
    """The three photographs as (stage, side, side, 3) bytes. find: gives the path of one of MPFB's files."""
    if (who, tone) not in _pictures:
        _pictures[who, tone] = np.stack([_natural(_read(os.path.join(os.path.dirname(find("skins", material)), name)), tone) for material, name in files(who, tone)])
    return _pictures[who, tone]


def draw(skin, lib, stages, age):
    """(side, side, 3) floats, 0 to 1, as they go into the image."""
    share = np.array([np.interp(age, AGES, row) for row in np.eye(3)], np.float32)
    a = sum(stages[i].astype(np.float32) * (share[i] / 255) for i in range(3) if share[i] > 0)
    kept, back, on = _kept(skin, lib)
    light = a @ np.array([0.3, 0.6, 0.1], np.float32)
    plain = _patch(a, CHEEK_BROW[0])                            # the hairline is orange in the pictures: the head takes the hue of the brow
    a += ((light[..., None] * (plain / (plain @ np.array([0.3, 0.6, 0.1]))) - a) * (0.8 * np.minimum(4 * back, 1))[..., None]).astype(np.float32)
    dark = np.clip((np.quantile(light[(kept > 0.99) & (back < 0.01)], 0.5) - light) / 0.1, 0, 1) * back      # stubble: MPFB's has a reddish glow
    a += ((light[..., None] - a) * (STUBBLE * dark)[..., None]).astype(np.float32)
    q = SIZE // SOFT
    small = a.reshape(SOFT, q, SOFT, q, 3).mean((1, 3)) * on[..., None]
    small, weight = _blur(small, 24), _blur(on, 24)
    return a * kept[..., None] + _large(small / (weight[..., None] + 1e-4)) * (1 - kept[..., None])


def update(rig, find):
    """Draws the skin's picture for the character's age and complexion, if they are not what it shows already. find: gives the path of one of MPFB's files."""
    skin, s, who = character.parts(rig)["skin"], rig.character_builder, rig["character_builder_who"]
    node = skin.active_material.node_tree.nodes.get(NODE) if skin.active_material else None
    if node is None:
        return                                                  # the user gave the skin a material of their own
    wanted = "%s %s %d" % (who, s.skin_tone, round(s.age))
    if node.image and node.image.get(MADE) == wanted:
        return
    a = draw(skin, character.library(who), picture(who, s.skin_tone, find), s.age)
    im = node.image
    if im is None:
        im = node.image = bpy.data.images.new(rig.name + " skin", SIZE, SIZE, alpha=False)
    im.pixels.foreach_set(np.concatenate([a, np.ones_like(a[..., :1])], 2).ravel())
    im.update()
    im[MADE] = wanted


def material(name):
    """The skin's own material: the picture gives the colour, and its fine light and dark the pores and lines."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (0.60, 0.38, 0.29, 1.0)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = character.shader(m)
    colour, grey, bump = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeRGBToBW"), nodes.new("ShaderNodeBump")
    colour.name = colour.label = NODE
    colour.location, grey.location, bump.location = (-620, 300), (-420, -100), (-220, -100)
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = PORES, 0.001
    links.new(colour.outputs["Color"], shader.inputs["Base Color"])
    links.new(colour.outputs["Color"], grey.inputs["Color"])
    links.new(grey.outputs["Val"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    shader.inputs["Roughness"].default_value = 0.55
    shader.inputs["Subsurface Weight"].default_value, shader.inputs["Subsurface Scale"].default_value = 0.15, 0.01
    return m


def lines(rig):
    """The depth of the skin's fine lines in metres, (side, side), as the material shows them; None where the skin has no picture."""
    skin = character.parts(rig)["skin"]
    node = skin.active_material.node_tree.nodes.get(NODE) if skin.active_material else None
    if not node or not node.image or tuple(node.image.size) != (SIZE, SIZE):
        return None
    a = np.empty(SIZE * SIZE * 4, np.float32)
    node.image.pixels.foreach_get(a)
    return (_linear(a.reshape(SIZE, SIZE, 4)[..., :3]) @ np.array([0.21, 0.72, 0.07])) * PORES * 0.001


def keep(rig):
    """Before the scene is saved or given away: a drawn image is only saved when it is packed."""
    skin = character.parts(rig).get("skin")
    node = skin.active_material.node_tree.nodes.get(NODE) if skin and skin.active_material and skin.active_material.node_tree else None
    if node and node.image and not node.image.library and (node.image.is_dirty or not node.image.packed_file):
        node.image.pack()
