#!/usr/bin/env python3
"""Tests which functions moonbind binds, and how: tests/moonbind/list.py MOONBIND BLOOD

- list/shapes has a function for each rule. The comments in its source, "// Direct" and so on, say what is right.
- physics must be bound as in examples/moonbind/app, which was written by hand.
- semver and std/json: some functions that were checked by hand, and that none is missing. Needs the network once.
- http, with each choice of --allow. Needs the network once.
- Scripts and packages with mistakes give an error with the file and line.
"""
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "../..")
MOONBIND, BLOOD = (os.path.abspath(a) for a in sys.argv[1:3])
KINDS = {"direct": "Direct", "host call": "Host calls", "skipped": "Skipped"}


def moonbind(script, *more):
    p = subprocess.run([MOONBIND, "build", script, "--list", "--blood", BLOOD, *more], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def lists(out):
    """By name in Lua: for each function its kind, and why it is skipped."""
    all = {}
    for part in out.split("\n\n"):
        name = part[:part.index(":")]
        fs = all[name] = {}
        for kind, label, why in re.findall(r"^  (direct|host call|skipped) +(\S.*)(?:\n {15}(.*))?", part, re.M):
            fs[re.match(r"[\w.]+", label)[0]] = (KINDS[kind], why)
        counts = [int(n) for n in re.findall(r"\d+", part.strip().split("\n")[-1])]
        assert counts == [sum(k == kind for k, _ in fs.values()) for kind in KINDS.values()], counts
    return all


def shapes():
    status, out, err = moonbind(os.path.join(HERE, "list/shapes.lua"))
    assert status == 0, err
    got = {n: k for n, (k, _) in lists(out)["blood/shapes"].items()}
    want = {"LIMIT": "Skipped"}
    section = None
    for line in open(os.path.join(HERE, "list/shapes/src/shapes.blood")):
        if m := re.match(r"// (.*)", line):
            section = m[1]
        elif m := re.match(r"pub fn ([\w.]+)", line):
            want[m[1]] = section
    assert got == want, {n: (got.get(n), want.get(n)) for n in {*got, *want} if got.get(n) != want.get(n)}
    for line in ["Color: text", "Size: table", "Box2: table", "Secret: handle", "Plain: handle", "Shape: handle"]:
        assert "shapes." + line in out, line
    assert "shared.Point: table" in out and "shared.Pen: handle" in out


def physics():
    app = os.path.join(ROOT, "examples/moonbind/app")
    status, out, err = moonbind(os.path.join(app, "game.lua"), "--path", os.path.join(ROOT, "examples/moonbind"))
    assert status == 0, err
    got = {n: k for n, (k, _) in lists(out)["blood/physics"].items()}
    text = open(os.path.join(app, "bound.blood")).read()
    want = {n: "Direct" for n in re.findall(r'register_module_fn\("physics", "(\w+)"', text)}
    want |= {"World." + n: "Host calls" for n in re.findall(r'"physics\.World\.(\w+)" =>', text)}
    assert got == want, (got, want)


def others():
    status, out, err = moonbind(os.path.join(HERE, "list/others.lua"))
    assert status == 0, err
    all = lists(out)
    assert list(all) == ["blood/std/json", "blood/semver/VersionReq", "blood/semver"], list(all)
    semver, json = all["blood/semver"], all["blood/std/json"]
    host = [
        "Version.new", "Version.parse", "Version.to_str", "Version.cmp_precedence", "Version.is_prerelease",
        "VersionReq.parse", "VersionReq.matches", "VersionReq.comparator_cloned", "Prerelease.as_str", "BuildMetadata.len",
    ]
    for n in host:
        assert semver[n][0] == "Host calls", n
    for n, why in {"Version.push_to": "changes `s`", "VersionReq.comparators": "result is a list", "VersionReq.STAR": "a constant"}.items():
        assert why in semver[n][1], n
    # What stands in the signatures decides, so this looks at them from the other side.
    for n in ["Value.parse", "Value.get", "Value.as_f64", "Value.encode", "Writer.new", "Writer.finish"]:
        assert json[n][0] == "Host calls", n
    assert json["format_pretty"][0] == "Direct"
    for n, why in {"encode": "generic", "Cursor.kind": "points into memory", "Doc.parse": "points into memory", "Cursor.new": "is a list"}.items():
        assert why in json[n][1], n
    for name, scope in [("blood/semver", "semver"), ("blood/std/json", "std.json")]:
        work = os.path.join(HERE, "list/.moonbind/others.lua")
        text = subprocess.run([BLOOD, "map", "--sig", scope], cwd=work, capture_output=True, text=True).stdout
        want = {n.removeprefix(scope + ".") for n in re.findall(r"^  pub (?:fn|const) ([\w.]+)", text, re.M)}
        assert {n for n in want if n} == set(all[name]), name
        for label in re.findall(r"^  (?:direct|host call) +(.*)", next(p for p in out.split("\n\n") if p.startswith(name + ":")), re.M):
            assert not re.search(r"\[|\b(Vec|Map|Set|buf|Cursor|Pull|Doc|DocNode)\b|needs|\w<\w+: ", label), label


def allowed():
    """Blood's own package http needs others with access to files and the network."""
    with tempfile.TemporaryDirectory() as d:
        def listed(allow):
            script = os.path.join(d, "http_%s.lua" % allow.replace(",", "_"))
            with open(script, "w") as f:
                f.write('require("blood/http")')
            status, out, err = moonbind(script, *(["--allow", allow] if allow else []))
            assert status == 0, err
            return lists(out)["blood/http"]

        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            choices = ["", "fs", "net", "fs,net"]
            kinds = dict(zip(choices, pool.map(listed, choices)))
        names = set(kinds[""])
        assert len(names) > 1000, len(names)
        assert all(set(k) == names for k in kinds.values())
        for allow, fs in kinds.items():
            for n, (kind, why) in fs.items():
                # What --allow doesn't name can't change.
                if kind != kinds["fs,net"][n][0]:
                    assert kind == "Skipped" and "--allow" in why, (allow, n, why)
        # The program can't name a type of a package that only http has.
        for fs in kinds.values():
            (kind, why), = [v for n, v in fs.items() if n.split("(")[0] == "Response.html"]
            assert kind == "Skipped" and why == "`body` is of the package 'html'. Require it in the script, too", why
        got = {a: sum(k != "Skipped" for k, _ in fs.values()) for a, fs in kinds.items()}
        print("functions of http with --allow:", got)
        assert got[""] <= got["fs"] < got["fs,net"] and got[""] < got["net"], got


def mistakes():
    with tempfile.TemporaryDirectory() as d:
        def write(name, text):
            os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
            with open(os.path.join(d, name), "w") as f:
                f.write(text)

        write("noname/package.blood", "Package { }")
        write("other/package.blood", 'Package { name: "x" }')
        write("dep/package.blood", 'Package { name: "dep", deps: [Dep { name: "gone" }] }')
        write("broken/package.blood", 'Package { name: "broken" }')
        write("broken/good.blood", "namespace broken\npub fn good() {}\n")
        write("broken/bad.blood", 'namespace broken\npub fn bad() -> u64 { "x" }\n')
        cases = {
            "unknown": ('local a = 1\nrequire("blood/nosuch")', "unknown.lua:2: no package 'nosuch'"),
            "two": ('require("blood/nosuch")\nrequire("blood/nosuch2/T")', "two.lua:2: no package 'nosuch2'"),
            "noname": ('require("blood/noname")', "package.blood has no name"),
            "other": ('require("blood/other")', "is named 'x', not 'other'"),
            "dep": ('require("blood/dep")', "needs the package 'gone'"),
            "broken": ('require("blood/broken")', os.path.join(os.path.realpath(d), "broken/bad.blood:2:23")),
            "walk": ('require("blood/walk")', "the package 'walk' runs C code"),
            "git": ('require("blood/git")', "the package 'git' needs 'diff', which runs C code"),
            "type": ('\n\nrequire("blood/std/json/Nope")', "type.lua:3: the package 'std' has no public 'std.json.Nope'"),
            "dots": ('require("blood/../x")', "dots.lua:1: 'blood/../x' is no package name"),
            "lua": ('x = "abc', "lua.lua:1: unfinished string"),
        }
        for name, (text, _) in cases.items():
            write(name + ".lua", text)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            runs = {name: pool.submit(moonbind, os.path.join(d, name + ".lua")) for name in cases}
        for name, (_, want) in cases.items():
            status, out, err = runs[name].result()
            assert status == 1 and want in err and out == "", (name, status, out, err)
        write("dynamic.lua", 'local n = "a"\nrequire("blood/" .. n)')
        status, _, err = moonbind(os.path.join(d, "dynamic.lua"))
        assert status == 0 and "dynamic.lua:2: this name is put together" in err, err


bad = 0
for test in [shapes, physics, others, allowed, mistakes]:
    try:
        test()
        print("ok  ", test.__name__)
    except AssertionError as e:
        bad += 1
        print("FAIL", test.__name__, e)
sys.exit(bad > 0)
