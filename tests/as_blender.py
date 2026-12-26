"""Runs a script in Blender without Blender's program, with the bpy package from PyPI:
    python as_blender.py [--bare] script.py args        is        blender --background --python script.py -- args
MPFB is switched on first, as it is in a Blender someone has set up; --bare leaves it off."""
import os
import sys

import bpy                                                      # first: the others exist only once it is there
import addon_utils

args = sys.argv[1:]
bare = args[0] == "--bare"
file, *args = args[bare:]
file = os.path.abspath(file)
if not bare:
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
sys.argv = [bpy.app.binary_path or "blender", "--"] + args
with open(file, encoding="utf-8") as f:
    exec(compile(f.read(), file, "exec"), {"__name__": "__main__", "__file__": file})
