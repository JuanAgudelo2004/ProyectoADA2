"""Branch and Bound DIDÁCTICO sobre el modelo construido por el software.

Extrae del modelo PuLP (función objetivo, restricciones y cotas) los coeficientes del problema
entero, resuelve cada relajación lineal con scipy.linprog (HiGHS) y gestiona el árbol de
ramificación explícitamente (profundidad primero, ramifica sobre la variable más fraccionaria,
rama «≤ ⌊v⌋» primero). Se usa SÓLO para el análisis de la instancia reducida del informe:
la resolución real de los escenarios la hace el solver (HiGHS/CBC).

Uso:  python -m experimentos.branch_and_bound
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import dataclass, field

import numpy as np
import pulp
from scipy.optimize import linprog

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from ayudas.constructor_modelo import construir_modelo          # noqa: E402
from ayudas.generador import escenario_reducido                  # noqa: E402
from ayudas.servicio import ejecutar                             # noqa: E402

TOL = 1e-7


@dataclass
class Nodo:
    id: int
    padre: int | None
    rama: str                      # texto de la restricción añadida, p.ej. "x3 <= 2"
    lb: list
    ub: list
    profundidad: int
    z_lp: float | None = None
    x_lp: list | None = None
    estado: str = ""               # ramificado | podado: infactible | podado: cota | podado: entero (incumbente)
    hijos: list = field(default_factory=list)
    incumbente_al_visitar: float | None = None
    orden_visita: int = 0


def extraer_lp(modelo):
    """Devuelve (nombres, c, A, b, lb, ub) del problema  max c·x  s.a.  A x <= b,  lb <= x <= ub."""
    prob = modelo.prob
    vars_ = sorted(prob.variables(), key=lambda v: v.name)
    idx = {v.name: i for i, v in enumerate(vars_)}
    n = len(vars_)
    c = np.zeros(n)
    for v, coef in prob.objective.items():
        c[idx[v.name]] = coef
    filas, rhs = [], []
    for nombre, cons in prob.constraints.items():
        a = np.zeros(n)
        for v, coef in cons.items():
            a[idx[v.name]] = coef
        b = -cons.constant
        if cons.sense == pulp.LpConstraintLE:
            filas.append(a); rhs.append(b)
        elif cons.sense == pulp.LpConstraintGE:
            filas.append(-a); rhs.append(-b)
        else:
            filas.append(a); rhs.append(b); filas.append(-a); rhs.append(-b)
    lb = [v.lowBound if v.lowBound is not None else 0.0 for v in vars_]
    ub = [v.upBound if v.upBound is not None else math.inf for v in vars_]
    return [v.name for v in vars_], c, np.array(filas), np.array(rhs), lb, ub, \
        [v.cat == pulp.LpInteger for v in vars_], list(prob.constraints.keys())


def resolver_lp(c, A, b, lb, ub):
    res = linprog(-c, A_ub=A, b_ub=b, bounds=list(zip(lb, [None if math.isinf(u) else u for u in ub])),
                  method="highs")
    if res.status == 2:
        return None, None
    return -res.fun, list(res.x)


def branch_and_bound(c, A, b, lb0, ub0, enteras, max_nodos=500):
    nodos, pila, contador = [], [], 0
    raiz = Nodo(0, None, "raíz (relajación lineal)", list(lb0), list(ub0), 0)
    nodos.append(raiz)
    pila.append(raiz)
    mejor_z, mejor_x, visita = -math.inf, None, 0
    while pila and len(nodos) < max_nodos:
        nodo = pila.pop()
        visita += 1
        nodo.orden_visita = visita
        nodo.incumbente_al_visitar = None if mejor_z == -math.inf else mejor_z
        z, x = resolver_lp(c, A, b, nodo.lb, nodo.ub)
        nodo.z_lp, nodo.x_lp = z, x
        if z is None:
            nodo.estado = "podado: infactible"
            continue
        if z <= mejor_z + TOL:
            nodo.estado = "podado: cota (z_LP ≤ incumbente)"
            continue
        fraccion = [(abs(x[i] - round(x[i])), i) for i in range(len(x)) if enteras[i] and abs(x[i] - round(x[i])) > TOL]
        if not fraccion:
            nodo.estado = "podado: entero → nuevo incumbente"
            mejor_z, mejor_x = z, [round(v) if enteras[i] else v for i, v in enumerate(x)]
            continue
        _, j = max(fraccion)
        v = x[j]
        nodo.estado = f"ramificado en x{j}"
        izq = Nodo(len(nodos), nodo.id, f"{j}:≤{math.floor(v)}", list(nodo.lb), list(nodo.ub), nodo.profundidad + 1)
        izq.ub[j] = math.floor(v)
        nodos.append(izq)
        der = Nodo(len(nodos), nodo.id, f"{j}:≥{math.ceil(v)}", list(nodo.lb), list(nodo.ub), nodo.profundidad + 1)
        der.lb[j] = math.ceil(v)
        nodos.append(der)
        nodo.hijos = [izq.id, der.id]
        pila.append(der)
        pila.append(izq)           # se visita primero la rama ≤
    return nodos, mejor_z, mejor_x


def main():
    esc = escenario_reducido()
    modelo = construir_modelo(esc)
    nombres, c, A, b, lb, ub, enteras, nom_cons = extraer_lp(modelo)
    print("Variables:", nombres)
    print("c =", c.tolist())
    for nm, fila, rhs in zip(nom_cons, A, b):
        print(f"  {nm}: {fila.tolist()} <= {rhs}")
    print("lb =", lb, " ub =", ub)
    nodos, z, x = branch_and_bound(c, A, b, lb, ub, enteras)
    print(f"\nNodos creados: {len(nodos)}")
    for n in sorted(nodos, key=lambda n: n.orden_visita):
        xs = None if n.x_lp is None else [round(v, 4) for v in n.x_lp]
        print(f"#{n.orden_visita} (id {n.id}, padre {n.padre}) {n.rama:22s} z_LP={n.z_lp if n.z_lp is None else round(n.z_lp, 4)} "
              f"x={xs} inc={n.incumbente_al_visitar} -> {n.estado}")
    print("\nÓptimo entero B&B:", z, dict(zip(nombres, x)))
    res = ejecutar(esc, "HiGHS")
    envios = {f"{e['centro']}→{e['zona']}|{e['tipo']}": e["cantidad"] for e in res.envios}
    print("Solución del software:", res.valor_objetivo, envios)
    salida = {
        "variables": nombres, "c": c.tolist(), "A": A.tolist(), "b": b.tolist(), "restricciones": nom_cons,
        "lb": lb, "ub": ub, "optimo_bb": z, "x_bb": x, "optimo_software": res.valor_objetivo,
        "nodos": [{"orden": n.orden_visita, "id": n.id, "padre": n.padre, "rama": n.rama, "z_lp": n.z_lp,
                   "x_lp": n.x_lp, "estado": n.estado, "inc": n.incumbente_al_visitar, "hijos": n.hijos,
                   "lb": n.lb, "ub": [None if math.isinf(u) else u for u in n.ub]} for n in nodos],
    }
    os.makedirs(os.path.join(RAIZ, "experimentos", "resultados"), exist_ok=True)
    with open(os.path.join(RAIZ, "experimentos", "resultados", "branch_and_bound.json"), "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
