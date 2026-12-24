"""E3b: confirmatory extension of E3 on the remaining 16-bit unsigned RevSCA-2.0 designs (WSL)."""
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
OUT = HERE.parents[1]/"datos"/"sexta-ronda"/"e3b"
ARCH = ("AR-BL", "AR-CK", "AR-RC", "BD-KS", "CT-BK", "OS-CU", "OS-RL", "WT-CL", "WT-CS")
DESIGNS = [f"16bit-{pp}-{a}" for pp in ("BP", "SP") for a in ARCH]


def prepare():
    from redes_publicas import BASE, identify
    from defectos_publicos import mutations
    (OUT/"redes").mkdir(parents=True, exist_ok=True)
    (OUT/"casos").mkdir(exist_ok=True)
    rows, manifest = [], []
    with tempfile.TemporaryDirectory() as tmp:
        program = Path(tmp)/"revsca"
        raw = urllib.request.urlopen(BASE.split("Benchmarks/")[0]+"revsca", timeout=60).read()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == "c58f47d071c45302e5911568e25d7006c3d4768e"
        program.write_bytes(raw)
        program.chmod(0o700)
        for design in DESIGNS:
            root = OUT/"redes"/design
            root.mkdir(exist_ok=True)
            binary = urllib.request.urlopen(BASE+design+".aig", timeout=60).read()
            info = dict(diseno=design, sha256_aig=hashlib.sha256(binary).hexdigest())
            try:
                gates, order = identify(binary)
            except ValueError as error:
                manifest.append(dict(info, admitido=0, motivo=str(error)))
                continue
            folder = Path(tmp)/design
            folder.mkdir()
            (folder/"source.aig").write_bytes(binary)
            try:
                proc = subprocess.run([str(program), "source.aig", "result.txt", "-u"], cwd=folder,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
                log = proc.stdout+((folder/"result.txt").read_bytes() if (folder/"result.txt").exists() else b"")
            except subprocess.TimeoutExpired:
                log = b"timeout 120 s"
            (root/"revsca.log").write_bytes(log)
            if "The multiplier is correct!" not in log.decode(errors="replace").splitlines():
                manifest.append(dict(info, admitido=0, motivo="RevSCA no verifico la red sana en 120 s"))
                continue
            (root/"sana.tsv").write_text("".join(" ".join(g)+"\n" for g in gates))
            n = 0
            for row, job in mutations(design, gates):
                rows.append(row)
                if job is None:
                    continue
                case, net, windows, initial = job
                rec = dict(caso=case, diseno=design, familia=row["familia"], punto=row["sitio"], mutante=net.decode(),
                           sitios=[l.split()[0] for l in windows.decode().splitlines()], inicial=[initial["a"], initial["b"]])
                (OUT/"casos"/(case+".json")).write_text(json.dumps(rec))
                n += 1
            manifest.append(dict(info, admitido=1, defectos=n, puertas=len(gates), **order))
            print(design, n, flush=True)
    (OUT/"manifiesto.json").write_text(json.dumps(manifest, indent=1)+"\n")
    with (OUT/"extracciones.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(sum(m["admitido"] for m in manifest), "designs,", sum(m.get("defectos", 0) for m in manifest), "defects")


def run(job):
    from e3_publico import Worker, arm, scalar
    idx, path = job
    case = path.stem
    dest = OUT/"corridas"/(case+".json")
    if dest.exists():
        return json.loads(dest.read_text())
    c = json.loads(path.read_text())
    healthy = [l.split() for l in (OUT/"redes"/c["diseno"]/"sana.tsv").read_text().splitlines()]
    initial = tuple(c["inicial"])
    assert scalar([l.split() for l in c["mutante"].splitlines()], *initial) != initial[0]*initial[1]
    order = ["selector", "enumeracion"] if idx % 2 == 0 else ["enumeracion", "selector"]
    records = {}
    for policy in order:
        worker = Worker()
        try:
            records[policy], final = arm(worker, case, healthy, c["mutante"], c["sitios"], initial, policy)
        finally:
            worker.stop()
        if final:
            (OUT/"corridas"/f"{case}-{policy}.tsv").write_text(final)
    rec = dict(case=case, design=c["diseno"], family=c["familia"], order=order, sites=c["sitios"], **records)
    dest.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


if __name__ == "__main__":
    if sys.argv[1] == "preparar":
        prepare()
    else:
        lock = json.loads((OUT.parent/"cierre-previo.json").read_text())["e3b"]["sha256"]
        for rel, digest in lock.items():
            assert hashlib.sha256((HERE.parents[1]/rel).read_bytes()).hexdigest() == digest, rel
        (OUT/"corridas").mkdir(exist_ok=True)
        jobs = list(enumerate(sorted((OUT/"casos").glob("*.json"))))
        with ProcessPoolExecutor(6) as pool:
            for r in pool.map(run, jobs):
                print(r["case"], {p: (r[p]["outcome"], r[p]["wall"]) for p in ("selector", "enumeracion")}, flush=True)
