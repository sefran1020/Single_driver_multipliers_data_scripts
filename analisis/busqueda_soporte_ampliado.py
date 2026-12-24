"""Run the frozen eight-bit cohort with larger quadratic windows (Linux)."""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "campana"))
import control
from oraculo_8b import simulate, truth_column

OUT = control.DATA / "busqueda-soporte-ampliado"
POLICIES = ("guiada", "fija")


def worker_files(base):
    # Derive from the frozen sources; change only mask representations.
    campaign = base / "campana"
    pilot = base / "piloto_16b"
    campaign.mkdir()
    pilot.mkdir()
    for filename in ("corrida.py", "verificador.py"):
        shutil.copy(HERE / "campana" / filename, campaign)
    (pilot / "exportar.py").symlink_to(HERE / "piloto_16b/exportar.py")
    for rel, edits in {
        "campana/reparar.jl": [
            ("Int[],Bool[],Int[]", "Int[],Bool[],BigInt[]"),
            ("sum(Int(pattern", "sum(BigInt(pattern"),
            ("active = 3", "active = big(3)"),
            ("active |= (1<<", "active |= (big(1)<<")],
        "piloto_16b/sintesis.jl": [
            ("Tuple{Int,Bool,UInt64}", "Tuple{BigInt,Bool,BigInt}"),
            ("UInt64(1)", "big(1)"), ("solution = 0", "solution = big(0)"),
            ("solution |= 1 <<", "solution |= big(1) <<")]
    }.items():
        source = (HERE / rel).read_text()
        for old, new in edits:
            assert source.count(old) == 1, old
            source = source.replace(old, new)
        (base / rel).write_text(source)
    julia = shutil.which("julia") or Path.home()/".juliaup/bin/julia"
    subprocess.run([julia, "--startup-file=no", "-e",
                    'include(ARGS[1]); x=big(1)<<136; @assert solve([x],[true],x)[1]==x; '
                    'cols=[big(1)<<k for k in 0:69]; push!(cols,cols[end]); '
                    '@assert solve(cols,[falses(70);true],(big(1)<<70)-1)[2]==[70,71]',
                    str(pilot / "sintesis.jl")], check=True)
    return campaign


def run_block(args):
    cpu, jobs, campaign = args
    os.sched_setaffinity(0, {cpu})
    control.HERE = campaign
    for row, limit, windows in jobs:
        case = row["caso"]
        target = OUT / str(limit) / (case + ".tar.gz")
        if target.exists():
            continue
        healthy, net, original, initial = control.build(row)
        lines = original.decode().splitlines()
        assert [line.split()[0] for line in lines] == [w["sitio"] for w in windows]
        for line, w in zip(lines, windows):
            assert line.split()[1:] == w["senales"].split()[:4]
        window = "".join(f"{w['sitio']} {w['senales']}\n" for w in windows).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / case
            control.stage(root, net, window, initial)
            for policy in row["orden"].split():
                if policy in POLICIES:
                    result = control.supervise(root, policy, healthy, 8)
                    if result["estado"] in ("error_herramienta", "indeterminado"):
                        raise RuntimeError((case, policy, (root/(policy+".log")).read_text(),
                                            (root/policy/"julia.log").read_text()))
            part = target.with_suffix(".part")
            with tarfile.open(part, "w:gz", compresslevel=1) as archive:
                archive.add(root, arcname=case)
            part.replace(target)


def main():
    rows = [r for r in control.checked_bank() if r["ancho"] == "8"]
    instrument = json.loads((control.BANK / "instrumento.json").read_text())
    for rel, digest in instrument["fuentes"].items():
        assert control.sha(HERE.parent / rel) == digest, rel
    with (control.DATA/"soporte-ampliado.csv").open() as f:
        reference = list(csv.DictReader(f))
    jobs = []
    for i, row in enumerate(rows):
        for limit in ((8,16) if i%2==0 else (16,8)):
            windows = [w for w in reference if w["caso"] == row["caso"] and int(w["limite"]) == limit]
            jobs.append((row, limit, windows))
    assert len(jobs) == 240
    for limit in (8,16):
        (OUT / str(limit)).mkdir(exist_ok=True, parents=True)
    cpus = (0,2,4,6,8,10)
    if sys.argv[1:] == ["--resumir"]:
        summarize(jobs)
        return
    with tempfile.TemporaryDirectory() as tmp:
        campaign = worker_files(Path(tmp))
        with ProcessPoolExecutor(len(cpus)) as pool:
            list(pool.map(run_block, [(cpu, jobs[i::len(cpus)], campaign) for i,cpu in enumerate(cpus)]))
    summarize(jobs)


def summarize(jobs):
    results = []
    inputs = {"zero": 0, "one": (1 << 65536) - 1}
    for k in range(8):
        for side, shift in (("a", 8), ("b", 0)):
            inputs[f"{side}{k}"] = truth_column((i >> (shift+k)) & 1 for i in range(65536))
    target = [truth_column(((i >> 8) * (i & 255) >> k) & 1 for i in range(65536)) for k in range(16)]
    checked = set()
    for row, limit, windows in jobs:
        case = row["caso"]
        with tarfile.open(OUT / str(limit) / (case+".tar.gz")) as archive:
            stored = archive.extractfile(case+"/candidatos.tsv").read().decode().splitlines()
            assert stored == [w["sitio"]+" "+w["senales"] for w in windows]
            for policy in POLICIES:
                r = json.load(archive.extractfile(f"{case}/{policy}.json"))
                assert r["estado"] in ("certificado","busqueda_agotada","tiempo_agotado","memoria_agotada")
                feasible = any(w["coef"] != "" for w in windows)
                assert feasible or r["estado"] != "certificado"
                prefix = f"{case}/{policy}/"
                if r["estado"] == "certificado":
                    detail = json.load(archive.extractfile(prefix+"resultado_interno.json"))
                    j = detail["propuestas"]
                    verdict = json.load(archive.extractfile(prefix+f"veredicto_{j}.json"))
                    patch = archive.extractfile(prefix+f"propuesta_{j}.tsv").read()
                    assert verdict["motor"] == "AMulet2+Pacheck2"
                    assert verdict["estado"] == "certificado"
                    assert hashlib.sha256(patch).hexdigest() == r["parche_sha256"] == verdict["sha256"]
                    if verdict["sha256"] not in checked:
                        gates = [line.split() for line in patch.decode().splitlines()]
                        wires = simulate(gates, inputs, None, None)
                        assert all(wires[f"p{k}"] == expected for k, expected in enumerate(target))
                        checked.add(verdict["sha256"])
                member = prefix+"traza.tsv"
                trace = archive.extractfile(member).read().splitlines() if member in archive.getnames() else []
                if r["estado"] in ("certificado", "busqueda_agotada"):
                    assert trace
                results.append(dict(limite=limit, factible=int(feasible), visitas=max(0,len(trace)-1),
                                    propuestas=sum(n.startswith(prefix+"propuesta_") for n in archive.getnames()), **r))
    with (OUT/"corridas.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main()
