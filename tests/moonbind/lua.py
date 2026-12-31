#!/usr/bin/env python3
"""Tests calls from Blood to Lua: tests/moonbind/lua.py BLOOD

- right and wrong values, errors in Lua, memory and speed (lua/app)
- calls that must not compile
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BLOOD = os.path.abspath(sys.argv[1])
PARTS = ["tools/moonbind/run", "tests/moonbind/lua/rules", "tests/moonbind/lua/app"]

# What `blood check` says to these calls
REFUSED = [
    ('let _ = rules.damage(mut lua, "ten", 3)?', "expected `f64`, found `str`"),
    ("let _ = rules.damage(mut lua, 10.0)?", "expected 3 arguments, got 2"),
    ("let s: str = rules.damage(mut lua, 10.0, 3)?", "expected `str`, found `f64`"),
    ("rules.damage(mut lua, 10.0, 3)", "raises `moonbind_run.LuaError`, which is not handled"),
    ("let _ = rules.dammage(mut lua, 10.0, 3)?", "did you mean rules.damage?"),
    ("let s: str = rules.greet(mut lua)?", "expected 2 arguments, got 1"),
    ('let v: Vec<fn() -> ()> = rules.greet(mut lua, "Ann")?', "rejected"),
]


def blood(root, *args):
    p = subprocess.run([BLOOD, *args], cwd=root, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main():
    failed = False
    with tempfile.TemporaryDirectory() as root:
        shutil.copytree(os.path.join(ROOT, "src"), os.path.join(root, "src"))
        for name in os.listdir(ROOT):
            if name.endswith(".blood") and name != "workspace.blood":
                shutil.copy(os.path.join(ROOT, name), root)
        for part in PARTS:
            shutil.copytree(os.path.join(ROOT, part), os.path.join(root, part))
        with open(os.path.join(root, "workspace.blood"), "w") as f:
            f.write("Workspace { members: [\".\", %s] }\n" % ", ".join('"%s"' % p for p in PARTS))

        app = os.path.join(root, "a.out")
        status, text = blood(root, "build", "lua_app.main", "--opt", "3", "-o", app)
        if status == 0:
            p = subprocess.run([app], capture_output=True, text=True, timeout=100)
            status, text = p.returncode, p.stdout + p.stderr
        good = status == 0 and text.endswith("ok\n")
        print("%s calls\n%s" % ("ok  " if good else "FAIL", text))
        failed = failed or not good

        path = os.path.join(root, PARTS[2], "src/main.blood")
        with open(path) as f:
            source = f.read()
        start = "    let lua = moonbind_run.new_lua()?\n"
        for line, want in REFUSED:
            with open(path, "w") as f:
                f.write(source.replace(start, start + "    " + line + "\n", 1))
            status, text = blood(root, "check")
            good = status != 0 and want in text
            print("%s refused: %s%s" % ("ok  " if good else "FAIL", line, "" if good else "\n" + text))
            failed = failed or not good
    sys.exit(failed)


main()
