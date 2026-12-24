"""Auditoría del manifiesto y ejecución de un caso dentro del presupuesto común."""
import argparse
import csv
import hashlib
import json
import os
import platform
import signal
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import psutil
from congelar import HERE, DATA, candidates, csvrows, encoded, fingerprint, prior, save, scalar, sha

BANK=DATA/"campana-principal"


def checked_bank():
    closure=json.loads((BANK/"cierre.json").read_text())
    for rel,digest in closure["huellas"].items():
        assert sha(BANK/rel)==digest, rel
    for rel,digest in closure["fuentes"].items():
        assert sha(HERE.parents[1]/rel)==digest,rel
    return csvrows(BANK/"manifiesto.csv")


def build(row):
    healthy=BANK/"redes"/(row["red"]+".tsv")
    gates=[tuple(l.split()) for l in healthy.read_text().splitlines()]
    i=int(row["indice"])
    replacement=[tuple(l.split()) for l in row["sustitucion"].split(" | ")]
    assert gates[i]==tuple(row["original"].split()) and gates[i][0]==row["punto"]
    assert replacement[-1][0]==row["punto"]
    bad=gates[:i]+replacement+gates[i+1:]
    window=list(candidates(bad,row["sospechosos"].split()))
    net,win=encoded(bad),encoded(window)
    assert fingerprint(net)==row["sha_mutante"] and fingerprint(win)==row["sha_ventana"]
    assert " | ".join(" ".join(g) for g in window)==row["ventana"]
    a,b=int(row["a"]),int(row["b"])
    expected=scalar(bad,int(row["ancho"]),a,b)
    assert a*b==int(row["producto"]) and expected==int(row["salida_mutante"]) and expected!=a*b
    return healthy,net,win,dict(propuesta=0,a=a,b=b,producto=a*b,salida=expected)


def audit(rows):
    excluded,seen=prior()
    draws=csvrows(BANK/"extracciones.csv")
    assert [x["caso"] for x in draws if x["estado"]=="confirmado"]==[r["caso"] for r in rows]
    for r in rows:
        assert r["punto"] not in excluded[int(r["ancho"]),r["red"].split("_")[0]]
        assert r["sha_mutante"] not in seen
        seen.add(r["sha_mutante"])
        assert set(r["orden"].split())=={"fija","guiada","pares","soporte_fijo"}
        build(r)
    print(f"{len(rows)} testigos y ventanas reproducidos; {len(draws)} extracciones.")


def supervise(root,policy,healthy,width,seconds=60,memory=2**31,interval=.05):
    if platform.system()!="Linux":
        raise RuntimeError("Ejecutar todo el árbol de procesos en Linux para medir la memoria conjunta")
    args=[sys.executable,str(HERE/"corrida.py"),str(root),policy,str(healthy),str(width)]
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",JULIA_NUM_THREADS="1")
    begin=time.monotonic()
    peak=samples=0
    state=None
    with (root/(policy+".log")).open("w") as log, subprocess.Popen(args,start_new_session=True,env=env,
            stdout=log,stderr=subprocess.STDOUT) as child:
        group=psutil.Process(child.pid)
        try:
            while child.poll() is None:
                try:
                    family=[group]+group.children(recursive=True)
                except psutil.NoSuchProcess:
                    break
                rss=0
                for task in family:
                    try:
                        rss+=task.memory_info().rss
                    except psutil.NoSuchProcess:
                        pass
                peak=max(peak,rss)
                samples+=1
                if rss>memory or time.monotonic()-begin>=seconds:
                    state="memoria_agotada" if rss>memory else "tiempo_agotado"
                    break
                time.sleep(interval)
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL)
            code=child.wait()
    elapsed=time.monotonic()-begin
    if state is None and elapsed>seconds:
        state="tiempo_agotado"
    result=root/policy/"resultado_interno.json"
    detail=json.loads(result.read_text()) if result.exists() and code==0 else {}
    state=state or detail.get("estado","error_herramienta")
    assert state in ("certificado","busqueda_agotada","tiempo_agotado","memoria_agotada","error_herramienta","indeterminado")
    if state=="certificado":
        patch=root/policy/("propuesta_"+str(detail["propuestas"])+".tsv")
        assert sha(patch)==detail["parche_sha256"]
    official=dict(caso=root.name,politica=policy,estado=state,segundos=round(elapsed,3),
                  rss_pico_muestreado_bytes=peak,muestras=samples,codigo_salida=code,
                  parche_sha256=detail.get("parche_sha256","") if state=="certificado" else "")
    save(root/(policy+".json"),official)
    return official


def stage(root,net,window,initial):
    root.mkdir(parents=True,exist_ok=False)
    (root/"mutante.tsv").write_bytes(net)
    (root/"candidatos.tsv").write_bytes(window)
    save(root/"inicial.json",initial)


def controls(dest):
    for width,bank,key in [(8,"piloto-ampliado-8b","filas_8_producto_sustitucion"),
                            (16,"piloto-cegis-16b","wallace_final_sustitucion")]:
        src=DATA/bank/key
        healthy=DATA/bank/(key.split("_")[0]+".tsv")
        if width==8:
            r=next(row for row in csvrows(src.parent/"manifiesto.csv") if row["caso"]==key)
            a,b=int(r["a"]),int(r["b"])
            gates=[l.split() for l in (src/"mutante.tsv").read_text().splitlines()]
            initial=dict(propuesta=0,a=a,b=b,producto=a*b,salida=scalar(gates,8,a,b))
        else:
            initial=dict(propuesta=0,**json.loads((src/"control_inicial.json").read_text()))
        work=dest/key
        stage(work,(src/"mutante.tsv").read_bytes(),(src/"candidatos.tsv").read_bytes(),initial)
        for policy in ("fija","guiada","pares","soporte_fijo"):
            row=supervise(work,policy,healthy,width)
            print(width,policy,row["estado"],row["rss_pico_muestreado_bytes"],flush=True)
            assert row["estado"]==("busqueda_agotada" if policy=="soporte_fijo" else "certificado")
            assert row["muestras"]>0 and row["rss_pico_muestreado_bytes"]>0


def main():
    p=argparse.ArgumentParser()
    cmd=p.add_subparsers(dest="modo",required=True)
    cmd.add_parser("auditar")
    cmd.add_parser("calibrar").add_argument("destino",type=Path)
    run=cmd.add_parser("caso")
    run.add_argument("id")
    run.add_argument("destino",type=Path)
    args=p.parse_args()
    if not __debug__: raise RuntimeError("Ejecutar sin -O")
    if args.modo=="calibrar":
        controls(args.destino.resolve())
        return
    rows=checked_bank()
    if args.modo=="auditar":
        audit(rows)
        return
    frozen=json.loads((BANK/"instrumento.json").read_text())
    for rel,digest in frozen["fuentes"].items():
        assert sha(HERE.parents[1]/rel)==digest,rel
    assert sha(BANK/"cierre.json")==frozen["sha_cierre"]
    r=next(r for r in rows if r["caso"]==args.id)
    healthy,net,win,initial=build(r)
    work=args.destino.resolve()/args.id
    stage(work,net,win,initial)
    for policy in r["orden"].split():
        print(supervise(work,policy,healthy,int(r["ancho"])),flush=True)


if __name__=="__main__":
    main()

