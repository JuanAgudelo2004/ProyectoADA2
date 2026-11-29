"""Orquestación: Datos → Validación → Modelo → Solver → Solución → Interpretación."""
from __future__ import annotations

import time

from .constructor_modelo import construir_modelo
from .modelo_datos import Escenario
from .resultados import ResultadoOptimizacion, interpretar
from .solver import ESTADO_INFACTIBLE, resolver
from .validacion import ErrorValidacion, validar
from .verificador import verificar


def ejecutar(esc: Escenario, nombre_solver: str = "HiGHS", progreso=None) -> ResultadoOptimizacion:
    """Ejecuta el flujo completo. `progreso` es un callback opcional que recibe mensajes de texto."""
    avisar = progreso or (lambda m: None)
    t0 = time.perf_counter()

    avisar("1/6 Validando la información del escenario...")
    informe = validar(esc)
    if not informe.es_valido:
        raise ErrorValidacion(informe)

    avisar("2/6 Generando variables y 3/6 construyendo función objetivo y restricciones...")
    modelo = construir_modelo(esc)
    avisar(f"     {modelo.resumen()}")

    avisar(f"4/6 Ejecutando el solver ({nombre_solver})...")
    sol = resolver(modelo, nombre_solver)

    relajado = False
    if (sol.estado == ESTADO_INFACTIBLE or modelo.minimos_inalcanzables) and \
            any(z.cobertura_minima > 0 for z in esc.zonas):
        avisar("     Las coberturas mínimas no pueden cumplirse todas a la vez: se relajan y se reoptimiza.")
        modelo = construir_modelo(esc, relajar_minimos=True)
        sol = resolver(modelo, nombre_solver)
        relajado = True

    avisar("5/6 Interpretando la solución...")
    res = interpretar(modelo, sol, time.perf_counter() - t0)
    res.advertencias = list(informe.advertencias) + res.advertencias
    if relajado:
        res.advertencias.insert(0, "Las coberturas mínimas por zona eran incompatibles con los recursos/rutas "
                                   "disponibles; se resolvió SIN esa restricción.")
    if res.tiene_solucion:
        avisar("6/6 Verificando factibilidad de la solución de forma independiente...")
        res.violaciones = verificar(esc, sol.x, comprobar_minimos=not relajado)
    res.tiempo_total = time.perf_counter() - t0
    avisar("Listo.")
    return res
