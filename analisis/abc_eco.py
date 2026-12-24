"""Run Berkeley ABC's DAC 2018 runeco binary with the original ordered sites and supports."""
import csv
import json
import resource
import re
import subprocess
import sys
import tempfile
import time
import tarfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent/"campana"))
from control import DATA, build, checked_bank
from congelar import savecsv, sha
from verificador import Oracle, formal, product, read


DEST = DATA/"abc-eco"


def structural(gates, width, target=None):
    pins = [f"{p}{k}" for p in "ab" for k in range(width)]
    outs = [f"p{k}" for k in range(2*width)]
    names = {"zero": "1'b0", "one": "1'b1", target:"t_0"}
    wires = [names.get(g[0],g[0]) for g in gates if g[0] not in outs]
    lines = ["module top("+",".join(pins+outs)+");","input "+",".join(pins)+";",
             "output "+",".join(outs)+";", "wire "+",".join(wires)+";"]
    for n, op, *args in gates:
        if n != target:
            lines.append(op.lower()+" ("+",".join([n]+[names.get(w,w) for w in args])+");")
    return "\n".join(lines+["endmodule",""])


def run(row, all_upstream=False, source=build, output=None):
    if output is None:
        output=DATA/"abc-eco-divisores" if all_upstream else DEST
    result_path = output/(row["caso"]+".json")
    if result_path.exists() and json.loads(result_path.read_text()).get("adapter")==6:
        return json.loads(result_path.read_text())
    healthy, net, win, _ = source(row)
    gates = [s.split() for s in net.decode().splitlines()]
    width = int(row["ancho"])
    resource.setrlimit(resource.RLIMIT_AS, (2**31, 2**31))
    begin = time.monotonic()
    deadline = begin+60
    oracle = Oracle(read(healthy),width)
    examples = [(int(row["a"]),int(row["b"]))]
    attempts = []
    status = "agotada"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for idx, line in enumerate(win.decode().splitlines()):
            site,*signals = line.split()
            if all_upstream:
                signals=[f"{p}{k}" for p in "ab" for k in range(width)]
                for name,*_ in gates:
                    if name==site:
                        break
                    if name!="aux_inv" and name not in {f"p{k}" for k in range(2*width)}:
                        signals.append(name)
            d = root/str(idx)
            d.mkdir()
            (d/"abc.rc").write_bytes((DEST/"abc.rc").read_bytes())
            (d/"G.v").write_text(structural([s.split() for s in healthy.read_text().splitlines()],width))
            (d/"F.v").write_text(structural(gates,width,site))
            (d/"weights.txt").write_text("".join(f"{w} 1\n" for w in signals))
            try:
                answer = subprocess.run(["yosys-abc","-c","runeco F.v G.v weights.txt"],cwd=d,
                    capture_output=True,text=True,timeout=max(.01,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                status = "tiempo"
                break
            attempts.append(dict(site=site,log=answer.stdout+answer.stderr,code=answer.returncode))
            if not (d/"patch.v").exists():
                if answer.returncode or "ECO does not exist." not in answer.stdout:
                    status = "sin_parche_no_clasificado"
                continue
            patch = (d/"patch.v").read_text()
            attempts[-1]["patch"] = patch
            # Inline the emitted patch primitives, including zero-input constant modules.
            # The campaign checker validates the exported product independently of ABC.
            declared = re.search(r"^\s*input\s*([^;]*);",patch,re.M)
            used = {s.strip() for s in declared[1].split(",") if s.strip()}
            assert used <= set(signals), (used,signals)
            names = {k:k for k in used}
            names.update({"1'b0":"zero","1'b1":"one"})
            logic = []
            for op, args in re.findall(r"^\s*(\w+)\s*\(([^)]*)\)\s*;",patch,re.M):
                out,*pins = [s.strip() for s in args.split(",")]
                ins = [names[s] for s in pins]
                dest = site if out=="t_0" else "abc_"+out
                positive={"nand":"and","nor":"or","xnor":"xor"}.get(op,op)
                if positive not in {"buf","not","and","or","xor"}:
                    raise ValueError(f"Unsupported ABC primitive: {op}")
                while len(ins)>2:
                    tmp = "abc_chain_"+str(len(logic))
                    logic.append([tmp,positive.upper(),*ins[:2]])
                    ins = [tmp]+ins[2:]
                result=dest if positive==op else "abc_before_not_"+str(len(logic))
                logic.append([result,positive.upper(),*ins])
                if result!=dest:
                    logic.append([dest,"NOT",result])
                names[out] = dest
            if names.get("t_0")!=site:
                raise ValueError(f"Unsupported ABC patch for {row['caso']} at {site}: {patch}")
            proposal = d/"patch.tsv"
            proposal.write_text("".join(" ".join(g)+"\n" for g in
                [gate for original in gates for gate in (logic if original[0]==site else [original])]))
            if time.monotonic() >= deadline:
                status = "tiempo"
                break
            candidate = read(proposal)
            verdict = None
            for a,b in examples:
                value = product(candidate,a,b,width)
                if value!=a*b:
                    verdict = dict(estado="contraejemplo",motor="replay",a=a,b=b,salida=value,producto=a*b)
                    break
            if verdict is None:
                verdict = oracle.witness(candidate)
            if verdict is None:
                verdict = formal(proposal,d/"proof",deadline,width)
            attempts[-1]["check"] = verdict
            if time.monotonic()>deadline or verdict["estado"]=="tiempo_agotado":
                status = "tiempo"
                break
            if verdict["estado"]=="certificado":
                status = "equivalente"
                elapsed = time.monotonic()-begin
                with tarfile.open(output/(row["caso"]+".tar.gz"),"w:gz",compresslevel=1) as archive:
                    for name in ("proof","patch.tsv","patch.v","weights.txt","F.v","G.v"):
                        archive.add(d/name,arcname=name)
                break
            examples.append((verdict["a"],verdict["b"]))
            status = "candidato_refutado"
    elapsed = elapsed if status=="equivalente" else time.monotonic()-begin
    record = dict(caso=row["caso"],adapter=6,estado=status,segundos=round(elapsed,3),intentos=attempts)
    result_path.write_text(json.dumps(record,indent=1))
    return record


if __name__=="__main__":
    DEST.mkdir(exist_ok=True)
    bank = [r for r in checked_bank() if r["ancho"]=="8" or r["familia"]=="sustitucion"]
    if len(sys.argv)>1:
        print(run(next(r for r in bank if r["caso"]==sys.argv[1])))
    else:
        with ProcessPoolExecutor(max_workers=4) as pool:
            result = list(pool.map(run,bank))
        savecsv(DEST/"corridas.csv",[{k:v for k,v in r.items() if k!="intentos"} for r in result])
        print(Counter(r["estado"] for r in result))
