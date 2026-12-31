#!/usr/bin/env python3
"""How long parsing JSON takes: tests/moonbind/json_speed.py MOONBIND BLOOD

In native Blood, in Lua with Blood's std.json, and in Lua with json_in_lua.lua. All three run std.json or the
parser on the same texts. Shown is the median of five runs, less what an empty loop takes.
"""
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MOONBIND, BLOOD = (os.path.abspath(a) for a in sys.argv[1:3])
SMALL = '{"id": 7, "name": "ball", "at": [1.5, 2.5], "tags": ["red", "round"], "on": true}'
LARGE = "[%s]" % ",".join('{"id":%d,"name":"item %d","half":%.1f,"tags":[%s]}' % (i, i, i / 2, ",".join('"t%d"' % k for k in range(i % 4))) for i in range(1, 1001))
BLOOD_LUA = "local parse = require('blood/std/json').Value.parse\n"
PLAIN = "local parse = require('json_in_lua')\n"
READ_BLOOD = "for i = 0, v:len() - 1 do n = n + v:at_view(i):get_view('half'):as_f64() end"
READ_PLAIN = "for i = 1, #v do n = n + v[i].half end"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(os.path.join(HERE, "native_json"), os.path.join(tmp, "native_json"))
        shutil.copy(os.path.join(HERE, "json_in_lua.lua"), tmp)
        with open(os.path.join(tmp, "workspace.blood"), "w") as out:
            out.write('Workspace { members: ["native_json"] }')
        script = os.path.join(tmp, "s.lua")
        with open(script, "w") as out:
            out.write(BLOOD_LUA)
        app, native = os.path.join(tmp, "app"), os.path.join(tmp, "native")
        builds = [subprocess.Popen([BLOOD, "build", "--opt", "3", "--lto", "thin", "native_json.main", "-o", native], cwd=tmp, stdout=subprocess.DEVNULL),
                  subprocess.Popen([MOONBIND, "build", script, "-o", app, "--blood", BLOOD])]
        for b in builds:
            assert b.wait() == 0

        def lua(text, times, start, body):
            took = []
            for line in ["", body]:
                with open(script, "w") as out:
                    out.write("%slocal text, n = [==[%s]==], 0\nfor _ = 1, %d do %s end" % (start, text, times, line))
                begin = time.perf_counter()
                subprocess.run([app, script], check=True)
                took.append(time.perf_counter() - begin)
            return (took[1] - took[0]) / times * 1e6

        def blood(text, times, *read):
            path = os.path.join(tmp, "text.json")
            with open(path, "w") as out:
                out.write(text)
            return int(subprocess.run([native, path, str(times), *read], check=True, capture_output=True, text=True).stdout.split()[0]) / 1000

        parse = "local v = parse(text) "
        rows = [
            ("small text, %d bytes" % len(SMALL), 100000, SMALL, "", "", []),
            ("large text, %d bytes" % len(LARGE), 100, LARGE, "", "", []),
            ("large text, and read 1000 numbers", 50, LARGE, READ_BLOOD, READ_PLAIN, ["read"]),
        ]
        print("%-36s %14s %14s %14s" % ("in µs", "native Blood", "Lua, std.json", "Lua, plain"))
        for name, times, text, a, b, read in rows:
            runs = [[blood(text, times, *read), lua(text, times, BLOOD_LUA, parse + a), lua(text, times, PLAIN, parse + b)] for _ in range(5)]
            print("%-36s %14.1f %14.1f %14.1f" % (name, *(statistics.median(r[i] for r in runs) for i in range(3))))


main()
