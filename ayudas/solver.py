"""Ejecución del solver sobre el modelo construido (CBC por defecto; HiGHS alternativo)."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import pulp

from .constructor_modelo import ModeloConstruido

ESTADO_OPTIMO = "Óptima"
ESTADO_FACTIBLE = "Factible (no se garantiza optimalidad)"
ESTADO_INFACTIBLE = "Infactible"
ESTADO_NO_ACOTADO = "No acotada"
ESTADO_SIN_SOLUCION = "Sin solución"


@dataclass
class SolucionCruda:
    estado: str
    solver: str
    tiempo: float                                  # segundos de resolución
    valor_objetivo: float = 0.0
    x: dict = field(default_factory=dict)          # (c,z,t) -> cantidad
    u: dict = field(default_factory=dict)          # (c,z)   -> 0/1
    mensaje: str = ""

    @property
    def tiene_solucion(self):
        return self.estado in (ESTADO_OPTIMO, ESTADO_FACTIBLE)


def solvers_disponibles():
    disponibles = pulp.listSolvers(onlyAvailable=True)
    nombres = []
    if "HiGHS" in disponibles:      # solver por defecto: es el más rápido en las pruebas del informe
        nombres.append("HiGHS")
    if "PULP_CBC_CMD" in disponibles:
        nombres.append("CBC")
    return nombres


def _crear_solver(nombre, tiempo_limite, gap, msg):
    if nombre == "HiGHS":
        return pulp.HiGHS(msg=msg, timeLimit=tiempo_limite, gapRel=gap), "HiGHS"
    return pulp.PULP_CBC_CMD(msg=msg, timeLimit=tiempo_limite, gapRel=gap), "CBC (COIN-OR)"


def resolver(modelo: ModeloConstruido, nombre_solver: str = "HiGHS", mostrar_log: bool = False) -> SolucionCruda:
    par = modelo.esc.parametros
    disponibles = solvers_disponibles()
    if not disponibles:
        raise RuntimeError("No hay ningún solver disponible (instale PuLP con CBC o highspy).")
    if nombre_solver not in disponibles:
        nombre_solver = disponibles[0]

    # Modelo vacío: ninguna variable (nada se puede enviar). Solución trivial óptima.
    if modelo.estadisticas.n_variables == 0:
        return SolucionCruda(ESTADO_OPTIMO, "ninguno (modelo vacío)", 0.0,
                             mensaje="No existe ningún envío posible con los datos actuales.")

    solver, etiqueta = _crear_solver(nombre_solver, par.tiempo_limite, par.gap_relativo, mostrar_log)
    t0 = time.perf_counter()
    modelo.prob.solve(solver)
    tiempo = time.perf_counter() - t0

    estado_pulp = pulp.LpStatus[modelo.prob.status]
    sol = SolucionCruda(ESTADO_SIN_SOLUCION, etiqueta, tiempo)
    if estado_pulp == "Optimal":
        sol.estado = ESTADO_OPTIMO
        if getattr(modelo.prob, "sol_status", 1) == pulp.LpSolutionIntegerFeasible:
            sol.estado = ESTADO_FACTIBLE
            sol.mensaje = "Se alcanzó el límite de tiempo/brecha; la mejor solución entera encontrada no es necesariamente óptima."
    elif estado_pulp == "Infeasible":
        sol.estado = ESTADO_INFACTIBLE
        return sol
    elif estado_pulp == "Unbounded":
        sol.estado = ESTADO_NO_ACOTADO
        return sol
    else:
        # Algunos solvers devuelven "Not Solved" al agotar el tiempo aunque tengan incumbente.
        con_valores = any(v.value() is not None for v in modelo.x.values())
        if con_valores and any((v.value() or 0) > 0 for v in modelo.x.values()):
            sol.estado = ESTADO_FACTIBLE
            sol.mensaje = "Límite de tiempo alcanzado con solución factible."
        else:
            return sol

    # Lectura de valores: se redondean las enteras para eliminar ruido numérico.
    for clave, var in modelo.x.items():
        val = var.value() or 0.0
        if var.cat == pulp.LpInteger:
            val = float(round(val))
        elif abs(val) < 1e-7:
            val = 0.0
        sol.x[clave] = val
    for clave, var in modelo.u.items():
        sol.u[clave] = int(round(var.value() or 0.0))
    sol.valor_objetivo = pulp.value(modelo.prob.objective) or 0.0
    return sol
