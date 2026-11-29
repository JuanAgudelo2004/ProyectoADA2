"""Verificación INDEPENDIENTE de la solución.

No usa PuLP ni el modelo construido: recalcula desde los datos del escenario cada una de
las restricciones del enunciado (1-10) y las adicionales. Sirve como prueba de que el
modelo construido automáticamente es coherente con las reglas del negocio.
"""
from __future__ import annotations

from .modelo_datos import Escenario

TOL = 1e-6


def verificar(esc: Escenario, x: dict, comprobar_minimos: bool = True) -> list:
    """x: {(centro, zona, tipo): cantidad}. Devuelve la lista de violaciones (vacía = factible)."""
    v = []
    w = {t.nombre: t.peso_carga for t in esc.tipos}
    div = {t.nombre: t.divisible for t in esc.tipos}
    par = esc.parametros

    envio_ct, carga_c, carga_cz, recibido = {}, {}, {}, {}
    costo, carga_total = 0.0, 0.0
    for (c, z, t), q in x.items():
        if q < -TOL:                                                    # (8) no negatividad
            v.append(f"Cantidad negativa en {c}→{z} ({t}): {q}")
        if q <= TOL:
            continue
        centro, zona, ruta = esc.centro(c), esc.zona(z), esc.ruta(c, z)
        if centro is None or zona is None or ruta is None:
            v.append(f"Envío por una ruta inexistente {c}→{z}")
            continue
        if not ruta.disponible:                                         # (4) ruta bloqueada
            v.append(f"Envío por la ruta bloqueada {c}→{z}")
        if not centro.activo:
            v.append(f"Envío desde el centro inactivo {c}")
        if t in ruta.tipos_excluidos:
            v.append(f"El tipo «{t}» está excluido en la ruta {c}→{z}")
        if not div[t] and abs(q - round(q)) > TOL:                      # (9) integralidad
            v.append(f"«{t}» es indivisible pero se enviaron {q} en {c}→{z}")
        envio_ct[c, t] = envio_ct.get((c, t), 0.0) + q
        carga_c[c] = carga_c.get(c, 0.0) + q * w[t]
        carga_cz[c, z] = carga_cz.get((c, z), 0.0) + q * w[t]
        recibido[z, t] = recibido.get((z, t), 0.0) + q
        costo += q * w[t] * ruta.costo
        carga_total += q * w[t]

    for (c, t), q in envio_ct.items():                                  # (1) inventario (+reserva)
        centro = esc.centro(c)
        disp = centro.inventario.get(t, 0.0) - centro.reserva.get(t, 0.0)
        if q > disp + TOL:
            v.append(f"{c} despacha {q:g} de «{t}» pero sólo dispone de {disp:g}")
    for c, carga in carga_c.items():                                    # (2) despacho
        cap = esc.centro(c).despacho_max
        if cap is not None and carga > cap + TOL:
            v.append(f"{c} supera su capacidad de despacho ({carga:g} > {cap:g})")
    for (c, z), carga in carga_cz.items():                              # (3) capacidad de ruta
        r = esc.ruta(c, z)
        if r.capacidad is not None and carga > r.capacidad + TOL:
            v.append(f"Ruta {c}→{z} supera su capacidad ({carga:g} > {r.capacidad:g})")
        if r.envio_minimo > TOL and TOL < carga < r.envio_minimo - TOL:
            v.append(f"Ruta {c}→{z} usada con {carga:g} < envío mínimo {r.envio_minimo:g}")
    for (z, t), q in recibido.items():                                  # (5) demanda
        d = esc.zona(z).demanda.get(t, 0.0)
        if q > d + TOL:
            v.append(f"La zona {z} recibe {q:g} de «{t}» pero demanda {d:g}")
    if comprobar_minimos:                                               # cobertura mínima
        for z in esc.zonas:
            for t, d in z.demanda.items():
                if d > 0 and z.cobertura_minima > 0 and recibido.get((z.nombre, t), 0.0) < z.cobertura_minima * d - TOL:
                    v.append(f"La zona {z.nombre} no alcanza su cobertura mínima en «{t}»")
    if par.presupuesto_transporte is not None and costo > par.presupuesto_transporte + TOL:
        v.append(f"El costo {costo:.2f} supera el presupuesto {par.presupuesto_transporte:.2f}")
    if par.carga_total_max is not None and carga_total > par.carga_total_max + TOL:
        v.append(f"La carga total {carga_total:g} supera el límite global {par.carga_total_max:g}")
    return v
