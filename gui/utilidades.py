"""Utilidades de interfaz: tablas, lectura de números, gráfico de barras."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class ErrorEntrada(ValueError):
    """Dato mal digitado en un formulario (se muestra al usuario tal cual)."""


def fmt(v, dec=2):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return f"{v:.{dec}f}".rstrip("0").rstrip(".")
    return str(v)


def leer_num(texto, campo, opcional=False, minimo=None, maximo=None, entero=False):
    t = (texto or "").strip().replace(",", ".")
    if not t:
        if opcional:
            return None
        raise ErrorEntrada(f"El campo «{campo}» es obligatorio.")
    try:
        v = float(t)
    except ValueError:
        raise ErrorEntrada(f"«{campo}» debe ser un número (se escribió «{texto}»).") from None
    if minimo is not None and v < minimo:
        raise ErrorEntrada(f"«{campo}» debe ser mayor o igual que {minimo:g}.")
    if maximo is not None and v > maximo:
        raise ErrorEntrada(f"«{campo}» debe ser menor o igual que {maximo:g}.")
    if entero and abs(v - round(v)) > 1e-9:
        raise ErrorEntrada(f"«{campo}» debe ser un número entero.")
    return int(round(v)) if entero else v


def leer_texto(texto, campo):
    t = (texto or "").strip()
    if not t:
        raise ErrorEntrada(f"El campo «{campo}» es obligatorio.")
    return t


def tabla(parent, columnas, alto=8, seleccion="browse"):
    """columnas: [(id, titulo, ancho)] -> (frame, treeview)"""
    marco = ttk.Frame(parent)
    tv = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings", height=alto,
                      selectmode=seleccion)
    for id_, titulo, ancho in columnas:
        tv.heading(id_, text=titulo)
        tv.column(id_, width=ancho, anchor="w", stretch=True)
    sb = ttk.Scrollbar(marco, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=sb.set)
    tv.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    tv.tag_configure("par", background="#f5f7fa")
    tv.tag_configure("rojo", foreground="#b03a2e")
    tv.tag_configure("gris", foreground="#888888")
    return marco, tv


def llenar(tv, filas, etiquetas=None, nclave=1):
    """Reemplaza el contenido del Treeview conservando la selección por clave (primeras nclave columnas)."""
    previa = [tuple(str(v) for v in tv.item(i, "values")[:nclave]) for i in tv.selection()]
    tv.delete(*tv.get_children())
    nuevos = []
    for k, fila in enumerate(filas):
        tags = ["par"] if k % 2 else []
        if etiquetas:
            extra = etiquetas(fila)
            if extra:
                tags.append(extra)
        iid = tv.insert("", "end", values=[fmt(v) for v in fila], tags=tuple(tags))
        if tuple(fmt(v) for v in fila[:nclave]) in previa:
            nuevos.append(iid)
    if nuevos:
        tv.selection_set(nuevos)


def fila_formulario(parent, fila, etiqueta, widget, col=0, ancho=None):
    ttk.Label(parent, text=etiqueta).grid(row=fila, column=col * 2, sticky="e", padx=(8, 4), pady=3)
    widget.grid(row=fila, column=col * 2 + 1, sticky="w", padx=(0, 12), pady=3)
    if ancho:
        widget.configure(width=ancho)
    return widget


class GraficoBarras(tk.Frame):
    """Barras horizontales 0-100 % dibujadas con Canvas (sin dependencias externas)."""

    def __init__(self, master, titulo=""):
        super().__init__(master, bg="white")
        self.titulo = titulo
        self.datos = []
        self.canvas = tk.Canvas(self, bg="white", highlightthickness=0, height=160)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", lambda e: self.dibujar())

    def poner(self, datos):
        self.datos = datos
        self.dibujar()

    @staticmethod
    def _color(v):
        return "#2e8b57" if v >= 80 else "#e0a030" if v >= 50 else "#c0392b"

    def dibujar(self):
        c = self.canvas
        c.delete("all")
        ancho = max(c.winfo_width(), 300)
        x0, x1, alto_f = 210, ancho - 70, 24
        c.create_text(8, 10, text=self.titulo, anchor="w", font=("TkDefaultFont", 10, "bold"))
        for i, (etiqueta, valor) in enumerate(self.datos):
            y = 28 + i * alto_f
            c.create_text(x0 - 8, y + 9, text=etiqueta[:34], anchor="e")
            c.create_rectangle(x0, y, x1, y + 18, fill="#eceff1", outline="")
            c.create_rectangle(x0, y, x0 + (x1 - x0) * max(0, min(valor, 100)) / 100, y + 18,
                               fill=self._color(valor), outline="")
            c.create_text(x1 + 6, y + 9, text=f"{valor:.1f}%", anchor="w")
        c.configure(scrollregion=(0, 0, ancho, 36 + len(self.datos) * alto_f))
