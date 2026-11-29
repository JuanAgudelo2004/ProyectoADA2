"""Pestañas de captura y edición del escenario (la 'entrada' de datos de la interfaz)."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ayudas.modelo_datos import Centro, Ruta, TipoAyuda, Zona
from .utilidades import (ErrorEntrada, fila_formulario, fmt, leer_num, leer_texto, llenar, tabla)


class PestanaBase(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app

    @property
    def esc(self):
        return self.app.esc

    def error(self, e):
        messagebox.showerror("Dato no válido", str(e), parent=self)

    def cambio(self):
        self.app.notificar_cambio()

    def refrescar(self):
        pass

    @staticmethod
    def botones(parent, acciones):
        marco = ttk.Frame(parent)
        for texto, cmd in acciones:
            ttk.Button(marco, text=texto, command=cmd).pack(side="left", padx=4)
        return marco

    def seleccion(self, tv):
        sel = tv.selection()
        return str(tv.item(sel[0], "values")[0]) if sel else None


# ===================================================================== GENERAL
class PestanaGeneral(PestanaBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        # --- escenario
        f1 = ttk.LabelFrame(self, text="Escenario")
        f1.pack(fill="x", padx=8, pady=6)
        self.v_nombre, self.v_desc = tk.StringVar(), tk.StringVar()
        fila_formulario(f1, 0, "Nombre", ttk.Entry(f1, textvariable=self.v_nombre), ancho=40)
        fila_formulario(f1, 1, "Descripción", ttk.Entry(f1, textvariable=self.v_desc), ancho=90)
        ttk.Button(f1, text="Aplicar", command=self.aplicar_escenario).grid(row=0, column=2, padx=6)

        # --- prioridades
        f2 = ttk.LabelFrame(self, text="Niveles de prioridad y peso de referencia (π)")
        f2.pack(fill="x", padx=8, pady=6)
        marco, self.tv_p = tabla(f2, [("nombre", "Prioridad", 160), ("peso", "Peso π", 90)], alto=5)
        marco.pack(side="left", padx=8, pady=6)
        self.tv_p.bind("<<TreeviewSelect>>", self._sel_prioridad)
        form = ttk.Frame(f2)
        form.pack(side="left", padx=10)
        self.p_nombre, self.p_peso = tk.StringVar(), tk.StringVar()
        fila_formulario(form, 0, "Nombre", ttk.Entry(form, textvariable=self.p_nombre), ancho=18)
        fila_formulario(form, 1, "Peso (> 0)", ttk.Entry(form, textvariable=self.p_peso), ancho=18)
        self.botones(form, [("Agregar", self.agregar_p), ("Actualizar", self.actualizar_p),
                            ("Eliminar", self.eliminar_p)]).grid(row=2, column=0, columnspan=2, pady=4)

        # --- parámetros
        f3 = ttk.LabelFrame(self, text="Parámetros globales del modelo y del solver")
        f3.pack(fill="x", padx=8, pady=6)
        self.v_presup, self.v_carga, self.v_lam = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_tiempo, self.v_gap = tk.StringVar(), tk.StringVar()
        fila_formulario(f3, 0, "Presupuesto de transporte (vacío = sin límite)", ttk.Entry(f3, textvariable=self.v_presup), 0, 14)
        fila_formulario(f3, 1, "Carga total máxima (vacío = sin límite)", ttk.Entry(f3, textvariable=self.v_carga), 0, 14)
        fila_formulario(f3, 0, "Peso del costo λ (vacío = automático)", ttk.Entry(f3, textvariable=self.v_lam), 1, 14)
        fila_formulario(f3, 1, "Tiempo límite del solver (s)", ttk.Entry(f3, textvariable=self.v_tiempo), 1, 14)
        fila_formulario(f3, 2, "Brecha relativa (gap)", ttk.Entry(f3, textvariable=self.v_gap), 1, 14)
        ttk.Button(f3, text="Aplicar parámetros", command=self.aplicar_param).grid(row=2, column=0, pady=6)
        ttk.Label(self, foreground="#555", wraplength=1000, justify="left", text=(
            "La función objetivo maximiza Σ π(zona)·α(tipo)·población·(atendido/demandado) − λ·costo de transporte. "
            "Con λ automático el costo sólo actúa como criterio de desempate entre soluciones con la misma cobertura."
        )).pack(fill="x", padx=14, pady=4)

    def aplicar_escenario(self):
        self.esc.nombre = self.v_nombre.get().strip() or "Escenario"
        self.esc.descripcion = self.v_desc.get().strip()
        self.cambio()

    def _sel_prioridad(self, _=None):
        n = self.seleccion(self.tv_p)
        if n:
            self.p_nombre.set(n)
            self.p_peso.set(fmt(self.esc.prioridades[n]))

    def agregar_p(self):
        try:
            n = leer_texto(self.p_nombre.get(), "Nombre")
            peso = leer_num(self.p_peso.get(), "Peso", minimo=1e-9)
            if n in self.esc.prioridades:
                raise ErrorEntrada(f"Ya existe la prioridad «{n}». Use «Actualizar».")
        except ErrorEntrada as e:
            return self.error(e)
        self.esc.prioridades[n] = peso
        self.cambio()

    def actualizar_p(self):
        viejo = self.seleccion(self.tv_p)
        if not viejo:
            return self.error("Seleccione una prioridad de la tabla.")
        try:
            n = leer_texto(self.p_nombre.get(), "Nombre")
            peso = leer_num(self.p_peso.get(), "Peso", minimo=1e-9)
            if n != viejo and n in self.esc.prioridades:
                raise ErrorEntrada(f"Ya existe la prioridad «{n}».")
        except ErrorEntrada as e:
            return self.error(e)
        if n != viejo:
            self.esc.renombrar_prioridad(viejo, n)
        self.esc.prioridades[n] = peso
        self.cambio()

    def eliminar_p(self):
        n = self.seleccion(self.tv_p)
        if not n:
            return
        usadas = [z.nombre for z in self.esc.zonas if z.prioridad == n]
        if usadas:
            return self.error(f"La prioridad «{n}» la usan las zonas: {', '.join(usadas[:5])}. Cámbielas antes de eliminarla.")
        del self.esc.prioridades[n]
        self.cambio()

    def aplicar_param(self):
        p = self.esc.parametros
        try:
            p.presupuesto_transporte = leer_num(self.v_presup.get(), "Presupuesto", True, 0)
            p.carga_total_max = leer_num(self.v_carga.get(), "Carga total máxima", True, 0)
            p.peso_costo = leer_num(self.v_lam.get(), "λ", True, 0)
            p.tiempo_limite = leer_num(self.v_tiempo.get(), "Tiempo límite", minimo=0.1)
            p.gap_relativo = leer_num(self.v_gap.get(), "Gap", minimo=0, maximo=0.99)
        except ErrorEntrada as e:
            return self.error(e)
        messagebox.showinfo("Parámetros", "Parámetros aplicados.", parent=self)

    def refrescar(self):
        e = self.esc
        self.v_nombre.set(e.nombre)
        self.v_desc.set(e.descripcion)
        llenar(self.tv_p, [(k, v) for k, v in e.prioridades.items()])
        p = e.parametros
        self.v_presup.set(fmt(p.presupuesto_transporte))
        self.v_carga.set(fmt(p.carga_total_max))
        self.v_lam.set(fmt(p.peso_costo, 6))
        self.v_tiempo.set(fmt(p.tiempo_limite))
        self.v_gap.set(fmt(p.gap_relativo, 8))


# ================================================================ TIPOS DE AYUDA
class PestanaTipos(PestanaBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        marco, self.tv = tabla(self, [("nombre", "Tipo de ayuda", 220), ("unidad", "Unidad", 90),
                                      ("div", "Divisible", 80), ("peso", "Peso de carga", 110),
                                      ("imp", "Importancia α", 110)], alto=12)
        marco.pack(fill="both", expand=True, padx=8, pady=8)
        self.tv.bind("<<TreeviewSelect>>", self._sel)
        f = ttk.LabelFrame(self, text="Datos del tipo de ayuda")
        f.pack(fill="x", padx=8, pady=6)
        self.v = {k: tk.StringVar() for k in ("nombre", "unidad", "peso", "imp")}
        self.v_div = tk.BooleanVar(value=False)
        fila_formulario(f, 0, "Nombre", ttk.Entry(f, textvariable=self.v["nombre"]), 0, 26)
        fila_formulario(f, 1, "Unidad (kit, litro...)", ttk.Entry(f, textvariable=self.v["unidad"]), 0, 26)
        fila_formulario(f, 0, "Peso de carga por unidad", ttk.Entry(f, textvariable=self.v["peso"]), 1, 12)
        fila_formulario(f, 1, "Importancia α (> 0)", ttk.Entry(f, textvariable=self.v["imp"]), 1, 12)
        ttk.Checkbutton(f, text="Divisible (puede enviarse en cantidades fraccionarias)",
                        variable=self.v_div).grid(row=2, column=0, columnspan=4, sticky="w", padx=8)
        self.botones(f, [("Agregar", self.agregar), ("Actualizar selección", self.actualizar),
                         ("Eliminar", self.eliminar)]).grid(row=3, column=0, columnspan=4, pady=6)
        ttk.Label(self, foreground="#555", wraplength=1000, text=(
            "Indivisible ⇒ la variable de envío es ENTERA. Divisible ⇒ continua. El peso de carga convierte unidades "
            "en 'unidades de carga' para las capacidades de despacho y de ruta. α permite dar prioridad diferenciada por tipo.")
        ).pack(fill="x", padx=12)

    def _sel(self, _=None):
        n = self.seleccion(self.tv)
        t = self.esc.tipo(n) if n else None
        if t:
            self.v["nombre"].set(t.nombre)
            self.v["unidad"].set(t.unidad)
            self.v["peso"].set(fmt(t.peso_carga, 4))
            self.v["imp"].set(fmt(t.importancia, 4))
            self.v_div.set(t.divisible)

    def _leer(self):
        return (leer_texto(self.v["nombre"].get(), "Nombre"), self.v["unidad"].get().strip() or "unidad",
                leer_num(self.v["peso"].get() or "1", "Peso de carga", minimo=1e-9),
                leer_num(self.v["imp"].get() or "1", "Importancia", minimo=1e-9))

    def agregar(self):
        try:
            n, u, w, a = self._leer()
            if self.esc.tipo(n):
                raise ErrorEntrada(f"Ya existe el tipo «{n}».")
        except ErrorEntrada as e:
            return self.error(e)
        self.esc.tipos.append(TipoAyuda(n, u, self.v_div.get(), w, a))
        self.cambio()

    def actualizar(self):
        viejo = self.seleccion(self.tv)
        if not viejo:
            return self.error("Seleccione un tipo en la tabla.")
        try:
            n, u, w, a = self._leer()
            if n != viejo and self.esc.tipo(n):
                raise ErrorEntrada(f"Ya existe el tipo «{n}».")
        except ErrorEntrada as e:
            return self.error(e)
        if n != viejo:
            self.esc.renombrar_tipo(viejo, n)
        t = self.esc.tipo(n)
        t.unidad, t.divisible, t.peso_carga, t.importancia = u, self.v_div.get(), w, a
        self.cambio()

    def eliminar(self):
        n = self.seleccion(self.tv)
        if n and messagebox.askyesno("Eliminar", f"¿Eliminar «{n}» y sus inventarios/demandas?", parent=self):
            self.esc.eliminar_tipo(n)
            self.cambio()

    def refrescar(self):
        llenar(self.tv, [(t.nombre, t.unidad, t.divisible, t.peso_carga, t.importancia) for t in self.esc.tipos])


# ============================================================== CENTROS + INVENTARIO
class PestanaCentros(PestanaBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        arriba = ttk.Frame(self)
        arriba.pack(fill="both", expand=True, padx=8, pady=4)
        marco, self.tv = tabla(arriba, [("nombre", "Centro", 200), ("activo", "Activo", 70),
                                        ("desp", "Despacho máx.", 110), ("total", "Unidades en inventario", 150)], alto=7)
        marco.pack(side="left", fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", self._sel)
        f = ttk.LabelFrame(arriba, text="Centro de almacenamiento")
        f.pack(side="left", padx=8, fill="y")
        self.v_nombre, self.v_desp, self.v_act = tk.StringVar(), tk.StringVar(), tk.BooleanVar(value=True)
        fila_formulario(f, 0, "Nombre", ttk.Entry(f, textvariable=self.v_nombre), 0, 22)
        fila_formulario(f, 1, "Despacho máx. (vacío = sin límite)", ttk.Entry(f, textvariable=self.v_desp), 0, 22)
        ttk.Checkbutton(f, text="Centro activo", variable=self.v_act).grid(row=2, column=0, columnspan=2, sticky="w", padx=8)
        self.botones(f, [("Agregar", self.agregar), ("Actualizar", self.actualizar),
                         ("Eliminar", self.eliminar)]).grid(row=3, column=0, columnspan=2, pady=6)

        abajo = ttk.LabelFrame(self, text="Inventario del centro seleccionado")
        abajo.pack(fill="both", expand=True, padx=8, pady=4)
        marco2, self.tv_i = tabla(abajo, [("tipo", "Tipo de ayuda", 220), ("inv", "Inventario", 100),
                                          ("res", "Reserva mínima", 120), ("disp", "Despachable", 100)], alto=6)
        marco2.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        self.tv_i.bind("<<TreeviewSelect>>", self._sel_inv)
        g = ttk.Frame(abajo)
        g.pack(side="left", padx=10)
        self.v_tipo, self.v_inv, self.v_res = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.cb_tipo = ttk.Combobox(g, textvariable=self.v_tipo, state="readonly", width=24)
        fila_formulario(g, 0, "Tipo", self.cb_tipo)
        fila_formulario(g, 1, "Inventario", ttk.Entry(g, textvariable=self.v_inv), 0, 12)
        fila_formulario(g, 2, "Reserva mínima", ttk.Entry(g, textvariable=self.v_res), 0, 12)
        self.botones(g, [("Guardar inventario", self.guardar_inv)]).grid(row=3, column=0, columnspan=2, pady=4)

    # ----- centros
    def _sel(self, _=None):
        n = self.seleccion(self.tv)
        c = self.esc.centro(n) if n else None
        if c:
            self.v_nombre.set(c.nombre)
            self.v_desp.set(fmt(c.despacho_max))
            self.v_act.set(c.activo)
        self._llenar_inv()

    def _leer(self):
        return leer_texto(self.v_nombre.get(), "Nombre"), leer_num(self.v_desp.get(), "Despacho máximo", True, 0)

    def agregar(self):
        try:
            n, d = self._leer()
            if self.esc.centro(n):
                raise ErrorEntrada(f"Ya existe el centro «{n}».")
        except ErrorEntrada as e:
            return self.error(e)
        self.esc.centros.append(Centro(n, self.v_act.get(), d))
        self.cambio()

    def actualizar(self):
        viejo = self.seleccion(self.tv)
        if not viejo:
            return self.error("Seleccione un centro en la tabla.")
        try:
            n, d = self._leer()
            if n != viejo and self.esc.centro(n):
                raise ErrorEntrada(f"Ya existe el centro «{n}».")
        except ErrorEntrada as e:
            return self.error(e)
        if n != viejo:
            self.esc.renombrar_centro(viejo, n)
        c = self.esc.centro(n)
        c.despacho_max, c.activo = d, self.v_act.get()
        self.cambio()

    def eliminar(self):
        n = self.seleccion(self.tv)
        if n and messagebox.askyesno("Eliminar", f"¿Eliminar el centro «{n}» y sus rutas?", parent=self):
            self.esc.eliminar_centro(n)
            self.cambio()

    # ----- inventarios
    def _llenar_inv(self):
        n = self.seleccion(self.tv)
        c = self.esc.centro(n) if n else None
        filas = []
        if c:
            for t in self.esc.tipos:
                inv, res = c.inventario.get(t.nombre, 0), c.reserva.get(t.nombre, 0)
                filas.append((t.nombre, inv, res, max(0, inv - res)))
        llenar(self.tv_i, filas)

    def _sel_inv(self, _=None):
        t = self.seleccion(self.tv_i)
        c = self.esc.centro(self.seleccion(self.tv) or "")
        if t and c:
            self.v_tipo.set(t)
            self.v_inv.set(fmt(c.inventario.get(t, 0)))
            self.v_res.set(fmt(c.reserva.get(t, 0)))

    def guardar_inv(self):
        c = self.esc.centro(self.seleccion(self.tv) or "")
        if not c:
            return self.error("Seleccione primero un centro.")
        try:
            t = leer_texto(self.v_tipo.get(), "Tipo")
            tipo = self.esc.tipo(t)
            inv = leer_num(self.v_inv.get() or "0", "Inventario", minimo=0, entero=not tipo.divisible)
            res = leer_num(self.v_res.get() or "0", "Reserva", minimo=0, entero=not tipo.divisible)
            if res > inv:
                raise ErrorEntrada("La reserva no puede superar el inventario.")
        except ErrorEntrada as e:
            return self.error(e)
        c.inventario[t] = inv
        c.reserva[t] = res
        self.cambio()

    def refrescar(self):
        llenar(self.tv, [(c.nombre, c.activo, c.despacho_max, sum(c.inventario.values())) for c in self.esc.centros],
               lambda f: "gris" if f[1] is False else None)
        self.cb_tipo["values"] = [t.nombre for t in self.esc.tipos]
        self._llenar_inv()


# =============================================================== ZONAS + DEMANDAS
class PestanaZonas(PestanaBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        arriba = ttk.Frame(self)
        arriba.pack(fill="both", expand=True, padx=8, pady=4)
        marco, self.tv = tabla(arriba, [("nombre", "Zona afectada", 200), ("pob", "Población", 90),
                                        ("prio", "Prioridad", 90), ("min", "Cobertura mín.", 100),
                                        ("dem", "Demanda total", 100)], alto=7)
        marco.pack(side="left", fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", self._sel)
        f = ttk.LabelFrame(arriba, text="Zona afectada")
        f.pack(side="left", padx=8, fill="y")
        self.v_nombre, self.v_pob, self.v_prio, self.v_min = (tk.StringVar() for _ in range(4))
        fila_formulario(f, 0, "Nombre", ttk.Entry(f, textvariable=self.v_nombre), 0, 22)
        fila_formulario(f, 1, "Población afectada", ttk.Entry(f, textvariable=self.v_pob), 0, 22)
        self.cb_prio = ttk.Combobox(f, textvariable=self.v_prio, state="readonly", width=19)
        fila_formulario(f, 2, "Prioridad", self.cb_prio)
        fila_formulario(f, 3, "Cobertura mínima (0-1)", ttk.Entry(f, textvariable=self.v_min), 0, 22)
        self.botones(f, [("Agregar", self.agregar), ("Actualizar", self.actualizar),
                         ("Eliminar", self.eliminar)]).grid(row=4, column=0, columnspan=2, pady=6)

        abajo = ttk.LabelFrame(self, text="Demandas de la zona seleccionada")
        abajo.pack(fill="both", expand=True, padx=8, pady=4)
        marco2, self.tv_d = tabla(abajo, [("tipo", "Tipo de ayuda", 240), ("dem", "Demanda", 110),
                                          ("unidad", "Unidad", 90)], alto=6)
        marco2.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        self.tv_d.bind("<<TreeviewSelect>>", self._sel_dem)
        g = ttk.Frame(abajo)
        g.pack(side="left", padx=10)
        self.v_tipo, self.v_dem = tk.StringVar(), tk.StringVar()
        self.cb_tipo = ttk.Combobox(g, textvariable=self.v_tipo, state="readonly", width=24)
        fila_formulario(g, 0, "Tipo", self.cb_tipo)
        fila_formulario(g, 1, "Demanda", ttk.Entry(g, textvariable=self.v_dem), 0, 12)
        self.botones(g, [("Guardar demanda", self.guardar_dem)]).grid(row=2, column=0, columnspan=2, pady=4)

    def _sel(self, _=None):
        n = self.seleccion(self.tv)
        z = self.esc.zona(n) if n else None
        if z:
            self.v_nombre.set(z.nombre)
            self.v_pob.set(fmt(z.poblacion))
            self.v_prio.set(z.prioridad)
            self.v_min.set(fmt(z.cobertura_minima))
        self._llenar_dem()

    def _leer(self):
        n = leer_texto(self.v_nombre.get(), "Nombre")
        pob = leer_num(self.v_pob.get(), "Población", minimo=1e-9)
        prio = leer_texto(self.v_prio.get(), "Prioridad")
        mn = leer_num(self.v_min.get() or "0", "Cobertura mínima", minimo=0, maximo=1)
        return n, pob, prio, mn

    def agregar(self):
        try:
            n, pob, prio, mn = self._leer()
            if self.esc.zona(n):
                raise ErrorEntrada(f"Ya existe la zona «{n}».")
        except ErrorEntrada as e:
            return self.error(e)
        self.esc.zonas.append(Zona(n, pob, prio, {}, mn))
        self.cambio()

    def actualizar(self):
        viejo = self.seleccion(self.tv)
        if not viejo:
            return self.error("Seleccione una zona en la tabla.")
        try:
            n, pob, prio, mn = self._leer()
            if n != viejo and self.esc.zona(n):
                raise ErrorEntrada(f"Ya existe la zona «{n}».")
        except ErrorEntrada as e:
            return self.error(e)
        if n != viejo:
            self.esc.renombrar_zona(viejo, n)
        z = self.esc.zona(n)
        z.poblacion, z.prioridad, z.cobertura_minima = pob, prio, mn
        self.cambio()

    def eliminar(self):
        n = self.seleccion(self.tv)
        if n and messagebox.askyesno("Eliminar", f"¿Eliminar la zona «{n}» y sus rutas?", parent=self):
            self.esc.eliminar_zona(n)
            self.cambio()

    def _llenar_dem(self):
        z = self.esc.zona(self.seleccion(self.tv) or "")
        filas = []
        if z:
            filas = [(t.nombre, z.demanda.get(t.nombre, 0), t.unidad) for t in self.esc.tipos]
        llenar(self.tv_d, filas)

    def _sel_dem(self, _=None):
        t = self.seleccion(self.tv_d)
        z = self.esc.zona(self.seleccion(self.tv) or "")
        if t and z:
            self.v_tipo.set(t)
            self.v_dem.set(fmt(z.demanda.get(t, 0)))

    def guardar_dem(self):
        z = self.esc.zona(self.seleccion(self.tv) or "")
        if not z:
            return self.error("Seleccione primero una zona.")
        try:
            t = leer_texto(self.v_tipo.get(), "Tipo")
            tipo = self.esc.tipo(t)
            q = leer_num(self.v_dem.get() or "0", "Demanda", minimo=0, entero=not tipo.divisible)
        except ErrorEntrada as e:
            return self.error(e)
        z.demanda[t] = q
        self.cambio()

    def refrescar(self):
        llenar(self.tv, [(z.nombre, z.poblacion, z.prioridad, z.cobertura_minima, sum(z.demanda.values()))
                         for z in self.esc.zonas])
        self.cb_prio["values"] = list(self.esc.prioridades)
        self.cb_tipo["values"] = [t.nombre for t in self.esc.tipos]
        self._llenar_dem()


# ====================================================================== RUTAS
class PestanaRutas(PestanaBase):
    def __init__(self, master, app):
        super().__init__(master, app)
        marco, self.tv = tabla(self, [("o", "Centro origen", 170), ("d", "Zona destino", 170), ("est", "Estado", 90),
                                      ("costo", "Costo/carga", 90), ("cap", "Capacidad", 90),
                                      ("min", "Envío mín.", 80), ("excl", "Tipos excluidos", 220)],
                               alto=13, seleccion="extended")
        marco.pack(fill="both", expand=True, padx=8, pady=8)
        self.tv.bind("<<TreeviewSelect>>", self._sel)
        f = ttk.LabelFrame(self, text="Ruta (centro → zona)")
        f.pack(fill="x", padx=8, pady=4)
        self.v_o, self.v_d, self.v_costo, self.v_cap, self.v_min, self.v_excl = (tk.StringVar() for _ in range(6))
        self.v_disp = tk.BooleanVar(value=True)
        self.cb_o = ttk.Combobox(f, textvariable=self.v_o, state="readonly", width=22)
        self.cb_d = ttk.Combobox(f, textvariable=self.v_d, state="readonly", width=22)
        fila_formulario(f, 0, "Centro origen", self.cb_o, 0)
        fila_formulario(f, 1, "Zona destino", self.cb_d, 0)
        fila_formulario(f, 0, "Costo por unidad de carga", ttk.Entry(f, textvariable=self.v_costo), 1, 12)
        fila_formulario(f, 1, "Capacidad (vacío = sin límite)", ttk.Entry(f, textvariable=self.v_cap), 1, 12)
        fila_formulario(f, 0, "Envío mínimo si se usa", ttk.Entry(f, textvariable=self.v_min), 2, 12)
        fila_formulario(f, 1, "Tipos excluidos (separar con ;)", ttk.Entry(f, textvariable=self.v_excl), 2, 26)
        ttk.Checkbutton(f, text="Ruta disponible (desmarcar = bloqueada)", variable=self.v_disp
                        ).grid(row=2, column=0, columnspan=3, sticky="w", padx=8)
        self.botones(f, [("Guardar ruta (crear/actualizar)", self.guardar), ("Eliminar", self.eliminar),
                         ("Bloquear seleccionadas", lambda: self.estado(False)),
                         ("Habilitar seleccionadas", lambda: self.estado(True)),
                         ("Crear rutas faltantes", self.crear_faltantes)]).grid(row=3, column=0, columnspan=6, pady=6)

    def _sel(self, _=None):
        sel = self.tv.selection()
        if not sel:
            return
        o, d = self.tv.item(sel[0], "values")[:2]
        r = self.esc.ruta(o, d)
        if r:
            self.v_o.set(r.origen)
            self.v_d.set(r.destino)
            self.v_costo.set(fmt(r.costo))
            self.v_cap.set(fmt(r.capacidad))
            self.v_min.set(fmt(r.envio_minimo))
            self.v_excl.set(";".join(r.tipos_excluidos))
            self.v_disp.set(r.disponible)

    def _leer(self):
        o, d = leer_texto(self.v_o.get(), "Centro origen"), leer_texto(self.v_d.get(), "Zona destino")
        costo = leer_num(self.v_costo.get() or "0", "Costo", minimo=0)
        cap = leer_num(self.v_cap.get(), "Capacidad", True, 0)
        mn = leer_num(self.v_min.get() or "0", "Envío mínimo", minimo=0)
        excl = [t.strip() for t in self.v_excl.get().split(";") if t.strip()]
        for t in excl:
            if not self.esc.tipo(t):
                raise ErrorEntrada(f"El tipo excluido «{t}» no existe.")
        return o, d, costo, cap, mn, excl

    def guardar(self):
        try:
            o, d, costo, cap, mn, excl = self._leer()
        except ErrorEntrada as e:
            return self.error(e)
        r = self.esc.ruta(o, d)
        if r is None:
            r = Ruta(o, d)
            self.esc.rutas.append(r)
        r.disponible, r.costo, r.capacidad, r.envio_minimo, r.tipos_excluidos = self.v_disp.get(), costo, cap, mn, excl
        self.cambio()

    def eliminar(self):
        for iid in self.tv.selection():
            o, d = self.tv.item(iid, "values")[:2]
            self.esc.rutas = [r for r in self.esc.rutas if not (r.origen == o and r.destino == d)]
        self.cambio()

    def estado(self, disponible):
        sel = self.tv.selection()
        if not sel:
            return self.error("Seleccione una o varias rutas en la tabla.")
        for iid in sel:
            o, d = self.tv.item(iid, "values")[:2]
            self.esc.ruta(o, d).disponible = disponible
        self.cambio()

    def crear_faltantes(self):
        try:
            costo = leer_num(self.v_costo.get() or "1", "Costo", minimo=0)
            cap = leer_num(self.v_cap.get(), "Capacidad", True, 0)
        except ErrorEntrada as e:
            return self.error(e)
        n = 0
        for c in self.esc.centros:
            for z in self.esc.zonas:
                if self.esc.ruta(c.nombre, z.nombre) is None:
                    self.esc.rutas.append(Ruta(c.nombre, z.nombre, True, costo, cap))
                    n += 1
        messagebox.showinfo("Rutas", f"Se crearon {n} rutas con el costo y la capacidad del formulario.", parent=self)
        self.cambio()

    def refrescar(self):
        llenar(self.tv, [(r.origen, r.destino, "Disponible" if r.disponible else "BLOQUEADA", r.costo, r.capacidad,
                          r.envio_minimo, "; ".join(r.tipos_excluidos)) for r in self.esc.rutas],
               lambda f: "rojo" if f[2] == "BLOQUEADA" else None, nclave=2)
        self.cb_o["values"] = [c.nombre for c in self.esc.centros]
        self.cb_d["values"] = [z.nombre for z in self.esc.zonas]
