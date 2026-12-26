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

- Blender 5.3 or newer (made with 5.3.1). Used on Windows; its tests also run on Linux.
- MPFB 2.0.18 or newer (made with 2.0.18), from Blender: Edit, Preferences, Get Extensions, search for MPFB, Install. Switch it on.
- Three free packs from the [MakeHuman community](https://static.makehumancommunity.org/assets/assetpacks.html): MakeHuman system assets (267 MB, with the skins, eyes and teeth), Faceunits 01 and Visemes 02. Load each in MPFB's own tab, which you see in the 3D view when you press N; it is called MPFB and its version. There: Apply assets, Library Settings, Load pack from zip file.
- For games: Godot 4.8.

A new Blender first asks to allow online access before it shows extensions. If something is missing, the add-on says which.

## Install

1. Download `character_builder-1.0.1.zip` from this page's Releases. Do not unpack it.
2. In Blender: Edit, Preferences, Get Extensions, the arrow farthest to the right at the top, Install from Disk. Choose the zip.
3. In the 3D view press N. The tab is called Character.

## Make a character

1. In a new scene, delete Blender's cube first. Press New man or New woman. It takes about twenty seconds. Each new character stands in the middle of the scene, so move the last one aside first: click its rig, the lines drawn over the body, and not the skin. The rest goes along.
2. Turn the dials. Body has age, muscle, body fat, height, proportions and skin tone. Regions and Where the fat sits are for single places. Rest the pointer on a dial to read what it does. Back to average undoes them all but the skin tone.
3. Skin, Muscle and Bone show or hide the layers. Muscle relief draws the muscles finely on the skin; switch it off if posing is slow.
4. Face has the expressions and speech sounds as sliders. They can be keyed like anything else.

## Pose and render

The buttons for this and for all exports are in the section Pose, render and export. It shows when a character is selected.

1. Click the character's rig, go to Pose Mode and turn the bones. The skin at knees, hips, elbows and shoulders follows by itself.
2. Before a render, press Apply response. It stores how the skin answers in every frame of the scene, so that the render is right on any computer, also without this add-on. Do it again after changing the animation. Remove stored response takes it back.

## Into Godot

1. Make a project in Godot if you have none yet. In Blender, press Export to Godot and save the .glb inside that project's folder. Do not copy it there by hand later: the file beside it that tells Godot how to import it is made for the place you chose.
2. Open the project. The character imports by itself. Drag the .glb from the FileSystem dock into a scene. Its skeleton is Godot's humanoid, so clips for that profile fit.
3. To play clips from another file, double-click that file in the FileSystem dock. Choose its Skeleton3D, and under Retarget make a new BoneMap with a new SkeletonProfileHumanoid. See that its bones are matched. Close the window with Reimport. Then, in the Import dock, set Import As to Animation Library and press Reimport again. Add an AnimationPlayer below the character in your scene, and load the file into it: Animation, Manage Animations, Load Library.

Use Godot's Forward+ or Mobile renderer. In the Compatibility renderer dark patches can appear on the skin; there, make the character local in your scene (right-click, Make Local), choose its mesh, right-click the mesh in the Inspector, Make Unique (Recursive), and turn off Normal Map in the skin's material.

A .glb is about 16 MB, half of it the shapes for face and joints. Beside it lie a bone map, the credits, and two scripts, which set the skin's shapes at the joints in the game. Godot adds the character's pictures. Leave them all there. The scripts, the bone map and the credits are written anew at every export, so keep changes of your own in other files.

The export holds the character alone, standing at rest: no animation or pose from Blender, and no clothes, hair or other objects that you have added. Export again over the same file to change a character; scenes that use it keep working.

## Into another Blender file

Press Export to a Blender file. In the other scene: File, Append (or Link), the .blend, Collection, the character. If it is animated, press Apply response before you export, or its joints keep one shape on a computer without this add-on. To pose a linked character, choose it and use Object, Library Override, Make.

Save settings writes the dials to a small text file. New from settings builds the same character again from it.

## What you may do with the characters

The bodies come from an anatomy atlas that is shared under CC BY-SA 4.0, and that licence goes with every character you make. In short, and not as legal advice:

- You may use them for anything, also in a game you sell.
- You must give the credits, and say what you changed. Each export has the text in a file beside it. Put it where your players can find it.
- If you change a character and give it away, in a game too, the changed character stays under CC BY-SA 4.0: others may take it and use it.
- Z-Anatomy, whose atlas this is, says about its licence that an app made to read the model must share its code as well. We take that to mean programs that show the anatomy, such as this add-on, and not a game that a character appears in. If it matters to you, ask them.
- You may not put copy protection on the character that stops others from doing so. If a shop or a console demands that, read the licence before you publish there.

| What | Licence |
| --- | --- |
| The add-on's program | GPL-3.0-or-later ([LICENSE](LICENSE)) |
| The bodies, bones and muscles in `data`, every character made with them, and the pictures here | [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt) |
| The two scripts that go into your Godot project | [MIT](LICENSES/MIT.txt), so they ask nothing of the rest of your game |

[THIRD_PARTY.md](THIRD_PARTY.md) names every source that is in the add-on or in your characters. `sbom-ship.spdx3.json` lists for programs to read what is in the add-on, and `sbom.spdx3.json` also what you install beside it, such as MPFB and its packs, and what its tests use.

## Known flaws

- All men have one face and all women another. It changes with age, fat and skin tone, but there are no dials for nose, jaw, lips or eyes.
- Heavy men keep strong shoulders and arms and lean calves, and the belly does not hang.
- The point of the elbow is jagged when it bends past about 100 degrees.
- A small dimple can show at the front of the armpit, and a slit at the groin.
- With Bone or Muscle shown together with Skin, some of it comes through the skin behind a bent knee, at the armpit of a raised arm and at the top of a lifted thigh, more so on thin bodies and in deep bends. At rest a little can show at the armpit where several region dials are turned far. Dials are also about a second slower then. A character in Godot has the skin alone, so nothing of this shows there.
- Up close, the lashes of a shut eye look like small tufts. In speech only the lower teeth show. The shaved hair keeps a faint orange tint.
- In Godot the feet can sink 12 to 23 mm into the floor while a clip plays.

## If you want to change the program

The add-on is in `character_builder`.

- `core.py` makes one body from all dials, with numpy alone. The bodies in `data/` were worked out beforehand; the add-on only mixes and stretches them.
- `character.py` puts the body into the scene. `mpfb_body.py` is the only file that calls MPFB. `layers.py`, `relief.py` and `complexion.py` make the inner layers, the fine relief and the skin's colour.
- `response.py` and `character_response.gd` hold the same rule for the joints, once for Blender and once for Godot. Change both.
- `godot.py` and `blender_file.py` export. `panel.py` holds the tab.
- The scripts in `tests` that begin with `trial` try the add-on in Blender and in Godot without a window. Each says at its top how to start it. Letters and a number such as BOD-06 in a check's name stand for a line in our own list of requirements. On Linux, `tests/get_tools.py` fetches everything they need, some 1.2 GB; it wants Python 3.13 and git. It brings Blender as a Python package, so there you start them like this, where FOLDER is the one you gave to `get_tools.py`: `BLENDER_USER_RESOURCES=FOLDER/blender_user FOLDER/python/bin/python tests/as_blender.py tests/trial.py` and what the trial asks for.
- Copy `LICENSE`, `LICENSES`, `THIRD_PARTY.md`, `sbom-ship.spdx3.json` and this README, without its pictures, into `character_builder`, then build the zip with `blender --command extension build --source-dir character_builder`.
