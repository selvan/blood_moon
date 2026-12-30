"""Tests `bloodmoon decompile`: the source has to do the same as the bytecode. Used by run.py."""
import collections
import glob
import os
import re

import programs

# These programs look at things that a decompiled program cannot keep.
OTHER = {
    "more errors.lua": "looks at its own line numbers",
    "more constructs.lua, no debug information": "looks for the name of one of its functions",
    "more gc.lua": "depends on when a variable that is no longer used ends",
}


class Reader:
    """Reads bytecode without debug information."""

    def __init__(self, data):
        self.data, self.at, self.texts = data, 0, []

    def byte(self):
        self.at += 1
        return self.data[self.at - 1]

    def take(self, n):
        self.at += n
        return self.data[self.at - n:self.at]

    def number(self):
        x = 0
        while True:
            c = self.byte()
            x = x << 7 | c & 0x7F
            if c < 0x80:
                return x

    def text(self):
        n = self.number()
        if n == 0:
            i = self.number()
            return self.texts[i - 1] if i else None
        self.texts.append(self.take(n)[:-1])
        return self.texts[-1]

    def constant(self):
        kind = self.byte()
        if kind == 0x13:
            return kind, self.take(8)
        if kind == 3:
            return kind, self.number()
        return kind, self.text() if kind in (4, 0x14) else None

    def function(self):
        """Parameters, flags, registers, instructions, constants, captured variables, and nested functions."""
        self.number(), self.number()
        head = self.take(3)
        n = self.number()
        self.at += -self.at % 4
        code = self.take(4 * n)
        consts = [self.constant() for _ in range(self.number())]
        captured = [self.take(3) for _ in range(self.number())]
        nested = [self.function() for _ in range(self.number())]
        self.text()
        assert [self.number() for _ in range(4)] == [0, 0, 0, 0], "debug information"
        return head, code, consts, captured, nested


def read(path):
    with open(path, "rb") as h:
        r = Reader(h.read())
    # The header, and how many variables the main function captures.
    r.at = 4 + 2 + 6 + 1 + 4 + 1 + 4 + 1 + 8 + 1 + 8 + 1
    return r.function()


def compare(a, b):
    """How many functions are the same, and how many there are."""
    same, total = int(a[:4] == b[:4]), 1
    for x, y in zip(a[4], b[4]):
        s, t = compare(x, y)
        same, total = same + s, total + t
    return same, total


def plain(text):
    """What a program prints, without addresses, random numbers and times, and without places and names in errors."""
    text = re.sub(r"seeds 0X\w+:\w+|[\d.]+ msec|\d+ comparisons|optimizations \(\d\)", "", text)
    text = re.sub(r"\S*\.lua:\d+:?|\[string \"[^\n]*?\"\]:\d+:?|line \d+", "", text)
    return re.sub(r"0x[0-9a-f]+", "PTR", re.sub(r"\s*\((local|upvalue|global|field|method|constant) '[^']*'\)", "", text))


class Tests:
    def __init__(self, args, work, run):
        self.args, self.work, self.run = args, os.path.join(work, "decompile"), run
        self.dump = os.path.join(work, "dump.lua")
        os.makedirs(self.work)
        self.counts, self.reasons, self.examples = collections.Counter(), collections.Counter(), {}
        self.functions = [0, 0]

    def sources(self):
        """Programs that only `decompile` is tested with: random ones, and each part of the traps alone."""
        out = []
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "decompile.lua")) as h:
            text = h.read()
        parts = text.split("\n\n-- ")
        end = "\nprint(table.concat(log, \"\\n\"))\n"
        texts = [("decompile.lua", text)] + [(f"decompile.lua, part {i}", parts[0] + "\n-- " + p.replace(end, "") + end) for i, p in enumerate(parts[1:], 1)]
        seeds = range(self.args.seed, self.args.seed + self.args.random * 5)
        texts += [(f"program {s}", programs.program(s, (4, 4, 4, 8, 14)[s % 5])) for s in seeds]
        for name, text in texts:
            path = os.path.join(self.work, re.sub(r"\W+", "_", name) + ".lua")
            with open(path, "w") as h:
                h.write(text)
            out.append((name, path))
        return out

    def one(self, job):
        """Decompiles one program. Gives its name, the result, and more about it."""
        (name, path), strip, shake = job
        title = name + (", no debug information" if strip == "1" else "") + (f", changed with {shake}" if shake else "")
        base = os.path.join(self.work, re.sub(r"\W+", "_", title))
        c = self.run([self.args.lua, self.dump, path, base + ".in", strip])
        if c[0]:
            return title, "failed", f"C Lua does not compile the original: {c[2].strip()[:300]}"
        r = self.run([self.args.bloodmoon, "decompile", base + ".in", base + ".out.lua"] + ([f"--shake={shake}"] if shake else []))
        if r[0] == 1 and "not supported yet" in r[2] and "went wrong" not in r[2] and not os.path.exists(base + ".out.lua"):
            return title, "not yet", r[2].strip().split("\n")[-1].strip()
        if r[0]:
            return title, "failed", f"status {r[0]}: {r[2].strip()[:300]}"
        self.run([self.args.lua, self.dump, path, base + ".a", "1"])
        c = self.run([self.args.lua, self.dump, base + ".out.lua", base + ".b", "1"])
        if c[0]:
            return title, "failed", f"C Lua does not compile the source: {c[2].strip()[:300]}"
        a, b = read(base + ".a"), read(base + ".b")
        if a == b:
            return title, "same", compare(a, b)
        if name in OTHER or title in OTHER:
            return title, "other", OTHER.get(name) or OTHER[title]
        more = name.startswith("more ")
        ways = [([self.args.lua] + (["-e", "_port=true _soft=true"] if more else []) + [p], os.path.dirname(path) if more else self.work) for p in (path, base + ".out.lua")]
        x, y = (self.run(c, 60, cwd) for c, cwd in ways)
        if x[0] == "timeout" or (x[0] and name.startswith(("decompile", "program"))):
            return title, "failed", f"the original does not run: {x[0]} {x[2][-300:]}"
        if x[0] == y[0] and plain(x[1]) == plain(y[1]) and (more or plain(x[2].split("\n")[0]).split(":", 1)[-1] == plain(y[2].split("\n")[0]).split(":", 1)[-1]):
            return title, "equal", compare(a, b)
        old, new = plain(x[1]).split("\n"), plain(y[1]).split("\n")
        first = next((i for i, (p, q) in enumerate(zip(old, new)) if p != q), min(len(old), len(new)))
        return title, "failed", f"status {x[0]} and {y[0]}, line {first + 1} of the output: {old[first:first + 1]} and {new[first:first + 1]} {y[2].strip()[-300:]}"

    def all(self, pool, items):
        """Decompiles everything. Gives errors."""
        errors = []
        own = self.sources()
        jobs = [(i, s, 0) for i in items + own for s in "01"]
        # Changed code: only programs of which most can be written.
        jobs += [(i, "01"[k % 2], self.args.seed + k) for i in own for k in range(8 if i[0].startswith("decompile") else 1)]
        for title, kind, more in pool.map(self.one, jobs):
            group = "changed code" if ", changed with " in title else "written for this" if title.startswith(("program ", "decompile")) else "all others"
            self.counts[group, kind] += 1
            if kind == "failed":
                errors.append(f"decompile, {title}: {more}")
            elif kind == "not yet":
                reason = more.split(": ", 1)[1]
                self.reasons[group, reason] += 1
                self.examples.setdefault((group, reason), f"{title}, {more.split(': ')[0]}")
            elif kind in ("same", "equal") and group != "changed code":
                self.functions[0] += more[0]
                self.functions[1] += more[1]
        return errors

    def report(self):
        for group in ("all others", "written for this", "changed code"):
            print(f"decompile, {group}: " + ", ".join(f"{self.counts[group, k]} {k}" for k in ("same", "equal", "not yet", "other", "failed")))
            for (g, reason), n in self.reasons.most_common():
                if g == group:
                    print(f"    {n} not yet: {reason} (such as {self.examples[g, reason]})")
        print(f"    functions that are exactly the same: {self.functions[0]} of {self.functions[1]}")

    def damaged(self, path, title):
        """Source for a damaged file has to be Lua. It is never run."""
        out = path + ".lua"
        r = self.run([self.args.bloodmoon, "decompile", path, out], 60)
        bad = None
        if r[0] == 0:
            c = self.run([self.args.lua, self.dump, out, out + "c", "1"])
            if c[0]:
                bad = f"C Lua does not compile the source: {c[2].strip()[:300]}"
        elif r[0] != 1 or not r[2] or "went wrong" in r[2] or os.path.exists(out):
            bad = f"status {r[0]}: {r[2].strip()[:300]}"
        for f in glob.glob(glob.escape(out) + "*"):
            os.remove(f)
        return (f"decompile, {title}: {bad}" if bad else None), r[0]
