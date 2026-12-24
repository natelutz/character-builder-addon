# Character Builder

A Blender add-on that builds adult men and women from real anatomy: skeleton, muscle, fat and skin, all shaped by dials. The characters pose in Blender, their skin changes at the joints as a real one does, and they play standard clips in Godot.

![One man: bone, muscle and skin, then muscular, heavy and old](pictures/layers.jpg)

![Four faces: a man of 18 and one of 55, a woman of 30 and one of 80, with light, tan and dark skin](pictures/faces.jpg)

- Dials for age (18 to 80), muscle, body fat, height, proportions, twelve regions of the body and where the fat sits, and a light, tan or dark skin that ages with the person.
- Bones and muscles that you can show under the skin.
- 52 face expressions, with the names ARKit uses, and 15 speech sounds.
- Knees, hips, elbows and shoulders that change shape as they bend, in Blender and in Godot.
- Export to Godot with a humanoid skeleton, ready for retargeted clips.

Characters come without clothes, and with eyebrows, eyelashes and a shaved head.

## What you need

- Blender 5.3 or newer (made with 5.3.1). Tried on Windows only.
- MPFB 2.0.18 or newer (made with 2.0.18), from Blender: Edit, Preferences, Get Extensions, search for MPFB, Install. Switch it on.
- Three free packs from the [MakeHuman community](https://static.makehumancommunity.org/assets/assetpacks.html): MakeHuman system assets (267 MB, with the skins, eyes and teeth), Faceunits 01 and Visemes 02. Load each in MPFB's own tab: Apply assets, Library settings, Load pack from zip file.
- For games: Godot 4.8.

A new Blender first asks to allow online access before it shows extensions. If something is missing, the add-on says which.

## Install

1. Download `character_builder-1.0.0.zip` from this page's Releases. Do not unpack it.
2. In Blender: Edit, Preferences, Get Extensions, the small arrow at the top right, Install from Disk. Choose the zip.
3. In the 3D view press N. The tab is called Character.

## Make a character

1. Press New man or New woman. It takes about twenty seconds. Each new character stands in the middle of the scene, so move the last one aside first.
2. Turn the dials. Body has age, muscle, body fat, height, proportions and skin tone. Regions and Where the fat sits are for single places. Rest the pointer on a dial to read what it does. Back to average undoes them all but the skin tone.
3. Skin, Muscle and Bone show or hide the layers. Muscle relief draws the muscles finely on the skin; switch it off if posing is slow.
4. Face has the expressions and speech sounds as sliders. They can be keyed like anything else.

## Pose and render

The buttons for this and for all exports are in the section Pose, render and export. It shows when a character is selected.

1. Click the character's rig, go to Pose Mode and turn the bones. The skin at knees, hips, elbows and shoulders follows by itself.
2. Before a render, press Apply response. It stores how the skin answers in every frame of the scene, so that the render is right on any computer, also without this add-on. Do it again after changing the animation. Remove stored response takes it back.

## Into Godot

1. Press Export to Godot and save the .glb inside your Godot project's folder.
2. Open the project. The character imports by itself. Drag the .glb from the FileSystem dock into a scene. Its skeleton is Godot's humanoid, so clips for that profile fit.
3. To play clips from another file, set that file's bone map to the humanoid profile in its import settings (Skeleton3D, Retarget), import again, and add its animations to an AnimationPlayer on the character.

Use Godot's Forward+ or Mobile renderer. In the Compatibility renderer dark patches can appear on the skin; there, turn off the normal map in the skin's material.

A .glb is about 16 MB, most of it the skin's picture. Beside it lie a bone map and two scripts, which set the skin's shapes at the joints in the game. They are used at import. Leave them there.

The export holds the character alone, standing at rest: no animation or pose from Blender, and no clothes, hair or other objects that you have added. Export again over the same file to change a character; scenes that use it keep working.

## Into another Blender file

Press Export to a Blender file. In the other scene: File, Append (or Link), the .blend, Collection, the character.

Save settings writes the dials to a small text file. New from settings builds the same character again from it.

## What you may do with the characters

The bodies come from an anatomy atlas that is shared under CC BY-SA 4.0, and that licence goes with every character you make. In short, and not as legal advice:

- You may use them for anything, also in a game you sell.
- You must give the credits. Each export has them in a text file beside it. Put them where your players can find them.
- If you change a character and give it away, in a game too, the changed character stays under CC BY-SA 4.0: others may take it and use it.
- Z-Anatomy, whose atlas this is, says about its licence that an app made to read the model must share its code as well. We take that to mean programs that show the anatomy, such as this add-on, and not a game that a character appears in. If it matters to you, ask them.
- You may not put copy protection on the character that stops others from doing so. If a shop or a console demands that, read the licence before you publish there.

| What | Licence |
| --- | --- |
| The add-on's program | GPL-3.0-or-later ([LICENSE](LICENSE)) |
| The bodies, bones and muscles in `data`, every character made with them, and the pictures here | [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt) |
| The two scripts that go into your Godot project | [MIT](LICENSES/MIT.txt), so they ask nothing of the rest of your game |

[THIRD_PARTY.md](THIRD_PARTY.md) names every source that is in the add-on or in your characters.

## Known flaws

- All men have one face and all women another. It changes with age, fat and skin tone, but there are no dials for nose, jaw, lips or eyes.
- Heavy men keep strong shoulders and arms and lean calves, and the belly does not hang.
- The point of the elbow is jagged when it bends past about 100 degrees.
- A small dimple can show at the front of the armpit, and a slit at the groin.
- With Bone or Muscle shown together with Skin, a little muscle can come through behind a deeply bent knee, at the armpit of a raised arm, or where several region dials are at their ends. Dials are also about a second slower then.
- Up close, the lashes of a shut eye look like small tufts. In speech only the lower teeth show. The shaved hair keeps a faint orange tint.
- In Godot the feet sink 12 to 23 mm into the floor.

## If you want to change the program

- `core.py` makes one body from all dials, with numpy alone. The bodies in `data/` were worked out beforehand; the add-on only mixes and stretches them.
- `character.py` puts the body into the scene. `mpfb_body.py` is the only file that calls MPFB. `layers.py`, `relief.py` and `complexion.py` make the inner layers, the fine relief and the skin's colour.
- `response.py` and `character_response.gd` hold the same rule for the joints, once for Blender and once for Godot. Change both.
- `godot.py` and `blender_file.py` export. `panel.py` holds the tab.
- `tests/trial.py` and `tests/trial_files.py` try the add-on in Blender without a window. Each says at its top how to start it.
- Copy `LICENSE`, `LICENSES`, `THIRD_PARTY.md` and this README into `character_builder`, then build the zip with `blender --command extension build --source-dir character_builder`.
