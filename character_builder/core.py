"""One body from all its dials, with numpy alone.

The muscles, the fat and the skin were solved beforehand, by scripts that are not part of the add-on, at three muscle and three or four fat settings and at the upper end of each
fat-placement dial. Here the finished bodies are blended, which takes no time, and then stretched bone by bone for height, proportions and the region dials.
Every layer goes through the same stretch, so what lay under the skin stays under it.

    lib = Library("lib_man.npz")
    body = lib.build(muscle=1.2, fat=0.18, age=60, height=1.80, shoulders=1.05, fat_places={"belly": 1.5})
    body.skin, body.heads, body.tails, body.shapes, body.eyes        # mm, floor at 0
    body.carry(points, near, share)                                  # a deeper layer through the same stretch (Library.attach makes near and share)
"""
import numpy as np

LIMITS = {"muscle": (0.75, 1.5), "height": (0.85, 1.18), "proportions": (-1.0, 1.0), "age": (18, 80), "head": (0.9, 1.12), "hands": (0.88, 1.15), "feet": (0.88, 1.15),
          "shoulders": (0.88, 1.14), "chest": (0.88, 1.15), "waist": (0.86, 1.18), "hips": (0.88, 1.15), "upper_arms": (0.86, 1.18), "forearms": (0.88, 1.16),
          "thighs": (0.88, 1.16), "calves": (0.88, 1.16), "neck": (0.86, 1.18)}        # height as a share of the average body's; region dials as a share of the region's width
PLACES = ("belly", "hips", "chest", "thighs", "upper_arms", "forearms", "calves", "back", "neck", "shoulders")
REGIONS = tuple(k for k in LIMITS if k not in ("muscle", "height", "proportions", "age"))
# The atlas's skulls are longer and narrower than most people's, and the woman's small. How much wider, deeper and higher a head is made, skull and all, to have the size
# of soldiers of the same height (ANSUR II, 1216 men and 647 women: length 199 and 188 mm, breadth 154 and 147, chin to bridge of the nose 122 and 112, pupils 64 and 61 apart).
HEAD = {"man": (1.06, 0.965, 1.02), "woman": (1.08, 0.975, 1.08)}
PLACE_LIMITS = (0.4, 2.0)                                                              # a place's fat against its usual amount
SIDES = ("_l", "_r")
MIDDLE_AGE = 35                                                                        # the solved bodies are of this age
# Muscle left at an age, against 35. From the muscle share of the body's weight by decade (Janssen 2000, 468 adults), with the fat that comes with age taken out.
MUSCLE_LEFT = {"man": ((18, 35, 65, 80), (1.0, 1.0, 0.92, 0.84)), "woman": ((18, 35, 65, 80), (1.0, 1.0, 0.96, 0.88))}
# How far each part of the back leans further ahead at 80 than at 35, in degrees; limbs and head stay upright. The upper back rounds by some 13 degrees more.
STOOP = {"spine_01": -2.0, "spine_02": 2.0, "spine_03": 11.0, "neck_01": 17.0}


def clamp(name, v):
    lo, hi = LIMITS[name]
    return float(min(max(v, lo), hi))


def between(x, at):
    """Shares of the solved settings at x: straight lines between neighbours."""
    return np.array([np.interp(x, at, row) for row in np.eye(len(at))])


class Body:
    """What build() returns. All in mm, the floor at 0, the front at -y, the left at +x."""

    def carry(self, points, near, share):
        """Moves a deeper layer (bone, muscle) as the skin around it was moved."""
        w = np.einsum("nk,nkb->nb", share, self._w[near])
        return self._stretch(points, w)

    def _stretch(self, P, w):
        out = np.zeros_like(P, dtype=float)
        for b in range(w.shape[1]):
            k = np.nonzero(w[:, b] > 1e-5)[0]
            out[k] += w[k, b, None] * ((P[k] - self._from[b]) @ self._S[b].T + self._to[b])
        return out + self._lift


class Library:
    def __init__(self, path, head=(1.0, 1.0, 1.0)):
        z = np.load(path)
        self.head = np.array(head)                                                                         # wider, deeper, higher: one of HEAD
        self.skin, self.at_muscle, self.at_fat = z["skin"].astype(float), z["at_muscle"], z["at_fat"]      # [muscle, fat, point, 3]
        self.place, self.place_names = z["place"].astype(float), z["place_names"].tolist()                 # what the upper end of each fat-placement dial adds
        self.ages = z["ages"].astype(float)                                                                # what 18 and what 80 adds: the same fat in other places
        self.w, self.soft, self.bones, self.parent = z["w"], z["soft"].astype(float), z["bones"].tolist(), z["parent"]
        self.heads, self.tails, self.eyes = z["heads"].astype(float), z["tails"].astype(float), z["eyes"].astype(float)
        self.shape_names, self.shapes = z["shape_names"].tolist(), z["shapes"].astype(float)
        self.fit, self.fit_names = z["fit"], z["fit_names"].tolist()                                       # [muscle, region]: what brings the ends to measured people's girths
        self.height = float(np.ptp(self.skin[1, 1][:, 2]))
        self.index = {n: i for i, n in enumerate(self.bones)}

    def scales(self, d):
        """For each bone: how much longer, wider and deeper (limbs: longer, thicker, thicker). d: the clamped dials."""
        out = {n: np.ones(3) for n in self.bones}
        p = d["proportions"]
        for n in self.bones:
            base = n[:-2] if n.endswith(SIDES) else n
            s = out[n]
            if base in ("thigh", "calf"):
                s[:] = 1 + 0.06 * p, *[d["thighs" if base == "thigh" else "calves"]] * 2
            elif base in ("upperarm", "lowerarm"):
                s[:] = 1 + 0.035 * p, *[d["upper_arms" if base == "upperarm" else "forearms"]] * 2
            elif base == "clavicle":
                s[:] = d["shoulders"], 1, 1
            elif base == "neck_01":
                s[:] = 1 - 0.03 * p, d["neck"], d["neck"]
            elif base == "head":
                s[:] = d["head"] * d["size"] ** -0.6 * self.head[[2, 0, 1]]        # a tall person's head is hardly larger than a short one's
            elif base == "pelvis":
                s[:] = 1 - 0.03 * p, d["hips"], 1 + 0.5 * (d["hips"] - 1)
            elif base in ("spine_01", "spine_02"):
                near = 1.0 if base == "spine_01" else 0.6               # the waist lies at the lower of the two; the upper one shares with the chest
                w = near * (d["waist"] - 1) + (1 - near) * (d["chest"] - 1)
                s[:] = 1 - 0.05 * p, 1 + w, 1 + w
            elif base == "spine_03":
                s[:] = 1 - 0.05 * p, d["chest"] * (1 + 0.45 * (d["shoulders"] - 1)), d["chest"]
            elif base in ("foot", "ball"):
                s[:] = d["feet"]
            else:
                s[:] = d["hands"]
        return out

    def muscle_at(self, muscle, age, who):
        """The muscle dial's setting that a body of this age ends up with."""
        return clamp("muscle", clamp("muscle", muscle) * np.interp(clamp("age", age), *MUSCLE_LEFT[who]))

    def build(self, muscle=1.0, fat=None, height=1.0, proportions=0.0, age=MIDDLE_AGE, fat_places=None, who="man", **regions):
        """muscle: 1 is the average adult of that age; fat: share of the body's weight; height: share of the average height; proportions: -1 long trunk, 1 long legs."""
        fat = float(self.at_fat[1]) if fat is None else float(min(max(fat, self.at_fat[0]), self.at_fat[-1]))
        d = {k: 1.0 for k in LIMITS}
        d.update(proportions=clamp("proportions", proportions), size=clamp("height", height))
        for k, v in regions.items():
            if k not in LIMITS:
                raise KeyError("no dial called " + k)
            d[k] = clamp(k, v)
        age = clamp("age", age)
        m, f = between(self.muscle_at(muscle, age, who), self.at_muscle), between(fat, self.at_fat)
        P = np.einsum("m,f,mfnk->nk", m, f, self.skin)
        for k, v in zip(self.fit_names, m @ self.fit):
            d[k] *= v
        lots = fat / (1 - fat) / (self.at_fat[1] / (1 - self.at_fat[1]))          # there is more to move about on a fatter body
        for k, v in (fat_places or {}).items():
            v = min(max(v, PLACE_LIMITS[0]), PLACE_LIMITS[1])
            P = P + (v - 1) * lots ** 0.7 * self.place[self.place_names.index(k)]
        old = max(age - MIDDLE_AGE, 0) / (LIMITS["age"][1] - MIDDLE_AGE)
        young = max(MIDDLE_AGE - age, 0) / (MIDDLE_AGE - LIMITS["age"][0])
        P = P + lots ** 0.7 * (young * self.ages[0] + old * self.ages[1])
        s = self.scales(d)
        n = len(self.bones)
        S, to = np.zeros((n, 3, 3)), np.zeros((n, 3))
        for i, name in enumerate(self.bones):                                      # parents come first
            lon, wide, deep = s[name]
            if name.endswith(SIDES):
                u = self.tails[i] - self.heads[i]
                u = u / np.linalg.norm(u)
                S[i] = wide * np.eye(3) + (lon - wide) * np.outer(u, u)
            else:
                S[i] = np.diag([wide, deep, lon])
                if old and name in STOOP:
                    a = np.radians(STOOP[name] * old)
                    S[i] = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]) @ S[i]
            q = self.parent[i]
            to[i] = self.heads[i] if q < 0 else to[q] + S[q] @ (self.heads[i] - self.heads[q])
        b = Body()
        b._w, b._from, b._S, b._to, b._lift = self.soft, self.heads, S, to, 0.0
        Q = b._stretch(P, self.soft)
        k = d["size"] * self.height / np.ptp(Q[:, 2]) * np.ptp(P[:, 2]) / self.height  # proportions and head do not change the height, only the height dial does
        b._S, b._to = S * k, to * k
        b._lift = np.array([0, 0, -Q[:, 2].min() * k])
        b.skin = Q * k + b._lift
        b.heads = b._to + b._lift
        b.tails = np.einsum("bij,bj->bi", b._S, self.tails - self.heads) + b.heads
        turn = np.einsum("nb,bij->nij", self.soft, b._S)
        b.shapes = np.einsum("nij,snj->sni", turn, self.shapes)
        h = self.index["head"]
        b.eyes = np.c_[(self.eyes[:, :3] - self.heads[h]) @ b._S[h].T + b.heads[h], self.eyes[:, 3] * b._S[h][1, 1]]
        b.w, b.bones, b.parent, b.shape_names = self.w, self.bones, self.parent, self.shape_names
        return b

    def attach(self, points, k=6):
        """For a deeper layer: which skin points each of its points goes with, and how much. Slow; done once and stored."""
        P = self.skin[1, 1]
        near, share = np.empty((len(points), k), np.int32), np.empty((len(points), k), np.float32)
        for a in range(0, len(points), 2000):
            q = ((points[a:a + 2000, None] - P[None]) ** 2).sum(2)
            i = np.argpartition(q, k, axis=1)[:, :k]
            g = 1 / (np.take_along_axis(q, i, 1) + 25.0)
            near[a:a + 2000], share[a:a + 2000] = i, g / g.sum(1, keepdims=True)
        return near, share
