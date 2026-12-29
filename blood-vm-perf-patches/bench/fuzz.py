"""fuzz.py SEED0 COUNT ref=cmd new=cmd [old=cmd]: random Lua programs, output compared. Many snippets per process."""
import re,random,tempfile,subprocess,sys,os,concurrent.futures as cf
S=os.environ.get("FUZZ_DIR",tempfile.gettempdir())
class G:
    def __init__(s,seed): s.r=random.Random(seed); s.n=0; s.wild=s.r.choice([0,0,0,.03,.1]); s.more=s.r.random()<.7
    def lit(s):
        return s.r.choice(["0","1","2","-1","-3","7","127","128","129","-127","-128","255","256","70000","1.5","-0.5","0.0","2.0","nan","nil","true","false","'a'","'b'"])
    def num(s): return s.r.choice(["1","2","3","-4","7","100","127","128","129","-127","-128","300","66000","0.5","2.0"])
    def var(s,v): return s.r.choice(v)
    def expr(s,v,d):
        """A number, or now and then anything."""
        r=s.r; c=r.random()
        if c<s.wild: return s.any(v,d)
        c=r.random(); nv=[x for x in v if x!="va"]
        if d<=0 or c<.25: return s.var(nv) if r.random()<.7 else s.num()
        if s.more and r.random()<.12: return s.extra(v,d)
        if c<.60:
            op=r.choice("+-*%+-"); rhs=s.expr(v,d-1) if r.random()<.5 else s.num()
            if op=="%" and r.random()<.9: rhs=r.choice(["7","3","128","300","2.5","-3","66000"])
            lhs=s.expr(v,d-1) if r.random()<.85 else s.num()
            return f"({lhs} {op} {rhs})"
        if c<.70: return f"({s.cond(v,d-1)} and {s.expr(v,d-1)} or {s.expr(v,d-1)})"
        if c<.75: return f"(- {s.expr(v,d-1)})"
        if c<.80: return f"id({s.expr(v,d-1)})"
        if c<.84: return f"bump({s.expr(v,d-1)})"
        if c<.89: return f"t[{r.choice(['1','2'])}]"
        if c<.93: return "t."+r.choice("xy")
        if c<.96: return f"({{ {s.expr(v,d-1)}, x = {s.expr(v,d-1)} }}).x"
        return f"({{ {s.expr(v,d-1)}, x = {s.expr(v,d-1)} }})[1]"
    def extra(s,v,d):
        """Edges of arithmetic, strings as numbers, and calls that pass on several values."""
        r=s.r; e=lambda: s.expr(v,d-1); c=r.random()
        if c<.12: return f"({e()} // {r.choice(['7','-3','2.5','-1','math.huge',e()])})"
        if c<.20: return f"({e()} % {r.choice(['math.huge','-math.huge','1e17','-1','0.3',e()])})"
        if c<.28: return r.choice(["math.maxinteger","math.mininteger","(math.maxinteger + 1)","1e17","1e300","-1e-7","(1 << 62)"])
        if c<.36: return f"({r.choice([chr(34)+'10'+chr(34),chr(34)+' 0x1F '+chr(34),chr(34)+'2.5e1'+chr(34)])} {r.choice('+-*%')} {e()})"
        if c<.42: return f"(1 {r.choice(['<<','>>'])} {r.choice(['-1','63','64','-64','math.mininteger','3'])})"
        if c<.50: return f"cnt({s.multi(v,d-1)})"
        if c<.60: return f"({s.multi(v,d-1)})"
        if c<.70: return f"({{ {e()}, {s.multi(v,d-1)} }})[{r.randint(1,4)}]"
        if c<.80: return f"rec({r.randint(0,9)}, {e()})"
        if c<.86: return f"cnt(id(), {s.multi(v,d-1)}, {e()})"
        if c<.93: return f"(function(...) local a, b, c = ... id(id()) many() return c or b or a or {e()} end)({s.multi(v,d-1)})"
        return f"#{{ full({s.multi(v,d-1)}) }}"
    def multi(s,v,d):
        r=s.r; e=lambda: s.expr(v,min(d,1)); c=r.random()
        if d<=0 or c<.35: return f"two({e()}, {e()})"
        if c<.6: return f"pass({e()}, {s.multi(v,d-1)})"
        if c<.75: return f"t:meth({s.multi(v,d-1)})"
        if c<.85: return f"pass({s.multi(v,d-1)}, {e()})"
        return f"table.unpack({{ {e()}, {e()}, {e()} }})"
    def jump(s,v,w,nv,d):
        """goto, labels, and errors that carry a value."""
        r=s.r; c=r.random(); a=s.var(nv); e=lambda vs=v: s.expr(vs,1); s.n+=1; k=f"k{s.n}"; x=f"v{s.n}"; in_=[z for z in v]+[x]
        lab=r.choice(["next","skip"]); clos=lambda: r.choice([f"fns[#fns + 1] = function() {x} = {x} + 1 return {x} end",f"local c <close> = closer({r.randint(1,9)})","local tb = { 1 }","out(1)"])
        if c<.35:
            return [f"for {k} = 1, {r.randint(1,4)} do local {x} = {e()} {clos()}",f"if {s.cond(in_,1)} then goto {lab} end"]+(["do "+clos()+f" if {s.cond(in_,1)} then goto {lab} end end"] if r.random()<.5 else [])+[f"{a} = {e(in_)} local z = 1 ::{lab}:: end"]
        if c<.55:
            return [f"do local {k} = 0 ::{lab}:: {k} = {k} + 1 do local {x} = {e()} {clos()} if {k} < {r.randint(1,4)} then goto {lab} end out({x}) end end"]
        if c<.65:
            return [f"do do local {x} = {e()} {clos()} for {k} in iter({r.randint(1,4)}) do {clos()} if {s.cond(in_,1)} then {r.choice(['goto '+lab,'break','goto '+lab])} end end out({x}) end ::{lab}:: out({a}) end"]
        if c<.90:
            err=r.choice([f"error({{ {e()} }})",f"error({e()}, 0)","error(nil)",f"assert({s.cond(v,1)}, {{ {e()} }})",f"coroutine.wrap(function() error({{ {e()} }}) end)()",f"{a} = {e()}"])
            h=r.choice([""," local c <close> = setmetatable({}, { __close = function(_, m) see(m) end })",f" local c <close> = setmetatable({{}}, {{ __close = function(_, m) see(m) error({{ {e()} }}) end }})"])
            f=f"function(){h}{h if r.random()<.3 else ''} {err} end"
            return [r.choice([f"see(select(2, pcall({f})))",f"see(select(2, xpcall({f}, function(m) see(m) return {e()} end)))",f"see(select(2, coroutine.resume(coroutine.create({f}))))"])]
        return [f"out((tostring({e()} / {r.choice(['3','7','1e20','1e-9'])}) .. ''):byte({r.randint(-4,4)}, {r.randint(-3,6)}))",f"out(#tostring({e()} * {r.choice(['0.1','1e15','1e-6'])}))"]
    def xstmt(s,v,w,d):
        r=s.r; c=r.random(); e=lambda: s.expr(v,1); nv=[x for x in w if x!="va"]
        if r.random()<.35: return s.jump(v,w,nv,d)
        if r.random()<.25: return s.heap(v,nv)
        if c<.40:
            pl=lambda: r.choice([s.var(nv),"t.x","t.y",f"t[{s.var(nv)}]",f"t[{e()}]","t[id(1)]"])
            n=r.randint(1,4); vals=[e() for _ in range(r.randint(1,n+1))]
            if r.random()<.4: vals[-1]=s.multi(v,1)
            return [", ".join(pl() for _ in range(n))+" = "+", ".join(vals)]
        if c<.55:
            s.n+=3; nm=[f"v{s.n-k}" for k in range(3)]; o=[f"local {', '.join(nm)} = {e()}, {s.multi(v,1)}"]
            return o+[f"out({nm[2]}) out(cnt({', '.join(nm)}))"]
        if c<.65: return [f"out(string.format('%{r.choice(['','.3','.0','+.9','012.2','-9.1'])}{r.choice('fge')}', {e()}))"]
        if c<.75: return [f"do local c <close> = closer({r.randint(1,9)}) {s.var(nv)} = {e()} end"]
        if c<.85:
            s.n+=1; i=f"i{s.n}"; return [f"for {i} = {r.choice(['math.maxinteger - 1, math.maxinteger','math.mininteger + 1, math.mininteger, -1','1, 2.5','1, 0/0','3, -math.huge','-1, -2.5, -1','1, 9, 3'])} do out({i}) end"]
        if c<.95: 
            a=s.var(nv); return [f"do local g = coroutine.wrap(function(...) local n = cnt(...) while true do local a, b = coroutine.yield(n, {e()}) n = b end end) out((g({s.multi(v,1)}))) out(g()) {a} = g(1, {e()}) or 0 end"]
        s.n+=1; return [f"do local q{s.n} = {{ {e()} }} fns[#fns + 1] = function() return q{s.n}[1] end end"]
    def heap(s,v,nv):
        """Strings and coroutines that die, or live on in tables, closures and other coroutines; errors at some level."""
        r=s.r; e=lambda: s.expr(v,1); a=s.var(nv); s.n+=1; k=f"k{s.n}"; c=r.random()
        if c<.25: return [f"for {k} = 1, {r.randint(2,30)} do keep['k' .. {k} % 7] = 'v' .. {k} .. tostring({e()}) end",f"outs(keep['k' .. {r.randint(0,7)}])"]
        if c<.45:
            return [f"do local {k} = coroutine.wrap(function(p) local q = 'q' .. tostring(p) while true do p = coroutine.yield(q .. tostring({e()})) q = q:sub(-20) .. 'x' end end) outs({k}({e()})) keep[{r.randint(1,3)}] = {k} end",f"if keep[{r.randint(1,3)}] then outs((keep[{r.randint(1,3)}] or tostring)(1)) end"]
        if c<.6: return [f"do local {k} = 'up' .. tostring({e()}) local co = coroutine.create(function() local w = {k} .. 'w' fns[#fns + 1] = function() w = w:sub(1, 30) .. 'z' return #w end coroutine.yield() end) coroutine.resume(co) end"]
        if c<.7: return [f"for {k} = 1, {r.randint(1,5)} do local z = coroutine.create(function() local y <close> = closer({r.randint(1,9)}) coroutine.yield({k} .. 'n') end) outs(select(2, coroutine.resume(z)))"+r.choice([""," coroutine.close(z)"])+" end"]
        err=r.choice([f"error('m' .. tostring({e()}), {r.randint(0,3)})","error('m')",f"assert({s.cond(v,1)}, 'said')",f"local z = {r.choice(['nil','{}','va'])} {a} = z.x.y",f"{a} = {r.choice(['{}','nil','va','true'])} {r.choice(['+','..','<','&','//','%'])} {e()}",f"va = va()",f"{a} = 1 // 0 | {e()}",f"for i = 1, {r.choice(['nil','va'])} do end","table.sort({ 1, 'x' })","table.sort({ 3, 2 }, function() error('cmp', 2) end)",f"id(id(up({r.randint(0,3)})))",f"coroutine.wrap(function() error('w', {r.randint(1,2)}) end)()"])
        return s.wrap(err)
    def breaks(s,line):
        """Breaks a statement over several lines, to compare the lines in messages."""
        out=""
        for part in re.split(r"( [-+*%<>=~]=? |, )",line):
            if part[-1:]==" " and part[:-1] and s.r.random()<.3 and len(part)<5: part=part[:-1]+chr(10) if s.r.random()<.6 or part==", " else chr(10)+part
            out+=part
        return out
    def wrap(s,err):
        return s.r.choice([["outs(select(2, pcall(function()",err,"end)))"],["outs(select(2, xpcall(function()",err,"end, function(m) return m end)))"],["outs(select(2, coroutine.resume(coroutine.create(function()",err,"end))))"],["outs(select(2, pcall(function() local c <close> = closer(3)",err,"end)))"]])
    def any(s,v,d):
        r=s.r;c=r.random()
        if d<=0 or c<.3: return s.lit()
        if c<.45: return "va"
        if c<.6: return "("+s.cond(v,d-1)+")"
        if c<.7: return f"({s.any(v,d-1)} {r.choice(['and','or'])} {s.any(v,d-1)})"
        if c<.75: return f"t:get({s.expr(v,d-1)})"
        if c<.8: return f"t[{r.choice(['0','255','256',s.var(v)])}]"
        if c<.93: return f"({r.choice(['o','o',s.expr(v,1)])} {r.choice('+-*%')} {r.choice(['o','3','200','1.5',s.expr(v,1)])})"
        return "(-o)"
    def cond(s,v,d):
        r=s.r;c=r.random()
        if d<=0 or c<.45: return f"{s.expr(v,d-1)} {r.choice(['<','<=','>','>='])} {s.expr(v,d-1) if r.random()<.5 else s.num()}"
        if c<.62: return f"{s.any(v,d-1)} {r.choice(['==','~='])} {s.any(v,d-1) if r.random()<.5 else s.lit()}"
        if c<.82: return f"({s.cond(v,d-1)}) {r.choice(['and','or'])} ({s.cond(v,d-1)})"
        if c<.92: return f"not ({s.cond(v,d-1)})"
        return s.any(v,d-1)
    def block(s,v,d,loop=False):
        v=list(v); out=[]
        for _ in range(s.r.randint(1,4)): out+=s.stmt(v,d)
        if loop and s.r.random()<.3: out.append(f"if {s.cond(v,1)} then break end")
        return out
    def stmt(s,v,d):
        r=s.r;c=r.random(); w=[x for x in v if x[0]=='v']
        if s.more and r.random()<.2: return s.xstmt(v,w,d)
        if c<.2 or not w:
            s.n+=1; e=s.expr(v,2); nm=f"v{s.n}"; o=[f"local {nm} = {e}"]; v.append(nm); return o
        if c<.27: return [f"va = {s.any(v,3)}"]
        if c<.45: return [f"{s.var([x for x in w if x!='va'])} = {s.expr(v,3)}"]
        if c<.52: return [f"t[{r.choice(['1','2','255','256'])}] = {s.expr(v,2)}"]
        if c<.57: return [f"t.{r.choice('xy')} = {s.expr(v,2)}"]
        if c<.62:
            a=s.var([x for x in w if x!="va"]); return [f"fns[#fns + 1] = function() {a} = {s.expr([a],1)}; return {a} end"]
        if c<.66: return [f"out({s.expr(v,2)})"]
        if c<.69 and len(w)>1:
            a,b=r.sample(w,2); return [f"{a}, {b} = {s.expr(v,1)}, {s.expr(v,1)}"]
        if d<=0: return [f"out({s.var(v)})"]
        if c<.80:
            o=[f"if {s.cond(v,2)} then"]+s.block(v,d-1)
            if r.random()<.4: o+=[f"elseif {s.cond(v,1)} then"]+s.block(v,d-1)
            if r.random()<.5: o+=["else"]+s.block(v,d-1)
            return o+["end"]
        if c<.88:
            s.n+=1;i=f"i{s.n}"; return [f"for {i} = {r.choice(['1, 3','3, 1, -1','1, 0','0, 1, 0.5'])} do"]+s.block(v+[i],d-1,True)+["end"]
        s.n+=1;k=f"n{s.n}"
        if c<.93: return [f"local {k} = 0",f"while {k} < 3 and ({s.cond(v,1)}) do {k} = {k} + 1"]+s.block(v,d-1,True)+["end"]
        b=s.block(v,d-1)
        lv=[l.split()[1].rstrip(",") for l in b if l.startswith("local v") ]
        return [f"local {k} = 0","repeat "+f"{k} = {k} + 1"]+b+[f"until {k} >= 3 or ({s.cond(v+([lv[0]] if lv else []),1)})"]
PRE="""local nan = 0/0
local function show(x) local k = type(x)
 if k == 'number' then if x ~= x then return 'nan' end if x == math.floor(x) and x > -1e15 and x < 1e15 then return string.format('%d', x) .. (math.type(x) == 'float' and 'f' or '') end return string.format('%.14g', x) end
 if k == 'table' or k == 'function' then return k end return tostring(x) end
local function cnt(...) return select('#', ...) end local function two(a, b) return a, b end local function pass(...) return ... end
local function full(a, ...) if a == nil then a = 0 end if select('#', ...) == 0 then return a end return a, full(...) end
local function iter(n) return function(_, k) k = (k or 0) + 1 if k <= n then return k end end end
local function rec(n, a) if n < 1 then return a end return (rec(n - 1, a)) end
local function many() return 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 end
local mt = {} local function m(n, r) return function(a, b) return r end end
local function up(l) error('up', l) end
local function strip(m) m = tostring(m):gsub(" ?%(%a+ '[^']*'%)", ''):gsub("bad argument #.*", 'bad argument'):gsub("string%.format '.*", 'bad argument') return m end
local keep = {}
mt.__add = function(a, b) return type(a) == 'table' and 11 or 12 end
mt.__sub = function(a, b) return type(a) == 'table' and 13 or 14 end
mt.__mul = function(a, b) return type(a) == 'table' and 15 or 16 end
mt.__mod = function(a, b) return type(a) == 'table' and 17 or 18 end
mt.__unm = function(a) return 19 end
mt.__lt = function(a, b) return type(a) == 'table' end
mt.__le = function(a, b) return type(b) == 'table' end
"""
def prog(seed,count):
    o=[PRE]
    for i in range(count):
        g=G(seed*1000+i); v=["v0","va","vb"]
        body=[]
        for _ in range(6): body+=g.stmt(v,2)
        if g.r.random()<.4: body=[g.breaks(b) for b in body]
        o.append(f"""do local buf = {{}} local steps = 0
local function out(x) steps = steps + 1 if #buf < 60 then buf[#buf + 1] = show(x) end end
local function outs(x) steps = steps + 1 if #buf < 60 then buf[#buf + 1] = type(x) == 'string' and strip(x) or type(x) end end
local function run()
 local o = setmetatable({{}}, mt) local t = {{ 5, 6, x = 3, y = 4 }} function t.get(self, q) return self.x == q end function t.meth(self, ...) return self.x, ... end
 local function see(m) out(type(m)) if type(m) == 'table' then out(m[1]) else outs(m) end end
 local function closer(n) return setmetatable({{}}, {{ __close = function() out(n) end }}) end
 local fns = {{}} local v0, va, vb = 1, 2.5, 10
 local function id(q) return q end local function bump(q) v0 = v0 == 1 and 2 or 1 return q end
 {chr(10).join(' '+b for b in body)}
 for k = 1, #fns do out(fns[k]()) end
 out(v0) out(va) out(vb) out(t[1]) out(t[2]) out(t.x) out(t[255])
end
local ok, e = pcall(run)
print({i}, ok, ok or type(e) == 'string' and strip(e) or type(e), table.concat(buf, ' ')) end""")
    return o
def run(c,f):
    try: p=subprocess.run(c.split()+[f],capture_output=True,text=True,timeout=int(os.environ.get("LIMIT","5")))
    except subprocess.TimeoutExpired: return ["TIMEOUT"]
    return p.stdout.splitlines()+([f"EXIT {p.returncode} "+p.stderr[:300]] if p.returncode else [])
def one(seed):
    f=f"{S}/fz{seed}.lua"; pr=prog(seed,20); open(f,"w").write("\n".join(pr))
    r={l:run(c,f) for l,c in cmds}
    os.unlink(f); return seed,pr,r
if __name__=="__main__":
    s0,n=int(sys.argv[1]),int(sys.argv[2]); cmds=[x.split("=",1) for x in sys.argv[3:]]
    worse=0;bad=0;okp=0;rt=0;oldbad=0
    with cf.ThreadPoolExecutor(3) as ex:
        for seed,pr,r in ex.map(one,range(s0,s0+n)):
            ref=r[cmds[0][0]]; new=r[cmds[1][0]]; old=r[cmds[2][0]] if len(cmds)>2 else None
            for i in range(max(len(ref),len(new))):
                a=ref[i] if i<len(ref) else None; b=new[i] if i<len(new) else None
                o=old[i] if old and i<len(old) else None
                if a==b: okp+=1; rt+= bool(a and "true" in a.split("\t")[1:2])
                if old and o!=a: oldbad+=1
                if a!=b:
                    bad+=1; worse+= o!=b
                    if o!=b and worse<=int(os.environ.get("SHOW","4")): print("SEED",seed,i,"\nref",a,"\nnew",b,"\nold",o,"\n",pr[i+1] if i+1<len(pr) else "")
    print(f"same={okp} (ran to the end: {rt}) differ={bad} old-differs={oldbad} worse={worse}")
