"""What the trials measure on a character in Blender: which bone or muscle can be seen through the skin, where the skeleton's own joints lie, and how large each part of the body is."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

WAYS = [Vector((x, y, z)).normalized() for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]
WAYS += [Vector(v).normalized() for v in ((1, 0.4, 0.3), (0.4, -1, 0.2), (-0.4, -1, -0.2), (0.3, 0.3, 1), (0.5, -1, 0.5), (-0.5, -1, 0.6), (0, -1, 0.35), (0, -1, -0.35))]


def drawn(ob):
    """The mesh as it is drawn: rig and shapes in."""
    bpy.context.view_layer.update()
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def points(mesh):
    a = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(float)


def triangles(mesh):
    """The points of each triangle. For the bone and muscle layers, which have no other faces."""
    a = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", a)
    return a.reshape(-1, 3)


def volume(P, T):
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    return float(np.einsum("ni,ni->", a, np.cross(b, c)) / 6)


def bare(parts, every=1):
    """{layer: (how many, the farthest one's distance in mm)}: pieces of bone and muscle that can be seen from outside through the skin. Corners and middles of triangles.
    A piece is looked at from 34 sides if the skin's nearest face is behind it or closer than 1 mm; one to three free ways are a look through a nostril."""
    corners, sides = [], []
    for part in ("skin", "eyes"):
        mesh, n = drawn(parts[part]), len(corners)
        corners += [v.co[:] for v in mesh.vertices]
        sides += [[n + i for i in p.vertices] for p in mesh.polygons]
    hull = BVHTree.FromPolygons(corners, sides)
    found = {}
    for layer in ("bone", "muscle"):
        mesh = drawn(parts[layer])
        P = points(mesh)
        for p in np.r_[P, P[triangles(mesh)].mean(1)][::every].tolist():
            p = Vector(p)
            at, normal, _, far = hull.find_nearest(p)
            if (p - at).dot(normal) < 0 and far > 0.001:
                continue
            if sum(hull.ray_cast(p, w)[0] is None for w in WAYS) > 3:
                found.setdefault(layer, []).append(1000 * far)
    return {k: (len(v), round(max(v), 1)) for k, v in found.items()}


def pieces(n, T):
    """A number for every point, the same for all points of one connected piece of a mesh."""
    lab = np.arange(n)
    while True:
        low, new = lab[T].min(1), lab.copy()
        for c in range(3):
            np.minimum.at(new, T[:, c], low)
        new = new[new]
        if (new == lab).all():
            return lab
        lab = new


def ball(P, c, r, near):
    """Middle and radius of the ball that a joint's head is: a sphere through the points on the side of `near`, fitted until it settles."""
    near = np.array(near) / np.linalg.norm(near)
    for _ in range(30):
        k = (np.abs(np.linalg.norm(P - c, axis=1) - r) < 1.8) & ((P - c) @ near > -0.1 * r)
        x = np.linalg.lstsq(np.c_[2 * P[k], np.ones(k.sum())], (P[k] ** 2).sum(1), rcond=None)[0]
        c, r = x[:3], float(np.sqrt(x[3] + x[:3] @ x[:3]))
    return c, r


class Joints:
    """The left limbs' joints as the bones themselves have them, in mm, to hold against the rig's.
    Made on the average body: it notes where each joint lies among the points of the bone that turns in it. at() finds the same place on any other body.
    Hip and shoulder are balls, so there the average body is measured on its own too: balls() gives the fitted middles."""
    MOVES = {"hip": "thigh_l", "knee": "calf_l", "ankle": "foot_l", "shoulder": "upperarm_l", "elbow": "lowerarm_l", "wrist": "hand_l"}

    def __init__(self, B, T, heads, tails):
        lab = pieces(len(B), T)
        self.B, self.first, self.near = B, {}, {}
        for joint, bone in self.MOVES.items():
            a, z = heads[bone], tails[bone]
            along = np.clip((B - a) @ (z - a) / ((z - a) @ (z - a)), 0, 1)
            far = np.linalg.norm(B - a - along[:, None] * (z - a), axis=1)
            size = {k: np.linalg.norm(np.ptp(B[lab == k], 0)) for k in np.unique(lab[far < 30])}
            k = max(size, key=size.get) if joint not in ("ankle", "wrist") else None        # the long bone; hand and foot have many small ones
            mine = np.flatnonzero(lab == k) if k is not None else np.flatnonzero((far < 40) & (along > 0))
            self.near[joint] = mine[np.argsort(((B[mine] - a) ** 2).sum(1))[:120]]
            self.first[joint] = a
            if joint in ("hip", "shoulder"):
                self.long = {**getattr(self, "long", {}), joint: B[lab == k]}

    def balls(self):
        return {j: ball(self.long[j], self.first[j], 23.0, n)[0] for j, n in (("hip", (-0.7, -0.1, 0.7)), ("shoulder", (-0.75, 0.2, 0.6)))}

    def at(self, B):
        out = {}
        for joint, near in self.near.items():
            c = self.first[joint]
            out[joint] = np.linalg.lstsq(np.c_[self.B[near] - c, np.ones(len(near))], B[near], rcond=None)[0][3]
        return out
