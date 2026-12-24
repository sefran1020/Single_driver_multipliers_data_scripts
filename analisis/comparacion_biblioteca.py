"""Matched live CEGIS runs. Store the same evidence as the main campaign."""
import hashlib
import json
import os
import shutil
import tarfile
import tempfile
from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from pathlib import Path

from busqueda_soporte_ampliado import HERE, control, worker_files

POL = ("guiada","fija","completa","minima")
OUT = control.DATA/"comparacion-biblioteca"


def prepare(base, wide=False):
    campaign = worker_files(base)
    if wide:
        return campaign
    shutil.copy(HERE/"piloto_16b/sintesis.jl",base/"piloto_16b")
    src=(HERE/"campana/reparar.jl").read_text()
    src=src.replace("function propuesta(",(HERE/"bases_directas.jl").read_text()+"\nfunction propuesta(")
    src=src.replace("        active = 3", """        if policy in ("completa","minima")
            baseline(gates,point,wires,terms,cols,labels,policy,examples,path,trace,times) && return true
            continue
        end
        active = 3""")
    src=src.replace('("guiada","fija","pares","soporte_fijo")','("guiada","fija","pares","soporte_fijo","completa","minima")')
    (campaign/"reparar.jl").write_text(src)
    return campaign


def run_block(args):
    cpu, jobs, campaign, dest = args
    os.sched_setaffinity(0,{cpu})
    control.HERE=campaign
    for row, policies, window in jobs:
        case=row["caso"]
        target=dest/(case+".tar.gz")
        if target.exists():
            continue
        healthy,net,original,initial=control.build(row)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/case
            control.stage(root,net,window if window is not None else original,initial)
            for p in policies:
                r=control.supervise(root,p,healthy,int(row["ancho"]))
                if r["estado"] in ("error_herramienta","indeterminado"):
                    raise RuntimeError((r,(root/(p+".log")).read_text(),(root/p/"julia.log").read_text()))
            part=target.with_suffix(".part")
            with tarfile.open(part,"w:gz",compresslevel=1) as tar:
                tar.add(root,arcname=case)
            part.replace(target)


def campaign(jobs,dest,wide=False,localizer=False):
    dest.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        worker=prepare(Path(tmp),wide)
        if localizer:
            runner=worker/"corrida.py"
            marker="    oracle=Oracle(read(Path(healthy)),width)"
            source=runner.read_text()
            assert source.count(marker)==1
            source=source.replace(marker,"    sys.path.append("+repr(str(HERE))+")\n    from localizar_por_simulacion import localize\n    localize(root,policy,width)\n"+marker)
            runner.write_text(source)
        cpus=(0,2,4,6,8,10)
        with ProcessPoolExecutor(len(cpus)) as pool:
            list(pool.map(run_block,[(cpu,jobs[i::len(cpus)],worker,dest) for i,cpu in enumerate(cpus)]))


def bank():
    rows=control.checked_bank()
    frozen=json.loads((control.BANK/"instrumento.json").read_text())
    for name,digest in frozen["fuentes"].items():
        assert control.sha(HERE.parent/name)==digest
    return sorted(rows,key=lambda r:hashlib.sha256(("direct-v1/"+r["caso"]).encode()).digest())


def main():
    orders=list(permutations(POL))
    rows=[r for r in bank() if r["ancho"]=="8"]
    assert len(rows)==120
    campaign([(r,orders[i%24],None) for i,r in enumerate(rows)],OUT)


if __name__=="__main__":
    main()
