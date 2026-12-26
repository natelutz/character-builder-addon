# Changes

## 1.0.1

- A file that also holds a character linked from another file is saved whole again. In 1.0.0 the save stopped at the linked character with "Cannot pack linked image", and the fine relief of the others could be lost.
- An export to Godot that fails inside Blender's own exporter, as in a folder that can't be written to, says why in one line. It used to show the program's inner error text.
- An export or a settings file that fails halfway leaves the last good file. In 1.0.0 it could be replaced although the message said it was not.
- Safer with files from strangers: the names of bones in a scene no longer get into the files that Godot reads, where a crafted one could have run a script. If you use 1.0.0, do not export characters from .blend files you do not trust.
- An exported .blend no longer names your folders when you had packed the pictures yourself, and takes in no file that is not a picture.
- The file window warns, with a red button, before it writes over a file, and the file that is open can't be written over. A settings file with a value that makes no sense is refused in one line.
- Bone and Muscle: where several region dials are turned far, what came through the skin at rest is drawn in, from as much as 18 mm to about 3.
- Without one of its body files the add-on builds nothing, and says where it looked.
- The README is clearer about moving a character, about clips in Godot, and about linked characters.
- Many more tests, which run without a screen (`tests`).

## 1.0.0

First public release.

- Adult men and women built from an anatomy atlas, with dials for age, muscle, fat, height, proportions and regions.
- Bones, muscles and fine relief to show or hide.
- Light, tan and dark skin that ages with the person.
- 52 face expressions and 15 speech sounds.
- Skin that changes at knees, hips, elbows and shoulders, in Blender and in Godot.
- Export to Godot 4.8 and to another Blender file; settings files.
