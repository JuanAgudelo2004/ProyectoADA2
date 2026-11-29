"""Validación de la información del escenario antes de construir el modelo.

Devuelve errores (impiden optimizar) y advertencias (se puede optimizar,
pero el usuario debe saberlo), siempre con mensajes comprensibles.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .modelo_datos import Escenario

EPS = 1e-9


@dataclass
class InformeValidacion:
    errores: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)

    @property
    def es_valido(self):
        return not self.errores

    def texto(self):
        lineas = []
        for e in self.errores:
            lineas.append(f"[ERROR] {e}")
        for a in self.advertencias:
            lineas.append(f"[AVISO] {a}")
        if not lineas:
            lineas.append("Sin errores ni advertencias.")
        return "\n".join(lineas)


class ErrorValidacion(Exception):
    def __init__(self, informe: InformeValidacion):
        super().__init__("El escenario contiene errores:\n" + informe.texto())
        self.informe = informe


def _es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def _es_entero(v):
    return abs(v - round(v)) <= 1e-9


def _duplicados(nombres):
    vistos, dup = set(), set()
    for n in nombres:
        (dup if n in vistos else vistos).add(n)
    return sorted(dup)


def validar(esc: Escenario) -> InformeValidacion:
    inf = InformeValidacion()
    err, av = inf.errores.append, inf.advertencias.append

    # ---- estructura mínima ----
    if not esc.tipos:
        err("No hay tipos de ayuda registrados.")
    if not esc.centros:
        err("No hay centros de almacenamiento registrados.")
    if not esc.zonas:
        err("No hay zonas afectadas registradas.")
    if not esc.prioridades:
        err("No hay niveles de prioridad definidos.")

    # ---- nombres ----
    for etiqueta, lista in (("tipo de ayuda", esc.tipos), ("centro", esc.centros), ("zona", esc.zonas)):
        for item in lista:
            if not str(item.nombre).strip():
                err(f"Hay un {etiqueta} sin nombre.")
        for d in _duplicados([i.nombre for i in lista]):
            err(f"El nombre de {etiqueta} «{d}» está repetido.")

    # ---- prioridades ----
    for nombre, peso in esc.prioridades.items():
        if not _es_numero(peso) or peso <= 0:
            err(f"La prioridad «{nombre}» debe tener un peso numérico mayor que 0 (valor: {peso}).")

    # ---- tipos ----
    for t in esc.tipos:
        if not _es_numero(t.peso_carga) or t.peso_carga <= 0:
            err(f"Tipo «{t.nombre}»: el peso de carga debe ser mayor que 0.")
        if not _es_numero(t.importancia) or t.importancia <= 0:
            err(f"Tipo «{t.nombre}»: la importancia debe ser mayor que 0.")

    nombres_tipos = {t.nombre for t in esc.tipos}
    nombres_centros = {c.nombre for c in esc.centros}
    nombres_zonas = {z.nombre for z in esc.zonas}

    # ---- centros ----
    for c in esc.centros:
        if c.despacho_max is not None and (not _es_numero(c.despacho_max) or c.despacho_max < 0):
            err(f"Centro «{c.nombre}»: la capacidad de despacho no puede ser negativa.")
        for tipo, cant in c.inventario.items():
            if tipo not in nombres_tipos:
                err(f"Centro «{c.nombre}»: el inventario menciona el tipo inexistente «{tipo}».")
                continue
            if not _es_numero(cant) or cant < 0:
                err(f"Centro «{c.nombre}»: el inventario de «{tipo}» debe ser un número ≥ 0 (valor: {cant}).")
            elif not esc.tipo(tipo).divisible and not _es_entero(cant):
                err(f"Centro «{c.nombre}»: «{tipo}» es indivisible, su inventario debe ser entero (valor: {cant}).")
        for tipo, res in c.reserva.items():
            if tipo not in nombres_tipos:
                err(f"Centro «{c.nombre}»: la reserva menciona el tipo inexistente «{tipo}».")
                continue
            if not _es_numero(res) or res < 0:
                err(f"Centro «{c.nombre}»: la reserva de «{tipo}» debe ser ≥ 0.")
            elif res > c.inventario.get(tipo, 0) + EPS:
                av(f"Centro «{c.nombre}»: la reserva de «{tipo}» ({res}) supera su inventario; no podrá despachar ese tipo.")
        if c.activo and not any(r.origen == c.nombre and r.disponible for r in esc.rutas):
            av(f"Centro «{c.nombre}» está activo pero no tiene rutas disponibles.")
        if not c.activo:
            av(f"Centro «{c.nombre}» está inactivo: su inventario no se usará.")

    # ---- zonas ----
    for z in esc.zonas:
        if not _es_numero(z.poblacion) or z.poblacion <= 0:
            err(f"Zona «{z.nombre}»: la población afectada debe ser mayor que 0.")
        if z.prioridad not in esc.prioridades:
            err(f"Zona «{z.nombre}»: la prioridad «{z.prioridad}» no está definida en la tabla de prioridades.")
        if not _es_numero(z.cobertura_minima) or not (0 <= z.cobertura_minima <= 1):
            err(f"Zona «{z.nombre}»: la cobertura mínima debe estar entre 0 y 1 (valor: {z.cobertura_minima}).")
        for tipo, cant in z.demanda.items():
            if tipo not in nombres_tipos:
                err(f"Zona «{z.nombre}»: la demanda menciona el tipo inexistente «{tipo}».")
                continue
            if not _es_numero(cant) or cant < 0:
                err(f"Zona «{z.nombre}»: la demanda de «{tipo}» debe ser un número ≥ 0 (valor: {cant}).")
            elif not esc.tipo(tipo).divisible and not _es_entero(cant):
                err(f"Zona «{z.nombre}»: «{tipo}» es indivisible, su demanda debe ser entera (valor: {cant}).")
        if sum(v for v in z.demanda.values() if _es_numero(v)) <= 0:
            av(f"Zona «{z.nombre}» no tiene demanda registrada; no recibirá ayudas.")
        if not any(r.destino == z.nombre and r.disponible for r in esc.rutas):
            if any(v > 0 for v in z.demanda.values() if _es_numero(v)):
                av(f"Zona «{z.nombre}» tiene demanda pero ninguna ruta disponible: quedará sin atender.")

    # ---- rutas ----
    pares = [(r.origen, r.destino) for r in esc.rutas]
    for o, d in _duplicados(pares):
        err(f"La ruta {o} → {d} está definida más de una vez.")
    for r in esc.rutas:
        et = f"Ruta {r.origen} → {r.destino}"
        if r.origen not in nombres_centros:
            err(f"{et}: el centro de origen no existe.")
        if r.destino not in nombres_zonas:
            err(f"{et}: la zona de destino no existe.")
        if not _es_numero(r.costo) or r.costo < 0:
            err(f"{et}: el costo debe ser un número ≥ 0 (valor: {r.costo}).")
        if r.capacidad is not None and (not _es_numero(r.capacidad) or r.capacidad < 0):
            err(f"{et}: la capacidad de transporte debe ser ≥ 0.")
        if not _es_numero(r.envio_minimo) or r.envio_minimo < 0:
            err(f"{et}: el envío mínimo debe ser ≥ 0.")
        elif r.capacidad is not None and r.envio_minimo > r.capacidad + EPS:
            av(f"{et}: el envío mínimo ({r.envio_minimo}) supera su capacidad ({r.capacidad}); la ruta no podrá usarse.")
        for t in r.tipos_excluidos:
            if t not in nombres_tipos:
                err(f"{et}: excluye el tipo inexistente «{t}».")

    # ---- parámetros globales ----
    p = esc.parametros
    for nombre, v in (("presupuesto de transporte", p.presupuesto_transporte),
                      ("carga total máxima", p.carga_total_max), ("peso del costo (λ)", p.peso_costo)):
        if v is not None and (not _es_numero(v) or v < 0):
            err(f"El parámetro «{nombre}» debe ser ≥ 0.")
    if not _es_numero(p.tiempo_limite) or p.tiempo_limite <= 0:
        err("El tiempo límite del solver debe ser mayor que 0.")
    if not _es_numero(p.gap_relativo) or not (0 <= p.gap_relativo < 1):
        err("La brecha relativa (gap) debe estar en [0, 1).")

    # ---- balance global (informativo) ----
    if inf.es_valido:
        for t in esc.tipos:
            oferta = sum(max(0.0, c.inventario.get(t.nombre, 0) - c.reserva.get(t.nombre, 0))
                         for c in esc.centros if c.activo)
            demanda = sum(z.demanda.get(t.nombre, 0) for z in esc.zonas)
            if demanda > oferta + EPS:
                av(f"«{t.nombre}»: demanda total ({demanda:g}) > disponibilidad ({oferta:g}). "
                   f"Habrá demanda no atendida.")
            elif demanda == 0 and oferta > 0:
                av(f"«{t.nombre}» tiene inventario pero ninguna zona lo demanda.")
    return inf
