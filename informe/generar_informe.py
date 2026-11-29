"""Genera informe_tecnico.pdf: inyecta datos reales (CSV/JSON de experimentos) en plantilla.tex.

Uso:  python informe/generar_informe.py
"""
import csv
import json
import os
import shutil
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from ayudas.generador import escenario_conceptual                 # noqa: E402
from ayudas.servicio import ejecutar                              # noqa: E402

RES = os.path.join(RAIZ, "experimentos", "resultados")
DIR = os.path.join(RAIZ, "informe")


# ------------------------------------------------------------------ utilidades LaTeX
def esc(t):
    t = str(t)
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_")):
        t = t.replace(a, b)
    return t.replace("→", r"$\rightarrow$")


def n(x, d=2):
    """Número con coma decimal (estilo español); enteros sin decimales."""
    if x is None or x == "":
        return "--"
    x = float(x)
    if abs(x - round(x)) < 1e-9 and d is not None:
        return f"{int(round(x))}"
    return f"{x:.{d}f}".replace(".", "{,}")


def tabla(cabecera, filas, alin=None, pie=None, caption=None, label=None, small=True, ancho_texto=False):
    alin = alin or "l" + "r" * (len(cabecera) - 1)
    s = ["\\begin{table}[H]\\centering" + ("\\small" if small else "")]
    if caption:
        s.append(f"\\caption{{{caption}}}" + (f"\\label{{{label}}}" if label else ""))
    s.append(f"\\begin{{tabular}}{{{alin}}}\\toprule")
    s.append(" & ".join(f"\\textbf{{{c}}}" for c in cabecera) + r" \\ \midrule")
    for f in filas:
        s.append(" & ".join(str(c) for c in f) + r" \\")
    s.append(r"\bottomrule\end{tabular}")
    if pie:
        s.append(f"\\par\\smallskip{{\\footnotesize {pie}}}")
    s.append("\\end{table}")
    return "\n".join(s)


def leer(nombre):
    with open(os.path.join(RES, nombre), encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------ tablas
def t_tamanos():
    ref = [r for r in leer("instancias_referencia.csv") if r["solver"] == "HiGHS"]
    filas = [[esc(r["instancia"]), r["centros"], r["zonas"], r["tipos"], r["rutas"], r["modelo"], r["enteras"],
              r["binarias"]] for r in ref]
    return tabla(["Instancia", "Centros", "Zonas", "Tipos", "Rutas", "Modelo", "Var. enteras", "Binarias"], filas,
                 "lrrrrcrr", caption="Instancias de referencia y tipo de modelo generado.")


OBS = {
    "conceptual_3x5x4": "Escasez en los 4 tipos; 1 ruta bloqueada; 1 binaria (envío mínimo).",
    "pequena": "Tamaño «Pequeña» (3 centros, 5 zonas, 3 tipos).",
    "mediana": "Tamaño «Mediana» (5, 12, 5); sin binarias.",
    "grande": "Tamaño «Grande» (8, 24, 7); reservas y exclusiones.",
    "grande_con_lotes": "Igual que «grande» con envíos mínimos (binarias).",
    "muy_grande_15x60x10": "Prueba de estrés (15, 60, 10).",
}


def t_instancias():
    ref = leer("instancias_referencia.csv")
    h = {r["instancia"]: r for r in ref if r["solver"] == "HiGHS"}
    filas = []
    for nom, r in h.items():
        obs = OBS.get(nom, "")
        if nom == "grande_con_lotes" and "grande" in h:
            obs += f" Tiempo {float(r['tiempo_s']) / max(float(h['grande']['tiempo_s']), 1e-9):.1f}$\\times$ el de «grande»."
        filas.append([esc(nom), r["variables"], r["restricciones"], n(r["tiempo_s"], 3), n(r["objetivo"], 2),
                      n(r["cobertura_pct"], 2), n(r["no_atendida"], 1), obs])
    cab = ["Instancia", "Variables", "Restr.", "Tiempo (s)", "Valor objetivo", "Cobertura \\%", "No atendida", "Observaciones"]
    s = tabla(cab, filas, "lrrrrrrp{5.0cm}", caption="Resultados por instancia con HiGHS (demanda no atendida en unidades).",
              small=True)
    # comparación con CBC
    filas2 = []
    for nom in h:
        c = next((r for r in ref if r["instancia"] == nom and r["solver"] == "CBC"), None)
        if c:
            filas2.append([esc(nom), n(h[nom]["tiempo_s"], 3), n(c["tiempo_s"], 3), n(h[nom]["objetivo"], 3),
                           n(c["objetivo"], 3), h[nom]["estado"], c["estado"], h[nom]["violaciones"] + "/" + c["violaciones"]])
    s2 = tabla(["Instancia", "t HiGHS (s)", "t CBC (s)", "Objetivo HiGHS", "Objetivo CBC", "Estado H.", "Estado C.", "Viol."],
               filas2, "lrrrrccc", caption="Comparación HiGHS vs.\\ CBC en las instancias de referencia.")
    return s + "\n" + s2


def t_conc_datos():
    e = escenario_conceptual()
    tn = [t.nombre for t in e.tipos]
    corto = {"Kit de mercado": "Mercado", "Agua": "Agua (L)", "Kit de aseo": "Aseo", "Kit primera infancia": "1.ª infancia"}
    ct = tabla(["Centro", "Despacho"] + [corto[t] for t in tn] + ["Reserva"],
               [[esc(c.nombre), n(c.despacho_max)] + [n(c.inventario.get(t, 0)) for t in tn] +
                [", ".join(f"{k}: {v}" for k, v in c.reserva.items()) or "--"] for c in e.centros],
               "lr" + "r" * len(tn) + "l", caption="Escenario conceptual: centros e inventarios.")
    zt = tabla(["Zona", "Población", "Prioridad", "Cob. mín."] + [corto[t] for t in tn],
               [[esc(z.nombre), n(z.poblacion), z.prioridad, n(z.cobertura_minima)] + [n(z.demanda.get(t, 0)) for t in tn]
                for z in e.zonas], "lrcr" + "r" * len(tn), caption="Escenario conceptual: zonas y demandas.")
    rt = tabla(["Origen", "Destino", "Estado", "Costo", "Capacidad", "Env. mín.", "Excluye"],
               [[esc(r.origen), esc(r.destino), "disponible" if r.disponible else "\\textbf{bloqueada}", n(r.costo, 1),
                 n(r.capacidad), n(r.envio_minimo), esc(", ".join(r.tipos_excluidos)) or "--"] for r in e.rutas],
               "llcrrrl", caption="Escenario conceptual: rutas (costo por unidad de carga; capacidad en unidades de carga).")
    pr = ("Pesos de prioridad: " + ", ".join(f"{k} = {n(v)}" for k, v in e.prioridades.items()) +
          ". Tipos: " + "; ".join(f"{esc(t.nombre)} ({'divisible' if t.divisible else 'indivisible'}, $w={n(t.peso_carga, 2)}$, "
                                  f"$\\alpha={n(t.importancia, 1)}$)" for t in e.tipos) + ".")
    return ct + "\n" + zt + "\n" + rt + "\n\n" + pr


def t_conc_resultados():
    r = ejecutar(escenario_conceptual(), "HiGHS")
    ind = (f"\\textbf{{Estado:}} {esc(r.estado)}. \\textbf{{Modelo:}} {r.estadisticas.tipo_modelo} con {r.estadisticas.n_variables} "
           f"variables ({r.estadisticas.n_continuas} continuas, {r.estadisticas.n_enteras} enteras, {r.estadisticas.n_binarias} binaria) "
           f"y {r.estadisticas.n_restricciones} restricciones. \\textbf{{Valor objetivo:}} {n(r.valor_objetivo, 2)}. "
           f"\\textbf{{Cobertura global}} (unidades): {n(r.cobertura_global, 2)}\\,\\%; \\textbf{{cobertura ponderada}}: "
           f"{n(r.cobertura_ponderada, 2)}\\,\\%. \\textbf{{Demanda atendida / no atendida:}} {n(r.atendida_total, 0)} / "
           f"{n(r.no_atendida_total, 0)} unidades. \\textbf{{Costo total de transporte:}} {n(r.costo_total, 2)}. "
           f"\\textbf{{Verificación independiente:}} {len(r.violaciones)} violaciones.")
    z = tabla(["Zona", "Prioridad", "Demandado", "Atendido", "No atendido", "Cobertura \\%"],
              [[esc(x["zona"]), x["prioridad"], n(x["demanda"]), n(x["atendida"]), n(x["no_atendida"]), n(x["cobertura"], 1)]
               for x in r.por_zona], "llrrrr", caption="Cobertura por zona (escenario conceptual).")
    t = tabla(["Tipo", "Inventario", "Demandado", "Atendido", "No atendido", "Cobertura \\%"],
              [[esc(x["tipo"]), n(x["inventario"]), n(x["demanda"]), n(x["atendida"]), n(x["no_atendida"]), n(x["cobertura"], 1)]
               for x in r.por_tipo], "lrrrrr", caption="Cobertura por tipo de ayuda.")
    m = tabla(["Zona"] + [esc(x["nombre"]) for x in []] or ["Zona"], [], "l") if False else ""
    env = tabla(["Centro", "Zona", "Tipo", "Cantidad", "Costo"],
                [[esc(e["centro"]), esc(e["zona"]), esc(e["tipo"]), n(e["cantidad"], 1), n(e["costo"], 2)] for e in r.envios],
                "lllrr", caption="Plan de envíos (cantidades por centro, zona y tipo).")
    c = tabla(["Centro", "Carga despachada", "Capacidad", "Uso \\%"],
              [[esc(x["centro"]), n(x["carga"], 1), n(x["capacidad"]), n(x["uso"], 1)] for x in r.por_centro],
              "lrrr", caption="Uso de la capacidad de despacho.")
    inv = tabla(["Centro", "Tipo", "Inicial", "Enviado", "Restante"],
                [[esc(i["centro"]), esc(i["tipo"]), n(i["inicial"]), n(i["enviado"], 1), n(i["restante"], 1)]
                 for i in r.inventario if i["inicial"] > 0], "llrrr", caption="Inventario restante en cada centro.")
    ru = tabla(["Origen", "Destino", "Carga", "Capacidad", "Uso \\%", "Costo"],
               [[esc(u["origen"]), esc(u["destino"]), n(u["carga"], 1), n(u["capacidad"]), n(u["uso"], 1), n(u["costo"], 1)]
                for u in r.rutas_usadas], "llrrrr", caption="Rutas utilizadas.")
    obs = "\\begin{itemize}[leftmargin=1.3em]\n" + "\n".join(f"\\item {esc(o)}" for o in r.observaciones[:8]) + "\n\\end{itemize}"
    return ind + "\n" + z + "\n" + t + "\n" + env + "\n" + c + "\n" + inv + "\n" + ru + \
        "\n\\textbf{Causas de la demanda no atendida (extracto generado por la aplicación):}\n" + obs


def t_escala():
    d = leer("escalabilidad.csv")
    inst = []
    for r in d:
        if r["instancia"] not in inst:
            inst.append(r["instancia"])
    filas = []
    for i in inst:
        h = next((r for r in d if r["instancia"] == i and r["solver"] == "HiGHS"), None)
        c = next((r for r in d if r["instancia"] == i and r["solver"] == "CBC"), None)
        if h:
            filas.append([i.replace("+lotes", "+lotes"), h["variables"], h["binarias"], h["restricciones"], n(h["tiempo_s"], 3),
                          h["estado"], n(c["tiempo_s"], 3) if c else "--", c["estado"] if c else "--"])
    return tabla(["Instancia (C$\\times$Z$\\times$T)", "Variables", "Binarias", "Restr.", "t HiGHS (s)", "Estado", "t CBC (s)", "Estado"],
                 filas, "lrrrrcrc", caption="Escalabilidad: tiempo de solución por tamaño (límite 30\\,s por corrida).")


def t_gap():
    d = leer("sensibilidad_gap_cbc.csv")
    return tabla(["Brecha relativa", "Tiempo (s)", "Estado", "Valor objetivo"],
                 [[("$10^{%d}$" % round(__import__("math").log10(float(r["gap"])))) if float(r["gap"]) > 0 else "0",
                   n(r["tiempo_s"], 2), r["estado"], n(r["objetivo"], 3)] for r in d],
                 "rrcr", caption="CBC en la instancia «grande» (límite 30\\,s) según la brecha relativa.")


def t_relaj():
    d = leer("relajacion_lineal.csv")
    return tabla(["Instancia", "Óptimo entero/mixto", "Relajación LP", "Brecha \\%"],
                 [[esc(r["instancia"]), n(r["z_entero"], 3), n(r["z_relajacion_lp"], 3), n(abs(float(r["brecha_pct"])), 4)] for r in d],
                 "lrrr", caption="Brecha de integralidad (relajación lineal vs.\\ óptimo).")


def t_bb():
    d = json.load(open(os.path.join(RES, "branch_and_bound.json"), encoding="utf-8"))
    filas = []
    for nd in sorted(d["nodos"], key=lambda q: q["orden"]):
        padre = "--" if nd["padre"] is None else str(d["nodos"][nd["padre"]]["orden"])
        if nd["rama"].startswith("raíz"):
            rama = "Relajación lineal"
        else:
            j, cond = nd["rama"].split(":")
            rama = f"$x_{int(j) + 1}" + cond.replace("≤", "\\le ").replace("≥", "\\ge ") + "$"
        if nd["z_lp"] is None:
            z, x = "--", "infactible"
        else:
            z = n(nd["z_lp"], 2)
            x = "(" + ", ".join(n(v, 2) for v in nd["x_lp"]) + ")"
        est = esc(nd["estado"].replace("podado: ", "poda: ")).replace("≤", "$\\le$")
        if "ramificado en x" in est:
            k = int(est.split("ramificado en x")[1]) + 1
            est = f"ramificado en $x_{k}$"
        inc = "--" if nd["inc"] is None else n(nd["inc"], 0)
        filas.append([nd["orden"], padre, rama, z, x, inc, est])
    return tabla(["Nodo", "Padre", "Subproblema", "$Z_{LP}$", "Solución $x^{LP}$", "Incumbente", "Resultado"], filas,
                 "rrlrlrl", caption="Nodos del árbol de Branch and Bound en orden de visita (maximización).")


def main():
    plantilla = open(os.path.join(DIR, "plantilla.tex"), encoding="utf-8").read()
    esca = leer("escalabilidad.csv")
    reemplazos = {
        "@@T_TAMANOS@@": t_tamanos(), "@@T_CONC_DATOS@@": t_conc_datos(), "@@T_INSTANCIAS@@": t_instancias(),
        "@@T_CONC_RESULTADOS@@": t_conc_resultados(), "@@T_ESCALA@@": t_escala(), "@@T_GAP@@": t_gap(),
        "@@T_RELAJ@@": t_relaj(), "@@T_BB_NODOS@@": t_bb(),
        "@@VAR_MAX@@": str(max(int(r["variables"]) for r in esca)),
    }
    for k, v in reemplazos.items():
        plantilla = plantilla.replace(k, v)
    ruta = os.path.join(DIR, "informe_tecnico.tex")
    open(ruta, "w", encoding="utf-8").write(plantilla)
    for _ in range(2):
        p = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "informe_tecnico.tex"],
                           cwd=DIR, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            print("\n".join(l for l in p.stdout.splitlines() if l.startswith("!") or "Error" in l or l.startswith("l.")))
            raise SystemExit("Error de LaTeX")
    for ext in ("aux", "log", "out", "toc"):
        try:
            os.remove(os.path.join(DIR, f"informe_tecnico.{ext}"))
        except FileNotFoundError:
            pass
    print("PDF generado:", os.path.join(DIR, "informe_tecnico.pdf"))


if __name__ == "__main__":
    main()
