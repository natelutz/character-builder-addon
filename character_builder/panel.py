"""The add-on's tab in the sidebar: the dials, and what the user can do with a character."""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty

from . import blender_file, character, core, godot, mpfb_body

_quiet = False                                                  # while several dials are set at once


def _changed(self, context):
    if not _quiet:
        rig = self.id_data
        if "character_builder_who" in rig:
            character.update(rig)


def _region(name, what):
    lo, hi = core.LIMITS[name]
    return FloatProperty(name=name.replace("_", " ").capitalize(), description=what + ". 1 is usual", default=1.0, min=lo, max=hi, precision=2, step=1, update=_changed)


def _fat(name, where):
    lo, hi = core.PLACE_LIMITS
    return FloatProperty(name=name.replace("_", " ").capitalize(), description="Fat %s, against what is usual at this body fat. 1 is usual, 2 is twice as much" % where,
                         default=1.0, min=lo, max=hi, precision=2, step=5, update=_changed)


class Settings(bpy.types.PropertyGroup):
    muscle: FloatProperty(name="Muscle", description="Muscle on the whole body. 1 is the average adult of this age, 1.5 someone who has trained for years", default=1.0,
                          min=core.LIMITS["muscle"][0], max=core.LIMITS["muscle"][1], precision=2, step=1, update=_changed)
    fat: FloatProperty(name="Body fat", description="Fat as a share of the body's weight, in percent. A woman does not get leaner than 20", default=22, min=12, max=46, precision=1, step=50, update=_changed)
    height: FloatProperty(name="Height", description="Standing height without shoes. A man goes from 1.46 to 2.03 m, a woman from 1.35 to 1.88 m", default=1.72, min=1.3, max=2.1, unit="LENGTH", precision=3, step=1, update=_changed)
    proportions: FloatProperty(name="Proportions", description="Long trunk and short legs at -1, long legs and short trunk at 1. The height stays the same", default=0.0,
                               min=-1, max=1, precision=2, step=5, update=_changed)
    age: FloatProperty(name="Age", description="Years. With age there is less muscle, more of the fat sits on the trunk, the upper back rounds and the face ages. "
                       "Body fat and height stay as you set them", default=core.MIDDLE_AGE, min=core.LIMITS["age"][0], max=core.LIMITS["age"][1], precision=0, step=100, update=_changed)
    skin_tone: EnumProperty(name="Skin tone", description="The skin's colour. Lines and spots come with the age dial", items=[("light", "Light", "Light skin"), ("tan", "Tan", "Tan skin"), ("dark", "Dark", "Dark skin")],
                            update=_changed)
    shoulders: _region("shoulders", "Width of the shoulders, by the length of the collarbones")
    chest: _region("chest", "Width and depth of the rib cage")
    waist: _region("waist", "Width and depth of the waist")
    hips: _region("hips", "Width of the pelvis, and of the hips with it")
    upper_arms: _region("upper_arms", "Thickness of the upper arms")
    forearms: _region("forearms", "Thickness of the forearms")
    thighs: _region("thighs", "Thickness of the thighs")
    calves: _region("calves", "Thickness of the lower legs")
    neck: _region("neck", "Thickness of the neck")
    head: _region("head", "Size of the head, with eyes and teeth")
    hands: _region("hands", "Size of the hands")
    feet: _region("feet", "Size of the feet")
    fat_belly: _fat("belly", "on the belly")
    fat_hips: _fat("hips", "on the hips")
    fat_chest: _fat("chest", "on the chest")
    fat_thighs: _fat("thighs", "on the thighs")
    fat_upper_arms: _fat("upper_arms", "on the upper arms")
    fat_forearms: _fat("forearms", "on the forearms")
    fat_calves: _fat("calves", "on the calves")
    fat_back: _fat("back", "on the back")
    fat_neck: _fat("neck", "on the neck")
    fat_shoulders: _fat("shoulders", "on the shoulders")
    fat_face: _fat("face", "in the face: cheeks, jaw and under the chin")
    show_skin: BoolProperty(name="Skin", description="Show the skin, with face, brows and lashes", default=True, update=_changed)
    show_muscle: BoolProperty(name="Muscle", description="Show the muscles under the skin", default=False, update=_changed)
    show_bone: BoolProperty(name="Bone", description="Show the skeleton under the skin", default=False, update=_changed)
    relief: BoolProperty(name="Muscle relief", description="Shows muscles and bones on the skin in fine relief. Off, the skin is plain and posing is quicker", default=True,
                         update=_changed)
    live: BoolProperty(name="Skin answers the pose", description="Knees, hips, elbows and shoulders change shape as they bend, while you pose", default=True)

    def set(self, dials):
        """Several dials at once; the caller updates the character afterwards."""
        global _quiet
        _quiet = True
        try:
            for k, v in dials.items():
                setattr(self, k, v)
        finally:
            _quiet = False

    def reset(self, lib):
        global _quiet
        _quiet = True
        try:
            for k in ("muscle", "proportions", "age", *core.REGIONS, "fat_face", *("fat_" + p for p in core.PLACES)):
                self.property_unset(k)
            self.fat, self.height = float(lib.at_fat[1]) * 100, lib.height / 1000
        finally:
            _quiet = False


class CHARACTER_BUILDER_OT_new(bpy.types.Operator):
    bl_idname, bl_label, bl_options = "character_builder.new", "New character", {"REGISTER", "UNDO"}
    bl_description = "Builds an average adult: skin, muscles, bones, face, and a rig, which is the set of bones you pose it by. The dials change it afterwards"
    who: EnumProperty(name="Who", items=[("man", "Man", "An average adult man"), ("woman", "Woman", "An average adult woman")])

    def execute(self, context):
        try:
            character.complete(self.who)
            rig = mpfb_body.create(self.who)
        except (mpfb_body.Missing, FileNotFoundError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        for o in context.selected_objects:
            o.select_set(False)
        rig.select_set(True)
        context.view_layer.objects.active = rig
        newer = mpfb_body.check(self.who)
        if newer:
            self.report({"WARNING"}, newer + " If something looks wrong, that may be why.")
        return {"FINISHED"}


class CHARACTER_BUILDER_OT_reset(bpy.types.Operator):
    bl_idname, bl_label, bl_options = "character_builder.reset", "Back to average", {"REGISTER", "UNDO"}
    bl_description = "Puts every dial of this character back to the average adult. Only the skin tone stays"

    def execute(self, context):
        rig = character.rig_of(context.object)
        rig.character_builder.reset(character.library(rig["character_builder_who"]))
        character.update(rig)
        return {"FINISHED"}


class CHARACTER_BUILDER_OT_apply_response(bpy.types.Operator):
    bl_idname, bl_label, bl_options = "character_builder.apply_response", "Apply response", {"REGISTER", "UNDO"}
    bl_description = "Works out how the skin answers the pose in every frame of the scene and stores it, so that a render shows it on any computer. Press it again after changing the animation"

    def execute(self, context):
        rig, scene = character.rig_of(context.object), context.scene
        now = scene.frame_current
        rig["character_builder_stored"] = 1                     # no second setting by follow_pose
        for f in range(scene.frame_start, scene.frame_end + 1):
            scene.frame_set(f)
            character.respond(rig, frame=f)
        scene.frame_set(now)
        self.report({"INFO"}, "Response stored for frames %d to %d" % (scene.frame_start, scene.frame_end))
        return {"FINISHED"}


class CHARACTER_BUILDER_OT_remove_response(bpy.types.Operator):
    bl_idname, bl_label, bl_options = "character_builder.remove_response", "Remove stored response", {"REGISTER", "UNDO"}
    bl_description = "Forgets the stored response. The skin answers the pose live again"

    def execute(self, context):
        rig = character.rig_of(context.object)
        keys = character.parts(rig)["skin"].data.shape_keys
        for k in keys.key_blocks:
            if k.name.startswith("fix_"):
                k.driver_remove("value")
                for f in [f for f in character.curves(keys) if f.data_path == 'key_blocks["%s"].value' % k.name]:
                    character.drop_curve(keys, f)
        if "character_builder_stored" in rig:
            del rig["character_builder_stored"]
        character.respond(rig)
        return {"FINISHED"}


def _reason(e):
    """What went wrong, in one line. An operator of Blender's own, such as its glTF export, hands over its whole traceback; the last line before the place says it."""
    lines = [n for n in str(e).split("\n") if n.strip() and not n.startswith("Location:")]
    return lines[-1] if "Traceback" in str(e) else str(e).strip()


class _File:
    """What the operators that write or read a file share: the file window, and one sentence when it fails."""
    filepath: StringProperty(subtype="FILE_PATH")
    ending, writes = "", True

    def invoke(self, context, event):
        rig = character.rig_of(context.object)
        self.filepath = (rig.name.lower() if rig and self.writes else "") + self.ending
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        path = bpy.path.ensure_ext(bpy.path.abspath(self.filepath), self.ending)
        try:
            self.run(context, path)
        except (OSError, RuntimeError, ValueError, mpfb_body.Missing) as e:
            self.report({"ERROR"}, ("%s failed%s: %s" % (self.bl_label, ", and the last good file was left alone" if self.writes else "", _reason(e))))
            return {"CANCELLED"}
        self.report({"INFO"}, ("Wrote " if self.writes else "Built from ") + path)
        return {"FINISHED"}


class CHARACTER_BUILDER_OT_export_godot(_File, bpy.types.Operator):
    bl_idname, bl_label = "character_builder.export_godot", "Export to Godot"
    bl_description = "Writes this character as one .glb, with its face, its rig and the shapes that knees, elbows, hips and shoulders take when they bend. Beside it go two scripts that set those shapes in the game. Save it inside your Godot project's folder"
    ending = ".glb"
    filter_glob: StringProperty(default="*.glb", options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})       # the file window warns before it writes over a file

    def run(self, context, path):
        godot.export(character.rig_of(context.object), path)
        if not godot.in_project(path):
            self.report({"WARNING"}, "This folder is not in a Godot project. Export into your project's folder instead: a copy put there by hand will not play clips")


class CHARACTER_BUILDER_OT_export_blender(_File, bpy.types.Operator):
    bl_idname, bl_label = "character_builder.export_blender", "Export to a Blender file"
    bl_description = "Writes this character and its rig as one collection into a .blend of its own. Link or append that collection in any other scene"
    ending = ".blend"
    filter_glob: StringProperty(default="*.blend", options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})       # the file window warns before it writes over a file

    def run(self, context, path):
        blender_file.export(character.rig_of(context.object), path)


class CHARACTER_BUILDER_OT_save_settings(_File, bpy.types.Operator):
    bl_idname, bl_label = "character_builder.save_settings", "Save settings"
    bl_description = "Writes this character's dials to a small text file, from which the same character can be built again"
    ending = ".json"
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})

    def run(self, context, path):
        blender_file.save_settings(character.rig_of(context.object), path)


class CHARACTER_BUILDER_OT_build_from_settings(_File, bpy.types.Operator):
    bl_idname, bl_label, bl_options = "character_builder.build_from_settings", "New from settings", {"REGISTER", "UNDO"}
    bl_description = "Builds a new character from a settings file that was saved here"
    ending, writes = ".json", False
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})

    def run(self, context, path):
        d = blender_file.read_settings(path)
        if bpy.ops.character_builder.new(who=d["who"]) != {"FINISHED"}:
            raise ValueError("the character could not be made")
        rig = character.rig_of(context.object)
        rig.character_builder.set({k: v for k, v in d.items() if k in blender_file.DIALS})
        character.update(rig)


class _Part:
    bl_space_type, bl_region_type, bl_category = "VIEW_3D", "UI", "Character"

    @classmethod
    def poll(cls, context):
        return character.rig_of(context.object) is not None


class CHARACTER_BUILDER_PT_main(bpy.types.Panel):
    bl_label, bl_space_type, bl_region_type, bl_category = "Character", "VIEW_3D", "UI", "Character"

    def draw(self, context):
        col = self.layout.column(align=True)
        rig = character.rig_of(context.object)
        row = col.row(align=True)
        row.operator("character_builder.new", text="New man", icon="ADD").who = "man"
        row.operator("character_builder.new", text="New woman", icon="ADD").who = "woman"
        col.operator("character_builder.build_from_settings", icon="FILE_FOLDER")
        if rig is None:
            col.label(text="Click a character to see its dials")
        else:
            col.label(text=rig.name, icon="ARMATURE_DATA")
            col.operator("character_builder.reset", icon="LOOP_BACK")
            row = col.row(align=True)
            for p in ("show_skin", "show_muscle", "show_bone"):
                row.prop(rig.character_builder, p, toggle=True)
            col.prop(rig.character_builder, "relief")


def _panel(name, label, props, closed=True):
    def draw(self, context):
        s = character.rig_of(context.object).character_builder
        col = self.layout.column(align=True)
        for p in props:
            col.prop(s, p, slider=p not in ("height",))
    return type("CHARACTER_BUILDER_PT_" + name, (_Part, bpy.types.Panel), {"bl_label": label, "bl_options": {"DEFAULT_CLOSED"} if closed else set(), "draw": draw,
                                                                           "bl_idname": "CHARACTER_BUILDER_PT_" + name})


class CHARACTER_BUILDER_OT_rest_face(bpy.types.Operator):
    bl_idname, bl_label, bl_options = "character_builder.rest_face", "Face at rest", {"REGISTER", "UNDO"}
    bl_description = "Puts every face shape of this character back to 0"

    def execute(self, context):
        for k in character.face_shapes(character.rig_of(context.object)):
            k.value = 0
        return {"FINISHED"}


class CHARACTER_BUILDER_PT_face(_Part, bpy.types.Panel):
    bl_label, bl_options = "Face", {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        shapes = character.face_shapes(character.rig_of(context.object))
        layout.operator("character_builder.rest_face", icon="LOOP_BACK")
        sounds = [k for k in shapes if k.name.startswith("viseme")]
        eyes = [k for k in shapes if k.name.startswith(("eye", "brow"))]
        for title, group in (("Eyes and brows", eyes), ("Mouth, jaw and cheeks", [k for k in shapes if k not in eyes and k not in sounds]), ("Speech sounds", sounds)):
            if group:
                col = layout.column(align=True)
                col.label(text=title)
                for k in group:
                    col.prop(k, "value", text=k.name, slider=True)


class CHARACTER_BUILDER_PT_pose(_Part, bpy.types.Panel):
    bl_label, bl_options = "Pose, render and export", {"DEFAULT_CLOSED"}

    def draw(self, context):
        rig = character.rig_of(context.object)
        col = self.layout.column(align=True)
        col.prop(rig.character_builder, "live")
        col.operator("character_builder.apply_response", icon="RENDER_ANIMATION")
        if rig.get("character_builder_stored"):
            col.operator("character_builder.remove_response", icon="TRASH")
        col.separator()
        col.operator("character_builder.export_godot", icon="EXPORT")
        col.operator("character_builder.export_blender", icon="FILE_BLEND")
        col.operator("character_builder.save_settings", icon="FILE_TEXT")


CLASSES = (Settings, CHARACTER_BUILDER_OT_new, CHARACTER_BUILDER_OT_reset, CHARACTER_BUILDER_OT_apply_response, CHARACTER_BUILDER_OT_remove_response, CHARACTER_BUILDER_OT_export_godot,
           CHARACTER_BUILDER_OT_export_blender, CHARACTER_BUILDER_OT_save_settings, CHARACTER_BUILDER_OT_build_from_settings, CHARACTER_BUILDER_OT_rest_face,
           CHARACTER_BUILDER_PT_main,
           _panel("body", "Body", ("age", "muscle", "fat", "height", "proportions", "skin_tone"), closed=False), _panel("regions", "Regions", core.REGIONS),
           _panel("fat", "Where the fat sits", ("fat_face", *("fat_" + p for p in core.PLACES))), CHARACTER_BUILDER_PT_face, CHARACTER_BUILDER_PT_pose)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Object.character_builder = PointerProperty(type=Settings)


def unregister():
    del bpy.types.Object.character_builder
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
