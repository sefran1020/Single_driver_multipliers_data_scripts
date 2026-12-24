"""Contraejemplos reproducibles y certificación PAC de multiplicadores sin signo."""
import hashlib
import json
import os
import platform
import re
import subprocess
import time
from collections import Counter
from pathlib import Path
import z3
from exportar import export


AMULET = os.environ.get("ASPA_AMULET","/home/francisco/.cache/aspa-val8/amulet2/amulet")
PAC = os.environ.get("ASPA_PAC","/home/francisco/.cache/aspa-val8/pacheck2/pacheck")
WSL = os.environ.get("ASPA_DISTRO","Ubuntu-24.04")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return [line.split() for line in path.read_text().splitlines()]


def evaluate(gates,inputs,width):
    v = inputs.copy()
    for name,op,*pins in gates:
        x,y = v[pins[0]],v[pins[-1]]
        if op == "AND":
            v[name] = x & y
        elif op == "OR":
            v[name] = x | y
        elif op == "XOR":
            v[name] = x ^ y
        elif op == "NOT":
            v[name] = x ^ v["one"]
        elif op == "BUF":
            v[name] = x
        else:
            raise ValueError(op)
    return [v[f"p{i}"] for i in reversed(range(2*width))]


def product(gates,a,b,width):
    bits = {f"{p}{k}":(value>>k)&1 for p,value in (("a",a),("b",b)) for k in range(width)}
    return int("".join(map(str,evaluate(gates,dict(bits,zero=0,one=1),width))),2)


class Oracle:
    """La red sana certificada sirve únicamente al verificador para buscar modelos."""
    def __init__(self,healthy,width):
        self.width = width
        self.a,self.b = z3.BitVecs("a b",width)
        self.inputs = {f"{p}{k}":z3.Extract(k,k,val)
                       for p,val in (("a",self.a),("b",self.b)) for k in range(width)}
        self.inputs.update(zero=z3.BitVecVal(0,1),one=z3.BitVecVal(1,1))
        self.reference = z3.Concat(*evaluate(healthy,self.inputs,width))

    def witness(self,gates):
        solver = z3.SolverFor("QF_BV")
        solver.set(timeout=1500,random_seed=0)
        solver.add(z3.Concat(*evaluate(gates,self.inputs,self.width)) != self.reference)
        status = solver.check()
        if status == z3.sat:
            m = solver.model()
            a,b = [m.eval(x,model_completion=True).as_long() for x in (self.a,self.b)]
            result = product(gates,a,b,self.width)
            if result == a*b:
                raise ValueError("El contraejemplo no se reproduce")
            return dict(estado="contraejemplo",a=a,b=b,salida=result,producto=a*b,motor="Z3")
        return None


def external(folder, program, args, limit):
    cmd = ["timeout","--foreground","-k","1",str(max(.1,limit)),program,*args]
    if platform.system()=="Windows":
        cmd = ["wsl","-d",WSL,"--",*cmd]
    return subprocess.run(cmd,cwd=folder,capture_output=True,text=True,timeout=max(.1,limit)+5)


def target_ok(path,width):
    s = path.read_text().strip()
    matches = list(re.finditer(r"([+-]?)(?:(\d+)\*)?(s\d+|a\d+\*b\d+)",s))
    got = Counter()
    for sign,c,term in (m.groups() for m in matches):
        got[term] += (-1 if sign=="-" else 1)*int(c or 1)
    expected = {f"s{i}":-(1<<i) for i in range(2*width)}
    expected.update({f"a{i}*b{j}":1<<(i+j) for i in range(width) for j in range(width)})
    return "".join(m[0] for m in matches)+";" == s and got==expected


def formal(net,folder,deadline,width):
    folder.mkdir()
    export(net,folder/"red.aag",width)
    args = ["-certify","red.aag","entrada.pol","prueba.pac","objetivo.pol"]
    for stage,program,argv in (("amulet",AMULET,args),("pacheck",PAC,args[-3:])):
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            return dict(estado="tiempo_agotado")
        proc = external(folder,program,argv,remaining)
        (folder/f"{stage}.log").write_text(proc.stdout+proc.stderr,encoding="utf-8")
        if proc.returncode in (124,137):
            return dict(estado="tiempo_agotado")
        if stage=="amulet" and proc.returncode==1 and "[amulet2] INCORRECT MULTIPLIER" in proc.stdout.splitlines():
            vector = (folder/"red.cex").read_text().splitlines()[0]
            if not re.fullmatch(rf"[01]{{{2*width}}}",vector):
                raise ValueError("Contraejemplo PAC inválido")
            a,b = [int(vector[k::2][::-1],2) for k in (0,1)]
            result = product(read(net),a,b,width)
            if result == a*b:
                raise ValueError("Contraejemplo PAC espurio")
            return dict(estado="contraejemplo",a=a,b=b,salida=result,producto=a*b,motor="AMulet2")
        if proc.returncode:
            raise RuntimeError(f"{stage} devolvió {proc.returncode} en {folder}")
        if stage=="amulet" and ("[amulet2] CORRECT MULTIPLIER" not in proc.stdout.splitlines()
                                 or not target_ok(folder/"objetivo.pol",width)):
            raise ValueError("Veredicto u objetivo algebraico incorrecto")
    return dict(estado="certificado",sha256=sha(net),motor="AMulet2+Pacheck2")
