"""Registro previo, generación de casos nuevos y ejecución aislada de la tanda."""
import csv
import json
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "piloto"
sys.path.insert(0, str(BASE))
from banco import generate
from ejecutar import write_net, digest, POLICIES, SECONDS, MEMORY
from verificar import check
import psutil

SEED = 20261203
FAMILIES = ("sustitucion", "atasco", "inversion", "reconexion")


def save_csv(path, records):
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)


def mutate(gates, i, family, rng):
    name, op, x, y = gates[i]
    if family == "sustitucion":
        replacement = [(name, {"AND":"OR", "OR":"XOR", "XOR":"AND"}[op], x, y)]
    elif family == "atasco":
        replacement = [(name, "BUF", rng.choice(("zero","one")))]
    elif family == "inversion":
        replacement = [("aux_inv", op, x, y), (name, "NOT", "aux_inv")]
    else:
        prior = [g[0] for g in gates[max(0,i-8):i]]
        prior += [f"{p}{k}" for p in ("a","b") for k in range(8)]
        substitute = rng.choice([w for w in prior if w not in (x,y)])
        pins = [x,y]
        pins[rng.randrange(2)] = substitute
        replacement = [(name,op,*pins)]
    return gates[:i]+replacement+gates[i+1:]


def candidates(bad, suspects):
    # La ventana observa solo la red recibida. Se excluye el nodo auxiliar
    # que materializa la inversión. Nunca se ofrece su valor como señal.
    previous = []
    for out,op,*pins in bad:
        if out == "aux_inv":
            helper_pins = pins
            continue
        if "aux_inv" in pins:
            pins = helper_pins
        if out in suspects:
            ranked = list(sorted(pins))
            for wire, other_pins in reversed(previous):
                ranked.extend(sorted(other_pins))
                ranked.append(wire)
            ranked.extend(f"{p}{k}" for p in ("a","b") for k in range(8))
            allowed = dict.fromkeys(w for w in ranked if w not in ("zero","one"))
            yield out, *list(allowed)[:4]
        previous.append((out,pins))


def prepare(dest):
    rng = random.Random(SEED)
    first = HERE.parents[1]/"datos/piloto-8b/manifiesto.csv"
    with first.open() as source:
        old = list(csv.DictReader(source))
    seen = {row["mutante_sha256"] for row in old}
    records = []
    for arch in ("filas","wallace"):
        gates,stages = generate(arch)
        healthy = dest/f"{arch}.tsv"
        write_net(healthy,gates)
        assert check(healthy) == (0,0,0)
        used = {row["punto_inyectado"] for row in old if row["caso"].startswith(arch+"_")}
        for stage in ("producto","reduccion","final"):
            for family in FAMILIES:
                pool = [i for i,(name,op,*pins) in enumerate(gates)
                        if stages.get(name)==stage and name not in used
                        and "zero" not in pins and len(set(pins)) == 2]
                i = rng.choice(pool)
                used.add(gates[i][0])
                case = f"{arch}_8_{stage}_{family}"
                folder = dest/case
                folder.mkdir()
                net = folder/"mutante.tsv"
                bad = mutate(gates,i,family,rng)
                write_net(net,bad)
                fingerprint = digest(net)
                assert fingerprint not in seen
                seen.add(fingerprint)
                start = max(0, min(i-rng.randrange(3),len(gates)-3))
                suspects = [g[0] for g in gates[start:start+3]]
                window = folder/"candidatos.tsv"
                write_net(window,candidates(bad,suspects))
                count,a,b = check(net)
                records.append(dict(caso=case,red=arch,etapa=stage,familia=family,
                    sana_sha256=digest(healthy),mutante_sha256=fingerprint,punto_inyectado=gates[i][0],
                    candidatos_sha256=digest(window),errores=count,a=a,b=b,
                    orden=" ".join(rng.sample(POLICIES,4))))
    save_csv(dest/"manifiesto.csv",records)
    return records


def run(net, window, policy, work):
    work.mkdir()
    cmd = ["julia","--startup-file=no","--threads=1",str(HERE/"reparar.jl"),
           str(net),str(window),policy,sys.executable,str(work)]
    start = time.perf_counter()
    peak = 0
    state = None
    with (work/"salida.txt").open("w") as log, subprocess.Popen(cmd, stdout=log,stderr=log) as proc:
        root = psutil.Process(proc.pid)
        while proc.poll() is None:
            try:
                tree = [root]+root.children(recursive=True)
            except psutil.NoSuchProcess:
                break
            memory = 0
            for task in tree:
                try:
                    memory += task.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            peak = max(peak,memory)
            if time.perf_counter()-start >= SECONDS or memory > MEMORY:
                state = "memoria_agotada" if memory > MEMORY else "tiempo_agotado"
                for task in reversed(tree):
                    try:
                        task.kill()
                    except psutil.NoSuchProcess:
                        pass
                break
            time.sleep(.05)
        code = proc.wait()
    elapsed = time.perf_counter()-start
    if not state:
        lines = (work/"salida.txt").read_text(errors="replace").splitlines()
        valid = ("certificado","busqueda_agotada","discrepancia_comprobador")
        state = lines[-1] if code == 0 and lines and lines[-1] in valid else "error_herramienta"
        if elapsed > SECONDS:
            state = "tiempo_agotado"
    patch = work/"parche.tsv"
    return dict(estado=state,segundos=round(elapsed,4),rss_bytes=peak,
                parche_sha256=digest(patch) if patch.exists() else "")


def main(dest):
    dest.mkdir(parents=True,exist_ok=False)
    sources = [HERE/"ampliar.py", HERE/"reparar.jl", BASE/"banco.py", BASE/"ejecutar.py", BASE/"verificar.py"]
    config = dict(semilla=SEED, bits=8, segundos=SECONDS, rss_bytes=MEMORY,
                  python=sys.version, sistema=platform.platform(), psutil=psutil.__version__,
                  julia=subprocess.check_output(["julia","--version"],text=True).strip(),
                  fuentes={str(p.relative_to(HERE.parent)):digest(p) for p in sources})
    (dest/"entorno.json").write_text(json.dumps(config,indent=2))
    records = prepare(dest)
    with (dest/"corridas.csv").open("w",newline="") as out:
        writer = csv.DictWriter(out,fieldnames="caso politica estado segundos rss_bytes parche_sha256".split())
        writer.writeheader()
        for case in records:
            if not case["errores"]:
                continue
            folder = dest/case["caso"]
            for policy in case["orden"].split():
                result = run(folder/"mutante.tsv",folder/"candidatos.tsv",policy,folder/policy)
                writer.writerow(dict(caso=case["caso"],politica=policy,**result))
                out.flush()
                print(case["caso"],policy,result["estado"],flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
