"""Interpretación de la solución: convierte valores de variables en indicadores de negocio."""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field

from .constructor_modelo import ModeloConstruido, EstadisticasModelo
from .solver import SolucionCruda

EPS = 1e-6


def _pct(num, den):
    return 100.0 * num / den if den > EPS else 100.0


@dataclass
class ResultadoOptimizacion:
    escenario: str
    estado: str
    solver: str
    tiempo_solver: float
    tiempo_total: float
    estadisticas: EstadisticasModelo
    valor_objetivo: float = 0.0
    beneficio: float = 0.0
    costo_total: float = 0.0
    lam: float = 0.0
    cobertura_global: float = 0.0          # % en unidades
    cobertura_ponderada: float = 0.0       # % ponderada por prioridad/población
    demanda_total: float = 0.0
    atendida_total: float = 0.0
    no_atendida_total: float = 0.0
    por_zona: list = field(default_factory=list)
    por_tipo: list = field(default_factory=list)
    matriz: list = field(default_factory=list)        # zona x tipo
    envios: list = field(default_factory=list)
    por_centro: list = field(default_factory=list)
    inventario: list = field(default_factory=list)
    rutas_usadas: list = field(default_factory=list)
    observaciones: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)
    violaciones: list = field(default_factory=list)   # salida del verificador
    minimos_relajados: bool = False
    modelo: object = None                              # ModeloConstruido (para exportar .lp)

    @property
    def tiene_solucion(self):
        return self.estado.startswith(("Óptima", "Factible"))


def interpretar(modelo: ModeloConstruido, sol: SolucionCruda, tiempo_total: float) -> ResultadoOptimizacion:
    esc = modelo.esc
    res = ResultadoOptimizacion(
        escenario=esc.nombre, estado=sol.estado, solver=sol.solver, tiempo_solver=sol.tiempo,
        tiempo_total=tiempo_total, estadisticas=modelo.estadisticas, lam=modelo.lam,
        minimos_relajados=modelo.minimos_relajados, modelo=modelo)
    if sol.mensaje:
        res.advertencias.append(sol.mensaje)
    if not sol.tiene_solucion:
        return res

    w = {t.nombre: t.peso_carga for t in esc.tipos}
    x = {k: v for k, v in sol.x.items() if v > EPS}

    # ---- envíos y costos --------------------------------------------------------------
    costo_total = 0.0
    for (c, z, t), q in sorted(x.items()):
        r = esc.ruta(c, z)
        costo = q * w[t] * r.costo
        costo_total += costo
        res.envios.append({"centro": c, "zona": z, "tipo": t, "cantidad": q, "costo": costo})
    res.costo_total = costo_total

    # ---- cobertura por zona y tipo ------------------------------------------------------
    atendida = {}
    for (c, z, t), q in x.items():
        atendida[z, t] = atendida.get((z, t), 0.0) + q
    beneficio = peso_tot = 0.0
    for z in esc.zonas:
        for t in esc.tipos:
            d = z.demanda.get(t.nombre, 0.0)
            if d <= EPS:
                continue
            a = min(atendida.get((z.nombre, t.nombre), 0.0), d)
            res.matriz.append({"zona": z.nombre, "tipo": t.nombre, "demanda": d, "atendida": a,
                               "no_atendida": d - a, "cobertura": _pct(a, d)})
            W = modelo.peso_necesidad[z.nombre, t.nombre]
            beneficio += W * a / d
            peso_tot += W
    res.beneficio = beneficio
    res.valor_objetivo = sol.valor_objetivo
    res.cobertura_ponderada = _pct(beneficio, peso_tot)

    for z in esc.zonas:
        filas = [m for m in res.matriz if m["zona"] == z.nombre]
        d = sum(m["demanda"] for m in filas)
        a = sum(m["atendida"] for m in filas)
        res.por_zona.append({"zona": z.nombre, "prioridad": z.prioridad, "poblacion": z.poblacion,
                             "demanda": d, "atendida": a, "no_atendida": d - a, "cobertura": _pct(a, d)})
    for t in esc.tipos:
        filas = [m for m in res.matriz if m["tipo"] == t.nombre]
        d = sum(m["demanda"] for m in filas)
        a = sum(m["atendida"] for m in filas)
        inv = sum(c.inventario.get(t.nombre, 0.0) for c in esc.centros if c.activo)
        res.por_tipo.append({"tipo": t.nombre, "unidad": t.unidad, "demanda": d, "atendida": a,
                             "no_atendida": d - a, "cobertura": _pct(a, d), "inventario": inv})
    res.demanda_total = sum(m["demanda"] for m in res.matriz)
    res.atendida_total = sum(m["atendida"] for m in res.matriz)
    res.no_atendida_total = res.demanda_total - res.atendida_total
    res.cobertura_global = _pct(res.atendida_total, res.demanda_total)

    # ---- centros: despacho e inventario restante -----------------------------------------
    enviado_ct, carga_c, carga_cz = {}, {}, {}
    for (c, z, t), q in x.items():
        enviado_ct[c, t] = enviado_ct.get((c, t), 0.0) + q
        carga_c[c] = carga_c.get(c, 0.0) + q * w[t]
        carga_cz[c, z] = carga_cz.get((c, z), 0.0) + q * w[t]
    for c in esc.centros:
        cap = c.despacho_max
        carga = carga_c.get(c.nombre, 0.0)
        res.por_centro.append({"centro": c.nombre, "activo": c.activo, "carga": carga,
                               "capacidad": cap, "uso": (100 * carga / cap) if cap else None})
        for t in esc.tipos:
            ini = c.inventario.get(t.nombre, 0.0)
            if ini <= 0 and enviado_ct.get((c.nombre, t.nombre), 0) <= 0:
                continue
            env = enviado_ct.get((c.nombre, t.nombre), 0.0)
            res.inventario.append({"centro": c.nombre, "tipo": t.nombre, "inicial": ini,
                                   "enviado": env, "restante": ini - env,
                                   "reserva": c.reserva.get(t.nombre, 0.0)})

    # ---- rutas utilizadas ------------------------------------------------------------------
    for (c, z), carga in sorted(carga_cz.items()):
        r = esc.ruta(c, z)
        res.rutas_usadas.append({"origen": c, "destino": z, "carga": carga, "capacidad": r.capacidad,
                                 "uso": (100 * carga / r.capacidad) if r.capacidad else None,
                                 "costo": carga * r.costo})

    res.observaciones = _explicar_faltantes(esc, modelo, res, enviado_ct, carga_c, carga_cz, costo_total)
    return res


def _explicar_faltantes(esc, modelo, res, enviado_ct, carga_c, carga_cz, costo_total):
    """Para cada necesidad no cubierta, identifica el recurso que la limita (cuello de botella)."""
    obs = []
    par = esc.parametros
    presupuesto_agotado = par.presupuesto_transporte is not None and costo_total >= par.presupuesto_transporte - 1e-6
    carga_global = sum(carga_c.values())
    carga_agotada = par.carga_total_max is not None and carga_global >= par.carga_total_max - 1e-6
    for m in res.matriz:
        if m["no_atendida"] <= EPS:
            continue
        z, t = m["zona"], m["tipo"]
        candidatos = []
        for c in esc.centros:
            r = esc.ruta(c.nombre, z)
            if c.activo and r and r.disponible and t not in r.tipos_excluidos:
                candidatos.append((c, r))
        if not candidatos:
            obs.append(f"{z} / {t}: ningún centro activo tiene una ruta habilitada que pueda llevar este tipo.")
            continue
        causas = []
        con_stock = []
        for c, r in candidatos:
            resto = c.inventario.get(t, 0.0) - c.reserva.get(t, 0.0) - enviado_ct.get((c.nombre, t), 0.0)
            if resto > EPS:
                con_stock.append((c, r))
        if not con_stock:
            causas.append("el inventario de los centros conectados se agotó")
        else:
            sat = []
            for c, r in con_stock:
                if c.despacho_max is not None and carga_c.get(c.nombre, 0) >= c.despacho_max - 1e-6:
                    sat.append(f"despacho de {c.nombre}")
                elif r.capacidad is not None and carga_cz.get((c.nombre, z), 0) >= r.capacidad - 1e-6:
                    sat.append(f"ruta {c.nombre}→{z}")
            if len(sat) == len(con_stock):
                causas.append("capacidad saturada (" + ", ".join(sat) + ")")
            elif presupuesto_agotado:
                causas.append("se agotó el presupuesto de transporte")
            elif carga_agotada:
                causas.append("se alcanzó el límite global de carga")
            else:
                causas.append("el recurso disponible se asignó a necesidades de mayor valor ponderado "
                              "o restringidas por envíos mínimos/enteros")
        obs.append(f"{z} / {t}: faltan {m['no_atendida']:g} ({100 - m['cobertura']:.1f}%) — {'; '.join(causas)}.")
    return obs


# --------------------------------------------------------------------- exportación
def exportar_csv(res: ResultadoOptimizacion, carpeta: str):
    os.makedirs(carpeta, exist_ok=True)

    def escribe(nombre, filas):
        if not filas:
            return
        with open(os.path.join(carpeta, nombre), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)

    escribe("cobertura_por_zona.csv", res.por_zona)
    escribe("cobertura_por_tipo.csv", res.por_tipo)
    escribe("cobertura_zona_tipo.csv", res.matriz)
    escribe("envios.csv", res.envios)
    escribe("centros.csv", res.por_centro)
    escribe("inventario_restante.csv", res.inventario)
    escribe("rutas_usadas.csv", res.rutas_usadas)
    with open(os.path.join(carpeta, "resumen.txt"), "w", encoding="utf-8") as f:
        f.write(resumen_texto(res))


def resumen_texto(res: ResultadoOptimizacion) -> str:
    est = res.estadisticas
    lineas = [
        f"Escenario: {res.escenario}",
        f"Estado de la solución: {res.estado}",
        f"Solver: {res.solver}   |   Tiempo de solver: {res.tiempo_solver:.3f} s",
        f"Modelo: {est.texto()}",
    ]
    if res.tiene_solucion:
        lineas += [
            f"Valor de la función objetivo: {res.valor_objetivo:.4f}",
            f"Cobertura global (unidades): {res.cobertura_global:.2f}%",
            f"Cobertura ponderada (prioridad y población): {res.cobertura_ponderada:.2f}%",
            f"Demanda atendida / no atendida: {res.atendida_total:g} / {res.no_atendida_total:g}",
            f"Costo total estimado de transporte: {res.costo_total:.2f}",
        ]
    return "\n".join(lineas)
