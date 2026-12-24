"""Desglose por diseño de la comparación pública y figura 2 con el reinicio separado.

Solo reagrupa registros archivados (e3d, e3e, e4, r1-tiempos-acumulados); no ejecuta reparadores.
Salida: datos/revision-integracion/por-diseno/{confirmatorio,optimizado}.csv y resumen.json,
        figuras/fig_tiempos_v2.pdf.
Uso:    .venv/Scripts/python.exe -B -X utf8 analisis/revision_integracion/por_diseno.py
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[2]
B = ROOT/"datos"/"sexta-ronda"
OUT = ROOT/"datos"/"revision-integracion"/"por-diseno"
OK = "verificado_por_referencia"
METHODS = ("selector", "sin_ordenacion", "abc", "enumeracion")


def records(folder):
    return [json.loads(p.read_text(encoding="utf8")) for p in sorted((B/folder).glob("*.json"))]


def design(case):
    return case.rsplit("-", 2)[0]


def write(name, rows):
    with (OUT/name).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def confirmatory():
    ablation = {r["case"]: r for r in records("e3e/corridas")}
    count = defaultdict(lambda: defaultdict(int))
    trials = records("e3d/corridas")
    assert len(trials) == len(ablation) == 108
    for t in trials:
        a = ablation[t["case"]]
        row = count[design(t["case"])]
        row["defectos"] += 1
        for m in ("selector", "abc", "enumeracion"):
            row[m+"_20"] += t["at20"][m] == OK
            row[m+"_60"] += t["at60"][m]["outcome"] == OK
        row["sin_ordenacion_20"] += a["s20"]["outcome"] == OK
        row["sin_ordenacion_60"] += a.get("s60", a["s20"])["outcome"] == OK
    rows = [dict(diseno=d, defectos=c["defectos"], **{f"{m}_{s}": c[f"{m}_{s}"] for s in (20, 60) for m in METHODS})
            for d, c in sorted(count.items())]
    assert len(rows) == 18 and all(r["defectos"] == 6 for r in rows)
    summary = {}
    for s in (20, 60):
        for m in METHODS:
            diff = [r[f"selector_{s}"]-r[f"{m}_{s}"] for r in rows]
            win, lose = sum(d > 0 for d in diff), sum(d < 0 for d in diff)
            summary[f"{m}_{s}"] = dict(verificados=sum(r[f"{m}_{s}"] for r in rows))
            if m != "selector":
                summary[f"{m}_{s}"].update(selector_gana=win, empata=18-win-lose, pierde=lose,
                                           p_signos_bilateral=binomtest(win, win+lose).pvalue)
    return rows, summary


def optimized():
    count = defaultdict(lambda: defaultdict(int))
    for r in records("e4/casos"):
        row = count[r["variante"], design(r["caso"])]
        row["defectos"] += 1
        row["con_nodo"] += bool(r["rectificables"])
        for m in ("selector", "enumeracion", "abc"):
            row[m] += bool(r["rectificables"]) and r[m]["outcome"] == OK
    rows = [dict(variante=v, diseno=d, **c) for (v, d), c in sorted(count.items())]
    assert len(rows) == 40 and all(r["defectos"] == 6 for r in rows)
    summary = {}
    for v in "DR":
        sub = [r for r in rows if r["variante"] == v]
        diff = [r["selector"]-r["enumeracion"] for r in sub]
        summary[v] = {k: sum(r[k] for r in sub) for k in ("defectos", "con_nodo", "selector", "enumeracion", "abc")}
        summary[v].update(disenos=len(sub), selector_gana=sum(d > 0 for d in diff),
                          empata=sum(d == 0 for d in diff), pierde=sum(d < 0 for d in diff))
    return rows, summary


def figure(summary):
    times = {m: t for m, t in json.loads((B/"r1-tiempos-acumulados.json").read_text()).items()}
    first = {m: sorted(x for x in times[m] if x < 20) for m in ("selector", "abc", "enumeracion")}
    first["sin_ordenacion"] = sorted(r["s20"]["wall"] for r in records("e3e/corridas") if r["s20"]["outcome"] == OK)
    style = {"selector": ("Selector", "-", 1.7), "sin_ordenacion": ("Pruning, no ranking", "-.", 1.3),
             "abc": ("ABC runeco", "--", 1.3), "enumeracion": ("Enumeration", ":", 1.7)}
    marker = {"selector": "o", "sin_ordenacion": "s", "abc": "^", "enumeracion": "D"}
    plt.rcParams.update({"font.family": "serif", "font.size": 8, "pdf.fonttype": 42})
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(4.3, 2.7), sharey=True, gridspec_kw=dict(width_ratios=[3.6, 1], wspace=0.06))
    for m, (name, ls, lw) in style.items():
        n = summary[m+"_20"]["verificados"]
        assert len(first[m]) == n, (m, len(first[m]), n)
        ax.step([0]+first[m]+[20], list(range(n+1))+[n], where="post", color="black", linestyle=ls, linewidth=lw, label=name)
        y = summary[m+"_60"]["verificados"]
        bx.plot([0], [y], marker[m], color="black", markerfacecolor="white" if m != "selector" else "black", markersize=5)
        bx.annotate(str(y), (0, y), xytext=(7, {"sin_ordenacion": 2, "abc": -2}.get(m, 0)), textcoords="offset points",
                    va="center", fontsize=7)
        ax.annotate(str(n), (20, n), xytext=(-2, -9 if m == "sin_ordenacion" else 3), textcoords="offset points",
                    ha="right", fontsize=7)
    ax.set(xlim=(0, 20), ylim=(0, 112), xticks=[0, 5, 10, 15, 20], yticks=[0, 20, 40, 60, 80, 100],
           xlabel="Time per defect (s), first pass", ylabel="Defects verified (of 108)")
    bx.set(xlim=(-1, 1.4), xticks=[0], xticklabels=["60 s"], xlabel="With restarts")
    bx.tick_params(axis="y", length=0)
    for a in (ax, bx):
        a.grid(axis="y", color="0.9", linewidth=0.5)
        a.set_axisbelow(True)
        a.spines[["top", "right"]].set_visible(False)
    bx.spines["left"].set_color("0.7")
    handles = [plt.Line2D([], [], color="black", linestyle=ls, linewidth=lw, marker=marker[m], markersize=4,
                          markerfacecolor="white" if m != "selector" else "black", label=name) for m, (name, ls, lw) in style.items()]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=7, handlelength=3.6, bbox_to_anchor=(0.53, 1.0))
    fig.subplots_adjust(left=0.11, right=0.98, bottom=0.15, top=0.84)
    path = ROOT/"figuras"/"fig_tiempos_v2.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    fig.savefig(path.with_suffix(".png"), dpi=220)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rows, pub = confirmatory()
    write("confirmatorio.csv", rows)
    rows4, opt = optimized()
    write("optimizado.csv", rows4)
    (OUT/"resumen.json").write_text(json.dumps(dict(confirmatorio=pub, optimizado=opt), indent=1)+"\n", encoding="utf8")
    figure(pub)
    for r in rows:
        print(*r.values())
    print(json.dumps(pub, indent=0))
    print(opt)
    for v in "DR":
        print(v, [(r["diseno"][6:], r["con_nodo"], r["selector"], r["enumeracion"]) for r in rows4 if r["variante"] == v])
