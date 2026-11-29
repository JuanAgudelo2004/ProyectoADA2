"""Entidades del dominio. No dependen del solver ni de la interfaz."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

PRIORIDADES_POR_DEFECTO = {"Crítica": 4.0, "Alta": 3.0, "Media": 2.0, "Baja": 1.0}


@dataclass
class TipoAyuda:
    nombre: str
    unidad: str = "unidad"
    divisible: bool = False        # False -> variable entera; True -> continua
    peso_carga: float = 1.0        # unidades de carga que ocupa una unidad (w_t)
    importancia: float = 1.0       # prioridad diferenciada por tipo (alpha_t)


@dataclass
class Centro:
    nombre: str
    activo: bool = True
    despacho_max: Optional[float] = None          # en unidades de carga; None = sin límite
    inventario: dict = field(default_factory=dict)  # tipo -> cantidad
    reserva: dict = field(default_factory=dict)     # tipo -> reserva mínima a conservar


@dataclass
class Zona:
    nombre: str
    poblacion: float = 0
    prioridad: str = "Media"
    demanda: dict = field(default_factory=dict)     # tipo -> cantidad
    cobertura_minima: float = 0.0                   # fracción [0,1] de cada demanda


@dataclass
class Ruta:
    origen: str
    destino: str
    disponible: bool = True
    costo: float = 0.0                              # costo por unidad de carga
    capacidad: Optional[float] = None               # unidades de carga; None = sin límite
    envio_minimo: float = 0.0                       # carga mínima si la ruta se usa
    tipos_excluidos: list = field(default_factory=list)


@dataclass
class Parametros:
    presupuesto_transporte: Optional[float] = None  # límite global de costo
    carga_total_max: Optional[float] = None         # límite global de carga transportada
    peso_costo: Optional[float] = None              # lambda; None = automático
    tiempo_limite: float = 60.0                     # segundos
    gap_relativo: float = 1e-6


@dataclass
class Escenario:
    nombre: str = "Escenario nuevo"
    descripcion: str = ""
    tipos: list = field(default_factory=list)
    prioridades: dict = field(default_factory=lambda: dict(PRIORIDADES_POR_DEFECTO))
    centros: list = field(default_factory=list)
    zonas: list = field(default_factory=list)
    rutas: list = field(default_factory=list)
    parametros: Parametros = field(default_factory=Parametros)

    # ---------- búsquedas ----------
    def tipo(self, nombre):
        return next((t for t in self.tipos if t.nombre == nombre), None)

    def centro(self, nombre):
        return next((c for c in self.centros if c.nombre == nombre), None)

    def zona(self, nombre):
        return next((z for z in self.zonas if z.nombre == nombre), None)

    def ruta(self, origen, destino):
        return next((r for r in self.rutas if r.origen == origen and r.destino == destino), None)

    # ---------- renombrar / eliminar con propagación ----------
    def renombrar_tipo(self, viejo, nuevo):
        for c in self.centros:
            for d in (c.inventario, c.reserva):
                if viejo in d:
                    d[nuevo] = d.pop(viejo)
        for z in self.zonas:
            if viejo in z.demanda:
                z.demanda[nuevo] = z.demanda.pop(viejo)
        for r in self.rutas:
            r.tipos_excluidos = [nuevo if t == viejo else t for t in r.tipos_excluidos]
        self.tipo(viejo).nombre = nuevo

    def eliminar_tipo(self, nombre):
        self.tipos = [t for t in self.tipos if t.nombre != nombre]
        for c in self.centros:
            c.inventario.pop(nombre, None)
            c.reserva.pop(nombre, None)
        for z in self.zonas:
            z.demanda.pop(nombre, None)
        for r in self.rutas:
            r.tipos_excluidos = [t for t in r.tipos_excluidos if t != nombre]

    def renombrar_centro(self, viejo, nuevo):
        for r in self.rutas:
            if r.origen == viejo:
                r.origen = nuevo
        self.centro(viejo).nombre = nuevo

    def eliminar_centro(self, nombre):
        self.centros = [c for c in self.centros if c.nombre != nombre]
        self.rutas = [r for r in self.rutas if r.origen != nombre]

    def renombrar_zona(self, viejo, nuevo):
        for r in self.rutas:
            if r.destino == viejo:
                r.destino = nuevo
        self.zona(viejo).nombre = nuevo

    def eliminar_zona(self, nombre):
        self.zonas = [z for z in self.zonas if z.nombre != nombre]
        self.rutas = [r for r in self.rutas if r.destino != nombre]

    def renombrar_prioridad(self, viejo, nuevo):
        self.prioridades[nuevo] = self.prioridades.pop(viejo)
        for z in self.zonas:
            if z.prioridad == viejo:
                z.prioridad = nuevo

    # ---------- serialización ----------
    def a_dict(self):
        return {
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "tipos_ayuda": [vars(t).copy() for t in self.tipos],
            "prioridades": dict(self.prioridades),
            "centros": [
                {"nombre": c.nombre, "activo": c.activo, "despacho_max": c.despacho_max,
                 "inventario": dict(c.inventario), "reserva": dict(c.reserva)}
                for c in self.centros],
            "zonas": [
                {"nombre": z.nombre, "poblacion": z.poblacion, "prioridad": z.prioridad,
                 "cobertura_minima": z.cobertura_minima, "demanda": dict(z.demanda)}
                for z in self.zonas],
            "rutas": [
                {"origen": r.origen, "destino": r.destino, "disponible": r.disponible,
                 "costo": r.costo, "capacidad": r.capacidad, "envio_minimo": r.envio_minimo,
                 "tipos_excluidos": list(r.tipos_excluidos)}
                for r in self.rutas],
            "parametros": vars(self.parametros).copy(),
        }

    @staticmethod
    def desde_dict(d):
        """Construye un escenario desde un diccionario (tolerante a campos ausentes)."""
        def filtra(cls, dic):
            return cls(**{k: v for k, v in dic.items() if k in cls.__dataclass_fields__})

        esc = Escenario(nombre=d.get("nombre", "Escenario"), descripcion=d.get("descripcion", ""))
        esc.tipos = [filtra(TipoAyuda, t) for t in d.get("tipos_ayuda", [])]
        esc.prioridades = {k: float(v) for k, v in d.get("prioridades", PRIORIDADES_POR_DEFECTO).items()}
        esc.centros = [filtra(Centro, c) for c in d.get("centros", [])]
        esc.zonas = [filtra(Zona, z) for z in d.get("zonas", [])]
        esc.rutas = [filtra(Ruta, r) for r in d.get("rutas", [])]
        esc.parametros = filtra(Parametros, d.get("parametros", {}))
        return esc
