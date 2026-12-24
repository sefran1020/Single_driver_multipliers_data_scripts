"""Calibrate PAC on internal designs and check public disambiguation controls."""
import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from panel import DATA, OUT, digest, errors, inputs_and_product, patterns, write_json
from abc_eco import structural
from prueba import formal
from verificador import product, read


def calibrate(design, healthy, public):
    width = 16 if public else int(design.split("_")[-1])
    gates=read(healthy)
    pairs=patterns(width)
    inp,target=inputs_and_product(pairs,width)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for i,(site,op,*pins) in enumerate(gates):
            if op!="AND" or len(set(pins))!=2:
                continue
            faulty=gates[:i]+[[site,"BUF","zero"]]+gates[i+1:]
            text="\n".join(" ".join(g) for g in faulty)
            bits=errors(text,inp,target)
            if bits:
                break
        else:
            raise ValueError("No detectable AND")
        a,b=pairs[(bits & -bits).bit_length()-1]
        fixed=gates[:i]+[["cal_x","NOT",pins[0]],["cal_y","NOT",pins[1]],
                          ["cal_or","OR","cal_x","cal_y"],[site,"NOT","cal_or"]]+gates[i+1:]
        assert product(faulty,a,b,width)!=a*b and product(fixed,a,b,width)==a*b
        controls={"sano":gates,"restaurado":fixed,"defectuoso":faulty}
        report=dict(design=design, width=width, reference=digest(healthy.read_bytes()),
                    site=site, a=a,b=b,expected=a*b,observed=product(faulty,a,b,width),pac={},cec={})
        for name,net in controls.items():
            path=root/(name+".tsv")
            path.write_text("".join(" ".join(g)+"\n" for g in net))
            if public and name!="sano" and report["pac"]["sano"]["estado"]!="certificado":
                break
            start=time.monotonic()
            verdict=formal(path,root/name,start+(120 if public else 60),width)
            report["pac"][name]=dict(**verdict,seconds=time.monotonic()-start)
            for stage in ("amulet","pacheck"):
                log=root/name/(stage+".log")
                if log.exists():
                    report["pac"][name][stage+"_log"]=log.read_text()[-1500:]
        if public:
            assert "The multiplier is correct!" in (healthy.parent/"revsca.log").read_text()
            for name,net in controls.items():
                (root/(name+".v")).write_text(structural(net,width))
            for name in controls:
                result=subprocess.run(["yosys-abc","-c",f"cec sano.v {name}.v"],cwd=root,
                                      capture_output=True,text=True,timeout=120,check=True)
                log=result.stdout+result.stderr
                expected="Networks are NOT EQUIVALENT" if name=="defectuoso" else "Networks are equivalent"
                assert expected in log,(name,log)
                report["cec"][name]=log
        else:
            assert [report["pac"][s]["estado"] for s in controls]==["certificado","certificado","contraejemplo"]
    return report


if __name__=="__main__":
    group=sys.argv[1]
    resource.setrlimit(resource.RLIMIT_AS,(2**31,2**31))
    os.sched_setaffinity(0,{12 if group=="publico" else 14})
    files=(sorted((DATA/"redes-publicas").glob("*/sana.tsv")) if group=="publico"
           else sorted((DATA/"campana-principal/redes").glob("*.tsv")))
    for path in files:
        public=group=="publico"
        design=path.parent.name if public else path.stem
        report=calibrate(design,path,public)
        write_json(OUT/("calibracion-"+design+".json"),report)
        print(design,{k:v["estado"] for k,v in report["pac"].items()},flush=True)
