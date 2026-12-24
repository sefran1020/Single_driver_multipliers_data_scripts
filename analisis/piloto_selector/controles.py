"""Check archived AMulet pin order, and run ABC on the six new carry cases."""
import csv
import json
import os
import sys
import tarfile
from collections import Counter
from pathlib import Path

from panel import DATA, OUT, carry, rows, write_json


def archived():
    counts=Counter()
    for path in sorted((DATA/"resultados-campana").glob("*.tar.gz")):
        case=path.name.split(".")[0]
        counts["defectos"]+=1
        with tarfile.open(path) as pack:
            members=pack.getnames()
            for policy in ("guiada","fija","pares","soporte_fijo"):
                base=f"{case}/{policy}"
                report=json.load(pack.extractfile(base+".json"))
                counts["corridas"]+=1
                if report["estado"]!="certificado":
                    continue
                detail=json.load(pack.extractfile(base+"/resultado_interno.json"))
                log=pack.extractfile(base+f"/prueba_{detail['propuestas']}/amulet.log").read().decode()
                assert "CORRECT MULTIPLIER" in log and "assuming ordering as in BTOR generated benchmarks" in log,(case,policy)
                counts["certificados_intercalados_"+policy]+=1
            for name in members:
                if name.endswith("/amulet.log"):
                    log=pack.extractfile(name).read().decode()
                    if "assuming ordering as in the ABC" in log:
                        counts["logs_agrupados"]+=1
                    counts["logs"]+=1
    assert counts["defectos"]==237
    write_json(OUT/"auditoria-orden-historico.json",dict(counts))
    print(dict(counts))


def run_abc():
    from abc_eco import run
    os.sched_setaffinity(0,{12})
    folder=OUT/"abc"
    folder.mkdir(exist_ok=True)
    for rank,index in enumerate(range(78,104,5)):
        healthy,net,sites,(a,b)=carry(index,rank)
        case=f"acarreo_8_n{index:04d}"
        # The adapter rebuilds all legal divisors internally from the net and the site.
        def source(row):
            return healthy,net,("\n".join(sites)+"\n").encode(),dict(a=a,b=b)
        row=dict(caso=case,ancho="8",a=a,b=b)
        outcome=run(row,True,source,folder)
        print(case,outcome["estado"],flush=True)


if __name__=="__main__":
    {"historico":archived,"abc":run_abc}[sys.argv[1]]()
