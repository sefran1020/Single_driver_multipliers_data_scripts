"""E4: public sixteen-bit defects optimized after injection: rectifiable-node scan (simulation, then SAT)
and the three searches at the nodes found. WSL."""
import csv
import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e3_publico
import e3c_abc
from e2_techo import LANES, ONE, PRIMARY, PUBLIC, W, lanes, miter, packed, run_net, step

DATA = HERE.parents[1]/"datos"
BASE = DATA/"sexta-ronda"
OUT = BASE/"e4"
OK = "verificado_por_referencia"
SCRIPTS = {"D": "strash; dc2",
           "R": "strash; balance; rewrite; refactor; balance; rewrite; rewrite -z; balance; refactor -z; rewrite -z; balance"}
MAXSAT = 12
ABCSAT = "read_blif m.blif; strash; fraig; dsat; write_cex cex.txt"


def blif(gates):
    rows = {"AND": "11 1", "OR": "1- 1\n-1 1", "XOR": "10 1\n01 1", "NOT": "0 1", "BUF": "1 1"}
    out = [".model top", ".inputs "+" ".join(PRIMARY), ".outputs "+" ".join(f"p{k}" for k in range(2*W)),
           ".names zero", ".names one\n1"]
    for name, op, *pins in gates:
        out.append(".names "+" ".join(pins)+" "+name+"\n"+rows[op])
    return "\n".join(out+[".end", ""])


def parse_aig(raw):
    head, rest = raw.split(b"\n", 1)
    _, m, i, l, o, a = head.split()
    i, l, o, a = map(int, (i, l, o, a))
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
            gates.append([f"i{var:05d}", "NOT", name[var]])
        return f"i{var:05d}"
    for j in range(a):
        lhs = 2*(i+1+j)
        r0 = lhs-delta()
        r1 = r0-delta()
        x, y = lit(r0), lit(r1)
        name[lhs >> 1] = f"g{lhs >> 1:05d}"
        gates.append([name[lhs >> 1], "AND", x, y])
    for k, x in enumerate(outs):
        gates.append([f"p{k}", "BUF", lit(x)])
    return gates


def optimize(gates, variant):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/"in.blif").write_text(blif(gates))
        subprocess.run(["yosys-abc", "-c", f"read_blif in.blif; {SCRIPTS[variant]}; write_aiger out.aig"],
                       cwd=root, check=True, capture_output=True, timeout=300)
        return parse_aig((root/"out.aig").read_bytes())


def cases():
    orig = {}
    for f in (BASE/"e3b"/"extracciones.csv", DATA/"redes-publicas"/"extracciones.csv"):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            if r.get("caso"):
                orig[r["caso"]] = r["original"].split()[2:]
    for path in sorted((BASE/"e3b"/"casos").glob("*.json")):
        c = json.loads(path.read_text())
        yield "confirmatorio", c["caso"], BASE/"e3b"/"redes"/c["diseno"]/"sana.tsv", c["mutante"], tuple(c["inicial"]), orig[c["caso"]]
    for arch in sorted(PUBLIC.glob("*/*.tar.gz")):
        case = arch.name[:-7]
        with tarfile.open(arch) as tar:
            net = tar.extractfile(f"{case}/mutante.tsv").read().decode()
            first = json.load(tar.extractfile(f"{case}/inicial.json"))
        yield "exploratorio", case, arch.parent/"sana.tsv", net, (first["a"], first["b"]), orig[case]


def run(job):
    (group, case, hpath, net, initial, pins), variant = job
    dest = OUT/"casos"/f"{case}-{variant}.json"
    if dest.exists():
        return json.loads(dest.read_text())
    healthy = [l.split() for l in hpath.read_text().splitlines()]
    faulty = [l.split() for l in net.splitlines()]
    opt = optimize(faulty, variant)
    pairs = lanes("e4/"+case)
    pairs[0] = initial
    base = packed(pairs)
    good = run_net(healthy, base, ONE)
    target = [good[f"p{k}"] for k in range(2*W)]
    ref = run_net(faulty, base, ONE)
    v = run_net(opt, base, ONE)
    assert all(v[f"p{k}"] == ref[f"p{k}"] for k in range(2*W)), (case, variant)
    restore = set()
    for pin in pins:
        restore |= {good[pin], good[pin] ^ ONE}
    rec = dict(caso=case, grupo=group, variante=variant, nodos=sum(g[1] == "AND" for g in opt))
    # simulation scan of every AND node
    survivors = []
    for i, (name, op, *_) in enumerate(opt):
        if op != "AND":
            continue
        both = ONE
        for value in (0, ONE):
            w = dict(v)
            w[name] = value
            for n2, op2, *p2 in opt[i+1:]:
                w[n2] = step(w, op2, p2, ONE)
            diff = 0
            for k in range(2*W):
                diff |= w[f"p{k}"] ^ target[k]
            both &= diff
            if not both:
                break
        if not both:
            survivors.append(name)
    rec["supervivientes"] = len(survivors)
    confirmed, undecided = [], 0
    for name in survivors[:MAXSAT]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"m.blif").write_text(miter(healthy, opt, name))
            try:
                proc = subprocess.run(["yosys-abc", "-c", ABCSAT], cwd=root, capture_output=True, text=True, timeout=60)
                log = proc.stdout+proc.stderr
                if "UNSATISFIABLE" in log:
                    confirmed.append(name)
                elif "SATISFIABLE" not in log:
                    undecided += 1
            except subprocess.TimeoutExpired:
                undecided += 1
        if len(confirmed) == 3:
            break
    rec.update(rectificables=confirmed, indeterminados=undecided)
    text = "".join(" ".join(g)+"\n" for g in opt)
    rec["sha_red"] = hashlib.sha256(text.encode()).hexdigest()
    if confirmed:
        e3_publico.BUDGET = e3c_abc.BUDGET = 20
        order = sorted(("selector", "enumeracion", "abc"), key=lambda m: hashlib.sha256(f"e4/{case}/{variant}/{m}".encode()).digest())
        for method in order:
            if method == "abc":
                r = e3c_abc.repair(case, healthy, text, confirmed)
                last = r["attempts"][-1] if r["attempts"] else {}
                out = dict(outcome=r["outcome"], wall=r["wall"])
            else:
                worker = e3_publico.Worker()
                try:
                    r, _ = e3_publico.arm(worker, case, healthy, text, confirmed, initial, method)
                finally:
                    worker.stop()
                last = r["trace"][-1]
                out = dict(outcome=r["outcome"], wall=r["wall"], proposals=r["proposals"])
            if out["outcome"] == OK:
                support = last.get("soporte", [])
                out.update(sitio=last.get("sitio"), soporte=support,
                           restauracion=int(bool(support) and all(v[s] in restore for s in support)))
            rec[method] = out
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


if __name__ == "__main__":
    (OUT/"casos").mkdir(parents=True, exist_ok=True)
    jobs = [(c, v) for c in cases() for v in "DR"]
    if sys.argv[1] != "lote":
        jobs = [j for j in jobs if j[0][1] == sys.argv[1]]
    else:
        assert len(jobs) == 240
    with ProcessPoolExecutor(6) as pool:
        for r in pool.map(run, jobs):
            print(r["caso"], r["variante"], r["nodos"], r["supervivientes"], len(r["rectificables"]), r["indeterminados"],
                  {m: r[m]["outcome"] for m in ("selector", "enumeracion", "abc") if m in r}, flush=True)
