"""Audit the certificates not re-checked after the input-order ambiguity: AMulet2 ordering line in the
archived log, and SAT equivalence of each certified netlist against its healthy netlist (WSL)."""
import csv
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[2]/"datos"
OUT = DATA/"sexta-ronda"/"auditoria-certificados.csv"
ROWS = {"AND": "11 1", "OR": "1- 1\n-1 1", "XOR": "10 1\n01 1", "NOT": "0 1", "BUF": "1 1"}
ABC = "read_blif m.blif; strash; fraig; dsat"
LIMIT = 120


def body(gates, prefix, shared):
    def nm(w):
        return w if w in shared else prefix+w
    return [".names "+" ".join(nm(w) for w in pins)+f" {nm(name)}\n{ROWS[op]}" for name, op, *pins in gates]


def equivalent(healthy, candidate, width):
    primary = [f"{s}{k}" for s in "ab" for k in range(width)]
    shared = set(primary) | {"zero", "one"}
    out = [".model miter", ".inputs "+" ".join(primary), ".outputs bad", ".names zero", ".names one\n1"]
    out += body(healthy, "h_", shared)+body(candidate, "c_", shared)
    n = 2*width
    for k in range(n):
        out.append(f".names h_p{k} c_p{k} d{k}\n10 1\n01 1")
    out.append(".names "+" ".join(f"d{k}" for k in range(n))+" bad\n"+"\n".join("-"*k+"1"+"-"*(n-1-k)+" 1" for k in range(n)))
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/"m.blif").write_text("\n".join(out+[".end", ""]))
        try:
            log = subprocess.run(["yosys-abc", "-c", ABC], cwd=tmp, capture_output=True, text=True, timeout=LIMIT).stdout
        except subprocess.TimeoutExpired:
            return "indeterminado"
    return "equivalente" if "UNSATISFIABLE" in log else "NO_EQUIVALENTE" if "SATISFIABLE" in log else "indeterminado"


def order_line(text):
    m = re.search(r"assuming ordering as in (\S+)", text or "")
    return m.group(1) if m else "sin_linea"


def gates_of(raw):
    return [l.split() for l in raw.decode().splitlines()]


def job(args):
    group, arch, healthy_path, width = args
    healthy = [l.split() for l in healthy_path.read_text().splitlines()]
    rows = []
    with tarfile.open(arch) as tar:
        names = tar.getnames()

        def read(n):
            return tar.extractfile(n).read() if n in names else None
        if "patch.tsv" in names:        # ABC archives hold only certified patches
            rows.append(dict(grupo=group, caso=arch.name[:-7], politica="abc",
                             orden=order_line((read("proof/amulet.log") or b"").decode(errors="replace")),
                             sat=equivalent(healthy, gates_of(read("patch.tsv")), width)))
        else:
            for n in names:
                if n.endswith("/resultado_interno.json"):
                    info = json.loads(read(n))
                    if info.get("estado") != "certificado":
                        continue
                    folder = n.rsplit("/", 1)[0]
                    k = info["propuestas"]
                    log = read(f"{folder}/prueba_{k}/amulet.log") or b""
                    rows.append(dict(grupo=group, caso=arch.name[:-7], politica=folder.rsplit("/", 1)[-1],
                                     orden=order_line(log.decode(errors="replace")),
                                     sat=equivalent(healthy, gates_of(read(f"{folder}/propuesta_{k}.tsv")), width)))
    return rows


def jobs():
    bank = DATA/"campana-principal"/"redes"
    for sub in ("agotados16-s8", "agotados16-s16"):
        for arch in sorted((DATA/"controles-sitios"/sub).glob("*.tar.gz")):
            yield sub, arch, bank/("_".join(arch.name.split("_")[:2])+".tsv"), 16
    for sub in ("abc-eco", "abc-eco-divisores"):
        for arch in sorted((DATA/sub).glob("*.tar.gz")):
            red = "_".join(arch.name.split("_")[:2])
            yield sub, arch, bank/(red+".tsv"), int(red.split("_")[1])
    ext = DATA/"extension-32b"
    for arch in sorted(ext.glob("*.tar.gz")):
        yield "extension-32b", arch, ext/(arch.name.split("_")[0]+".tsv"), 32


if __name__ == "__main__":
    todo = list(jobs())
    if len(sys.argv) > 1:
        todo = [t for t in todo if t[0] == sys.argv[1]][:int(sys.argv[2])]
    with ProcessPoolExecutor(8) as pool:
        rows = [r for block in pool.map(job, todo) for r in block]
    if len(sys.argv) == 1:
        with OUT.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    for k, v in sorted(Counter((r["grupo"], r["orden"], r["sat"]) for r in rows).items()):
        print(k, v)
