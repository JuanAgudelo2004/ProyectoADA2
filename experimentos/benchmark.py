"""Banco de experimentos computacionales.

Uso:  python -m experimentos.benchmark
Genera: instancias/*.json, experimentos/resultados/*.csv y figuras para el informe.
"""
from __future__ import annotations

import csv
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from ayudas import carga                                         # noqa: E402
from ayudas.generador import (INSTANCIAS_ESTANDAR, escenario_conceptual, generar_escenario)  # noqa: E402
from ayudas.servicio import ejecutar                             # noqa: E402
from ayudas.solver import solvers_disponibles                    # noqa: E402

DIR_INST = os.path.join(RAIZ, "instancias")
DIR_RES = os.path.join(RAIZ, "experimentos", "resultados")
DIR_FIG = os.path.join(RAIZ, "informe", "figuras")
LIMITE = 30.0


def crear_instancias():
    os.makedirs(DIR_INST, exist_ok=True)
    inst = {"conceptual_3x5x4": escenario_conceptual()}
    for nombre, kw in INSTANCIAS_ESTANDAR.items():
        inst[f"{nombre}"] = generar_escenario(**kw, nombre=f"Instancia {nombre}")
    inst["grande_con_lotes"] = generar_escenario(**INSTANCIAS_ESTANDAR["grande"], con_lotes=True,
                                                 nombre="Instancia grande con envíos mínimos (binarias)")
    inst["muy_grande_15x60x10"] = generar_escenario(15, 60, 10, semilla=44, nombre="Instancia muy grande 15x60x10")
    for nombre, esc in inst.items():
        carga.guardar_json(esc, os.path.join(DIR_INST, f"{nombre}.json"))
    carga.guardar_csv(inst["conceptual_3x5x4"], os.path.join(DIR_INST, "conceptual_3x5x4_csv"))
    return inst


def fila(esc, nombre, solver):
    esc.parametros.tiempo_limite = LIMITE
    r = ejecutar(esc, solver)
    est = r.estadisticas
    return {
        "instancia": nombre, "centros": len(esc.centros), "zonas": len(esc.zonas), "tipos": len(esc.tipos),
        "rutas": len(esc.rutas), "solver": r.solver.split(" ")[0], "modelo": est.tipo_modelo,
        "variables": est.n_variables, "enteras": est.n_enteras, "binarias": est.n_binarias,
        "restricciones": est.n_restricciones, "tiempo_s": round(r.tiempo_solver, 4), "estado": r.estado.split(" ")[0],
        "objetivo": round(r.valor_objetivo, 4), "cobertura_pct": round(r.cobertura_global, 2),
        "cobertura_pond_pct": round(r.cobertura_ponderada, 2), "no_atendida": round(r.no_atendida_total, 2),
        "costo": round(r.costo_total, 2), "violaciones": len(r.violaciones),
    }


def escribir_csv(nombre, filas):
    os.makedirs(DIR_RES, exist_ok=True)
    with open(os.path.join(DIR_RES, nombre), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def main(secciones=("ref", "escala", "gap")):
    inst = crear_instancias()
    solvers = solvers_disponibles()
    print("Solvers:", solvers, "secciones:", secciones, flush=True)

    # ---------- 1) instancias de referencia, ambos solvers --------------------------------------
    if "ref" in secciones:
        filas = []
        for nombre, esc in inst.items():
            for s in solvers:
                f = fila(esc, nombre, s)
                filas.append(f)
                escribir_csv("instancias_referencia.csv", filas)
                print(f"{nombre:24s} {f['solver']:6s} {f['modelo']:5s} var={f['variables']:5d} rest={f['restricciones']:5d} "
                      f"t={f['tiempo_s']:8.3f}s obj={f['objetivo']:12.3f} cob={f['cobertura_pct']:6.2f}% {f['estado']}", flush=True)

    # ---------- 2) escalabilidad (escritura incremental) -------------------------------------
    if "escala" in secciones:
        tamanos = [(2, 4, 2), (3, 8, 3), (4, 12, 4), (6, 20, 5), (8, 30, 6), (10, 40, 8), (12, 50, 9), (15, 70, 10),
                   (20, 100, 10)]
        esc_filas = []
        for (c, z, t) in tamanos:
            for lotes in (False, True):
                esc = generar_escenario(c, z, t, semilla=100 + c + z, con_lotes=lotes)
                for s in solvers:
                    f = fila(esc, f"{c}x{z}x{t}{'+lotes' if lotes else ''}", s)
                    f["lotes"] = lotes
                    esc_filas.append(f)
                    escribir_csv("escalabilidad.csv", esc_filas)
                    print(f"escala {f['instancia']:14s} {f['solver']:6s} var={f['variables']:6d} t={f['tiempo_s']:8.3f}s {f['estado']}", flush=True)
        graficas(esc_filas)

    # ---------- 3) sensibilidad al gap en CBC (instancia grande) -------------------------------
    if "gap" in secciones:
        gaps = []
        for gap in (0.0, 1e-6, 1e-4, 1e-2):
            esc = generar_escenario(**INSTANCIAS_ESTANDAR["grande"])
            esc.parametros.gap_relativo = gap
            esc.parametros.tiempo_limite = 30
            f = fila(esc, "grande", "CBC")
            f["gap"] = gap
            f["tiempo_limite"] = 30
            gaps.append(f)
            escribir_csv("sensibilidad_gap_cbc.csv", gaps)
            print(f"gap={gap}: t={f['tiempo_s']:.2f}s obj={f['objetivo']} {f['estado']}", flush=True)


def graficas(esc_filas):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(DIR_FIG, exist_ok=True)
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    for lotes, estilo in ((False, "-"), (True, "--")):
        for s, col in (("HiGHS", "#1f77b4"), ("CBC", "#d62728")):
            pts = [(f["variables"], max(f["tiempo_s"], 1e-3)) for f in esc_filas
                   if f["lotes"] == lotes and f["solver"] == s]
            if pts:
                ax[0].plot(*zip(*pts), estilo, marker="o", color=col,
                           label=f"{s}{' + envíos mínimos' if lotes else ''}")
    ax[0].set_xscale("log")
    ax[0].set_yscale("log")
    ax[0].set_xlabel("Número de variables")
    ax[0].set_ylabel("Tiempo de solución (s)")
    ax[0].set_title("Escalabilidad del tiempo de solución")
    ax[0].grid(True, which="both", alpha=0.3)
    ax[0].legend(fontsize=7)
    por_inst = {}
    for f in esc_filas:
        if f["solver"] == "HiGHS" and not f["lotes"]:
            por_inst[f["instancia"]] = f["restricciones"]
    ax[1].bar(list(por_inst), list(por_inst.values()), color="#1f77b4")
    ax[1].set_title("Restricciones generadas (modelo sin binarias)")
    ax[1].tick_params(axis="x", rotation=60)
    ax[1].set_ylabel("Restricciones")
    fig.tight_layout()
    fig.savefig(os.path.join(DIR_FIG, "escalabilidad.png"), dpi=160)


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("ref", "escala", "gap"))
