"""Character Builder: adult men and women built from real anatomy, for Blender and Godot."""
import bpy

from . import character, panel, relief

HANDLERS = ((bpy.app.handlers.frame_change_post, character.follow_pose), (bpy.app.handlers.depsgraph_update_post, character.follow_pose), (bpy.app.handlers.save_pre, relief.keep))


def register():
    panel.register()
    for when, what in HANDLERS:
        when.append(what)


def unregister():
    for when, what in HANDLERS:
        if what in when:
            when.remove(what)
    panel.unregister()
