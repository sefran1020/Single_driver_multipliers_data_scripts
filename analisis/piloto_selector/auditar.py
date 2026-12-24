"""Recheck saved PAC files, eight-bit truth tables and paired denominators."""
import argparse
import csv
import json
import os
import subprocess
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

from panel import OUT, digest, windows, panel
from oraculo_8b import truth_column, simulate
from prueba import arrange
from verificador import PAC, export, sha, target_ok


def truth():
    inp=dict(one=(1<<65536)-1,zero=0)
    for side,shift in (("a",8),("b",0)):
        for k in range(8):
            inp[side+str(k)]=truth_column((v>>(shift+k))&1 for v in range(65536))
    cols=[truth_column((((v>>8)*(v&255))>>k)&1 for v in range(65536)) for k in range(16)]
    return inp,cols


def verify(path,r,width,legal,inp,targets):
    with tarfile.open(path) as tar,tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        assert tar.extractfile("candidatos.tsv").read().decode()==legal
        for f in ("entrada.pol","prueba.pac","objetivo.pol","red.aag"):
            (root/f).write_bytes(tar.extractfile("proof/"+f).read())
        patch=root/"propuesta.tsv"
        patch.write_bytes(tar.extractfile("propuesta.tsv").read())
        last=r["trace"][-1]
        assert sha(patch)==last["sha256"]==last["veredicto"]["sha256"]
        assert target_ok(root/"objetivo.pol",width)
        export(patch,root/"rebuilt.aag",width)
        _,layout=arrange(root/"rebuilt.aag",width)
        assert sha(root/"rebuilt.aag")==sha(root/"red.aag") and layout==last["veredicto"]["layout"]
        subprocess.run([PAC,"entrada.pol","prueba.pac","objetivo.pol"],cwd=root,
                       stdout=subprocess.DEVNULL,check=True,timeout=60)
        if width==8:
            values=simulate([l.split() for l in patch.read_text().splitlines()],inp,None,None)
            assert all(values[f"p{i}"]==col for i,col in enumerate(targets))


def main(group):
    os.sched_setaffinity(0,{14})
    cases=panel()
    inp,targets=truth()
    summary=[]
    pairs=Counter()
    for case,(h,net,sites,initial) in cases.items():
        width=int(h.stem.split("_")[-1])
        family="acarreo" if case.startswith("acarreo") else str(width)
        for size,arms in [(0,("selector","enumeracion"))] if group=="principal" else (
                [(n,("directa","minima")) for n in (8,16)] if width==16 else []):
            outcomes=[]
            legal=windows([g.split() for g in net.decode().splitlines()],sites,width,size)
            for arm in arms:
                path=OUT/"corridas"/f"{case}-{size}-{arm}.json"
                r=json.loads(path.read_text())
                ok=r["outcome"]=="certificado"
                assert (r["case"],r["policy"],r["window"])==(case,arm,size)
                assert path.with_suffix(".tar.gz").exists()==ok
                assert not ok or r["wall"]<=r["budget"]
                if ok:
                    verify(path.with_suffix(".tar.gz"),r,width,legal,inp,targets)
                trace=r["trace"]
                if trace:
                    assert trace[0]["entrada"]==list(initial)
                for previous,current in zip(trace,trace[1:]):
                    v=previous["veredicto"]
                    assert current["entrada"]==[v["a"],v["b"]] and v["salida"]!=v["producto"]
                summary.append(dict(caso=case,grupo=family,ventana=size,politica=arm,estado=r["outcome"],
                                    propuestas=sum(t["respuesta"]=="patch" for t in trace),
                                    ajustes=sum(t["ajustes"] for t in trace),pared_s=r["wall"],fase=r["phase"]))
                outcomes.append(ok)
            pairs[family,size,*outcomes]+=1
    assert len(summary)==(132 if group=="principal" else 120)
    with (OUT/(group+".csv")).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=summary[0])
        w.writeheader()
        w.writerows(summary)
    print(group,len(summary),"pairs",dict(pairs),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("group",choices=("principal","secundario"))
    main(parser.parse_args().group)
