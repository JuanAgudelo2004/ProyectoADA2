"""Construcción AUTOMÁTICA del modelo matemático a partir de un Escenario.

Formulación (detalle y justificación en el informe, secciones 3-9)
-------------------------------------------------------------------
Conjuntos     C centros activos, Z zonas, T tipos de ayuda.
Arcos         A = {(c,z,t) : ruta c->z disponible, t no excluido, d_zt>0, y existe
                 inventario despachable de t en c}
Variables     x_czt >= 0   unidades del tipo t enviadas de c a z
                          (entera si t es indivisible, continua si es divisible)
              u_cz in {0,1} ruta usada (solo si la ruta tiene envío mínimo > 0)

Objetivo      max  sum_{(z,t)} v_zt * y_zt  -  lambda * sum_{(c,z,t)} cu_czt * x_czt
              con  y_zt = sum_c x_czt   y   v_zt = pi_z * alpha_t * n_z / d_zt

Restricciones (1) inventario  (2) despacho  (3) capacidad de ruta  (4) rutas
              bloqueadas (no se crean variables)  (5) y_zt <= d_zt  (8) x >= 0
              (9) integralidad  + adicionales: reserva, cobertura mínima,
              envío mínimo por ruta, presupuesto, carga global, exclusiones.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pulp

from .modelo_datos import Escenario

EPS = 1e-9


@dataclass
class EstadisticasModelo:
    n_variables: int = 0
    n_continuas: int = 0
    n_enteras: int = 0
    n_binarias: int = 0
    n_restricciones: int = 0
    n_necesidades: int = 0         # pares (zona, tipo) con demanda > 0
    tipo_modelo: str = "PL"

    def texto(self):
        return (f"{self.tipo_modelo}: {self.n_variables} variables "
                f"({self.n_continuas} continuas, {self.n_enteras} enteras, {self.n_binarias} binarias), "
                f"{self.n_restricciones} restricciones")


@dataclass
class ModeloConstruido:
    esc: Escenario
    prob: pulp.LpProblem
    x: dict = field(default_factory=dict)            # (c,z,t) -> variable
    u: dict = field(default_factory=dict)            # (c,z)   -> variable binaria
    valor_unitario: dict = field(default_factory=dict)  # (z,t) -> v_zt
    peso_necesidad: dict = field(default_factory=dict)  # (z,t) -> W_zt = pi*alpha*n
    lam: float = 0.0
    estadisticas: EstadisticasModelo = field(default_factory=EstadisticasModelo)
    minimos_relajados: bool = False
    minimos_inalcanzables: list = field(default_factory=list)
    notas: list = field(default_factory=list)

    def exportar_lp(self, ruta):
        """Escribe el modelo en formato CPLEX-LP (legible por humanos y por cualquier solver)."""
        self.prob.writeLP(ruta)

    def resumen(self):
        return self.estadisticas.texto()


def _cota_entera(valor, entera):
    return math.floor(valor + 1e-9) if entera else valor


def construir_modelo(esc: Escenario, relajar_minimos: bool = False) -> ModeloConstruido:
    inf = float("inf")
    par = esc.parametros
    idx_c = {c.nombre: i for i, c in enumerate(esc.centros)}
    idx_z = {z.nombre: i for i, z in enumerate(esc.zonas)}
    idx_t = {t.nombre: i for i, t in enumerate(esc.tipos)}
    activos = [c for c in esc.centros if c.activo]
    w = {t.nombre: t.peso_carga for t in esc.tipos}
    alpha = {t.nombre: t.importancia for t in esc.tipos}
    divisible = {t.nombre: t.divisible for t in esc.tipos}

    prob = pulp.LpProblem("Distribucion_Ayudas_Humanitarias", pulp.LpMaximize)
    modelo = ModeloConstruido(esc=esc, prob=prob, minimos_relajados=relajar_minimos)

    # ---------------- disponibilidad despachable b_ct = inventario - reserva -------------
    b = {}
    for c in activos:
        for t in esc.tipos:
            b[c.nombre, t.nombre] = max(0.0, c.inventario.get(t.nombre, 0.0) - c.reserva.get(t.nombre, 0.0))

    rutas = {(r.origen, r.destino): r for r in esc.rutas
             if r.disponible and r.origen in idx_c and r.destino in idx_z
             and esc.centro(r.origen).activo}

    # ---------------- necesidades y valor unitario v_zt = pi_z * alpha_t * n_z / d_zt ------
    necesidades = {}
    for z in esc.zonas:
        for t in esc.tipos:
            d = z.demanda.get(t.nombre, 0.0)
            if d > EPS:
                necesidades[z.nombre, t.nombre] = d
                W = esc.prioridades[z.prioridad] * alpha[t.nombre] * z.poblacion
                modelo.peso_necesidad[z.nombre, t.nombre] = W
                modelo.valor_unitario[z.nombre, t.nombre] = W / d

    # ---------------- variables de decisión x_czt ------------------------------------------
    cota = {}
    for (o, d_), r in rutas.items():
        c = esc.centro(o)
        K = r.capacidad if r.capacidad is not None else inf
        D = c.despacho_max if c.despacho_max is not None else inf
        for t in esc.tipos:
            tn = t.nombre
            if tn in r.tipos_excluidos or (d_, tn) not in necesidades:
                continue
            ub = min(b[o, tn], necesidades[d_, tn], K / w[tn], D / w[tn])
            ub = _cota_entera(ub, not divisible[tn])
            if ub <= EPS:
                continue
            cat = pulp.LpContinuous if divisible[tn] else pulp.LpInteger
            nombre = f"x_{idx_c[o]}_{idx_z[d_]}_{idx_t[tn]}"
            modelo.x[o, d_, tn] = pulp.LpVariable(nombre, lowBound=0, upBound=ub, cat=cat)
            cota[o, d_, tn] = ub

    X = modelo.x
    por_ct, por_zt, por_cz, por_c = {}, {}, {}, {}
    for (o, d_, tn), var in X.items():
        por_ct.setdefault((o, tn), []).append(var)
        por_zt.setdefault((d_, tn), []).append(var)
        por_cz.setdefault((o, d_), []).append((tn, var))
        por_c.setdefault(o, []).append((tn, var))

    # ---------------- función objetivo ---------------------------------------------------------
    costo_unit = {k: rutas[k[0], k[1]].costo * w[k[2]] for k in X}
    if par.peso_costo is not None:
        modelo.lam = par.peso_costo
    elif X and max(costo_unit.values()) > 0:
        marg_min = min(modelo.valor_unitario[z, t] for (_, z, t) in X)
        modelo.lam = 0.01 * marg_min / max(costo_unit.values())
        modelo.notas.append(f"λ automático = {modelo.lam:.3g} (el costo sólo desempata entre soluciones de igual cobertura).")
    beneficio = pulp.lpSum(modelo.valor_unitario[z, t] * v for (o, z, t), v in X.items())
    penalizacion = pulp.lpSum(costo_unit[k] * v for k, v in X.items())
    prob += beneficio - modelo.lam * penalizacion, "Cobertura_ponderada_menos_costo"

    # ---------------- (1) inventario (incluye la reserva mínima) --------------------------------
    for (o, tn), vars_ in por_ct.items():
        prob += pulp.lpSum(vars_) <= b[o, tn], f"inv_{idx_c[o]}_{idx_t[tn]}"

    # ---------------- (2) capacidad de despacho del centro --------------------------------------
    for o, lista in por_c.items():
        D = esc.centro(o).despacho_max
        if D is not None:
            prob += pulp.lpSum(w[tn] * v for tn, v in lista) <= D, f"desp_{idx_c[o]}"

    # ---------------- (3) capacidad de transporte de la ruta ------------------------------------
    for (o, d_), lista in por_cz.items():
        K = rutas[o, d_].capacidad
        if K is not None:
            prob += pulp.lpSum(w[tn] * v for tn, v in lista) <= K, f"ruta_{idx_c[o]}_{idx_z[d_]}"

    # ---------------- (5)/(6) demanda: lo atendido no supera lo demandado -----------------------
    for (d_, tn), vars_ in por_zt.items():
        prob += pulp.lpSum(vars_) <= necesidades[d_, tn], f"dem_{idx_z[d_]}_{idx_t[tn]}"

    # ---------------- adicional A: cobertura mínima por zona ------------------------------------
    for (d_, tn), d in necesidades.items():
        theta = esc.zona(d_).cobertura_minima
        if theta <= 0:
            continue
        if (d_, tn) not in por_zt:
            modelo.minimos_inalcanzables.append((d_, tn))
            continue
        if not relajar_minimos:
            requerido = theta * d
            if not divisible[tn]:
                requerido = math.ceil(requerido - 1e-9)
            prob += pulp.lpSum(por_zt[d_, tn]) >= requerido, f"min_{idx_z[d_]}_{idx_t[tn]}"

    # ---------------- adicional B: envío mínimo por ruta usada (binarias) -----------------------
    for (o, d_), lista in por_cz.items():
        r = rutas[o, d_]
        if r.envio_minimo <= EPS:
            continue
        c = esc.centro(o)
        K = r.capacidad if r.capacidad is not None else inf
        D = c.despacho_max if c.despacho_max is not None else inf
        M = min(K, D, sum(w[tn] * cota[o, d_, tn] for tn, _ in lista))
        u = pulp.LpVariable(f"u_{idx_c[o]}_{idx_z[d_]}", cat=pulp.LpBinary)
        modelo.u[o, d_] = u
        carga = pulp.lpSum(w[tn] * v for tn, v in lista)
        prob += carga <= M * u, f"lotmax_{idx_c[o]}_{idx_z[d_]}"
        prob += carga >= r.envio_minimo * u, f"lotmin_{idx_c[o]}_{idx_z[d_]}"

    # ---------------- adicional C: límites globales de transporte -------------------------------
    if par.presupuesto_transporte is not None and X:
        prob += pulp.lpSum(costo_unit[k] * v for k, v in X.items()) <= par.presupuesto_transporte, "presupuesto"
    if par.carga_total_max is not None and X:
        prob += pulp.lpSum(w[k[2]] * v for k, v in X.items()) <= par.carga_total_max, "carga_total"

    # ---------------- estadísticas del modelo ---------------------------------------------------
    st = modelo.estadisticas
    st.n_binarias = len(modelo.u)
    st.n_enteras = sum(1 for (_, _, tn) in X if not divisible[tn])
    st.n_continuas = len(X) - st.n_enteras
    st.n_variables = len(X) + len(modelo.u)
    st.n_restricciones = len(prob.constraints)
    st.n_necesidades = len(necesidades)
    if st.n_enteras + st.n_binarias == 0:
        st.tipo_modelo = "PL"
    elif st.n_continuas == 0:
        st.tipo_modelo = "PLE"
    else:
        st.tipo_modelo = "PLEM"
    return modelo
