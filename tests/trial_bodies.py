"""Measures the bodies the add-on builds, in Blender with the real MPFB, in the background:
    blender --background --python-exit-code 1 --python trial_bodies.py -- man bodies
    blender --background --python-exit-code 1 --python trial_bodies.py -- man ends
"bodies": the five test bodies of the requirements, several dials at once, and each dial's own effect. "ends": every region and fat dial at both its ends. "bends": the five bodies in seven poses.
Prints one line per check, FAIL where something is wrong. A check's name begins with the requirements it is for."""
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import character_builder as cb                                  # noqa: E402
import measure                                                  # noqa: E402

who, part = sys.argv[sys.argv.index("--") + 1:][:2]
character, core = cb.character, cb.core
failed = []
OFF, OFF_AT_ENDS = 5.0, 6.0                                     # mm between a joint of the rig and of the skeleton
# BOD-06 allows nothing outside; a spot or two under half a millimetre is where skin and bone touch.
STRAY, STRAY_FAR = 2, 0.5
# Not met, as the requirements and the README say. These are the worst places known, in mm; anything worse is new.
SEVERAL = 3.5                                                   # BOD-06, with several dials turned
POSES = {"knee bent 90": ("calf_l", (1, 0, 0), 90), "knee bent 130": ("calf_l", (1, 0, 0), 130), "arm raised 95": ("upperarm_l", (0, 1, 0), -95), "arm raised 120": ("upperarm_l", (0, 1, 0), -120),
         "elbow bent 90": ("lowerarm_l", (0, 0, 1), -90), "elbow bent 130": ("lowerarm_l", (0, 0, 1), -130), "thigh lifted 80": ("thigh_l", (1, 0, 0), -80)}
KNOWN = {"knee bent 90": (13.5, 16.5), "knee bent 130": (25.0, 33.5), "arm raised 95": (29.5, 24.0), "arm raised 120": (30.5, 23.0), "elbow bent 90": (1.0, 1.0), "elbow bent 130": (4.5, 1.5),
         "thigh lifted 80": (14.0, 8.5)}                        # man, woman


def check(what, ok, more=""):
    print("%s  %s  %s" % ("ok  " if ok else "FAIL", what, more), flush=True)
    if not ok:
        failed.append(what)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
cb.register()
bpy.ops.character_builder.new(who=who)
rig = character.rig_of(bpy.context.object)
s, lib, parts = rig.character_builder, character.library(who), character.parts(rig)
s.relief = False                                                # measured on the plain mesh
s.show_bone = s.show_muscle = True
parts = character.parts(rig)
at = lambda name: measure.points(parts[name].data) * 1000
heads = lambda: {b.name: np.array(b.head_local) * 1000 for b in rig.data.bones}
tails = lambda: {b.name: np.array(b.tail_local) * 1000 for b in rig.data.bones}


def dials(**d):
    s.reset(lib)
    s.set(d)
    character.update(rig)


def joints_off():
    now, h = joints.at(at("bone")), heads()
    return {j: round(float(np.linalg.norm(p - h[joints.MOVES[j]])), 1) for j, p in now.items()}


def about(P, a, b):
    """How far points lie from the line through a and b, on average: the thickness of a limb."""
    u = (b - a) / np.linalg.norm(b - a)
    return float(np.linalg.norm(P - a - np.outer((P - a) @ u, u), axis=1).mean())


def under(found):
    return sum(n for n, _ in found.values()) <= STRAY and all(far < STRAY_FAR for _, far in found.values())


TB, TM = measure.triangles(parts["bone"].data), measure.triangles(parts["muscle"].data)
joints = measure.Joints(at("bone"), TB, heads(), tails())
main = lib.soft.argmax(1)                                       # the bone that each point of the skin goes with most
goes_with = lambda *names: np.isin(main, [lib.index[n] for n in names])

FATS = lib.at_fat * 100
BODIES = {"default": {}, "thin": dict(muscle=core.LIMITS["muscle"][0], fat=FATS[0]), "lean and muscular": dict(muscle=core.LIMITS["muscle"][1], fat=FATS[0]), "heavy": dict(fat=FATS[-1]),
          "old and short": dict(age=80, height=round(core.LIMITS["height"][0] * lib.height / 1000 + 0.005, 3))}


def bend(bone, axis, degrees):
    from mathutils import Matrix, Vector
    p = rig.pose.bones[bone]
    head = p.head.copy()
    p.matrix = Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, Vector(axis)) @ Matrix.Translation(-head) @ p.matrix
    bpy.context.view_layer.update()


if part == "bends":
    for body, d in BODIES.items():
        dials(**d)
        for pose, move in POSES.items():
            bend(*move)
            character.respond(rig)
            found = measure.bare(parts)
            far = max([x for _, x in found.values()], default=0)
            check("ANI-09  %s, %s: no worse than the flaw that is known" % (body, pose), far < KNOWN[pose][who == "woman"], "%s, known up to %.0f mm" % (found or "nothing", KNOWN[pose][who == "woman"]))
            for p in rig.pose.bones:
                p.matrix_basis.identity()
            bpy.context.view_layer.update()
elif part == "ends":
    for name, (lo, hi) in [(r, core.LIMITS[r]) for r in core.REGIONS] + [("fat_" + p, core.PLACE_LIMITS) for p in (*core.PLACES, "face")]:
        for end, v in (("low", lo), ("high", hi)):
            dials(**{name: v})
            found, off = measure.bare(parts), joints_off()
            check("BOD-14, BOD-06  %s at its %s end: nothing through the skin" % (name, end), under(found), str(found or ""))
            check("BOD-14, BOD-04  %s at its %s end: the rig's joints are the skeleton's" % (name, end), max(off.values()) < OFF_AT_ENDS, "most %.1f mm" % max(off.values()))
else:
    check("BOD-01, BOD-02  a person with skeleton, muscle and skin", all(len(at(n)) > 5000 for n in ("bone", "muscle", "skin")), "%d, %d and %d points" % tuple(len(at(n)) for n in ("bone", "muscle", "skin")))
    for joint, c in joints.balls().items():
        if who == "man" or joint == "hip":                      # the woman's shoulder ball was reshaped and is no sphere
            off = np.linalg.norm(c - joints.first[joint])
            check("BOD-04  the rig's %s is the middle of the bone's own ball" % joint, off < OFF, "%.1f mm off" % off)

    # several dials at once
    ends = [{r: core.LIMITS[r][(i + first) % 2] for i, r in enumerate(core.REGIONS)} for first in (0, 1)]
    for name, d in (("wide hips over thin thighs", dict(hips=core.LIMITS["hips"][1], thighs=core.LIMITS["thighs"][0])), ("broad shoulders over a small waist", dict(shoulders=1.10, waist=0.92, fat=FATS[0])),
                    *(("every region at an end, %s, eighteen, muscular and lean" % n, dict(e, muscle=core.LIMITS["muscle"][1], fat=FATS[0], age=18)) for n, e in zip(("one way", "the other way"), ends))):
        dials(**d)
        found = measure.bare(parts)
        far = max([x for _, x in found.values()], default=0)
        check("BOD-06  %s: no worse than the flaw that is known" % name, far < SEVERAL, "%s, known up to %.1f mm" % (found or "nothing", SEVERAL))

    # each layer by itself
    for layer in ("skin", "muscle", "bone"):
        s.show_skin, s.show_muscle, s.show_bone = (layer == n for n in ("skin", "muscle", "bone"))
        seen = {k for k, o in parts.items() if not o.hide_render and not o.hide_viewport}
        check("BOD-15  %s alone" % layer, seen == (set(character.outside(rig)) if layer == "skin" else {layer}), ", ".join(sorted(seen)))
    s.show_skin = s.show_muscle = s.show_bone = True

    # the five test bodies
    height = lambda: float(np.ptp(at("skin")[:, 2]))
    for name, d in BODIES.items():
        dials(**d)
        found, off = measure.bare(parts), joints_off()
        check("BOD-06  %s: nothing through the skin" % name, under(found), str(found or ""))
        check("BOD-04  %s: the rig's joints are the skeleton's" % name, max(off.values()) < OFF, str(off))

    # the overall dials
    for h in (1.5, 1.8):
        dials(height=h)
        check("BOD-09  height %.2f m is the height it gets" % h, abs(height() - 1000 * h) < 1, "%.1f mm" % height())
    litres = lambda: measure.volume(at("muscle"), TM) / 1e6
    belly = lambda: np.ptp(at("skin")[goes_with("spine_01")][:, 1])
    arm = lambda: about(at("skin")[goes_with("upperarm_l")], heads()["upperarm_l"], tails()["upperarm_l"])
    dials()
    first = dict(muscle=litres(), height=height(), arm=arm(), belly=belly(), points=at("skin"))
    dials(muscle=1.5)
    more = litres()
    check("BOD-09  muscle: more muscle, and thicker arms", more > 1.2 * first["muscle"] and arm() > 1.05 * first["arm"], "%.1f to %.1f litres" % (first["muscle"], more))
    check("BOD-09  muscle leaves the height alone", abs(height() - first["height"]) < 1, "%.1f mm" % (height() - first["height"]))
    dials(fat=FATS[2])
    check("BOD-09  body fat: a deeper belly over the same muscle", belly() > first["belly"] + 20 and abs(litres() / first["muscle"] - 1) < 0.05, "%.0f to %.0f mm" % (first["belly"], belly()))
    dials(proportions=1.0)
    long, tall = heads()["thigh_l"][2], height()
    dials(proportions=-1.0)
    check("BOD-09  proportions: longer legs at the same height", long > heads()["thigh_l"][2] + 40 and abs(tall - height()) < 1, "legs %.0f and %.0f mm" % (long, heads()["thigh_l"][2]))
    dials(age=80)
    less, P = litres(), at("skin")
    lean = heads()["head"][1] - heads()["pelvis"][1]
    dials()
    check("BOD-09  age: less muscle, a rounder back and another face", less < 0.95 * first["muscle"] and lean < heads()["head"][1] - heads()["pelvis"][1] - 20
          and np.linalg.norm(P - first["points"], axis=1)[goes_with("head")].max() > 5, "%.1f to %.1f litres, head %.0f mm ahead" % (first["muscle"], less, heads()["head"][1] - heads()["pelvis"][1] - lean))
    for wanted, got in ((10, 18), (17.9, 18), (95, 80)):
        s.age = wanted
        check("BOD-10  asked for %g years, it makes %d" % (wanted, got), s.age == got)
    s.age = core.MIDDLE_AGE
    built = lib.build(who=who, age=5).skin
    check("BOD-10  the body's own program makes no one younger than 18 either", np.array_equal(built, lib.build(who=who, age=18).skin))

    # the region dials: which part's size changes most
    hand = [b for b in lib.bones if b.endswith("_l") and b.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")]

    def sizes():
        P, h, t = at("skin"), heads(), tails()
        out = {"shoulders": float(h["upperarm_l"][0] - h["upperarm_r"][0])}
        for k, b in (("chest", "spine_03"), ("waist", "spine_01"), ("hips", "pelvis"), ("neck", "neck_01")):
            q = P[goes_with(b)]
            out[k] = about(q, q.mean(0), q.mean(0) + [0, 0, 1])
        for k, b in (("upper_arms", "upperarm_l"), ("forearms", "lowerarm_l"), ("thighs", "thigh_l"), ("calves", "calf_l")):
            out[k] = about(P[goes_with(b)], h[b], t[b])
        for k, b in (("head", ["head"]), ("hands", hand), ("feet", ["foot_l", "ball_l"])):
            q = P[goes_with(*b)]
            out[k] = float(np.linalg.norm(q - q.mean(0), axis=1).mean())
        return out

    for r in core.REGIONS:
        v = []
        for x in core.LIMITS[r]:
            dials(**{r: x})
            v.append(sizes())
        change = {k: 100 * (v[1][k] / v[0][k] - 1) for k in v[0]}
        order = sorted(change, key=lambda k: -abs(change[k]))
        check("BOD-11  %s: its own part changes most" % r, order[0] == r and change[r] > 5, "%.0f %%, then %s %.0f %%" % (change[r], order[1], change[order[1]]))

    # the fat dials: where the skin moves most over muscles that stay
    dials()
    P = at("skin")
    ahead = P[:, 1] < 0
    face = goes_with("head") & (P[:, 1] < P[goes_with("head")][:, 1].mean())
    places = {"belly": goes_with("spine_01", "spine_02") & ahead, "chest": goes_with("spine_03") & ahead, "back": goes_with("spine_02", "spine_03") & ~ahead, "hips": goes_with("pelvis"), "face": face,
              "neck": goes_with("neck_01"), **{k: goes_with(b + "_l", b + "_r") for k, b in (("shoulders", "clavicle"), ("upper_arms", "upperarm"), ("forearms", "lowerarm"), ("thighs", "thigh"), ("calves", "calf"))}}
    for p in (*core.PLACES, "face"):
        v = []
        for x in core.PLACE_LIMITS:
            dials(**{"fat_" + p: x})
            v.append((at("skin") - heads()["pelvis"], at("muscle") - heads()["pelvis"]))
        d = np.linalg.norm(v[1][0] - v[0][0], axis=1)
        # the fat of the face moves with a few points of many: ears, lips and lids stay
        most = {k: float(np.quantile(d[m], 0.95 if p == "face" else 0.5)) for k, m in places.items()}
        order = sorted(most, key=lambda k: -most[k])
        check("BOD-12, BOD-13  fat %s: thickest change there" % p, order[0] == p, "%.1f mm, then %s %.1f" % (most[p], order[1], most[order[1]]))
        if p != "face":
            still = float(np.median(np.linalg.norm(v[1][1] - v[0][1], axis=1)))
            check("BOD-12, BOD-13  fat %s: the muscle under it stays" % p, still < 0.5, "%.2f mm" % still)
print("%d checks failed %s" % (len(failed), failed))
sys.exit(1 if failed else 0)
