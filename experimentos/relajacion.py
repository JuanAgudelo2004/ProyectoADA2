"""Compara el óptimo entero/mixto con el de su relajación lineal (brecha de integralidad)."""
import csv
import glob
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import pulp                                                      # noqa: E402

from ayudas import carga                                         # noqa: E402
from ayudas.constructor_modelo import construir_modelo           # noqa: E402
from ayudas.solver import resolver                               # noqa: E402


def main():
    filas = []
    archivos = sorted(glob.glob(os.path.join(RAIZ, "instancias", "*.json")))
    archivos.append(None)
    from ayudas.generador import escenario_reducido
    for ruta in archivos:
        if ruta is None:
            esc, nombre = escenario_reducido(), "reducida_bb"
        else:
            esc, nombre = carga.cargar_json(ruta), os.path.basename(ruta)[:-5]
        esc.parametros.tiempo_limite = 60
        m = construir_modelo(esc)
        sol = resolver(m, "HiGHS")
        z_mip = sol.valor_objetivo
        m2 = construir_modelo(esc)                               # relajación: se quitan integralidad y binarias
        for v in list(m2.x.values()) + list(m2.u.values()):
            v.cat = pulp.LpContinuous
        sol2 = resolver(m2, "HiGHS")
        z_lp = sol2.valor_objetivo
        brecha = 100 * (z_lp - z_mip) / z_lp if z_lp else 0.0
        filas.append({"instancia": nombre, "z_entero": round(z_mip, 4), "z_relajacion_lp": round(z_lp, 4),
                      "brecha_pct": round(brecha, 4), "t_mip_s": round(sol.tiempo, 4), "t_lp_s": round(sol2.tiempo, 4)})
        print(filas[-1])
    os.makedirs(os.path.join(RAIZ, "experimentos", "resultados"), exist_ok=True)
    with open(os.path.join(RAIZ, "experimentos", "resultados", "relajacion_lineal.csv"), "w",
              encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
