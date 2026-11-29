"""Dibuja el árbol de Branch and Bound a partir de experimentos/resultados/branch_and_bound.json."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
datos = json.load(open(os.path.join(RAIZ, "experimentos", "resultados", "branch_and_bound.json"), encoding="utf-8"))
nodos = {n["id"]: n for n in datos["nodos"]}


def etiqueta_rama(r):
    if r.startswith("raíz"):
        return ""
    j, cond = r.split(":")
    return f"$x_{{{int(j) + 1}}} {cond.replace('≤', chr(92) + 'leq ').replace('≥', chr(92) + 'geq ')}$"


# posición: x por orden de hojas (in-order), y por profundidad
def profundidad(i):
    return 0 if nodos[i]["padre"] is None else profundidad(nodos[i]["padre"]) + 1


pos, cont = {}, [0]


def colocar(i):
    hijos = nodos[i]["hijos"]
    if not hijos:
        pos[i] = (cont[0], -profundidad(i))
        cont[0] += 1
    else:
        for h in hijos:
            colocar(h)
        pos[i] = (sum(pos[h][0] for h in hijos) / len(hijos), -profundidad(i))


colocar(0)
colores = {"ramificado": "#d6e6f5", "infactible": "#f5c6c6", "cota": "#f9e1b0", "entero": "#c9ead1"}
fig, ax = plt.subplots(figsize=(11.5, 6.4))
for i, n in nodos.items():
    if n["padre"] is not None:
        (x0, y0), (x1, y1) = pos[n["padre"]], pos[i]
        ax.plot([x0, x1], [y0 - 0.16, y1 + 0.17], color="#555", lw=1)
        ax.text((x0 + x1) / 2 + 0.03, (y0 + y1) / 2, etiqueta_rama(n["rama"]), fontsize=9, color="#222",
                ha="left", va="center", bbox=dict(fc="white", ec="none", pad=0.5))
for i, n in nodos.items():
    x, y = pos[i]
    est = n["estado"]
    col = next(c for k, c in colores.items() if k in est)
    if n["z_lp"] is None:
        txt = f"Nodo {n['orden']}\nInfactible"
    else:
        xs = ", ".join(f"{v:.2f}".rstrip("0").rstrip(".") for v in n["x_lp"])
        txt = f"Nodo {n['orden']}\nz = {n['z_lp']:.2f}\nx = ({xs})"
    ax.text(x, y, txt, ha="center", va="center", fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.35", fc=col, ec="#444", lw=0.9))
    nota = {"ramificado": "", "infactible": "PODA: infactible", "cota": "PODA: cota", "entero": "ENTERO"}
    k = next(k for k in nota if k in est)
    if nota[k]:
        ax.text(x, y - 0.31, nota[k], ha="center", va="top", fontsize=8, fontweight="bold", color="#333")
ax.set_xlim(-0.6, cont[0] - 0.4)
ax.set_ylim(-3.7, 0.45)
ax.axis("off")
ax.set_title("Árbol de Branch and Bound (profundidad primero, rama «≤» primero). Maximización; óptimo entero z* = 170",
             fontsize=10)
os.makedirs(os.path.join(RAIZ, "informe", "figuras"), exist_ok=True)
fig.tight_layout()
fig.savefig(os.path.join(RAIZ, "informe", "figuras", "arbol_bb.png"), dpi=170)
print("ok")
