"""Proceso individual supervisado desde Linux."""
import json
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"piloto_16b"))
from verificador import Oracle, formal, product, read, sha
SECONDS=60


def save(path,data):
    path.write_text(json.dumps(data,indent=2)+"\n")


def repair(root,policy,oracle,initial,width):
    work = root/policy
    work.mkdir()
    start = time.monotonic()
    deadline = start+SECONDS
    check_time = solve_time = 0.
    examples = []
    state = "indeterminado"
    patch_hash = ""
    julia = shutil.which("julia") or str(Path.home()/".juliaup/bin/julia")
    args = [julia,"--startup-file=no","--threads=1",str(HERE/"reparar.jl"),
            str(root/"mutante.tsv"),str(root/"candidatos.tsv"),policy,str(work),str(width)]
    reply = queue.Queue()
    with (work/"julia.log").open("w") as err:
        proc = subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True)
        def reader():
            for line in proc.stdout:
                reply.put(line.strip())
            reply.put("EOF")
        thread = threading.Thread(target=reader,daemon=True)
        thread.start()
        try:
            example = initial
            while time.monotonic()<deadline:
                if (example["a"],example["b"]) in [(e["a"],e["b"]) for e in examples]:
                    raise ValueError("Contraejemplo ya usado")
                examples.append(example)
                save(work/"ejemplos.json",examples)
                t = time.monotonic()
                proc.stdin.write(f"{example['a']} {example['b']}\n")
                proc.stdin.flush()
                try:
                    response = reply.get(timeout=max(.001,deadline-time.monotonic()))
                except queue.Empty:
                    state = "tiempo_agotado"
                    break
                solve_time += time.monotonic()-t
                if response=="agotada":
                    state = "busqueda_agotada"
                    break
                if response!="propuesta":
                    raise RuntimeError(f"Respuesta de Julia: {response}, ver {work}")
                j = len(examples)
                net = work/f"propuesta_{j}.tsv"
                t = time.monotonic()
                gates = read(net)
                if any(product(gates,e["a"],e["b"],width) != e["producto"] for e in examples):
                    raise ValueError("La propuesta contradice una restricción acumulada")
                verdict = oracle.witness(gates)
                if verdict is None:
                    verdict = formal(net,work/f"prueba_{j}",deadline,width)
                check_time += time.monotonic()-t
                save(work/f"veredicto_{j}.json",dict(red=sha(net),**verdict))
                if time.monotonic()>deadline:
                    state="tiempo_agotado"
                    break
                if verdict["estado"]=="contraejemplo":
                    example = dict(propuesta=j,**verdict)
                    continue
                state=verdict["estado"]
                if state=="certificado":
                    patch_hash=sha(net)
                break
            else:
                state="tiempo_agotado"
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            thread.join(timeout=1)
    return dict(caso=root.name,politica=policy,estado=state,ejemplos=len(examples),
                propuestas=len(list(work.glob("propuesta_*.tsv"))),segundos=round(time.monotonic()-start,3),
                espera_julia_s=round(solve_time,3),verificar_s=round(check_time,3),parche_sha256=patch_hash)



if __name__=="__main__":
    root,policy,healthy,width=sys.argv[1:]
    root=Path(root)
    width=int(width)
    oracle=Oracle(read(Path(healthy)),width)
    initial=json.loads((root/"inicial.json").read_text())
    row=repair(root,policy,oracle,initial,width)
    save(root/policy/"resultado_interno.json",row)

