"""The licence and the credits that go with every character that leaves this add-on."""
import os

SHORT = ('Body from "BodyParts3D", (c) The Database Center for Life Science, CC BY 4.0, and "Z-Anatomy - The libre 3D atlas of anatomy", CC BY-SA 4.0; '
         "changed by Character Builder. This model: CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/")       # goes inside the .glb, where it cannot be lost

TEXT = """Licence and credits for {name}

This character's body is made from an atlas of human anatomy, so its shape is shared under
Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0): https://creativecommons.org/licenses/by-sa/4.0/

You may use it for anything, also for money, if you
  - give the credits below where your players or viewers can find them,
  - say what you changed,
  - share your changed version of this model under the same licence, and
  - put no copy protection on the model that stops others from using it as the licence allows.

Credits to give:
  "BodyParts3D, (c) The Database Center for Life Science licensed under CC Attribution 4.0 International"
      https://creativecommons.org/licenses/by/4.0/
      https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html
  "Z-Anatomy - The libre 3D atlas of anatomy - CC-BY-SA 4.0"
      https://github.com/Z-Anatomy/Models-of-human-anatomy
  "Cranial Nerves and Foramina - by University of Dundee, CAHID - CC-BY 4.0", which Z-Anatomy names among its sources
  Changed by Character Builder: muscle sizes, fat, skin, age, proportions and pose.

No credit is needed for these, which are CC0:
  Mesh, face parts and textures: MakeHuman and MPFB (MakeHuman system assets).
  Face shapes: the MakeHuman community's packs Faceunits 01 and Visemes 02.

The two scripts character_response.gd and character_import.gd are under the MIT licence, which
stands at their top. They put no condition on the rest of your game.
"""


def write(path):
    """Beside the exported file: "man.glb" gets "man credits.txt"."""
    folder, name = os.path.split(path)
    name = os.path.splitext(name)[0]
    with open(os.path.join(folder, name + " credits.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(TEXT.format(name=name))
