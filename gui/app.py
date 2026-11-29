"""Ventana principal: menús, pestañas y coordinación entre ellas."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ayudas import carga
from ayudas.generador import INSTANCIAS_ESTANDAR, escenario_conceptual, generar_escenario
from ayudas.modelo_datos import Escenario
from ayudas.solver import solvers_disponibles
from .pestanas_datos import (PestanaCentros, PestanaGeneral, PestanaRutas, PestanaTipos, PestanaZonas)
from .pestanas_ejecucion import PestanaOptimizar, PestanaResultados


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Optimización de la distribución de ayudas humanitarias")
        self.geometry("1180x800")
        self.minsize(980, 640)
        self.esc = Escenario()
        self.resultado = None
        disp = solvers_disponibles()
        self.var_solver = tk.StringVar(value=disp[0] if disp else "")
        self.var_estado = tk.StringVar()
        ttk.Style(self).theme_use("clam" if "clam" in ttk.Style(self).theme_names() else "default")

        self._crear_menu()
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=4, pady=4)
        self.pest_general = PestanaGeneral(self.nb, self)
        self.pest_tipos = PestanaTipos(self.nb, self)
        self.pest_centros = PestanaCentros(self.nb, self)
        self.pest_zonas = PestanaZonas(self.nb, self)
        self.pest_rutas = PestanaRutas(self.nb, self)
        self.pest_optimizar = PestanaOptimizar(self.nb, self)
        self.pest_resultados = PestanaResultados(self.nb, self)
        for p, t in ((self.pest_general, "1. Escenario y prioridades"), (self.pest_tipos, "2. Tipos de ayuda"),
                     (self.pest_centros, "3. Centros e inventarios"), (self.pest_zonas, "4. Zonas y demandas"),
                     (self.pest_rutas, "5. Rutas"), (self.pest_optimizar, "6. Optimizar"),
                     (self.pest_resultados, "7. Resultados")):
            self.nb.add(p, text=t)
        ttk.Label(self, textvariable=self.var_estado, relief="sunken", anchor="w").pack(fill="x", side="bottom")
        self.notificar_cambio()
        self.cargar_ejemplo("conceptual")

    # ------------------------------------------------------------------ menú
    def _crear_menu(self):
        m = tk.Menu(self)
        a = tk.Menu(m, tearoff=0)
        a.add_command(label="Nuevo escenario", command=self.nuevo)
        a.add_separator()
        a.add_command(label="Abrir escenario JSON...", command=self.abrir_json)
        a.add_command(label="Abrir escenario desde carpeta CSV...", command=self.abrir_csv)
        a.add_command(label="Guardar como JSON...", command=self.guardar_json)
        a.add_command(label="Guardar como carpeta CSV...", command=self.guardar_csv)
        a.add_separator()
        ej = tk.Menu(a, tearoff=0)
        ej.add_command(label="Conceptual (3 centros, 5 zonas, 4 tipos)", command=lambda: self.cargar_ejemplo("conceptual"))
        for nombre in INSTANCIAS_ESTANDAR:
            ej.add_command(label=f"Instancia {nombre}", command=lambda n=nombre: self.cargar_ejemplo(n))
        a.add_cascade(label="Cargar ejemplo", menu=ej)
        a.add_separator()
        a.add_command(label="Salir", command=self.destroy)
        m.add_cascade(label="Archivo", menu=a)
        h = tk.Menu(m, tearoff=0)
        h.add_command(label="Acerca de", command=lambda: messagebox.showinfo(
            "Acerca de", "Sistema de optimización para la distribución de ayudas humanitarias\n"
                         "Análisis y Diseño de Algoritmos II – Proyecto final\n\n"
                         "Modelo PL/PLE/PLEM construido automáticamente y resuelto con HiGHS o CBC (PuLP)."))
        m.add_cascade(label="Ayuda", menu=h)
        self.config(menu=m)

    # ------------------------------------------------------ gestión de escenario
    def notificar_cambio(self):
        for p in (self.pest_general, self.pest_tipos, self.pest_centros, self.pest_zonas, self.pest_rutas) \
                if hasattr(self, "pest_general") else ():
            p.refrescar()
        e = self.esc
        bloq = sum(1 for r in e.rutas if not r.disponible)
        self.var_estado.set(f"  {e.nombre}  |  {len(e.centros)} centros · {len(e.zonas)} zonas · {len(e.tipos)} tipos · "
                            f"{len(e.rutas)} rutas ({bloq} bloqueadas)")

    def _poner(self, esc):
        self.esc = esc
        self.resultado = None
        self.notificar_cambio()

    def nuevo(self):
        self._poner(Escenario())

    def cargar_ejemplo(self, clave):
        if clave == "conceptual":
            self._poner(escenario_conceptual())
        else:
            self._poner(generar_escenario(**INSTANCIAS_ESTANDAR[clave], nombre=f"Instancia {clave}"))

    def _abrir(self, funcion, ruta):
        try:
            self._poner(funcion(ruta))
        except carga.ErrorCarga as e:
            messagebox.showerror("No se pudo cargar el escenario", str(e), parent=self)

    def abrir_json(self):
        ruta = filedialog.askopenfilename(filetypes=[("Escenario JSON", "*.json")], parent=self)
        if ruta:
            self._abrir(carga.cargar_json, ruta)

    def abrir_csv(self):
        ruta = filedialog.askdirectory(title="Carpeta con los archivos CSV del escenario", parent=self)
        if ruta:
            self._abrir(carga.cargar_csv, ruta)

    def guardar_json(self):
        ruta = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Escenario JSON", "*.json")],
                                            parent=self)
        if ruta:
            carga.guardar_json(self.esc, ruta)

    def guardar_csv(self):
        ruta = filedialog.askdirectory(title="Carpeta de destino", parent=self)
        if ruta:
            carga.guardar_csv(self.esc, ruta)


def main():
    App().mainloop()
