"""Serial crossover of fresh and persistent workers through the full repair loop."""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from comparacion_biblioteca import HERE,OUT,bank,control
from verificador import Oracle,formal,product,read,sha


def start(source):
    julia=shutil.which("julia") or Path.home()/".juliaup/bin/julia"
    return subprocess.Popen([julia,"--startup-file=no","--threads=1",HERE/"servicio_local.jl",source,"-","-","-","8"],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)


def exchange(proc,line):
    proc.stdin.write(line+"\n")
    proc.stdin.flush()
    answer=proc.stdout.readline().strip()
    if not answer:
        raise RuntimeError(f"Julia exit {proc.poll()}")
    return answer


def close(proc):
    proc.stdin.close()
    assert proc.wait(timeout=15)==0


def measure(root,row,policy,source,worker):
    healthy,net,windows,initial=control.build(row)
    control.stage(root,net,windows,initial)
    work=root/policy
    work.mkdir()
    begin=time.monotonic()
    deadline=begin+60
    proc=worker or start(source)
    try:
        oracle=Oracle(read(healthy),8)
        assert exchange(proc,"\t".join(["OPEN",str(root),policy,str(work)]))=="READY"
        initialization=time.monotonic()-begin
        examples=[(initial["a"],initial["b"])]
        local=compiled=checking=0
        digest=""
        while time.monotonic()<deadline:
            a,b=examples[-1]
            answer,elapsed,jit=exchange(proc,f"{a}\t{b}").split("\t")
            local+=float(elapsed)
            compiled+=float(jit)
            if answer=="exhausted":
                outcome="busqueda_agotada"
                break
            assert answer=="patch"
            patch=work/f"propuesta_{len(examples)}.tsv"
            t=time.monotonic()
            gates=read(patch)
            assert all(product(gates,a,b,8)==a*b for a,b in examples)
            verdict=oracle.witness(gates)
            if verdict is None:
                verdict=formal(patch,work/f"prueba_{len(examples)}",deadline,8)
            checking+=time.monotonic()-t
            outcome=verdict["estado"]
            if outcome=="certificado":
                digest=sha(patch)
                assert digest==verdict["sha256"]
                break
            if outcome=="tiempo_agotado":
                break
            assert outcome=="contraejemplo"
            new=(verdict["a"],verdict["b"])
            assert new not in examples
            examples.append(new)
        else:
            outcome="tiempo_agotado"
        wall=time.monotonic()-begin
        if wall>60:
            outcome="tiempo_agotado"
        return dict(caso=row["caso"],politica=policy,estado=outcome,pared_s=wall,
                    inicializacion_s=initialization,local_s=local,compilacion_anidada_s=compiled,
                    comprobacion_s=checking,ejemplos=json.dumps(examples),parche=digest)
    finally:
        if worker is None:
            close(proc)


def main():
    os.sched_setaffinity(0,{2})
    ordered=sorted((r for r in bank() if r["ancho"]=="8"),
                   key=lambda r:hashlib.sha256(("aspa-service-1/"+r["caso"]).encode()).digest())
    strata={}
    for r in ordered:
        strata.setdefault((r["red"],r["familia"]),r)
    panel=list(strata.values())
    training=next(r for r in ordered if r not in panel)
    assert len(panel)==8
    results=[]
    with tempfile.TemporaryDirectory() as temp:
        base=Path(temp)
        src=base/"campana"
        src.mkdir()
        (base/"piloto_16b").mkdir()
        shutil.copyfile(HERE/"piloto_16b/sintesis.jl",base/"piloto_16b/sintesis.jl")
        code=(HERE/"campana/reparar.jl").read_text().split("function main()")[0]
        source=src/"reparar.jl"
        source.write_text(code)
        before=time.monotonic()
        service=start(source)
        try:
            for p in ("guiada","fija"):
                measure(base/("training-"+p),training,p,source,service)
            (OUT/"calentamiento-servicio.json").write_text(json.dumps(dict(caso=training["caso"],segundos=time.monotonic()-before)))
            for i,r in enumerate(panel):
                for j,p in enumerate(("guiada","fija") if i%2==0 else ("fija","guiada")):
                    for rep in range(2):
                        modes=("nuevo","persistente") if (rep+i+j)%2==0 else ("persistente","nuevo")
                        for pos,mode in enumerate(modes,1):
                            obs=measure(base/str(len(results)),r,p,source,service if mode=="persistente" else None)
                            results.append(dict(modo=mode,orden=rep+1,posicion=pos,**obs))
        finally:
            close(service)
    with (OUT/"procesos.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
    print("Fresh/persistent service:",len(results),"runs.")


if __name__=="__main__":
    main()
