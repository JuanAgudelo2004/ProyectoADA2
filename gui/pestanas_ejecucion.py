"""Pestañas de optimización (ejecución del flujo) y de presentación de resultados."""
from __future__ import annotations

import copy
import os
import queue
import tempfile
import threading
import tkinter as tk
import traceback
from tkinter import filedialog, messagebox, scrolledtext, ttk

from ayudas import servicio
from ayudas.constructor_modelo import construir_modelo
from ayudas.resultados import exportar_csv
from ayudas.solver import solvers_disponibles
from ayudas.validacion import ErrorValidacion, validar
from .utilidades import GraficoBarras, fmt, llenar, tabla


# ================================================================== OPTIMIZAR
class PestanaOptimizar(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.cola = queue.Queue()
        barra = ttk.Frame(self)
        barra.pack(fill="x", padx=10, pady=8)
        ttk.Label(barra, text="Solver:").pack(side="left")
        self.cb = ttk.Combobox(barra, textvariable=app.var_solver, state="readonly", width=10,
                               values=solvers_disponibles())
        self.cb.pack(side="left", padx=(4, 14))
        self.b_val = ttk.Button(barra, text="Validar datos", command=self.validar)
        self.b_val.pack(side="left", padx=4)
        self.b_opt = ttk.Button(barra, text="▶  Optimizar distribución", command=self.optimizar)
        self.b_opt.pack(side="left", padx=4)
        ttk.Button(barra, text="Ver modelo matemático (.lp)", command=self.ver_modelo).pack(side="left", padx=4)
        self.progreso = ttk.Progressbar(barra, mode="indeterminate", length=140)
        self.progreso.pack(side="right")
        self.log = scrolledtext.ScrolledText(self, height=20, font=("TkFixedFont", 10), wrap="word")
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.log.tag_configure("err", foreground="#b03a2e")
        self.log.tag_configure("av", foreground="#a56a00")
        self.log.tag_configure("ok", foreground="#1e7b4a")
        self.escribir("Flujo: Datos del escenario → Modelo matemático → Solver → Solución → Interpretación.\n"
                      "Pulse «Validar datos» para revisar el escenario o «Optimizar distribución» para resolverlo.\n")

    def escribir(self, texto, tag=None):
        self.log.insert("end", texto + ("\n" if not texto.endswith("\n") else ""), tag)
        self.log.see("end")

    def _mostrar_informe(self, informe):
        for e in informe.errores:
            self.escribir(f"[ERROR] {e}", "err")
        for a in informe.advertencias:
            self.escribir(f"[AVISO] {a}", "av")
        if informe.es_valido:
            self.escribir("Validación superada: no hay errores.", "ok")

    def validar(self):
        self.log.delete("1.0", "end")
        self._mostrar_informe(validar(self.app.esc))

    def optimizar(self):
        self.log.delete("1.0", "end")
        esc = copy.deepcopy(self.app.esc)
        solver = self.app.var_solver.get()
        self.b_opt.state(["disabled"])
        self.progreso.start(12)

        def trabajo():
            try:
                res = servicio.ejecutar(esc, solver, progreso=lambda m: self.cola.put(("msg", m)))
                self.cola.put(("ok", res))
            except ErrorValidacion as e:
                self.cola.put(("val", e.informe))
            except Exception:                       # noqa: BLE001 - se muestra al usuario
                self.cola.put(("exc", traceback.format_exc()))

        threading.Thread(target=trabajo, daemon=True).start()
        self.after(80, self._sondear)

    def _sondear(self):
        terminado = False
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "msg":
                    self.escribir(dato)
                elif tipo == "val":
                    self.escribir("No se puede optimizar: corrija los siguientes errores.", "err")
                    self._mostrar_informe(dato)
                    terminado = True
                elif tipo == "exc":
                    self.escribir("Error inesperado:\n" + dato, "err")
                    terminado = True
                elif tipo == "ok":
                    self.app.resultado = dato
                    self.app.pest_resultados.mostrar(dato)
                    self.escribir(f"Estado: {dato.estado}  |  Cobertura global: {dato.cobertura_global:.1f}%",
                                  "ok" if dato.tiene_solucion else "err")
                    for a in dato.advertencias:
                        self.escribir(f"[AVISO] {a}", "av")
                    if dato.violaciones:
                        self.escribir("¡El verificador encontró violaciones!\n" + "\n".join(dato.violaciones), "err")
                    self.app.nb.select(self.app.pest_resultados)
                    terminado = True
        except queue.Empty:
            pass
        if terminado:
            self.progreso.stop()
            self.b_opt.state(["!disabled"])
        else:
            self.after(80, self._sondear)

    def ver_modelo(self):
        informe = validar(self.app.esc)
        if not informe.es_valido:
            self.log.delete("1.0", "end")
            self.escribir("Corrija los errores antes de construir el modelo.", "err")
            return self._mostrar_informe(informe)
        modelo = construir_modelo(self.app.esc)
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "modelo.lp")
            modelo.exportar_lp(ruta)
            with open(ruta, encoding="utf-8") as f:
                texto = f.read()
        ventana = tk.Toplevel(self)
        ventana.title("Modelo matemático generado automáticamente (formato LP)")
        ventana.geometry("900x640")
        ttk.Label(ventana, text=modelo.resumen(), font=("TkDefaultFont", 10, "bold")).pack(anchor="w", padx=8, pady=4)
        caja = scrolledtext.ScrolledText(ventana, font=("TkFixedFont", 9), wrap="none")
        caja.pack(fill="both", expand=True, padx=8, pady=4)
        caja.insert("1.0", texto)

        def guardar():
            ruta_d = filedialog.asksaveasfilename(defaultextension=".lp", filetypes=[("Modelo LP", "*.lp")],
                                                  parent=ventana)
            if ruta_d:
                with open(ruta_d, "w", encoding="utf-8") as f:
                    f.write(texto)
        ttk.Button(ventana, text="Guardar como .lp", command=guardar).pack(pady=6)


# ================================================================= RESULTADOS
class PestanaResultados(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.res = None
        # ---- tarjetas de indicadores
        self.tarjetas = {}
        fila = ttk.Frame(self)
        fila.pack(fill="x", padx=8, pady=(8, 2))
        nombres = [("estado", "Estado de la solución"), ("glob", "Cobertura global"),
                   ("pond", "Cobertura ponderada"), ("aten", "Demanda atendida"),
                   ("no", "Demanda no atendida"), ("costo", "Costo de transporte"),
                   ("obj", "Valor objetivo"), ("tiempo", "Tiempo de solver"), ("modelo", "Modelo")]
        for i, (k, t) in enumerate(nombres):
            marco = ttk.LabelFrame(fila, text=t)
            marco.grid(row=i // 5, column=i % 5, padx=4, pady=3, sticky="nsew")
            lbl = ttk.Label(marco, text="—", font=("TkDefaultFont", 11, "bold"), wraplength=210)
            lbl.pack(padx=8, pady=4)
            self.tarjetas[k] = lbl
            fila.columnconfigure(i % 5, weight=1)
        barra = ttk.Frame(self)
        barra.pack(fill="x", padx=8)
        ttk.Button(barra, text="Exportar resultados (CSV)", command=self.exportar).pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=6)

        # ---- cobertura por zona
        f = ttk.Frame(self.nb)
        self.nb.add(f, text="Cobertura por zona")
        m, self.t_zona = tabla(f, [("z", "Zona", 180), ("p", "Prioridad", 80), ("pob", "Población", 80),
                                   ("d", "Demandado", 90), ("a", "Atendido", 90), ("n", "No atendido", 100),
                                   ("c", "Cobertura %", 90)], alto=7)
        m.pack(fill="x", padx=6, pady=4)
        self.g_zona = GraficoBarras(f, "Cobertura por zona (% de unidades demandadas)")
        self.g_zona.pack(fill="both", expand=True, padx=6, pady=4)

        # ---- cobertura por tipo
        f = ttk.Frame(self.nb)
        self.nb.add(f, text="Cobertura por tipo de ayuda")
        m, self.t_tipo = tabla(f, [("t", "Tipo", 200), ("u", "Unidad", 70), ("i", "Inventario total", 110),
                                   ("d", "Demandado", 90), ("a", "Atendido", 90), ("n", "No atendido", 100),
                                   ("c", "Cobertura %", 90)], alto=7)
        m.pack(fill="x", padx=6, pady=4)
        self.g_tipo = GraficoBarras(f, "Cobertura por tipo de ayuda (%)")
        self.g_tipo.pack(fill="both", expand=True, padx=6, pady=4)

        # ---- zona x tipo
        f = ttk.Frame(self.nb)
        self.nb.add(f, text="Recibido por zona")
        m, self.t_mat = tabla(f, [("z", "Zona", 200), ("t", "Tipo", 190), ("d", "Demanda", 90), ("a", "Recibido", 90),
                                  ("n", "No atendido", 100), ("c", "Cobertura %", 90)], alto=16)
        m.pack(fill="both", expand=True, padx=6, pady=6)

        # ---- envíos
        f = ttk.Frame(self.nb)
        self.nb.add(f, text="Envíos (plan de distribución)")
        m, self.t_env = tabla(f, [("c", "Centro origen", 180), ("z", "Zona destino", 180), ("t", "Tipo", 170),
                                  ("q", "Cantidad", 90), ("k", "Costo", 90)], alto=16)
        m.pack(fill="both", expand=True, padx=6, pady=6)

        # ---- centros
        f = ttk.Frame(self.nb)
        self.nb.add(f, text="Centros e inventario restante")
        m, self.t_cen = tabla(f, [("c", "Centro", 200), ("a", "Activo", 60), ("l", "Carga despachada", 120),
                                  ("cap", "Capacidad despacho", 130), ("u", "Uso %", 80)], alto=5)
        m.pack(fill="x", padx=6, pady=4)
        m, self.t_inv = tabla(f, [("c", "Centro", 180), ("t", "Tipo", 180), ("i", "Inventario inicial", 110),
                                  ("e", "Enviado", 80), ("r", "Restante", 80), ("res", "Reserva", 70)], alto=10)
        m.pack(fill="both", expand=True, padx=6, pady=4)

        # ---- rutas
        f = ttk.Frame(self.nb)
        self.nb.add(f, text="Rutas utilizadas")
        m, self.t_rut = tabla(f, [("o", "Origen", 180), ("d", "Destino", 180), ("c", "Carga", 80),
                                  ("cap", "Capacidad", 90), ("u", "Uso %", 70), ("k", "Costo", 90)], alto=16)
        m.pack(fill="both", expand=True, padx=6, pady=6)

        # ---- observaciones
        f = ttk.Frame(self.nb)
        self.nb.add(f, text="Interpretación")
        self.txt = scrolledtext.ScrolledText(f, wrap="word", font=("TkDefaultFont", 10))
        self.txt.pack(fill="both", expand=True, padx=6, pady=6)

    def mostrar(self, r):
        self.res = r
        t = self.tarjetas
        t["estado"].config(text=r.estado)
        t["tiempo"].config(text=f"{r.tiempo_solver:.3f} s  ({r.solver})")
        t["modelo"].config(text=f"{r.estadisticas.tipo_modelo} · {r.estadisticas.n_variables} var · "
                                f"{r.estadisticas.n_restricciones} rest.")
        for tv in (self.t_zona, self.t_tipo, self.t_mat, self.t_env, self.t_cen, self.t_inv, self.t_rut):
            tv.delete(*tv.get_children())
        self.txt.delete("1.0", "end")
        if not r.tiene_solucion:
            for k in ("glob", "pond", "aten", "no", "costo", "obj"):
                t[k].config(text="—")
            self.txt.insert("end", f"No se obtuvo solución. Estado: {r.estado}.\n")
            for a in r.advertencias:
                self.txt.insert("end", f"• {a}\n")
            return
        t["glob"].config(text=f"{r.cobertura_global:.2f} %")
        t["pond"].config(text=f"{r.cobertura_ponderada:.2f} %")
        t["aten"].config(text=fmt(r.atendida_total))
        t["no"].config(text=fmt(r.no_atendida_total))
        t["costo"].config(text=f"{r.costo_total:,.2f}")
        t["obj"].config(text=f"{r.valor_objetivo:,.3f}")
        llenar(self.t_zona, [(z["zona"], z["prioridad"], z["poblacion"], z["demanda"], z["atendida"],
                              z["no_atendida"], f"{z['cobertura']:.1f}") for z in r.por_zona])
        self.g_zona.poner([(z["zona"], z["cobertura"]) for z in r.por_zona])
        llenar(self.t_tipo, [(x["tipo"], x["unidad"], x["inventario"], x["demanda"], x["atendida"],
                              x["no_atendida"], f"{x['cobertura']:.1f}") for x in r.por_tipo])
        self.g_tipo.poner([(x["tipo"], x["cobertura"]) for x in r.por_tipo])
        llenar(self.t_mat, [(m["zona"], m["tipo"], m["demanda"], m["atendida"], m["no_atendida"],
                             f"{m['cobertura']:.1f}") for m in r.matriz], lambda f: "rojo" if float(f[5]) < 50 else None, 2)
        llenar(self.t_env, [(e["centro"], e["zona"], e["tipo"], e["cantidad"], round(e["costo"], 2)) for e in r.envios],
               nclave=3)
        llenar(self.t_cen, [(c["centro"], c["activo"], c["carga"], c["capacidad"],
                             None if c["uso"] is None else f"{c['uso']:.1f}") for c in r.por_centro])
        llenar(self.t_inv, [(i["centro"], i["tipo"], i["inicial"], i["enviado"], i["restante"], i["reserva"])
                            for i in r.inventario], nclave=2)
        llenar(self.t_rut, [(u["origen"], u["destino"], u["carga"], u["capacidad"],
                             None if u["uso"] is None else f"{u['uso']:.1f}", round(u["costo"], 2))
                            for u in r.rutas_usadas], nclave=2)
        ins = self.txt.insert
        ins("end", f"Escenario: {r.escenario}\n\n")
        ins("end", f"Cobertura global: {r.cobertura_global:.2f} % de las unidades demandadas.\n"
                   f"Cobertura ponderada: {r.cobertura_ponderada:.2f} % (cada necesidad pesa π·α·población).\n"
                   f"Costo total de transporte: {r.costo_total:,.2f}.  λ usado: {r.lam:.4g}\n\n")
        if r.violaciones:
            ins("end", "VERIFICACIÓN: se detectaron violaciones de restricciones:\n" +
                "\n".join(f"  ✗ {v}" for v in r.violaciones) + "\n\n")
        else:
            ins("end", "VERIFICACIÓN INDEPENDIENTE: la solución cumple todas las restricciones del problema ✔\n\n")
        if r.advertencias:
            ins("end", "Avisos:\n" + "\n".join(f"  • {a}" for a in r.advertencias) + "\n\n")
        if r.observaciones:
            ins("end", "Demanda no atendida y su causa (cuello de botella):\n" +
                "\n".join(f"  • {o}" for o in r.observaciones) + "\n")
        else:
            ins("end", "Toda la demanda registrada fue atendida.\n")

    def exportar(self):
        if not self.res or not self.res.tiene_solucion:
            return messagebox.showinfo("Exportar", "Primero ejecute una optimización con solución.", parent=self)
        carpeta = filedialog.askdirectory(title="Carpeta donde guardar los resultados", parent=self)
        if carpeta:
            exportar_csv(self.res, carpeta)
            messagebox.showinfo("Exportar", f"Resultados guardados en:\n{carpeta}", parent=self)
