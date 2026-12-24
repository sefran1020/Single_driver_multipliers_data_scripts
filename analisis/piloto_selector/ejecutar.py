"""Paired development pilot with persistent Julia and independently checked proofs (WSL)."""
import argparse
import json
import os
import shutil
import signal
import subprocess
import tarfile
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import psutil
import z3

from panel import HERE, OUT, digest, errors, inputs_and_product, manifest, panel, patterns, windows, write_json
from prueba import formal
from verificador import Oracle, evaluate, product, read, sha


class Limit(Exception):
    pass


class Worker:
    def __init__(self):
        self.proc=None

    def start(self):
        self.proc=subprocess.Popen([Path.home()/".juliaup/bin/julia","--startup-file=no","--threads=1",
                                    HERE/"selector.jl"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        # Exercise all four paths with a two-bit-input toy net, outside the measured state.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"mutante.tsv").write_text("p0 BUF a0\np1 BUF zero\n")
            (root/"candidatos.tsv").write_text("p0 a0 b0\n")
            for pol in ("enumeracion","selector","directa","minima"):
                self.open(root,pol,1)
                for a,b in ((1,0),(1,1),(0,1)):
                    assert self.exchange(f"{a}\t{b}").startswith("patch")

    def exchange(self,line):
        self.proc.stdin.write(line+"\n")
        self.proc.stdin.flush()
        answer=self.proc.stdout.readline().rstrip("\r\n")
        if not answer:
            raise RuntimeError(f"Julia exited {self.proc.poll()}")
        return answer

    def open(self,root,policy,width):
        assert self.exchange(f"OPEN\t{root}\t{policy}\t{root}\t{width}")=="READY"

    def stop(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.proc=None


def z3_step(oracle,gates,deadline):
    s=z3.SolverFor("QF_BV")
    s.set(timeout=max(1,min(1500,int(1000*(deadline-time.monotonic())))),random_seed=0)
    s.add(z3.Concat(*evaluate(gates,oracle.inputs,oracle.width))!=oracle.reference)
    state=s.check()
    info={"estado":str(state)}
    if state==z3.unknown:
        info["motivo"]=s.reason_unknown()
    if state!=z3.sat:
        return info,None
    m=s.model()
    a,b=[m.eval(x,model_completion=True).as_long() for x in (oracle.a,oracle.b)]
    actual=product(gates,a,b,oracle.width)
    assert actual!=a*b
    return info,dict(estado="contraejemplo",motor="Z3",a=a,b=b,salida=actual,producto=a*b)


def run_arm(worker,case,inputs,entry,policy,limit,budget,dest):
    healthy,net,sites,initial=inputs
    width=entry["width"]
    if worker.proc is None:
        worker.start()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        patch=root/"propuesta.tsv"
        begin=time.monotonic()
        deadline=begin+budget
        peak=0
        parent=psutil.Process()
        stage="inicializacion"
        traces=[]
        timed={}
        last=begin
        def phase(name):
            nonlocal stage,last
            now=time.monotonic()
            timed[stage]=timed.get(stage,0)+now-last
            stage,last=name,now
        def limits(*_):
            nonlocal peak
            if time.monotonic()>=deadline:
                raise Limit("tiempo_agotado")
            rss=parent.memory_info().rss
            for proc in parent.children(recursive=True):
                try:
                    rss+=proc.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            peak=max(peak,rss)
            if rss>2**31:
                raise Limit("memoria_agotada")
        signal.signal(signal.SIGALRM,limits)
        signal.setitimer(signal.ITIMER_REAL,.1,.1)
        try:
            gates=[line.split() for line in net.decode().splitlines()]
            window=windows(gates,sites,width,limit)
            if not limit:
                assert digest(window.encode())==entry["legal"]
            (root/"mutante.tsv").write_bytes(net)
            (root/"candidatos.tsv").write_text(window)
            worker.open(root,policy,width)
            oracle=Oracle(read(healthy),width)
            screen=patterns(width)
            vectors=inputs_and_product(screen,width)
            examples=[initial]
            while True:
                phase("seleccion")
                answer=worker.exchange("\t".join(map(str,examples[-1]))).split("\t")
                event=dict(entrada=examples[-1],ajustes=int(answer[1]),respuesta=answer[0])
                traces.append(event)
                if answer[0]=="exhausted":
                    outcome="busqueda_agotada"
                    break
                assert answer[0]=="patch"
                event.update(sitio=answer[2],soporte=answer[3].split(",") if answer[3] else [],
                             coef=answer[4],sha256=sha(patch))
                phase("simulacion")
                candidate=read(patch)
                assert all(product(candidate,a,b,width)==a*b for a,b in examples)
                wrong=errors(patch.read_text(),*vectors)
                if wrong:
                    a,b=screen[(wrong & -wrong).bit_length()-1]
                    actual=product(candidate,a,b,width)
                    assert actual!=a*b
                    verdict=dict(estado="contraejemplo",motor="simulacion",a=a,b=b,salida=actual,producto=a*b)
                else:
                    phase("z3")
                    event["z3"],verdict=z3_step(oracle,candidate,deadline)
                    if verdict is None:
                        phase("PAC")
                        proof=root/"proof"
                        if proof.exists():
                            # Only this temporary arm owns its formal scratch directory.
                            shutil.rmtree(proof)
                        verdict=formal(patch,proof,deadline,width)
                event["veredicto"]=verdict
                if verdict["estado"]=="contraejemplo":
                    pair=(verdict["a"],verdict["b"])
                    assert pair not in examples
                    examples.append(pair)
                    continue
                outcome=verdict["estado"]
                break
            limits()
        except Limit as error:
            outcome=str(error)
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)
        elapsed=time.monotonic()-begin
        terminal=stage
        phase("archivo")
        if elapsed>budget and outcome!="memoria_agotada":
            outcome="tiempo_agotado"
        if outcome in ("tiempo_agotado","memoria_agotada"):
            worker.stop()
        if outcome=="certificado":
            assert traces[-1]["veredicto"]["sha256"]==sha(patch)
            proofpath=dest.with_suffix(".tar.gz")
            part=proofpath.with_suffix(".part")
            with tarfile.open(part,"w:gz",compresslevel=1) as tar:
                for name in ("propuesta.tsv","proof","candidatos.tsv"):
                    tar.add(root/name,arcname=name)
            part.replace(proofpath)
        write_json(dest,dict(case=case,policy=policy,window=limit,budget=budget,outcome=outcome,wall=elapsed,
                             phase=terminal,seconds=timed,rss_peak=peak,trace=traces))


def block(args):
    idx,work,budget=args
    os.sched_setaffinity(0,{idx*2})
    cases=panel()
    worker=Worker()
    try:
        for entry,limit,policies in work:
            case=entry["case"]
            for p in policies:
                dest=OUT/"corridas"/f"{case}-{limit}-{p}.json"
                if dest.exists():
                    record=json.loads(dest.read_text())
                    assert record["case"]==case and record["policy"]==p and record["budget"]==budget
                    assert record["outcome"]!="certificado" or dest.with_suffix(".tar.gz").exists()
                    continue
                run_arm(worker,case,cases[case],entry,p,limit,budget,dest)
            print(case,limit,flush=True)
    finally:
        worker.stop()


def settings():
    lock=json.loads((OUT/"cierre-previo.json").read_text(encoding="utf-8-sig"))
    for name,sha256 in lock["sha256"].items():
        assert sha(OUT/name)==sha256
    entries=json.loads((OUT/"panel.json").read_text())
    assert entries==json.loads(json.dumps(manifest()))
    times=[]
    for stem in {e["design"] for e in entries}:
        cal=json.loads((OUT/f"calibracion-{stem}.json").read_text())["pac"]
        assert cal["defectuoso"]["estado"]=="contraejemplo"
        for key in ("sano","restaurado"):
            assert cal[key]["estado"]=="certificado"
            times.append(cal[key]["seconds"])
    assert max(times)<=15
    budget=20 if max(times)<=2 else 60
    return entries,budget


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("group",choices=["principal","secundario"])
    group=parser.parse_args().group
    entries,budget=settings()
    check=subprocess.check_output([Path.home()/".juliaup/bin/julia","--startup-file=no",HERE/"selector.jl","--validar"],text=True)
    assert check.strip()=="VALID\t1024"
    lock=dict(budget=budget,validation=check.strip(),julia_sha256=sha(HERE/"selector.jl"),
              runner_sha256=sha(Path(__file__)),proof_sha256=sha(HERE/"prueba.py"),z3=z3.get_full_version())
    lockfile=OUT/"instrumento.json"
    if lockfile.exists():
        assert json.loads(lockfile.read_text())==lock
    else:
        write_json(lockfile,lock)
    (OUT/"corridas").mkdir(exist_ok=True)
    work=[]
    for i,entry in enumerate(entries):
        if group=="principal":
            order=["selector","enumeracion"]
            work.append((entry,0,order if entry["first"]=="selector" else order[::-1]))
        elif entry["width"]==16:
            for n in ((8,16) if i%2==0 else (16,8)):
                order=["directa","minima"]
                work.append((entry,n,order if (i+(n==16))%2==0 else order[::-1]))
    blocks=[[] for _ in range(6)]
    for i,item in enumerate(work):
        blocks[i%6 if (i//6)%2==0 else 5-i%6].append(item)
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(block,[(i,b,budget) for i,b in enumerate(blocks)]))
