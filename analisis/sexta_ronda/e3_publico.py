"""E3: pilot selector/enumeration on the public RevSCA defects with the expanded signal set.
Second-level acceptance: ABC SAT equivalence against the RevSCA-validated healthy netlist (WSL)."""
import hashlib
import json
import re
import select
import subprocess
import sys
import tarfile
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from e2_techo import PRIMARY, PUBLIC, W, blif_body, lanes, outputs, packed, run_net

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1]/"datos"
OUT = DATA/"sexta-ronda"/"e3"
JULIA = Path.home()/".juliaup/bin/julia"
SELECTOR = HERE.parent/"piloto_selector"/"selector.jl"
BUDGET = 20
ABC = "read_blif m.blif; strash; fraig; dsat; write_cex cex.txt"


class Limit(Exception):
    pass


class Worker:
    def __init__(self):
        self.proc = subprocess.Popen([JULIA, "--startup-file=no", "--threads=1", SELECTOR],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"mutante.tsv").write_text("p0 BUF a0\np1 BUF zero\n")
            (root/"candidatos.tsv").write_text("p0 a0 b0\n")
            for pol in ("enumeracion", "selector"):
                assert self.exchange(f"OPEN\t{root}\t{pol}\t{root}\t1") == "READY"
                for a, b in ((1, 0), (1, 1), (0, 1)):
                    assert self.exchange(f"{a}\t{b}").startswith("patch")

    def exchange(self, line, deadline=None):
        self.proc.stdin.write(line+"\n")
        self.proc.stdin.flush()
        if deadline is not None:
            ready, _, _ = select.select([self.proc.stdout], [], [], max(0, deadline-time.monotonic()))
            if not ready:
                raise Limit
        answer = self.proc.stdout.readline().rstrip("\r\n")
        if not answer:
            raise RuntimeError(f"Julia exited {self.proc.poll()}")
        return answer

    def stop(self):
        self.proc.kill()
        self.proc.wait()


def windows(gates, sites):
    lines = []
    for site in sites:
        wires = list(PRIMARY)
        for name, *_ in gates:
            if name == site:
                break
            if name != "aux_inv" and not name.startswith("p"):
                wires.append(name)
        lines.append(" ".join([site]+wires))
    return "\n".join(lines)+"\n"


def scalar(gates, a, b):
    return outputs(run_net(gates, packed([(a, b)]), 1), 1)[0]


def equivalence(healthy, candidate, root, deadline):
    shared = set(PRIMARY) | {"zero", "one"}
    out = [".model miter", ".inputs "+" ".join(PRIMARY), ".outputs bad", ".names zero", ".names one\n1"]
    out += blif_body(healthy, "h_", shared=shared)+blif_body(candidate, "c_", shared=shared)
    for k in range(2*W):
        out.append(f".names h_p{k} c_p{k} d{k}\n10 1\n01 1")
    out.append(".names "+" ".join(f"d{k}" for k in range(2*W))+" bad\n"
               + "\n".join("-"*k+"1"+"-"*(2*W-1-k)+" 1" for k in range(2*W)))
    (root/"m.blif").write_text("\n".join(out+[".end", ""]))
    cex = root/"cex.txt"
    cex.unlink(missing_ok=True)
    try:
        proc = subprocess.run(["yosys-abc", "-c", ABC], cwd=root, capture_output=True, text=True,
                              timeout=max(.05, deadline-time.monotonic()))
    except subprocess.TimeoutExpired:
        raise Limit
    log = proc.stdout+proc.stderr
    if "UNSATISFIABLE" in log:
        return None
    assert "SATISFIABLE" in log, log[-300:]
    bits = re.sub(r"[^01]", "", cex.read_text())
    assert len(bits) == 2*W
    return sum(int(bits[k]) << k for k in range(W)), sum(int(bits[W+k]) << k for k in range(W))


def arm(worker, case, healthy, net, sites, initial, policy):
    gates = [l.split() for l in net.splitlines()]
    screen = lanes("e3/"+case)
    vectors = packed(screen)
    good = [a*b for a, b in screen]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/"mutante.tsv").write_text(net)
        (root/"candidatos.tsv").write_text(windows(gates, sites))
        patch = root/"propuesta.tsv"
        begin = time.monotonic()
        deadline = begin+BUDGET
        examples, trace = [initial], []
        try:
            assert worker.exchange(f"OPEN\t{root}\t{policy}\t{root}\t{W}", deadline) == "READY"
            while True:
                answer = worker.exchange("\t".join(map(str, examples[-1])), deadline).split("\t")
                event = dict(entrada=examples[-1], ajustes=int(answer[1]), respuesta=answer[0])
                trace.append(event)
                if answer[0] == "exhausted":
                    outcome = "busqueda_agotada"
                    break
                event.update(sitio=answer[2], soporte=answer[3].split(",") if answer[3] else [])
                candidate = [l.split() for l in patch.read_text().splitlines()]
                assert all(scalar(candidate, a, b) == a*b for a, b in examples)
                got = outputs(run_net(candidate, vectors, (1 << len(screen))-1), len(screen))
                miss = next((pair for pair, x, y in zip(screen, got, good) if x != y), None)
                event["motor"] = "simulacion"
                if miss is None:
                    event["motor"] = "ABC"
                    miss = equivalence(healthy, candidate, root, deadline)
                    if miss is None:
                        event["sha256"] = hashlib.sha256(patch.read_bytes()).hexdigest()
                        outcome = "verificado_por_referencia"
                        break
                assert scalar(candidate, *miss) != miss[0]*miss[1] and miss not in examples
                event["contraejemplo"] = miss
                examples.append(miss)
        except Limit:
            outcome = "tiempo_agotado"
        wall = time.monotonic()-begin
        if wall > BUDGET:
            outcome = "tiempo_agotado"
        final = patch.read_text() if outcome == "verificado_por_referencia" else None
    return dict(case=case, policy=policy, outcome=outcome, wall=round(wall, 3), proposals=sum(e["respuesta"] == "patch" for e in trace),
                trace=trace, señales=len(windows(gates, sites).splitlines()[0].split())-1), final


def run(job):
    idx, arch = job
    case = arch.name[:-7]
    dest = OUT/"corridas"/(case+".json")
    if dest.exists():
        return json.loads(dest.read_text())
    healthy = [l.split() for l in (arch.parent/"sana.tsv").read_text().splitlines()]
    with tarfile.open(arch) as tar:
        net = tar.extractfile(f"{case}/mutante.tsv").read().decode()
        sites = [l.split()[0] for l in tar.extractfile(f"{case}/candidatos.tsv").read().decode().splitlines()]
        first = json.load(tar.extractfile(f"{case}/inicial.json"))
    initial = (first["a"], first["b"])
    assert scalar([l.split() for l in net.splitlines()], *initial) != initial[0]*initial[1]
    order = ["selector", "enumeracion"] if idx % 2 == 0 else ["enumeracion", "selector"]
    records = {}
    for policy in order:
        worker = Worker()
        try:
            records[policy], final = arm(worker, case, healthy, net, sites, initial, policy)
        finally:
            worker.stop()
        if final:
            (OUT/"corridas"/f"{case}-{policy}.tsv").write_text(final)
    rec = dict(case=case, order=order, sites=sites, **records)
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


def controls():
    """Healthy vs healthy must be equivalent; each archived mutant must be refuted with a replayed witness."""
    for arch in sorted(PUBLIC.glob("*/*-1.tar.gz")):
        case = arch.name[:-7]
        healthy = [l.split() for l in (arch.parent/"sana.tsv").read_text().splitlines()]
        with tarfile.open(arch) as tar:
            bad = [l.split() for l in tar.extractfile(f"{case}/mutante.tsv").read().decode().splitlines()]
        with tempfile.TemporaryDirectory() as tmp:
            assert equivalence(healthy, healthy, Path(tmp), time.monotonic()+120) is None
            a, b = equivalence(healthy, bad, Path(tmp), time.monotonic()+120)
            assert scalar(bad, a, b) != a*b
        print("control", case, "ok", flush=True)


if __name__ == "__main__":
    (OUT/"corridas").mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "controles":
        controls()
    else:
        jobs = list(enumerate(sorted(PUBLIC.glob("*/*.tar.gz"))))
        with ProcessPoolExecutor(6) as pool:
            for r in pool.map(run, jobs):
                print(r["case"], {p: (r[p]["outcome"], r[p]["wall"], r[p]["proposals"], r[p]["señales"],
                                      r[p]["trace"][-1].get("sitio"), r[p]["trace"][-1].get("soporte")) for p in ("selector", "enumeracion")}, flush=True)
