"""E2: single-node rectifiability ceiling at the supplied sites, 16 bit (simulation witness, else ABC SAT)."""
import csv
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1]/"datos"
BANK = DATA/"campana-principal"
PUBLIC = DATA/"redes-publicas"
OUT = DATA/"sexta-ronda"/"e2"
W = 16
LANES = 4096
ONE = (1 << LANES)-1
PRIMARY = [f"{s}{k}" for s in "ab" for k in range(W)]
LIMIT = 60


def lanes(case):
    pairs = []
    for i in range(LANES):
        d = hashlib.sha256(f"e2/{case}/{i}".encode()).digest()
        pairs.append((int.from_bytes(d[:2], "little"), int.from_bytes(d[2:4], "little")))
    return pairs


def step(v, op, pins, one):
    x = v[pins[0]]
    if op == "NOT":
        return x ^ one
    if op == "BUF":
        return x
    y = v[pins[1]]
    return x & y if op == "AND" else x | y if op == "OR" else x ^ y


def run_net(gates, v, one, site=None, value=0):
    v = dict(v)
    for name, op, *pins in gates:
        v[name] = value if name == site else step(v, op, pins, one)
    return v


def packed(pairs):
    v = {"zero": 0, "one": (1 << len(pairs))-1}
    for k in range(W):
        v[f"a{k}"] = sum(((a >> k) & 1) << i for i, (a, b) in enumerate(pairs))
        v[f"b{k}"] = sum(((b >> k) & 1) << i for i, (a, b) in enumerate(pairs))
    return v


def outputs(v, n):
    return [sum(((v[f"p{k}"] >> i) & 1) << k for k in range(2*W)) for i in range(n)]


def blif_body(gates, prefix, site=None, value=None, shared=()):
    rows = {"AND": "11 1", "OR": "1- 1\n-1 1", "XOR": "10 1\n01 1", "NOT": "0 1", "BUF": "1 1"}
    def nm(w):
        return w if w in shared else prefix+w
    out = []
    for name, op, *pins in gates:
        if name == site:
            out.append(f".names {nm(name)}"+("\n1" if value else ""))
        else:
            out.append(".names "+" ".join(nm(w) for w in pins)+f" {nm(name)}\n{rows[op]}")
    return out


def miter(healthy, faulty, site):
    shared = set(PRIMARY) | {"zero", "one"}
    out = [".model miter", ".inputs "+" ".join(PRIMARY), ".outputs bad", ".names zero", ".names one\n1"]
    out += blif_body(healthy, "h_", shared=shared)
    for tag, value in (("f0_", 0), ("f1_", 1)):
        out += blif_body(faulty, tag, site, value, shared)
        for k in range(2*W):
            out.append(f".names h_p{k} {tag}p{k} {tag}d{k}\n10 1\n01 1")
        out.append(".names "+" ".join(f"{tag}d{k}" for k in range(2*W))+f" {tag}bad\n"
                   + "\n".join("-"*k+"1"+"-"*(2*W-1-k)+" 1" for k in range(2*W)))
    out.append(".names f0_bad f1_bad bad\n11 1")
    return "\n".join(out+[".end", ""])


def query(healthy, faulty, site, case):
    pairs = lanes(case)
    base = packed(pairs)
    good = run_net(healthy, base, ONE)
    bad = []
    for value in (0, ONE):
        v = run_net(faulty, base, ONE, site, value)
        diff = 0
        for k in range(2*W):
            diff |= v[f"p{k}"] ^ good[f"p{k}"]
        bad.append(diff)
    both = bad[0] & bad[1]
    if both:
        a, b = pairs[(both & -both).bit_length()-1]
        one = packed([(a, b)])
        for value in (0, 1):
            assert outputs(run_net(faulty, one, 1, site, value), 1)[0] != a*b
        return dict(estado="no_rectificable", motor="simulacion", a=a, b=b)
    begin = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/"m.blif").write_text(miter(healthy, faulty, site))
        try:
            proc = subprocess.run(["yosys-abc", "-c", ABC], cwd=root, capture_output=True, text=True, timeout=LIMIT)
        except subprocess.TimeoutExpired:
            return dict(estado="indeterminado", motor="ABC", segundos=LIMIT)
        log = proc.stdout+proc.stderr
        seconds = round(time.monotonic()-begin, 3)
        if "UNSATISFIABLE" in log or "Networks are equivalent" in log:
            return dict(estado="rectificable", motor="ABC", segundos=seconds)
        if "SATISFIABLE" in log or "NOT EQUIVALENT" in log.upper():
            cex = root/"cex.txt"
            bits = re.sub(r"[^01]", "", cex.read_text()) if cex.exists() else ""
            rec = dict(estado="no_rectificable", motor="ABC", segundos=seconds)
            if len(bits) == 2*W:
                a = sum(int(bits[k]) << k for k in range(W))
                b = sum(int(bits[W+k]) << k for k in range(W))
                one = packed([(a, b)])
                assert all(outputs(run_net(faulty, one, 1, site, value), 1)[0] != a*b for value in (0, 1)), (case, site)
                rec.update(a=a, b=b)
            else:
                rec["estado"] = "sat_sin_testigo"
            return rec
        return dict(estado="indeterminado", motor="ABC", segundos=seconds, log=log[-400:])


ABC = "read_blif m.blif; strash; fraig; dsat; write_cex cex.txt"


def cases():
    with (BANK/"manifiesto.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["ancho"] != "16":
                continue
            healthy = [l.split() for l in (BANK/"redes"/(r["red"]+".tsv")).read_text().splitlines()]
            i = int(r["indice"])
            faulty = healthy[:i]+[l.split() for l in r["sustitucion"].split(" | ")]+healthy[i+1:]
            yield dict(caso=r["caso"], grupo="campana", familia=r["familia"], punto=r["punto"]), healthy, faulty, r["sospechosos"].split()
    for arch in sorted(PUBLIC.glob("*/*.tar.gz")):
        case = arch.name[:-7]
        healthy = [l.split() for l in (arch.parent/"sana.tsv").read_text().splitlines()]
        with tarfile.open(arch) as tar:
            faulty = [l.split() for l in tar.extractfile(f"{case}/mutante.tsv").read().decode().splitlines()]
            sites = [l.split()[0] for l in tar.extractfile(f"{case}/candidatos.tsv").read().decode().splitlines()]
        changed = [f[0] for h, f in zip(healthy, faulty) if h != f]
        yield dict(caso=case, grupo="publico", familia=case.split("-")[-2], punto=changed[0]), healthy, faulty, sites


def run(job):
    meta, healthy, faulty, sites = job
    dest = OUT/"casos"/(meta["caso"]+".json")
    if dest.exists() and json.loads(dest.read_text()).get("abc") == ABC:
        return json.loads(dest.read_text())
    rec = dict(meta, abc=ABC, sitios=[dict(sitio=s, **query(healthy, faulty, s, meta["caso"])) for s in sites])
    dest.write_text(json.dumps(rec, indent=1))
    return rec


if __name__ == "__main__":
    (OUT/"casos").mkdir(parents=True, exist_ok=True)
    jobs = list(cases())
    if sys.argv[1] != "lote":
        jobs = [j for j in jobs if j[0]["caso"] in sys.argv[1:]]
    with ProcessPoolExecutor(8) as pool:
        for rec in pool.map(run, jobs):
            print(rec["caso"], rec["punto"], [(s["sitio"], s["estado"], s["motor"], s.get("segundos")) for s in rec["sitios"]], flush=True)
