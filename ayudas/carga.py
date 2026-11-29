"""Lectura y escritura de escenarios.

Formatos soportados
-------------------
* JSON: un solo archivo con todo el escenario.
* CSV : una carpeta con varios archivos (separador coma o punto y coma):
    tipos_ayuda.csv   nombre,unidad,divisible,peso_carga,importancia
    prioridades.csv   nombre,peso
    centros.csv       nombre,activo,despacho_max
    inventarios.csv   centro,tipo,cantidad,reserva
    zonas.csv         nombre,poblacion,prioridad,cobertura_minima
    demandas.csv      zona,tipo,cantidad
    rutas.csv         origen,destino,disponible,costo,capacidad,envio_minimo,tipos_excluidos
    parametros.csv    clave,valor            (opcional)
Los errores de formato se reportan con archivo y número de fila.
"""
from __future__ import annotations

import csv
import json
import os

from .modelo_datos import (Centro, Escenario, Parametros, Ruta, TipoAyuda, Zona,
                           PRIORIDADES_POR_DEFECTO)


class ErrorCarga(Exception):
    """Error de lectura con un mensaje pensado para el usuario final."""


# ----------------------------------------------------------------- utilidades
_VERDADERO = {"1", "true", "t", "si", "sí", "s", "yes", "y", "activo", "disponible", "verdadero"}
_FALSO = {"0", "false", "f", "no", "n", "inactivo", "bloqueada", "bloqueado", "falso"}


def _bool(valor, defecto, ctx):
    if valor is None or str(valor).strip() == "":
        return defecto
    v = str(valor).strip().lower()
    if v in _VERDADERO:
        return True
    if v in _FALSO:
        return False
    raise ErrorCarga(f"{ctx}: no se entiende el valor lógico «{valor}» (use sí/no, 1/0, true/false).")


def _num(valor, ctx, defecto=None, permitir_vacio=True):
    if valor is None or str(valor).strip() == "":
        if permitir_vacio:
            return defecto
        raise ErrorCarga(f"{ctx}: falta un valor numérico.")
    try:
        return float(str(valor).strip().replace(",", "."))
    except ValueError:
        raise ErrorCarga(f"{ctx}: «{valor}» no es un número válido.") from None


def _limpia(x):
    """Convierte floats enteros (3.0) a int para que el JSON sea legible."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


# ----------------------------------------------------------------------- JSON
def cargar_json(ruta_archivo: str) -> Escenario:
    try:
        with open(ruta_archivo, encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        raise ErrorCarga(f"No se encontró el archivo «{ruta_archivo}».") from None
    except json.JSONDecodeError as e:
        raise ErrorCarga(f"El archivo JSON está mal formado (línea {e.lineno}, columna {e.colno}): {e.msg}.") from None
    if not isinstance(datos, dict):
        raise ErrorCarga("El JSON debe contener un objeto con las claves tipos_ayuda, centros, zonas, rutas...")
    try:
        return Escenario.desde_dict(datos)
    except (TypeError, ValueError, AttributeError) as e:
        raise ErrorCarga(f"Estructura de JSON no válida: {e}") from None


def guardar_json(esc: Escenario, ruta_archivo: str):
    with open(ruta_archivo, "w", encoding="utf-8") as f:
        json.dump(esc.a_dict(), f, ensure_ascii=False, indent=2)


# ------------------------------------------------------------------------ CSV
def _leer_csv(carpeta, nombre, obligatorio=True):
    ruta = os.path.join(carpeta, nombre)
    if not os.path.exists(ruta):
        if obligatorio:
            raise ErrorCarga(f"Falta el archivo «{nombre}» en la carpeta seleccionada.")
        return []
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        muestra = f.read(2048)
        f.seek(0)
        delim = ";" if muestra.count(";") > muestra.count(",") else ","
        lector = csv.DictReader(f, delimiter=delim)
        filas = []
        for i, fila in enumerate(lector, start=2):
            fila = {(k or "").strip().lower(): (v or "").strip() for k, v in fila.items()}
            fila["__ctx"] = f"{nombre}, fila {i}"
            filas.append(fila)
        return filas


def _campo(fila, clave):
    if clave not in fila:
        raise ErrorCarga(f"{fila['__ctx']}: falta la columna «{clave}».")
    return fila[clave]


def cargar_csv(carpeta: str) -> Escenario:
    if not os.path.isdir(carpeta):
        raise ErrorCarga(f"«{carpeta}» no es una carpeta.")
    esc = Escenario(nombre=os.path.basename(os.path.normpath(carpeta)))
    esc.prioridades = {}

    for f in _leer_csv(carpeta, "tipos_ayuda.csv"):
        ctx = f["__ctx"]
        esc.tipos.append(TipoAyuda(
            nombre=_campo(f, "nombre"), unidad=f.get("unidad") or "unidad",
            divisible=_bool(f.get("divisible"), False, ctx),
            peso_carga=_num(f.get("peso_carga"), ctx, 1.0),
            importancia=_num(f.get("importancia"), ctx, 1.0)))

    filas_p = _leer_csv(carpeta, "prioridades.csv", obligatorio=False)
    for f in filas_p:
        esc.prioridades[_campo(f, "nombre")] = _num(f.get("peso"), f["__ctx"], permitir_vacio=False)
    if not filas_p:
        esc.prioridades = dict(PRIORIDADES_POR_DEFECTO)

    for f in _leer_csv(carpeta, "centros.csv"):
        ctx = f["__ctx"]
        esc.centros.append(Centro(
            nombre=_campo(f, "nombre"), activo=_bool(f.get("activo"), True, ctx),
            despacho_max=_num(f.get("despacho_max"), ctx, None)))

    for f in _leer_csv(carpeta, "inventarios.csv"):
        ctx = f["__ctx"]
        c = esc.centro(_campo(f, "centro"))
        if c is None:
            raise ErrorCarga(f"{ctx}: el centro «{f['centro']}» no existe en centros.csv.")
        tipo = _campo(f, "tipo")
        c.inventario[tipo] = _num(f.get("cantidad"), ctx, permitir_vacio=False)
        res = _num(f.get("reserva"), ctx, 0.0)
        if res:
            c.reserva[tipo] = res

    for f in _leer_csv(carpeta, "zonas.csv"):
        ctx = f["__ctx"]
        esc.zonas.append(Zona(
            nombre=_campo(f, "nombre"), poblacion=_num(f.get("poblacion"), ctx, permitir_vacio=False),
            prioridad=f.get("prioridad") or "Media",
            cobertura_minima=_num(f.get("cobertura_minima"), ctx, 0.0)))

    for f in _leer_csv(carpeta, "demandas.csv"):
        ctx = f["__ctx"]
        z = esc.zona(_campo(f, "zona"))
        if z is None:
            raise ErrorCarga(f"{ctx}: la zona «{f['zona']}» no existe en zonas.csv.")
        z.demanda[_campo(f, "tipo")] = _num(f.get("cantidad"), ctx, permitir_vacio=False)

    for f in _leer_csv(carpeta, "rutas.csv"):
        ctx = f["__ctx"]
        excl = [t.strip() for t in (f.get("tipos_excluidos") or "").replace("|", ";").split(";") if t.strip()]
        esc.rutas.append(Ruta(
            origen=_campo(f, "origen"), destino=_campo(f, "destino"),
            disponible=_bool(f.get("disponible"), True, ctx),
            costo=_num(f.get("costo"), ctx, 0.0), capacidad=_num(f.get("capacidad"), ctx, None),
            envio_minimo=_num(f.get("envio_minimo"), ctx, 0.0), tipos_excluidos=excl))

    p = esc.parametros
    for f in _leer_csv(carpeta, "parametros.csv", obligatorio=False):
        clave, ctx = _campo(f, "clave").lower(), f["__ctx"]
        if clave in Parametros.__dataclass_fields__:
            setattr(p, clave, _num(f.get("valor"), ctx, getattr(p, clave)))
        elif clave == "nombre":
            esc.nombre = f.get("valor") or esc.nombre
    return esc


def guardar_csv(esc: Escenario, carpeta: str):
    os.makedirs(carpeta, exist_ok=True)

    def escribe(nombre, cabecera, filas):
        with open(os.path.join(carpeta, nombre), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(cabecera)
            w.writerows(filas)

    esc_v = lambda x: "" if x is None else _limpia(x)  # noqa: E731
    sn = lambda b: "si" if b else "no"                  # noqa: E731
    escribe("tipos_ayuda.csv", ["nombre", "unidad", "divisible", "peso_carga", "importancia"],
            [[t.nombre, t.unidad, sn(t.divisible), _limpia(t.peso_carga), _limpia(t.importancia)] for t in esc.tipos])
    escribe("prioridades.csv", ["nombre", "peso"], [[k, _limpia(v)] for k, v in esc.prioridades.items()])
    escribe("centros.csv", ["nombre", "activo", "despacho_max"],
            [[c.nombre, sn(c.activo), esc_v(c.despacho_max)] for c in esc.centros])
    escribe("inventarios.csv", ["centro", "tipo", "cantidad", "reserva"],
            [[c.nombre, t, _limpia(q), _limpia(c.reserva.get(t, 0))] for c in esc.centros for t, q in c.inventario.items()])
    escribe("zonas.csv", ["nombre", "poblacion", "prioridad", "cobertura_minima"],
            [[z.nombre, _limpia(z.poblacion), z.prioridad, _limpia(z.cobertura_minima)] for z in esc.zonas])
    escribe("demandas.csv", ["zona", "tipo", "cantidad"],
            [[z.nombre, t, _limpia(q)] for z in esc.zonas for t, q in z.demanda.items()])
    escribe("rutas.csv", ["origen", "destino", "disponible", "costo", "capacidad", "envio_minimo", "tipos_excluidos"],
            [[r.origen, r.destino, sn(r.disponible), _limpia(r.costo), esc_v(r.capacidad),
              _limpia(r.envio_minimo), ";".join(r.tipos_excluidos)] for r in esc.rutas])
    p = esc.parametros
    escribe("parametros.csv", ["clave", "valor"],
            [["nombre", esc.nombre]] + [[k, esc_v(v)] for k, v in vars(p).items()])


def cargar_escenario(ruta: str) -> Escenario:
    """Carga un .json o una carpeta con CSV según corresponda."""
    if os.path.isdir(ruta):
        return cargar_csv(ruta)
    if ruta.lower().endswith(".json"):
        return cargar_json(ruta)
    raise ErrorCarga("Formato no soportado: use un archivo .json o una carpeta con archivos .csv.")
