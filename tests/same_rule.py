"""Do the add-on and the Godot script answer a pose alike? Feeds what character_response.gd saw (seen_<who>.json, from godot_trial.gd free, or trial_godot.gd) to response.py and compares:
    python same_rule.py <folder> man woman                      # needs numpy; the Python in Blender's own folder has it. trial_godot.gd writes such files too"""
import importlib.util
import json
import os
import sys

import numpy as np

ADDON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "character_builder")
spec = importlib.util.spec_from_file_location("response", os.path.join(ADDON, "response.py"))
response = importlib.util.module_from_spec(spec)
spec.loader.exec_module(response)
names = json.load(open(os.path.join(ADDON, "bone_names.json"), encoding="utf-8"))
AXES = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])          # Godot's x, y up, z ahead to Blender's x, -y ahead, z up
for who in sys.argv[2:]:
    worst = {}
    poses = json.load(open(os.path.join(sys.argv[1], "seen_%s.json" % who)))
    for values, bones in poses:
        rest, head, turn = ({names[b]: v[i] for b, v in bones.items() if b in names} for i in range(3))
        rest, head = ({b: AXES @ v for b, v in d.items()} for d in (rest, head))
        turn = {b: AXES @ np.reshape(v, (3, 3)).T @ AXES.T for b, v in turn.items()}
        for k, v in response.shares(head, rest, turn).items():
            worst[k] = max(worst.get(k, 0), abs(v - values[k[4:]]))
    k = max(worst, key=worst.get)
    print("%s  one rule in Blender and in the game, %s  %d poses, %d shapes, largest difference %.5f (%s)" % ("ok  " if worst[k] < 0.001 else "FAIL", who, len(poses), len(worst), worst[k], k))
