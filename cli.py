"""Resolución por línea de comandos (sin interfaz gráfica).

Ejemplos:
    python cli.py instancias/conceptual_3x5x4.json
    python cli.py instancias/grande.json --solver CBC --csv salida/ --lp modelo.lp
    python cli.py instancias/conceptual_3x5x4_csv          (carpeta con CSV)
"""
import argparse
import sys

from ayudas import carga
from ayudas.constructor_modelo import construir_modelo
from ayudas.resultados import exportar_csv, resumen_texto
from ayudas.servicio import ejecutar
from ayudas.solver import solvers_disponibles
from ayudas.validacion import ErrorValidacion


def main():
    ap = argparse.ArgumentParser(description="Optimización de distribución de ayudas humanitarias")
    ap.add_argument("escenario", help="archivo .json o carpeta con CSV")
    ap.add_argument("--solver", default=None, choices=["HiGHS", "CBC"])
    ap.add_argument("--csv", help="carpeta donde exportar los resultados")
    ap.add_argument("--lp", help="archivo donde guardar el modelo en formato LP")
    a = ap.parse_args()
    try:
        esc = carga.cargar_escenario(a.escenario)
        if a.lp:
            construir_modelo(esc).exportar_lp(a.lp)
        res = ejecutar(esc, a.solver or solvers_disponibles()[0], progreso=print)
    except (carga.ErrorCarga, ErrorValidacion) as e:
        print(e, file=sys.stderr)
        return 1
    print("\n" + resumen_texto(res))
    for z in res.por_zona:
        print(f"  {z['zona']:<28s} {z['prioridad']:<8s} cobertura {z['cobertura']:6.1f}%")
    for o in res.observaciones:
        print("  •", o)
    if res.violaciones:
        print("VIOLACIONES:", *res.violaciones, sep="\n  ")
    if a.csv:
        exportar_csv(res, a.csv)
        print("Resultados exportados en", a.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
