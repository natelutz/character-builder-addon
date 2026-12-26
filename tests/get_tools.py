"""Fetches what the tests need into a new folder: Blender as a Python package, MPFB, its three packs and Godot, each held to the checksum it had when it was first tried.
    python3.13 get_tools.py FOLDER
For Linux, and so for a cloud machine; needs Python 3.13, which bpy 5.3 asks for, and git. Some 1.2 GB. Run again after a break, it goes on where it stopped."""
import hashlib
import os
import subprocess
import sys
import urllib.request
import zipfile

PACKS = "https://files.makehumancommunity.org/"
FILES = {
    "packs/makehuman_system_assets_cc0.zip": (PACKS + "asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip", "b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107"),
    "packs/faceunits01.zip": (PACKS + "functional/faceunits01.zip", "d113107bd7eb59f3af4df6fc0ec29bfcc593f496d0b336aec14f086a80ce7146"),
    "packs/visemes02.zip": (PACKS + "functional/visemes02.zip", "a69ab6fb95ddd5f56f70acc7e859f5f9c6ae613c527d577ea1571eff2183d29e"),
    "godot.zip": ("https://github.com/godotengine/godot/releases/download/4.8-stable/Godot_v4.8-stable_linux.x86_64.zip", "df6cc1aa1dab73ae61bfe9607a4cbcd8e9d8312f1c2792bc7234c2c3bb3b8893"),
}
MPFB, MPFB_COMMIT = "v2.0.18", "d0a32e57a7f915cb2f2b95410e2117648c7bbb7e"
SETUP = """
import sys, bpy
work = sys.argv[1]
assert bpy.ops.extensions.package_install_files(filepath=work + "/mpfb.zip", repo="user_default", enable_on_install=True) == {"FINISHED"}
for p in ("makehuman_system_assets_cc0", "faceunits01", "visemes02"):
    assert bpy.ops.mpfb.load_pack("EXEC_DEFAULT", filepath=work + "/packs/%s.zip" % p) == {"FINISHED"}
"""


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    work = os.path.abspath(sys.argv[1])
    at = lambda *n: os.path.join(work, *n)
    os.makedirs(at("packs"), exist_ok=True)
    for name, (url, want) in FILES.items():
        if not os.path.exists(at(name)):
            print("fetching", url, flush=True)
            urllib.request.urlretrieve(url, at(name) + ".part")
            if digest(at(name) + ".part") != want:
                sys.exit("%s is not the file that was tried before" % url)
            os.replace(at(name) + ".part", at(name))
        elif digest(at(name)) != want:
            sys.exit("%s was changed since it was fetched. Delete it and run this again" % at(name))
    if not os.path.exists(at("godot")):
        with zipfile.ZipFile(at("godot.zip")) as z:
            z.extractall(at("godot"))
        os.chmod(at("godot", "Godot_v4.8-stable_linux.x86_64"), 0o755)
    if not os.path.exists(at("mpfb.zip")):
        if not os.path.exists(at("mpfb2")):
            subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", MPFB, "https://github.com/makehumancommunity/mpfb2", at("mpfb2")], check=True)
        if subprocess.run(["git", "-C", at("mpfb2"), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() != MPFB_COMMIT:
            sys.exit("MPFB's tag %s is not the commit that was tried before" % MPFB)
        if subprocess.run(["git", "-C", at("mpfb2"), "status", "--porcelain"], capture_output=True, text=True).stdout:
            sys.exit("%s was changed since it was fetched. Delete it and run this again" % at("mpfb2"))
        with zipfile.ZipFile(at("mpfb.zip.part"), "w", zipfile.ZIP_DEFLATED) as z:
            top = at("mpfb2", "src", "mpfb")
            for d, _, files in os.walk(top):
                for f in files:
                    z.write(os.path.join(d, f), os.path.relpath(os.path.join(d, f), top))
        os.replace(at("mpfb.zip.part"), at("mpfb.zip"))
    python = at("python", "bin", "python")
    if not os.path.exists(python):
        subprocess.run([sys.executable, "-m", "venv", at("python")], check=True)
    subprocess.run([python, "-m", "pip", "install", "-q", "--only-binary", ":all:", "--require-hashes", "-r", os.path.join(os.path.dirname(os.path.abspath(__file__)), "requirements.txt")], check=True)
    if not os.path.exists(at("blender_user", "done")):
        subprocess.run([python, "-c", SETUP, work], check=True, env={**os.environ, "BLENDER_USER_RESOURCES": at("blender_user")})
        open(at("blender_user", "done"), "w").close()
    print("ready:", work)


if __name__ == "__main__":
    main()
