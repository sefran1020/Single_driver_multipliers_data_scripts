"""Cumulative number of verified defects against time, 108 confirmatory public defects (print figure)."""
import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
B = ROOT/"datos"/"sexta-ronda"
OK = "verificado_por_referencia"
cum = json.loads((B/"r1-tiempos-acumulados.json").read_text())
poda = []
for f in glob.glob(str(B/"e3e"/"corridas"/"*.json")):
    r = json.load(open(f, encoding="utf8"))
    if r["s20"]["outcome"] == OK:
        poda.append(r["s20"]["wall"])
    elif r.get("s60", {}).get("outcome") == OK:
        poda.append(max(20.0, r["s60"]["wall"]))
series = [("Selector", sorted(cum["selector"]), "-", 1.6), ("Pruning, no ranking", sorted(poda), "-.", 1.3),
          ("ABC runeco", sorted(cum["abc"]), "--", 1.3), ("Enumeration", sorted(cum["enumeracion"]), ":", 1.6)]
plt.rcParams.update({"font.family": "serif", "font.size": 8, "pdf.fonttype": 42})
fig, ax = plt.subplots(figsize=(3.45, 2.5))
for name, t, style, lw in series:
    xs = [0]+t+[60]
    ys = [0]+list(range(1, len(t)+1))+[len(t)]
    ax.step(xs, ys, where="post", color="black", linestyle=style, linewidth=lw, label=name)
    ax.annotate(str(len(t)), (60, len(t)), xytext=(3, 0), textcoords="offset points", va="center", fontsize=7)
ax.axvline(20, color="0.6", linewidth=0.6)
ax.text(20.8, 4, "20 s limit of the first pass", fontsize=6.5, color="0.3")
ax.set_xlim(0, 60)
ax.set_ylim(0, 108)
ax.set_yticks([0, 20, 40, 60, 80, 100, 108])
ax.set_xlabel("Time per defect (s)")
ax.set_ylabel("Defects verified (of 108)")
ax.grid(axis="y", color="0.88", linewidth=0.5)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.legend(loc="lower right", frameon=False, fontsize=7, handlelength=3.2, bbox_to_anchor=(1.0, 0.08))
fig.tight_layout(pad=0.4)
out = ROOT/"figuras"/"fig_tiempos.pdf"
out.parent.mkdir(exist_ok=True)
fig.savefig(out)
fig.savefig(out.with_suffix(".png"), dpi=220)
print({n: len(t) for n, t, *_ in series})
