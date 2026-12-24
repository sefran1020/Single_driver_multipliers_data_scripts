"""Ejecutar con el Python de .venv y una carpeta de salida nueva."""
import csv
import hashlib
import json
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

import psutil
from banco import generate, draw_cases
from verificar import check

HERE = Path(__file__).resolve().parent
SEED = 20261202
SECONDS = 60
MEMORY = 2 * 1024**3
POLICIES = ["fija", "guiada", "pares", "soporte_fijo"]


def write_net(path, gates):
    path.write_text("".join(" ".join(g) + "\n" for g in gates), encoding="ascii")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute(net, suspects, policy, dest):
    dest.mkdir()
    args = ["julia", "--startup-file=no", "--threads=1", str(HERE/"reparar.jl"),
            str(net), ",".join(suspects), policy, sys.executable, str(dest)]
    begin = time.monotonic()
    peak = 0
    status = None
    with (dest/"salida.txt").open("w") as log, subprocess.Popen(
            args, stdout=log, stderr=subprocess.STDOUT) as proc:
        root = psutil.Process(proc.pid)
        while proc.poll() is None:
            try:
                family = [root] + root.children(recursive=True)
            except psutil.NoSuchProcess:
                break
            rss = 0
            for member in family:
                try:
                    rss += member.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            peak = max(peak, rss)
            if time.monotonic() - begin >= SECONDS or rss > MEMORY:
                status = "tiempo_agotado" if rss <= MEMORY else "memoria_agotada"
                for member in reversed(family):
                    try:
                        member.kill()
                    except psutil.NoSuchProcess:
                        pass
                break
            time.sleep(.05)
        code = proc.wait()
    elapsed = time.monotonic() - begin
    lines = (dest/"salida.txt").read_text(errors="replace").splitlines()
    last = lines[-1] if lines else ""
    if status is None and elapsed > SECONDS:
        status = "tiempo_agotado"
    if status is None:
        status = last if code == 0 and last in ("certificado","busqueda_agotada",
                                                "discrepancia_comprobador") else "error_herramienta"
    return status, round(elapsed,3), peak


def main(dest):
    dest.mkdir(parents=True, exist_ok=False)
    versions = dict(python=sys.version, platform=platform.platform(), psutil=psutil.__version__,
                    julia=subprocess.check_output(["julia","--version"],text=True).strip(),
                    semilla=SEED, segundos=SECONDS, memoria_bytes_muestreada=MEMORY,
                    scripts={p.name:digest(p) for p in HERE.iterdir() if p.suffix in (".py",".jl")})
    (dest/"entorno.json").write_text(json.dumps(versions, indent=2))
    rng = random.Random(SEED)
    with (dest/"manifiesto.csv").open("w", newline="") as mf, (dest/"corridas.csv").open("w", newline="") as rf:
        manifest, runs = csv.writer(mf), csv.writer(rf)
        manifest.writerow(["caso","sana_sha256","mutante_sha256","punto_inyectado","original","sustituta",
                           "sospechosos","errores_de_65536","a","b"])
        runs.writerow(["caso","politica","estado","segundos","rss_pico_muestreado_bytes","parche_sha256"])
        for j, arch in enumerate(("filas","wallace")):
            gates, stages = generate(arch)
            healthy = dest/f"{arch}.tsv"
            write_net(healthy,gates)
            assert check(healthy)[0] == 0
            for stage,bad,i,suspects in draw_cases(gates,stages,SEED+j):
                case = f"{arch}_8_{stage}"
                folder = dest/case
                folder.mkdir()
                net = folder/"mutante.tsv"
                write_net(net,bad)
                count,a,b = check(net)
                manifest.writerow([case,digest(healthy),digest(net),gates[i][0],gates[i][1],bad[i][1],
                                   " ".join(suspects),count,a,b])
                mf.flush()
                if not count:
                    continue
                for policy in rng.sample(POLICIES,len(POLICIES)):
                    work = folder/policy
                    status,elapsed,rss = execute(net,suspects,policy,work)
                    patch = work/"parche.tsv"
                    runs.writerow([case,policy,status,elapsed,rss,digest(patch) if patch.exists() else ""])
                    rf.flush()
                    print(case,policy,status,elapsed,flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
