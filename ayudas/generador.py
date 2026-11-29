"""Generación de escenarios de prueba (reproducibles mediante semilla) y escenarios de ejemplo."""
from __future__ import annotations

import math
import random

from .modelo_datos import (Centro, Escenario, Parametros, Ruta, TipoAyuda, Zona,
                           PRIORIDADES_POR_DEFECTO)

# nombre, unidad, divisible, peso_carga, importancia, consumo por persona
CATALOGO = [
    ("Kit de mercado", "kit", False, 1.0, 1.0, 0.25),
    ("Agua", "litro", True, 0.05, 1.2, 6.0),
    ("Kit de aseo", "kit", False, 0.5, 1.0, 0.25),
    ("Kit de cocina", "kit", False, 0.8, 1.0, 0.2),
    ("Kit de descanso", "kit", False, 1.2, 1.0, 0.25),
    ("Kit primera infancia", "kit", False, 0.5, 1.5, 0.06),
    ("Medicamentos básicos", "caja", False, 0.2, 1.5, 0.1),
    ("Carpas", "unidad", False, 2.0, 1.0, 0.05),
    ("Cobijas", "unidad", False, 0.3, 1.0, 0.5),
    ("Alimento infantil", "kg", True, 1.0, 1.3, 0.1),
]


def escenario_conceptual() -> Escenario:
    """3 centros, 5 zonas, 4 tipos; demanda > disponibilidad; una ruta bloqueada (ver enunciado §18)."""
    esc = Escenario(nombre="Escenario conceptual 3x5x4",
                    descripcion="Escenario de referencia: 3 centros, 5 zonas, 4 tipos de ayuda, escasez, "
                                "una ruta bloqueada, capacidades y costos heterogéneos.")
    esc.tipos = [
        TipoAyuda("Kit de mercado", "kit", False, 1.0, 1.0),
        TipoAyuda("Agua", "litro", True, 0.05, 1.2),
        TipoAyuda("Kit de aseo", "kit", False, 0.5, 1.0),
        TipoAyuda("Kit primera infancia", "kit", False, 0.5, 1.5),
    ]
    esc.centros = [
        Centro("Centro Norte", True, 380, {"Kit de mercado": 120, "Agua": 4000, "Kit de aseo": 150,
                                            "Kit primera infancia": 30}, {"Kit primera infancia": 5}),
        Centro("Centro Sur", True, 260, {"Kit de mercado": 80, "Agua": 3000, "Kit de aseo": 60,
                                          "Kit primera infancia": 40}),
        Centro("Centro Occidente", True, 220, {"Kit de mercado": 60, "Agua": 2500, "Kit de aseo": 90}),
    ]
    esc.zonas = [
        Zona("Barrio El Retiro", 1200, "Crítica", {"Kit de mercado": 90, "Agua": 3600, "Kit de aseo": 110,
                                                   "Kit primera infancia": 30}, 0.30),
        Zona("Vereda La Esperanza", 800, "Alta", {"Kit de mercado": 70, "Agua": 2400, "Kit de aseo": 60,
                                                  "Kit primera infancia": 20}),
        Zona("Comuna Norte", 1500, "Media", {"Kit de mercado": 110, "Agua": 4200, "Kit de aseo": 130,
                                             "Kit primera infancia": 25}),
        Zona("Albergue Central", 500, "Crítica", {"Kit de mercado": 40, "Agua": 1500, "Kit de aseo": 50,
                                                  "Kit primera infancia": 15}, 0.50),
        Zona("Corregimiento Rivera", 600, "Baja", {"Kit de mercado": 45, "Agua": 1800, "Kit de aseo": 40,
                                                   "Kit primera infancia": 10}),
    ]
    N, S, O = "Centro Norte", "Centro Sur", "Centro Occidente"
    Z1, Z2, Z3, Z4, Z5 = [z.nombre for z in esc.zonas]
    esc.rutas = [
        Ruta(N, Z1, True, 2.0, 200), Ruta(N, Z2, True, 4.5, 120), Ruta(N, Z3, True, 3.0, 220),
        Ruta(N, Z4, True, 5.0, 100), Ruta(N, Z5, True, 7.5, 90, envio_minimo=10),
        Ruta(S, Z1, False, 3.0, 150),                      # ruta BLOQUEADA
        Ruta(S, Z2, True, 2.5, 130), Ruta(S, Z3, True, 6.0, 100), Ruta(S, Z4, True, 3.5, 120),
        Ruta(S, Z5, True, 4.0, 140),
        Ruta(O, Z1, True, 5.5, 100), Ruta(O, Z2, True, 6.5, 80, tipos_excluidos=["Kit primera infancia"]),
        Ruta(O, Z3, True, 2.0, 150), Ruta(O, Z5, True, 3.0, 100),   # no hay ruta Occidente→Albergue
    ]
    esc.parametros = Parametros()
    return esc


def generar_escenario(n_centros: int, n_zonas: int, n_tipos: int, semilla: int = 1,
                      escasez: float = 0.70, p_bloqueo: float = 0.08, densidad: float = 0.85,
                      con_lotes: bool = False, con_minimos: bool = True, nombre: str | None = None) -> Escenario:
    """Genera un escenario aleatorio pero coherente.

    escasez  : oferta total ≈ escasez × demanda total (por tipo, con ruido). <1 => demanda no cubrible.
    densidad : probabilidad de que exista una ruta entre un centro y una zona.
    con_lotes: si True, ~30 % de las rutas tienen envío mínimo (introduce variables binarias).
    """
    rng = random.Random(semilla)
    esc = Escenario(nombre=nombre or f"Sintético {n_centros}x{n_zonas}x{n_tipos} (semilla {semilla})",
                    descripcion=f"Escenario generado automáticamente. Escasez={escasez}, densidad={densidad}.")
    cat = list(CATALOGO)
    while len(cat) < n_tipos:
        k = len(cat) + 1
        cat.append((f"Ayuda adicional {k}", "unidad", False, round(rng.uniform(0.3, 2), 1), 1.0, 0.1))
    cat = cat[:n_tipos]
    esc.tipos = [TipoAyuda(n, u, d, w, a) for n, u, d, w, a, _ in cat]
    consumo = {n: r for n, _, _, _, _, r in cat}

    # ---- zonas y demandas ------------------------------------------------------------------
    prioridades = list(PRIORIDADES_POR_DEFECTO)
    pesos_prior = [0.15, 0.30, 0.35, 0.20]
    for i in range(n_zonas):
        pob = int(round(math.exp(rng.uniform(math.log(200), math.log(3000))), -1))
        prio = rng.choices(prioridades, pesos_prior)[0]
        dem = {}
        for t in esc.tipos:
            if rng.random() < 0.08:
                continue
            q = pob * consumo[t.nombre] * rng.uniform(0.7, 1.3)
            q = round(q, -1) if (t.divisible and q > 100) else (round(q, 1) if t.divisible else max(1, round(q)))
            dem[t.nombre] = q
        if not dem:
            dem[esc.tipos[0].nombre] = max(1, round(pob * 0.25))
        esc.zonas.append(Zona(f"Zona {i + 1:02d}", pob, prio, dem,
                              0.10 if (con_minimos and prio == "Crítica") else 0.0))

    # ---- centros e inventarios ---------------------------------------------------------------
    esc.centros = [Centro(f"Centro {chr(65 + i) if i < 26 else i + 1}") for i in range(n_centros)]
    for t in esc.tipos:
        total = sum(z.demanda.get(t.nombre, 0) for z in esc.zonas)
        oferta = total * escasez * rng.uniform(0.85, 1.15)
        reparto = [rng.uniform(0.3, 1.0) for _ in esc.centros]
        s = sum(reparto)
        for c, r in zip(esc.centros, reparto):
            q = oferta * r / s
            c.inventario[t.nombre] = round(q) if not t.divisible else round(q, -1 if q > 100 else 0)
    w = {t.nombre: t.peso_carga for t in esc.tipos}
    for c in esc.centros:
        carga = sum(q * w[t] for t, q in c.inventario.items())
        c.despacho_max = round(carga * rng.uniform(0.6, 0.95))
        if rng.random() < 0.3:                                  # reserva en un tipo indivisible
            t = rng.choice([t for t in esc.tipos if not t.divisible])
            c.reserva[t.nombre] = int(c.inventario[t.nombre] * 0.05)

    # ---- rutas -------------------------------------------------------------------------------
    pos_c = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in esc.centros]
    pos_z = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in esc.zonas]
    hay = {}
    for i, c in enumerate(esc.centros):
        for j, z in enumerate(esc.zonas):
            hay[i, j] = rng.random() < densidad
    for j in range(len(esc.zonas)):                              # cada zona con al menos 2 rutas
        existentes = [i for i in range(len(esc.centros)) if hay[i, j]]
        for i in rng.sample(range(len(esc.centros)), len(esc.centros)):
            if len(existentes) >= min(2, len(esc.centros)):
                break
            if not hay[i, j]:
                hay[i, j] = True
                existentes.append(i)
    for (i, j), existe in hay.items():
        if not existe:
            continue
        c, z = esc.centros[i], esc.zonas[j]
        dist = math.dist(pos_c[i], pos_z[j])
        carga_zona = sum(q * w[t] for t, q in z.demanda.items())
        cap = max(5, round(carga_zona * rng.uniform(0.5, 1.0)))
        excl = [rng.choice(esc.tipos).nombre] if rng.random() < 0.05 else []
        esc.rutas.append(Ruta(c.nombre, z.nombre, rng.random() >= p_bloqueo, round(1 + dist / 12, 1), cap,
                              round(0.15 * cap) if (con_lotes and rng.random() < 0.3) else 0.0, excl))
    if p_bloqueo > 0 and all(r.disponible for r in esc.rutas) and len(esc.rutas) > 3:
        rng.choice(esc.rutas).disponible = False
    return esc


# Tamaños de referencia del enunciado (§13)
INSTANCIAS_ESTANDAR = {
    "pequena": dict(n_centros=3, n_zonas=5, n_tipos=3, semilla=11),
    "mediana": dict(n_centros=5, n_zonas=12, n_tipos=5, semilla=22),
    "grande": dict(n_centros=8, n_zonas=24, n_tipos=7, semilla=33),
}


def escenario_reducido() -> Escenario:
    """Instancia mínima (1 centro, 2 zonas, 2 tipos indivisibles) para el análisis manual de Branch and Bound.

    Costos = 0 y λ = 0: el objetivo es únicamente la cobertura ponderada, lo que da coeficientes enteros:
    v = π·α·n/d  ->  60, 40, 20, 15.
    """
    esc = Escenario(nombre="Instancia reducida para Branch and Bound",
                    descripcion="1 centro, 2 zonas, 2 tipos indivisibles. Relajación lineal fraccionaria.")
    esc.prioridades = {"Alta": 3.0, "Media": 2.0}
    esc.tipos = [TipoAyuda("Kit A", "kit", False, 3.0, 1.0), TipoAyuda("Kit B", "kit", False, 2.0, 1.0)]
    esc.centros = [Centro("C1", True, 11, {"Kit A": 4, "Kit B": 5})]
    esc.zonas = [Zona("Z1", 40, "Alta", {"Kit A": 2, "Kit B": 3}),
                 Zona("Z2", 30, "Media", {"Kit A": 3, "Kit B": 4})]
    esc.rutas = [Ruta("C1", "Z1", True, 0.0, 7), Ruta("C1", "Z2", True, 0.0, 6)]
    esc.parametros = Parametros(peso_costo=0.0)
    return esc
