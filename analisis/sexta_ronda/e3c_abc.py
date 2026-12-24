"""E3c: Berkeley ABC runeco on the public defects with the E3 protocol (same sites, legal set, 20 s, SAT acceptance)."""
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
sys.path.insert(0, str(HERE))
from e2_techo import PRIMARY, PUBLIC, W
from e3_publico import BUDGET, Limit, equivalence, scalar

DATA = HERE.parents[1]/"datos"
OUT = DATA/"sexta-ronda"/"e3c"
RC = (DATA/"abc-eco"/"abc.rc")
OUTS = [f"p{k}" for k in range(2*W)]


def structural(gates, target=None):
    names = {"zero": "1'b0", "one": "1'b1", target: "t_0"}
    wires = [names.get(g[0], g[0]) for g in gates if g[0] not in OUTS]
    lines = ["module top("+",".join(PRIMARY+OUTS)+");", "input "+",".join(PRIMARY)+";",
             "output "+",".join(OUTS)+";", "wire "+",".join(wires)+";"]
    for n, op, *args in gates:
        if n != target:
            lines.append(op.lower()+" ("+",".join([n]+[names.get(w, w) for w in args])+");")
    return "\n".join(lines+["endmodule", ""])


def inline(patch, site, signals, gates):
    """Same patch reader as analisis/abc_eco.py (adapter 6)."""
    declared = re.search(r"^\s*input\s*([^;]*);", patch, re.M)
    used = {s.strip() for s in declared[1].split(",") if s.strip()} if declared else set()
    assert used <= set(signals)
    names = {k: k for k in used}
    names.update({"1'b0": "zero", "1'b1": "one"})
    logic = []
    for op, args in re.findall(r"^\s*(\w+)\s*\(([^)]*)\)\s*;", patch, re.M):
        out, *pins = [s.strip() for s in args.split(",")]
        ins = [names[s] for s in pins]
        dest = site if out == "t_0" else "abc_"+out
        positive = {"nand": "and", "nor": "or", "xnor": "xor"}.get(op, op)
        if positive not in {"buf", "not", "and", "or", "xor"}:
            raise ValueError(f"Unsupported ABC primitive: {op}")
        while len(ins) > 2:
            tmp = "abc_chain_"+str(len(logic))
            logic.append([tmp, positive.upper(), *ins[:2]])
            ins = [tmp]+ins[2:]
        result = dest if positive == op else "abc_before_not_"+str(len(logic))
        logic.append([result, positive.upper(), *ins])
        if result != dest:
            logic.append([dest, "NOT", result])
        names[out] = dest
    if names.get("t_0") != site:
        raise ValueError("patch does not drive the target")
    return [g for original in gates for g in (logic if original[0] == site else [original])], sorted(used)


def repair(case, healthy, net, sites):
    gates = [l.split() for l in net.splitlines()]
    begin = time.monotonic()
    deadline = begin+BUDGET
    attempts, outcome = [], "sin_parche"
    with tempfile.TemporaryDirectory() as tmp:
        try:
            for idx, site in enumerate(sites):
                signals = list(PRIMARY)
                for name, *_ in gates:
                    if name == site:
                        break
                    if name != "aux_inv" and not name.startswith("p"):
                        signals.append(name)
                d = Path(tmp)/str(idx)
                d.mkdir()
                (d/"abc.rc").write_bytes(RC.read_bytes())
                (d/"G.v").write_text(structural(healthy))
                (d/"F.v").write_text(structural(gates, site))
                (d/"weights.txt").write_text("".join(f"{w} 1\n" for w in signals))
                try:
                    answer = subprocess.run(["yosys-abc", "-c", "runeco F.v G.v weights.txt"], cwd=d, capture_output=True,
                                            text=True, timeout=max(.01, deadline-time.monotonic()))
                except subprocess.TimeoutExpired:
                    raise Limit
                event = dict(sitio=site, señales=len(signals), codigo=answer.returncode)
                attempts.append(event)
                if not (d/"patch.v").exists():
                    event["respuesta"] = "sin_eco" if "ECO does not exist." in answer.stdout else "no_clasificado"
                    event["log"] = (answer.stdout+answer.stderr)[-300:]
                    if event["respuesta"] == "no_clasificado":
                        outcome = "sin_parche_no_clasificado"
                    continue
                patch = (d/"patch.v").read_text()
                candidate, used = inline(patch, site, signals, gates)
                event.update(respuesta="parche", soporte=used, parche=patch)
                miss = equivalence(healthy, candidate, d, deadline)
                if miss is None:
                    event["sha256"] = hashlib.sha256("".join(" ".join(g)+"\n" for g in candidate).encode()).hexdigest()
                    outcome = "verificado_por_referencia"
                    break
                assert scalar(candidate, *miss) != miss[0]*miss[1]
                event["contraejemplo"] = miss
                outcome = "candidato_refutado"
        except Limit:
            outcome = "tiempo_agotado"
    wall = time.monotonic()-begin
    if wall > BUDGET:
        outcome = "tiempo_agotado"
    return dict(case=case, outcome=outcome, wall=round(wall, 3), attempts=attempts)


def jobs():
    for path in sorted((DATA/"sexta-ronda"/"e3b"/"casos").glob("*.json")):
        c = json.loads(path.read_text())
        yield "confirmatorio", c["caso"], DATA/"sexta-ronda"/"e3b"/"redes"/c["diseno"]/"sana.tsv", c["mutante"], c["sitios"]
    for arch in sorted(PUBLIC.glob("*/*.tar.gz")):
        case = arch.name[:-7]
        with tarfile.open(arch) as tar:
            net = tar.extractfile(f"{case}/mutante.tsv").read().decode()
            sites = [l.split()[0] for l in tar.extractfile(f"{case}/candidatos.tsv").read().decode().splitlines()]
        yield "e3", case, arch.parent/"sana.tsv", net, sites


def run(job):
    group, case, healthy, net, sites = job
    dest = OUT/"corridas"/(case+".json")
    if dest.exists():
        return json.loads(dest.read_text())
    rec = dict(grupo=group, **repair(case, [l.split() for l in healthy.read_text().splitlines()], net, sites))
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


if __name__ == "__main__":
    (OUT/"corridas").mkdir(parents=True, exist_ok=True)
    todo = list(jobs())
    if sys.argv[1] == "prueba":
        g, case, healthy, net, sites = next(j for j in todo if j[1] == sys.argv[2])
        r = repair(case, [l.split() for l in healthy.read_text().splitlines()], net, sites)
        print(json.dumps(r, indent=1, ensure_ascii=False)[:1500])
    else:
        assert len(todo) == 120
        with ProcessPoolExecutor(6) as pool:
            for r in pool.map(run, todo):
                print(r["grupo"], r["case"], r["outcome"], r["wall"], [a["respuesta"] for a in r["attempts"]], flush=True)
