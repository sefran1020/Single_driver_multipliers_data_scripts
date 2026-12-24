"""Replay archived Julia proposal rounds on one pinned Linux CPU, without live verification."""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from busqueda_soporte_ampliado import HERE, OUT, POLICIES, worker_files, control


def panel(rows):
    cases = [r["caso"] for r in rows if r["ancho"] == "8"]
    assert len(set(cases)) == len(cases) == 120
    return sorted(cases, key=lambda name: hashlib.sha256(("local-replay-v1/"+name).encode()).digest())


def inputs(base, case, limit, archive_dir=None):
    dest = base / f"{case}-{limit}"
    dest.mkdir()
    with tarfile.open((archive_dir or OUT / str(limit)) / (case+".tar.gz")) as archive:
        def read(name):
            return archive.extractfile(case+"/"+name).read()
        for name in ("mutante.tsv","candidatos.tsv"):
            (dest/name).write_bytes(read(name))
        for policy in POLICIES:
            trace = read(policy+"/traza.tsv").splitlines(keepends=True)[1:]
            (dest/(policy+".trace")).write_bytes(b"".join(trace))
            examples = json.loads(read(policy+"/ejemplos.json"))
            receipt = json.loads(read(policy+".json"))
            hashes = []
            for j, ex in enumerate(examples, 1):
                found = j < len(examples) or receipt["estado"] == "certificado"
                patch = read(f"{policy}/propuesta_{j}.tsv") if found else None
                hashes.append(f"{ex['a']} {ex['b']} {hashlib.sha256(patch).hexdigest() if found else '-'}")
            (dest/(policy+".txt")).write_text("\n".join(hashes))
    return dest


def main():
    count_ops = sys.argv[1:] == ["--operaciones"]
    original = sys.argv[1:] == ["--cuatro"]
    output = control.DATA/"comparacion-biblioteca" if original else OUT
    selected = panel(control.checked_bank())
    instrument = json.loads((control.BANK/"instrumento.json").read_text())
    for rel, digest in instrument["fuentes"].items():
        assert control.sha(HERE.parent/rel) == digest
    os.sched_setaffinity(0, {2})
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        src = worker_files(base) / "reparar.jl"
        if original:
            shutil.copyfile(HERE/"campana/reparar.jl",src)
            shutil.copyfile(HERE/"piloto_16b/sintesis.jl",base/"piloto_16b/sintesis.jl")
        code = src.read_text().split("function main()")[0]
        # Time solve through candidate classification or the next-column decision,
        # before trace output and patch export. Forced-site visits bypass this loop.
        for marker in ('                println(trace,"$(length(examples))\\t$point\\t$active\\tpropuesta',
                       '            println(trace,"$(length(examples))\\t$point\\t$active\\t$kind'):
            assert code.count(marker) == 1
            indent = marker[:len(marker)-len(marker.lstrip())]
            code = code.replace(marker,indent+"times[2] += (time_ns()-t)/1e9\n"+marker)
        if count_ops:
            solver = base / "piloto_16b/sintesis.jl"
            source = solver.read_text()
            marker = "            b,r,w = pivots[pivot]"
            assert source.count(marker) == 1
            solver.write_text("const OPS = zeros(Int,5)\n"+source.replace(marker,"            OPS[2] += 1\n"+marker))
            for old,new in (
                ("coeff,w = solve", "OPS[1] += 1\n            coeff,w = solve"),
                ("diff = foldl", "OPS[3] += 1\n            OPS[4] += length(w)\n            diff = foldl"),
                ("filter!(j->isodd(diff", "OPS[5] += length(available)\n                filter!(j->isodd(diff")):
                assert code.count(old) == 1
                code = code.replace(old,new)
        src.write_text(code)
        jobs = []
        for i, case in enumerate(selected):
            for limit in ((4,) if original else (8,16) if i%2==0 else (16,8)):
                dest = inputs(base, case, limit,output if original else None)
                jobs.append(f"{case} {limit} {dest}")
        (base/"jobs").write_text("\n".join(jobs))
        julia = shutil.which("julia") or Path.home()/".juliaup/bin/julia"
        subprocess.run([julia,"--startup-file=no","--threads=1",HERE/"replay_local.jl",
                        src,base/"jobs",base/"mediciones.csv",base/"patch.tsv","8", "counts" if count_ops else "time"],check=True)
        shutil.copyfile(base/"mediciones.csv",output/("operaciones.csv" if count_ops else "replay-local.csv"))


if __name__ == "__main__":
    main()
