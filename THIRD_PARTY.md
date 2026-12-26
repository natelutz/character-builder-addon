# Where everything comes from

## In this repository and in every character

**BodyParts3D**, the anatomy. Credit: "BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International" ([licence](https://creativecommons.org/licenses/by/4.0/)). [Licence page](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html), last updated Feb 27, 2025.

**Z-Anatomy**, the atlas made from it. Credit: "Z-Anatomy - The libre 3D atlas of anatomy - CC-BY-SA 4.0" ([licence](LICENSES/CC-BY-SA-4.0.txt)), by Gauthier Kervyn. [Repository](https://github.com/Z-Anatomy/Models-of-human-anatomy), `Z-Anatomy.zip` at commit `9fbdbc3ac88d0b7ae91f4eece9ed0542edbde0c5`, downloaded Dec 13, 2026, SHA-256 `e029688545627bd0214b269e1063143abb580aad72b2c2445d6d8a9a0d9da736`. Its licence document, as read on that day: "All the code and content shared by 'Z-Anatomy' is under CC-BY-SA 4.0 (Before 2027) or CC-BY-NC-SA 4.0 license (From 2027)." The copy used here was shared before 2027, and a Creative Commons licence, once given, stays with that copy.

The same document says that an app made to read the model must share the changed model and the app's code. This add-on does both: the changed model is in `character_builder/data`, and all of the add-on's code is here. The scripts that worked out the data beforehand are not part of the add-on and are not here.

Only bones and muscles were taken from the atlas. Z-Anatomy names further sources:

- "Cranial Nerves and Foramina - by University of Dundee, CAHID - CC-BY 4.0" ([licence](https://creativecommons.org/licenses/by/4.0/)). It may have gone into the skull, so it is credited here.
- An inner ear (CC BY-NC-SA 4.0) and a kidney (CC BY-NC 4.0). **Neither is here.** The three small bones of the ear are left out too, because their source is not named apart. The bone layer was held against the atlas on Dec 26, 2026: nothing in it comes from those models.
- Brain models. Not here.

What was changed: bones resized and moved for a man's and a woman's proportions; muscles resized for three levels of training and bent with the joints; fat and skin laid over them; the points of bones and muscles thinned out. The results in `character_builder/data` and every character are offered under CC BY-SA 4.0.

How the credit is given: here, in a text file that the add-on writes beside every export, with the licence's address and what was changed, and in one line inside every .glb.

**MakeHuman base mesh**, from MPFB: the skin's points and faces. CC0. CC0 asks for nothing, not even credit. The program calls MPFB 2.0.18, whose code is GPL-3.0-or-later; this add-on is under the same licence, as that asks. MPFB is not included; you install it yourself, with three packs that are listed as CC0 on [their page](https://static.makehumancommunity.org/assets/assetpacks.html): MakeHuman system assets (eyes, teeth, tongue, brows, lashes, and the photographs that the skin's colour is mixed from), Faceunits 01 and Visemes 02 (face shapes, by Mika Suominen). The packs' own files say CC0 as well. They are not included either, but their meshes, pictures and shapes go into every character you make, which CC0 allows without conditions.

## Only used to work things out

Nothing of these is in this repository but numbers worked out from them.

- **ANSUR II** (US Army, 2012), body measurements, to check and set girths. A work of the US government, given out for public use.
- Muscle by age: Janssen and others, 2000.
- The lips and teeth of 380 adults: Royal Adelaide Hospital, [PMC10371930](https://pmc.ncbi.nlm.nih.gov/articles/PMC10371930/).
- Other published studies of muscle volume, fat thickness, body composition and joint movement.
