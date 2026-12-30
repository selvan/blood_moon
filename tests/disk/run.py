"""Tests `bloodmoon run` with --read and --write: what a program can reach on the disk, and what is saved.

run.py --bloodmoon BLOODMOON [--lua LUA]
"""
import argparse, os, subprocess, sys, tempfile, time

ap = argparse.ArgumentParser()
ap.add_argument("--bloodmoon", required=True)
ap.add_argument("--lua", help="C Lua 5.5, which must leave the same files")
opts = ap.parse_args()
BM, LUA = os.path.abspath(opts.bloodmoon), opts.lua and os.path.abspath(opts.lua)
failures = 0


def check(name, got, want):
    global failures
    if got != want:
        failures += 1
        print(f"FAILED {name}\n  got  {got!r}\n  want {want!r}")


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f: f.write(data)


def tree(root):
    out = {}
    for folder, _, files in os.walk(root):
        for n in files:
            p = os.path.join(folder, n)
            with open(p, "rb") as f: out[os.path.relpath(p, root)] = f.read()
    return out


class Box:
    """A folder with `data`, which programs get, and `secret`, which they don't."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.realpath(self.tmp.name)
        self.data = os.path.join(self.dir, "data")
        put(self.data + "/a.txt", b"one\ntwo\n")
        put(self.data + "/sub/b.bin", bytes(range(256)))
        put(self.dir + "/secret/key.txt", b"SECRET")

    def run(self, code, *flags, args=(), wait=True, exe=None):
        put(self.dir + "/prog/main.lua", code.encode())
        cmd = [exe, "prog/main.lua"] if exe else [BM, "run", *flags, "prog/main.lua", *args]
        p = subprocess.Popen(cmd, cwd=self.dir, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if not wait: return p
        out, err = p.communicate(timeout=30)
        return p.returncode, out, err.decode(errors="replace")


# What programs do with files leaves the same files as in C Lua.
WORK = r'''
local f = assert(io.open("data/a.txt", "a")) f:write("three\n") f:close()
local b = assert(io.open("data/sub/b.bin", "rb")):read("a")
print(#b, b:byte(256), b == string.char(table.unpack({b:byte(1, -1)})))
assert(io.open("data/sub/copy.bin", "wb")):write(b:reverse()):close()
assert(os.rename("data/sub/copy.bin", "./data//sub/../moved.bin"))
io.open("data/gone", "w"):close() assert(os.remove("data/gone"))
for l in io.lines("data/a.txt") do io.write(l, ";") end print()
local r = assert(io.open("data/a.txt", "r+")) r:write("ONE") r:seek("end") r:write("four") r:close()
assert(io.open("data/lib.lua", "w")):write("return ... , 7"):close()
print(select(2, assert(loadfile("data/lib.lua"))("x")), dofile("data/lib.lua"))
package.path = "data/?.lua" print(require("lib"))
print(io.open("data/none/x", "w")) print(io.open("data/none")) print(os.remove("data/none"))
local open = io.open("data/left open", "w") open:write("kept")
'''
b = Box()
code, out, err = b.run(WORK, "--write", "data")
check("work: status", (code, err), (0, ""))
files = tree(b.data)
check("work: files", files, {
    "a.txt": b"ONE\ntwo\nthree\nfour", "sub/b.bin": bytes(range(256)), "moved.bin": bytes(range(256))[::-1],
    "lib.lua": b"return ... , 7", "left open": b"kept"})
if LUA:
    c = Box()
    check("work: like C Lua", (code, out, err), c.run(WORK, exe=LUA))
    check("work: files like C Lua", files, tree(c.data))

# Without the options, everything stays in memory.
b = Box()
before = tree(b.dir)
code, out, _ = b.run('print(io.open("data/a.txt")) io.open("data/new", "w"):write("x"):close() print(io.open("data/new"):read("a"))')
check("memory only", (code, out), (0, b"nil\tdata/a.txt: No such file or directory\t2\nx\n"))
os.remove(b.dir + "/prog/main.lua")
check("memory only: files", tree(b.dir), before)

# --read doesn't allow changes.
b = Box()
before = tree(b.data)
code, out, _ = b.run('''print(io.open("data/a.txt"):read("l")) print(io.open("data/a.txt", "w")) print(io.open("data/a.txt", "r+"))
print(io.open("data/x", "a")) print(os.remove("data/a.txt")) print(os.rename("data/a.txt", "data/c"))''', "--read", "data")
no = b": Permission denied\t13\n"
check("read only", out, b"one\nnil\tdata/a.txt" + no + b"nil\tdata/a.txt" + no + b"nil\tdata/x" + no + b"nil\tdata/a.txt" + no + b"nil\tPermission denied\t13\n")
check("read only: files", tree(b.data), before)

# Nothing outside the folder can be read or changed.
b = Box()
os.symlink(b.dir + "/secret/key.txt", b.data + "/link")
os.symlink(b.dir + "/secret", b.data + "/folder")
os.mkfifo(b.data + "/pipe")
before = tree(b.dir + "/secret")
code, out, err = b.run('''local names = { "data/link", "data/folder/key.txt", "data/../secret/key.txt", "secret/key.txt", "/etc/passwd", "/etc/../etc/passwd",
  arg[1] .. "/secret/key.txt", "data/sub/../../secret/key.txt", "data/folder", "data/pipe", "data", "", "..", "data2/x", "/tmp/blood_lua_1/../../etc/passwd" }
for _, n in ipairs(names) do
  for _, mode in ipairs{ "r", "w", "a", "r+", "w+" } do
    local f = io.open(n, mode)
    if f then print("OPENED", n, mode, f:read("a")) f:close() end
  end
  if os.remove(n) then print("REMOVED", n) end
  if os.rename(n, "data/stolen") then print("RENAMED", n) end
  if os.rename("data/a.txt", n) then print("WROTE", n) end
  if loadfile(n) then print("LOADED", n) end
end
local t = os.tmpname() local f = assert(io.open(t, "w")) f:write("t") f:close() assert(os.rename(t, "data/t.txt"))
print("end")''', "--write", "data", args=[b.dir])
check("outside", (code, out, err), (0, b"end\n", ""))
check("outside: secret", tree(b.dir + "/secret"), before)
check("outside: links stay", [os.path.islink(b.data + "/" + n) for n in ("link", "folder")], [True, True])
check("outside: temporary file moved in", open(b.data + "/t.txt").read(), "t")

# A program's own arguments give it nothing.
b = Box()
code, out, _ = b.run('print(arg[1], arg[2], io.open("secret/key.txt"))', args=["--read", "secret"])
check("arguments", out, b"--read\tsecret\tnil\tsecret/key.txt: No such file or directory\t2\n")

# Paths in other forms lead to the same file.
b = Box()
os.symlink("data", b.dir + "/alias")
code, out, _ = b.run('''for _, n in ipairs{ "alias/a.txt", "./alias/a.txt", arg[1] .. "/alias/a.txt", arg[1] .. "/data/a.txt", "data/a.txt", "prog/../data/a.txt" } do
  local f = io.open(n) print(f and f:read("l")) end io.open("alias/new", "w"):write("n"):close()''', "--write", "alias", args=[b.dir])
check("other forms", out, b"one\n" * 6)
check("other forms: saved", open(b.data + "/new").read(), "n")

# A folder to change inside one to read.
b = Box()
code, out, _ = b.run('print((io.open("data/a.txt", "w"))) io.open("data/sub/n", "w"):write("n"):close()', "--read", "data", "--write", "data/sub")
check("nested", (out, os.path.exists(b.data + "/sub/n")), (b"nil\n", True))

# Changes are saved however the program ends.
for name, end, want in (("error", 'error("x")', 1), ("exit", "os.exit(7)", 7), ("exit and close", "os.exit(3, true)", 3)):
    b = Box()
    code, _, _ = b.run('KEEP = io.open("data/a.txt", "w") KEEP:write("new") ' + end, "--write", "data")
    check("ends with " + name, (code, tree(b.data)["a.txt"]), (want, b"new"))

# What another program changes meanwhile isn't overwritten, and a folder that turns into a link isn't followed.
SLOW = 'io.open("data/sub/b.bin", "w"):write("mine"):close() io.open("data/a.txt", "w"):write("mine"):close() local t = os.time() while os.time() < t + 2 do end'
b = Box()
p = b.run(SLOW, "--write", "data", wait=False)
time.sleep(0.7)
put(b.data + "/a.txt", b"theirs")
os.rename(b.data + "/sub", b.dir + "/old")
os.symlink(b.dir + "/secret", b.data + "/sub")
err = p.communicate(timeout=30)[1].decode()
check("meanwhile", (p.returncode, open(b.data + "/a.txt").read(), sorted(os.listdir(b.dir + "/secret"))), (1, "theirs", ["key.txt"]))
check("meanwhile: messages", (err.count("Not saved: "), "another program changed it" in err, "its folder has moved" in err), (2, True, True))

# Options that can't work are refused before the program starts.
b = Box()
for flags, part in ((["--read", "nowhere"], "No such folder"), (["--read", "data/a.txt"], "Not a folder"),
                    (["--sandbox", "--read", "data"], "sandbox"), (["--read", "data", "--preset", "sandbox", "--allow", "io"], "sandbox"),
                    (["--preset", "embedded", "--write", "data"], "need the io")):
    code, out, err = b.run('print("ran")', *flags)
    check("refused " + " ".join(flags), (code, out, part in err), (1, b"", True))
os.mkdir(b.dir + "/many")
for i in range(20001): open(f"{b.dir}/many/{i}", "w").close()
code, out, err = b.run('print("ran")', "--read", "many")
check("too many files", (code, out, "smaller folder" in err), (1, b"", True))
for cmd in ("repl", "-e"):
    p = subprocess.run([BM, cmd, "--read", "data", "return 1"], cwd=b.dir, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    check("refused for " + cmd, (p.returncode, p.stdout, b"only work with" in p.stderr), (1, b"", True))

# Files keep their permissions.
b = Box()
os.chmod(b.data + "/a.txt", 0o755)
b.run('io.open("data/a.txt", "w"):write("x"):close()', "--write", "data")
check("permissions", oct(os.stat(b.data + "/a.txt").st_mode & 0o777), "0o755")

print(f"{failures} failures" if failures else "OK")
sys.exit(1 if failures else 0)
