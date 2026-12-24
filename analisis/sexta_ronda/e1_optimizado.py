"""E1: exact node/window/support/degree decomposition after post-injection optimization (8 bit, WSL)."""
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1]/"datos"
BANK = DATA/"campana-principal"
OUT = DATA/"sexta-ronda"/"e1"
W = 8
NIN = 1 << (2*W)
ONE = (1 << NIN)-1
SCRIPTS = {"S": "strash", "D": "strash; dc2",
           "R": "strash; balance; rewrite; refactor; balance; rewrite; rewrite -z; balance; refactor -z; rewrite -z; balance"}
BRANCH_CAP = 300_000


def column(fn):
    packed = bytearray(NIN >> 3)
    for i in range(NIN):
        if fn(i):
            packed[i >> 3] |= 1 << (i & 7)
    return int.from_bytes(packed, "little")


INPUTS = {"zero": 0, "one": ONE}
for _k in range(W):
    INPUTS[f"a{_k}"] = column(lambda i: (i >> (W+_k)) & 1)
    INPUTS[f"b{_k}"] = column(lambda i: (i >> _k) & 1)
TARGET = [column(lambda i: ((i >> W)*(i & 255) >> k) & 1) for k in range(2*W)]
PRIMARY = [f"{s}{k}" for s in "ab" for k in range(W)]


def step(v, op, pins):
    x = v[pins[0]]
    if op == "NOT":
        return x ^ ONE
    if op == "BUF":
        return x
    y = v[pins[1]]
    return x & y if op == "AND" else x | y if op == "OR" else x ^ y


def simulate(gates):
    v = dict(INPUTS)
    for name, op, *pins in gates:
        v[name] = step(v, op, pins)
    return v


def wrong(v):
    bad = 0
    for k, col in enumerate(TARGET):
        bad |= v[f"p{k}"] ^ col
    return bad


def forced(gates, base, i, value):
    v = dict(base)
    v[gates[i][0]] = value
    for name, op, *pins in gates[i+1:]:
        v[name] = step(v, op, pins)
    return wrong(v)


# ---------- ABC round trip ----------
def blif(gates):
    rows = {"AND": "11 1\n", "OR": "1- 1\n-1 1\n", "XOR": "10 1\n01 1\n", "NOT": "0 1\n", "BUF": "1 1\n"}
    out = [".model top", ".inputs "+" ".join(PRIMARY), ".outputs "+" ".join(f"p{k}" for k in range(2*W)),
           ".names zero", ".names one\n1"]
    for name, op, *pins in gates:
        out.append(".names "+" ".join(pins)+" "+name+"\n"+rows[op].rstrip("\n"))
    return "\n".join(out+[".end", ""])


def parse_aig(raw):
    head, rest = raw.split(b"\n", 1)
    _, m, i, l, o, a = head.split()
    m, i, l, o, a = map(int, (m, i, l, o, a))
    assert i == 2*W and l == 0 and o == 2*W
    outs = []
    for _ in range(o):
        line, rest = rest.split(b"\n", 1)
        outs.append(int(line))
    pos = 0

    def delta():
        nonlocal pos
        x = shift = 0
        while True:
            byte = rest[pos]
            pos += 1
            x |= (byte & 127) << shift
            if byte < 128:
                return x
            shift += 7
    name = {0: "zero"}
    for k, pin in enumerate(PRIMARY):
        name[k+1] = pin
    gates, inverted = [], set()

    def lit(x):
        var = x >> 1
        if not x & 1:
            return name[var]
        if var == 0:
            return "one"
        if var not in inverted:
            inverted.add(var)
            gates.append([f"i{var:04d}", "NOT", name[var]])
        return f"i{var:04d}"
    for j in range(a):
        lhs = 2*(i+1+j)
        r0 = lhs-delta()
        r1 = r0-delta()
        x, y = lit(r0), lit(r1)
        name[lhs >> 1] = f"g{lhs >> 1:04d}"
        gates.append([name[lhs >> 1], "AND", x, y])
    for k, x in enumerate(outs):
        gates.append([f"p{k}", "BUF", lit(x)])
    return gates


def optimize(gates, variant):
    if variant == "N":
        return [list(g) for g in gates]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/"in.blif").write_text(blif(gates))
        subprocess.run(["yosys-abc", "-c", f"read_blif in.blif; {SCRIPTS[variant]}; write_aiger out.aig"],
                       cwd=root, check=True, capture_output=True, timeout=120)
        return parse_aig((root/"out.aig").read_bytes())


# ---------- feasibility ----------
def split(groups, col):
    out = []
    for p, q in groups:
        for a, b in ((p & col, q & col), (p & ~col, q & ~col)):
            if a or b:
                out.append((a, b))
    return out


def separated(cols, p, q):
    groups = [(p, q)]
    for c in cols:
        groups = split(groups, c)
    return all(not (a and b) for a, b in groups)


def quadratic(cols, p, q):
    care = p | q
    basis = [care]+[c & care for c in cols]+[x & y & care for x, y in combinations(cols, 2)]
    pivots = {}
    for value in basis:
        while value:
            k = value.bit_length()-1
            if k not in pivots:
                pivots[k] = value
                break
            value ^= pivots[k]
    target = p
    while target:
        k = target.bit_length()-1
        if k not in pivots:
            return False
        target ^= pivots[k]
    return True


def anf_tables(n):
    monos = sorted(range(1 << n), key=lambda m: (bin(m).count("1"), m))
    tables = []
    for coeff in range(1 << (1 << n)):
        used = [m for j, m in enumerate(monos) if coeff >> j & 1]
        degree = max((bin(m).count("1") for m in used), default=0)
        tt = 0
        for cell in range(1 << n):
            if sum(cell & m == m for m in used) & 1:
                tt |= 1 << cell
        tables.append((degree, tt))
    return sorted(tables)


ANF = {n: anf_tables(n) for n in range(4)}


def degree(cols, p, q):
    n = len(cols)
    req1 = req0 = 0
    for cell in range(1 << n):
        lanes = ONE
        for k, c in enumerate(cols):
            lanes &= c if cell >> k & 1 else ~c
        if lanes & p:
            req1 |= 1 << cell
        if lanes & q:
            req0 |= 1 << cell
    assert not req1 & req0
    return next(d for d, tt in ANF[n] if not tt & req0 and not ~tt & req1)


def bit(raw, i):
    return raw[i >> 3] >> (i & 7) & 1


def supports(cols, p, q, size, budget):
    """All supports of exactly `size` signals separating p from q (hitting sets of opposite-label pairs)."""
    raws = [c.to_bytes(NIN >> 3, "little") for c in cols]
    found, seen = set(), set()

    def search(chosen, groups):
        conflict = [(a, b) for a, b in groups if a and b]
        if not conflict:
            found.add(tuple(sorted(chosen)))
            return
        if len(chosen) == size:
            return
        best = None
        for a, b in conflict[:4]:
            for i, j in ((a.bit_length()-1, b.bit_length()-1), ((a & -a).bit_length()-1, (b & -b).bit_length()-1)):
                d = [k for k, raw in enumerate(raws) if bit(raw, i) != bit(raw, j)]
                if best is None or len(d) < len(best):
                    best = d
        for k in best:
            key = tuple(sorted(chosen+[k]))
            if key in seen:
                continue
            seen.add(key)
            budget[0] -= 1
            if budget[0] < 0:
                raise OverflowError
            search(chosen+[k], split(conflict, cols[k]))
    search([], [(p, q)])
    return sorted(found)


def window(gates, i, source, limit=16):
    """Netlist-order rule of the campaign: site pins, then earlier gates in reverse file order."""
    def res(w):
        return source.get(w, w)
    name, _, *pins = gates[i]
    ranked = sorted(res(w) for w in pins)
    for out, op, *args in reversed(gates[:i]):
        if out in source:
            continue
        ranked.extend(sorted(res(w) for w in args))
        ranked.append(out)
    ranked.extend(PRIMARY)
    return list(dict.fromkeys(w for w in ranked if w not in ("zero", "one", name)))[:limit]


def structure(gates, source):
    """Undirected neighbours and fanouts, with inverters of AIG variants made transparent."""
    def res(w):
        return source.get(w, w)
    near, fanout, order = {}, {}, {w: k for k, w in enumerate(PRIMARY)}
    for name, op, *pins in gates:
        if name in source:
            continue
        order[name] = len(order)
        for w in {res(w) for w in pins} - {"zero", "one"}:
            near.setdefault(name, []).append(w)
            near.setdefault(w, []).append(name)
            fanout.setdefault(w, []).append(name)
    return near, fanout, order


def cone(fanout, site):
    seen, stack = {site}, [site]
    while stack:
        for w in fanout.get(stack.pop(), ()):
            if w not in seen:
                seen.add(w)
                stack.append(w)
    return seen


def nearest(near, order, site, illegal, limit=16):
    """Legal divisors by undirected structural distance from the site, ties by netlist position."""
    seen, layer, out = {site}, [site], []
    while layer and len(out) < limit:
        nxt = sorted({w for u in layer for w in near.get(u, ()) if w not in seen}, key=order.get)
        seen.update(nxt)
        out.extend(w for w in nxt if w not in illegal and w != "aux_inv" and not w.startswith("p"))
        layer = nxt
    return out[:limit]


def analyse(gates, restore, variant):
    base = simulate(gates)
    assert wrong(base)
    source = {}
    if variant != "N":
        source = {g[0]: g[2] for g in gates if g[1] == "NOT"}
    sites = []
    near, fanout, order = structure(gates, source)
    legal_names = [w for w in order if w != "aux_inv" and not w.startswith("p")]
    budget_hit = False
    for i, (name, op, *pins) in enumerate(gates):
        is_site = name != "aux_inv" and (variant == "N" or op == "AND" or name.startswith("p"))
        if is_site:
            p, q = forced(gates, base, i, 0), forced(gates, base, i, ONE)
            if not p & q:
                care = p | q
                rec = dict(sitio=name, salida=int(name.startswith("p")))
                illegal = cone(fanout, name)
                eligible = [w for w in legal_names if w not in illegal]
                for key, win in (("w", nearest(near, order, name, illegal)), ("o", window(gates, i, source))):
                    for k in (4, 8, 16):
                        cols = [base[w] for w in win[:k]]
                        rec[f"{key}{k}"] = int(separated(cols, p, q))
                        rec[f"{key}{k}q"] = int(rec[f"{key}{k}"] and quadratic(cols, p, q))
                # distinct eligible columns on the care set, up to complement
                uniq = {}
                for w in eligible:
                    c = base[w] & care
                    if c in (0, care):
                        continue
                    uniq.setdefault(min(c, c ^ care), w)
                names = list(uniq.values())
                cols = [base[w] for w in names]
                rec.update(card=None, grado=None, soporte=None, restauracion=None, n_soportes=0)
                budget = [BRANCH_CAP]
                try:
                    for size in range(4):
                        found = supports(cols, p, q, size, budget) if size else ([()] if not (p and q) else [])
                        if found:
                            graded = [(degree([cols[k] for k in s], p, q), s) for s in found]
                            best = min(d for d, _ in graded)
                            minimal = [s for d, s in graded if d == best]
                            def is_restore(s):
                                return bool(s) and all(base[names[k]] in restore for k in s)
                            rec.update(card=size, grado=best, soporte=[names[k] for k in minimal[0]],
                                       n_soportes=len(found),
                                       restauracion=int(all(is_restore(s) for s in found)),
                                       alguna_no_restauracion=int(any(not is_restore(s) for s in found)),
                                       ninguna_restauracion=int(not any(is_restore(s) for s in found)))
                            break
                except OverflowError:
                    rec["incompleto"] = 1
                    budget_hit = True
                sites.append(rec)
    return dict(nodos=sum(g[1] == "AND" for g in gates), puertas=len(gates), rectificables=sites, tope=int(budget_hit))


def mutant(row):
    lines = (BANK/"redes"/(row["red"]+".tsv")).read_text().splitlines()
    healthy = [l.split() for l in lines]
    i = int(row["indice"])
    assert lines[i] == row["original"]
    gates = healthy[:i]+[l.split() for l in row["sustitucion"].split(" | ")]+healthy[i+1:]
    hv = simulate(healthy)
    assert not wrong(hv)
    restore = set()
    for pin in row["original"].split()[2:]:
        restore |= {hv[pin], hv[pin] ^ ONE}
    return healthy, gates, restore


def bank():
    with (BANK/"manifiesto.csv").open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if r["ancho"] == "8"]


def run(args):
    row, variant = args
    dest = OUT/"casos"/f"{row['caso']}-{variant}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    _, gates, restore = mutant(row)
    reference = simulate(gates)
    net = optimize(gates, variant)
    v = simulate(net)
    assert all(v[f"p{k}"] == reference[f"p{k}"] for k in range(2*W)), (row["caso"], variant)
    record = dict(caso=row["caso"], variante=variant, familia=row["familia"], etapa=row["etapa"], red=row["red"],
                  sha_red=hashlib.sha256("".join(" ".join(g)+"\n" for g in net).encode()).hexdigest(),
                  **analyse(net, restore, variant))
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=1))
    tmp.replace(dest)
    return record


def calibrate():
    rows = bank()
    assert len(rows) == 120
    for red in sorted({r["red"] for r in rows}):
        healthy = [l.split() for l in (BANK/"redes"/(red+".tsv")).read_text().splitlines()]
        for variant in "SDR":
            assert not wrong(simulate(optimize(healthy, variant))), (red, variant)
    with (DATA/"oraculo-8b.csv").open(encoding="utf-8-sig", newline="") as f:
        oracle = {r["caso"]: r for r in csv.DictReader(f)}
    for row in rows:
        _, gates, _ = mutant(row)
        base = simulate(gates)
        index = {g[0]: i for i, g in enumerate(gates)}
        got = [0, 0, 0]
        for win in row["ventana"].split(" | "):
            site, *signals = win.split()
            p, q = forced(gates, base, index[site], 0), forced(gates, base, index[site], ONE)
            if p & q:
                continue
            cols = [base[w] for w in signals]
            sep = separated(cols, p, q)
            got = [1, got[1] | sep, got[2] | (sep and quadratic(cols, p, q))]
        want = [int(oracle[row["caso"]][k]) for k in ("supplied_site", "supplied_four_signals", "supplied_quadratic")]
        assert list(map(int, got)) == want, (row["caso"], got, want)
    print("CALIBRATION OK", len(rows))


if __name__ == "__main__":
    (OUT/"casos").mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "calibrar":
        calibrate()
    else:
        variants = sys.argv[2] if len(sys.argv) > 2 else "NSDR"
        jobs = [(r, v) for r in bank() for v in variants]
        if sys.argv[1] != "lote":
            jobs = [j for j in jobs if j[0]["caso"] == sys.argv[1]]
        with ProcessPoolExecutor(12) as pool:
            for rec in pool.map(run, jobs):
                rs = rec["rectificables"]
                print(rec["caso"], rec["variante"], rec["nodos"], len(rs),
                      min((s["card"] for s in rs if s["card"] is not None), default="-"), rec["tope"], flush=True)
