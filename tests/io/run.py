"""Tests the standard streams and `os.clock` while a program runs: at a terminal, through pipes and with files.

run.py --bloodmoon BLOODMOON [--lua LUA]
"""
import argparse, os, pty, resource, select, signal, subprocess, sys, tempfile, time

ap = argparse.ArgumentParser()
ap.add_argument("--bloodmoon", required=True)
ap.add_argument("--lua", help="C Lua 5.5, which must do the same")
opts = ap.parse_args()
PROGRAMS = {"bloodmoon": [os.path.abspath(opts.bloodmoon), "run"]}
if opts.lua: PROGRAMS["lua"] = [os.path.abspath(opts.lua)]
failures = 0
tmp = tempfile.TemporaryDirectory()


# In `steps`: the program hasn't ended.
RUNNING = "running"


def check(name, ok, got=""):
    global failures
    if not ok:
        failures += 1
        print(f"FAILED {name}\n  got {got!r}")


def small_files():
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))


def script(text):
    path = os.path.join(tmp.name, "t.lua")
    with open(path, "w") as f: f.write(text)
    return path


class Live:
    """A running program. `see` waits for output, and only then does the test go on."""

    def __init__(self, cmd, terminal):
        self.got = b""
        if terminal:
            self.fd, side = pty.openpty()
            self.p = subprocess.Popen(cmd, stdin=side, stdout=side, stderr=side, start_new_session=True)
            os.close(side)
            self.to = self.fd
        else:
            self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.fd, self.to = self.p.stdout.fileno(), self.p.stdin.fileno()

    def see(self, text, seconds=20):
        end = time.time() + seconds
        while text not in self.got:
            left = end - time.time()
            if left <= 0 or not select.select([self.fd], [], [], left)[0]: return False
            try: data = os.read(self.fd, 65536)
            except OSError: return False  # the terminal is gone
            if not data: return False
            self.got += data
        self.got = self.got[self.got.index(text) + len(text):]
        return True

    def say(self, text): os.write(self.to, text)

    def end(self):
        if self.to != self.fd: self.p.stdin.close()
        try: return self.p.wait(20)
        except subprocess.TimeoutExpired:
            self.p.kill()
            return "still running"


def talk(name, text, steps, terminal=True, code=0, cmds=None):
    """`steps`: bytes to wait for, or ("say", bytes)."""
    for who, cmd in (cmds or PROGRAMS).items():
        live = Live(cmd + ([script(text)] if text else []), terminal)
        for step in steps:
            if step == RUNNING:
                check(f"{name} ({who}): shows before the end", live.p.poll() is None)
                continue
            if isinstance(step, tuple): live.say(step[1])
            elif not live.see(step):
                check(f"{name} ({who}): wait for {step}", False, live.got)
                live.p.kill()
                break
        else:
            got = live.end()
            check(f"{name} ({who}): exit code", got == code, got)


def run(cmd, data=b"", **kw):
    return subprocess.run(cmd, input=data, capture_output=True, timeout=60, **kw)


def same(name, text, data=b"", want=None):
    outs = {who: run(cmd + [script(text)], data) for who, cmd in PROGRAMS.items()}
    seen = {who: (r.returncode, r.stdout, r.stderr) for who, r in outs.items()}
    first = seen["bloodmoon"]
    if want is not None: check(name, first == want, first)
    if "lua" in seen: check(f"{name}: as C Lua", first == seen["lua"], seen)


# A prompt shows before the program waits, and typed lines arrive one at a time.
talk("ask for a name", 'io.write("name? ") local n = io.read() print("hi " .. n) io.write("age? ") print(io.read("n") + 1)',
     [b"name? ", ("say", b"Ann\n"), b"hi Ann\r\n", b"age? ", ("say", b"41\n"), b"42\r\n"])
talk("lines at a terminal", 'for l in io.lines() do print("[" .. l .. "]") end print("end")',
     [("say", b"a\n"), b"[a]", ("say", b"b\n"), b"[b]", ("say", b"\x04"), b"end"])
talk("input goes on after its end", 'print(io.read("a") == "x\\n") print(io.read())',
     [("say", b"x\n\x04"), b"true", ("say", b"more\n"), b"more\r\nmore\r\n"])
talk("parts of a line", 'print(io.read(2)) print(io.read(1)) print(io.read("L") == "d\\n") print(io.read("n", "n"))',
     [("say", b"abcd\n"), b"ab\r\n", b"c\r\n", b"true\r\n", ("say", b"1 0x10\n"), b"1\t16\r\n"])
talk("input in a coroutine", 'local c = coroutine.wrap(function() while true do coroutine.yield(io.read()) end end) print(1, c()) print(2, c())',
     [("say", b"p\n"), b"1\tp", ("say", b"q\n"), b"2\tq"])
talk("debug.debug", 'x = 1 debug.debug() print("x is", x)',
     [b"lua_debug> ", ("say", b"x = 7\n"), b"lua_debug> ", ("say", b"cont\n"), b"x is\t7"])

# Output shows while the program runs. Each of these goes on only when it was told to.
WAIT = " io.read() "
for terminal in (True, False):
    at = "at a terminal" if terminal else "in a pipe"
    talk("print " + at, 'print("one")' + WAIT + 'print("two")' + WAIT, [b"one", ("say", b"\n"), b"two", ("say", b"\n")], terminal)
    # The rest runs without asking for input, so nothing but the output itself can send it.
    busy = ' local n = 0 for i = 1, 1e8 do n = n + i end print("late")'
    talk("print while busy " + at, 'print("early")' + busy, [b"early", RUNNING, b"late"], terminal)
    talk("flush while busy " + at, 'io.write("early") io.flush()' + busy, [b"early", RUNNING, b"late"], terminal)
    talk("stderr while busy " + at, 'io.stderr:write("early")' + busy, [b"early", RUNNING, b"late"], terminal)
    talk("setvbuf no " + at, 'io.stdout:setvbuf("no") io.write("early")' + busy, [b"early", RUNNING, b"late"], terminal)
    talk("setvbuf line " + at, 'io.stdout:setvbuf("line") io.write("early\\nx")' + busy, [b"early", RUNNING, b"late"], terminal)
talk("a line of io.write at a terminal", 'io.write("early\\n") for i = 1, 1e8 do end', [b"early", RUNNING])

# Piped input and output are the same bytes as ever.
same("piped lines", 'for l in io.lines() do io.write("<", l, ">\\n") end', b"a\nb\n\nc", (0, b"<a>\n<b>\n<>\n<c>\n", b""))
same("all of it", 'local s = io.read("a") print(#s, io.read("a"), io.read("l"), io.read(0))', bytes(range(256)) * 2000)
same("every byte", 'io.write(io.read("a"))', bytes(range(256)) * 2000, (0, bytes(range(256)) * 2000, b""))
same("no input", 'print(io.read(), io.read("n"), io.read(0), #io.read("a"))', b"", (0, b"nil\tnil\tnil\t0\n", b""))
same("much output", 'for i = 1, 200000 do io.write(i, " ") end for i = 1, 20000 do print(i) end')
same("exit code and output", 'io.write("a") io.stderr:write("b") os.exit(3)', b"", (3, b"a", b"b"))
same("output at exit", 'setmetatable({}, {__gc = function() io.write("gc") end}) io.write("x")', b"", (0, b"xgc", b""))
r = run(PROGRAMS["bloodmoon"] + [script('io.write("a") error("oops")')])
check("an error comes after the output", r.returncode == 1 and r.stdout == b"a" and b"oops" in r.stderr, r)
r = subprocess.run(PROGRAMS["bloodmoon"] + [script('io.write("1") io.stderr:write("2") print("3") io.stderr:write("4") error("5")')],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
check("the order of output and errors", r.stdout.startswith(b"123\n4") and b"5" in r.stdout, r.stdout)

# Whoever reads the output may stop, and the program ends. A full disk is an error.
for who, cmd in PROGRAMS.items():
    p = subprocess.Popen(cmd + [script('while true do print("y") end')], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p.stdout.read(10)
    p.stdout.close()
    try: p.wait(20)
    except subprocess.TimeoutExpired:
        p.kill()
        check(f"output nobody reads ({who})", False, "still running")
if os.path.exists("/dev/full"):
    with open("/dev/full", "w") as full:
        r = subprocess.run(PROGRAMS["bloodmoon"] + [script('print("x")')], stdout=full, stderr=subprocess.PIPE, timeout=60)
    check("output that can't be written", r.returncode != 0 and r.stderr != b"", r)
    # A script is told when a flush or a write without a buffer fails, and can go on.
    tell = ' local function tell(...) io.stderr:write(tostring((...)), " ", tostring((select(2, ...))), " ", tostring((select(3, ...))), "\\n") end '
    lost, fine = b"nil No space left on device 28\n", b"true nil nil\n"
    # Without a buffer, C Lua has nothing left to flush. In Blood Moon nothing is left after the script was told.
    for name, text, want in (
        ("flush", 'io.write("x") tell(io.flush()) os.exit(0)', lost),
        ("file:flush", 'io.write("x") tell(io.stdout:flush()) os.exit(0)', lost),
        ("write without a buffer", 'io.stdout:setvbuf("no") tell(io.write("x")) tell(io.stdout:write("y")) tell(io.flush())', lost * 2 + fine),
        ("nothing to flush", 'tell(io.flush())', fine),
    ):
        for who, cmd in PROGRAMS.items():
            with open("/dev/full", "w") as full:
                r = subprocess.run(cmd + [script(tell + text)], stdout=full, stderr=subprocess.PIPE, timeout=60)
            check(f"a full disk, {name} ({who})", (r.returncode, r.stderr) == (0, want), r)
    # What nobody was told about still ends the program.
    for text in ('print("x")', 'io.write("x")', 'io.write("x") io.flush() print("y")', 'io.write("x") os.exit(0)', 'print("x") io.read()'):
        with open("/dev/full", "w") as full:
            r = subprocess.run(PROGRAMS["bloodmoon"] + [script(text)], stdout=full, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=60)
        check(f"a full disk, not told: {text}", r.returncode == 1 and b"IoError" in r.stderr, r)
    # Output works again when there is room: a file that may only get 4096 bytes, and is then made short.
    room = os.path.join(tmp.name, "room")
    text = 'io.write(("x"):rep(6000)) tell(io.flush()) io.read() io.write("again") tell(io.flush())'
    with open(room, "wb") as f:
        p = subprocess.Popen(PROGRAMS["bloodmoon"] + [script(tell + text)], stdout=f, stdin=subprocess.PIPE, stderr=subprocess.PIPE, preexec_fn=small_files)
        first = p.stderr.readline()
        f.truncate(0)
        f.seek(0)
        rest = p.communicate(b"\n", 60)[1]
    with open(room, "rb") as f: left = f.read()
    check("output works again", first.startswith(b"nil File too large") and rest == fine and left == b"again" and p.returncode == 0, (first, rest, left, p.returncode))

# Processor time grows when the program is busy, not while it waits.
clock = 'local t = os.clock() io.read() local waited = os.clock() - t t = os.clock() for i = 1, 3e7 do end print(waited < 0.2, os.clock() - t > 0.02, math.type(t))'
for who, cmd in PROGRAMS.items():
    live = Live(cmd + [script(clock)], False)
    time.sleep(1)
    live.say(b"\n")
    check(f"os.clock ({who})", live.see(b"true\ttrue\tfloat"), live.got)
    live.end()

# Without the io library, a program has output but no input.
talk("print without io", 'print("early", io) local n = 0 for i = 1, 1e8 do n = n + i end print("late")', [b"early\tnil", RUNNING, b"late"],
     cmds={"bloodmoon": PROGRAMS["bloodmoon"] + ["--deny", "io"]})

# `-e` and the REPL.
bm = PROGRAMS["bloodmoon"][0]
talk("-e", None, [b"n? ", ("say", b"5\n"), b"25\r\n"], cmds={"bloodmoon": [bm, "-e", 'io.write("n? ") local n = io.read("n") return n * n']})
talk("repl", None, [b"> ", ("say", b"x = io.read()\n"), ("say", b"typed\n"), b"> ", ("say", b"=x .. '!'\n"), b"typed!", b"> ",
                    ("say", b"print('p') error('e')\n"), b"p\r\n", b"e", b"> ", ("say", b":quit\n")], cmds={"bloodmoon": [bm, "repl"]})

print("IO_OK" if failures == 0 else f"{failures} FAILED")
sys.exit(failures != 0)
