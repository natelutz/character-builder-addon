"""How far each corrective shape is on, from the pose. The Godot script holds the same rule.

Every joint is read against its own rest: how far the lower bone has swung from where it lies at rest, seen from the upper bone. At rest every shape is off.
A shape made for one bend of a joint is wrong at another, so knee and elbow have several, with straight lines in between."""
import numpy as np

KEYS = {"knee": (45, 90, 135), "elbow": (65, 100, 130)}
DOWN = 30.0                                                     # the bodies are made with the arms this far out, in degrees


def _unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def _angle(a, b):
    return float(np.degrees(np.arccos(np.clip(_unit(a) @ _unit(b), -1, 1))))


def shares(head, rest, turn):
    """{shape: 0 to 1}. head, rest: {bone: place of its head}, posed and at rest; at rest z is up, the front at -y and the left at +x.
    turn: {bone: its turn away from rest, 3 by 3} for pelvis, spine_03, both thighs and both upper arms."""
    out = {}
    for s, o in (("_l", 1.0), ("_r", -1.0)):
        S = s[1].upper()
        # the direction of a bone from its head to the next one's, at rest and as the bone above it sees it now
        seen = lambda a, b, above: (_unit(rest[b + s] - rest[a + s]), turn[above].T @ _unit(head[b + s] - head[a + s]))
        for joint, a, b, above in (("knee", "calf", "foot", "thigh" + s), ("elbow", "lowerarm", "hand", "upperarm" + s)):
            degrees = _angle(*seen(a, b, above))
            at = (0,) + KEYS[joint]
            for i, k in enumerate(at[1:], 1):
                out["fix_%s%d_%s" % (joint, k, S)] = float(np.interp(degrees, at, np.eye(len(at))[i]))
        still, thigh = seen("thigh", "calf", "pelvis")
        lift = lambda v: np.degrees(np.arctan2(-v[1], -v[2]))
        out["fix_hip_" + S] = float(np.clip((lift(thigh) - lift(still)) / 90, 0, 1))
        still, arm = seen("upperarm", "lowerarm", "spine_03")
        side, front, back = max(arm[0] * o, 0.0), max(-arm[1], 0.0), max(arm[1] - max(still[1], 0.0), 0.0)
        whole = max(side + front + back, 1e-4)
        up, up0 = _angle(arm, np.array([0, 0, -1.0])), _angle(still, np.array([0, 0, -1.0]))
        raised = np.clip((up - up0) / (150 - DOWN), 0, 1)
        out["fix_armside_" + S], out["fix_armforward_" + S] = float(raised * side / whole), float(raised * front / whole)
        out["fix_armdown_" + S] = float(max(np.clip((up0 - up) / up0, 0, 1), np.clip(back / 0.5, 0, 1)))
        out["fix_armback_" + S] = float(np.clip(np.degrees(np.arcsin(min(back, 1.0))) / 40, 0, 1))
    return out
