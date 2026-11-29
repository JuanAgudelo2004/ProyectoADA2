# Sistema de optimización para la distribución de ayudas humanitarias

Proyecto final – Análisis y Diseño de Algoritmos II.

Aplicación con interfaz gráfica que recibe un escenario de emergencia (centros, tipos de ayuda, zonas,
prioridades, rutas), **construye automáticamente** un modelo de programación lineal entera mixta,
lo resuelve con un solver (HiGHS o CBC vía PuLP) y presenta la distribución propuesta.

```
Datos del escenario → Modelo matemático → Solver → Solución → Interpretación
```

## Instalación y ejecución

```bash
pip install -r requirements.txt     # Python 3.10+ (Tkinter viene con Python; en Linux: sudo apt install python3-tk)
python main.py                      # interfaz gráfica
python cli.py instancias/grande.json --solver HiGHS --csv salida/   # sin interfaz
python -m unittest discover -s tests -v                              # 25 pruebas automáticas
```

> Se fija `pulp==2.9.0`: las versiones 4.x cambiaron la API y no incluyen CBC.

## Uso rápido de la interfaz

1. **Archivo → Cargar ejemplo** (conceptual 3×5×4, pequeña, mediana, grande) o **Abrir JSON / carpeta CSV**.
2. Pestañas 1–5: editar prioridades y parámetros, tipos de ayuda, centros e inventarios, zonas y demandas, rutas
   (bloquear/habilitar, costo, capacidad, envío mínimo, tipos excluidos).
3. Pestaña 6: **Validar datos**, **Optimizar distribución**, **Ver modelo matemático (.lp)**.
4. Pestaña 7: estado, cobertura global/por zona/por tipo, envíos, recibido por zona, demanda no atendida,
   rutas usadas, costo, inventario restante y la interpretación de los cuellos de botella. Exportable a CSV.

## Formatos de archivo

**JSON** (un archivo; ver `instancias/*.json`):
`nombre, descripcion, tipos_ayuda[], prioridades{}, centros[], zonas[], rutas[], parametros{}`.

**Carpeta CSV** (separador `,` o `;`):

| archivo | columnas |
|---|---|
| `tipos_ayuda.csv` | nombre, unidad, divisible (si/no), peso_carga, importancia |
| `prioridades.csv` (opcional) | nombre, peso |
| `centros.csv` | nombre, activo, despacho_max |
| `inventarios.csv` | centro, tipo, cantidad, reserva |
| `zonas.csv` | nombre, poblacion, prioridad, cobertura_minima |
| `demandas.csv` | zona, tipo, cantidad |
| `rutas.csv` | origen, destino, disponible, costo, capacidad, envio_minimo, tipos_excluidos (separados por `;`) |
| `parametros.csv` (opcional) | clave, valor (presupuesto_transporte, carga_total_max, peso_costo, tiempo_limite, gap_relativo) |

Capacidad vacía = sin límite. Los errores se informan con archivo y fila.

## Modelo (resumen; detalle en `informe/informe_tecnico.pdf`)

* Variables: `x[c,z,t] ≥ 0` (entera si el tipo es indivisible) y `u[c,z] ∈ {0,1}` (sólo si hay envío mínimo).
* Objetivo: `max Σ π_z·α_t·n_z · (y_zt / d_zt) − λ · Σ costo·x`, con `y_zt = Σ_c x_czt`.
* Restricciones: inventario (− reserva), despacho, capacidad de ruta, atendido ≤ demanda, no negatividad,
  integralidad; adicionales: cobertura mínima por zona, envío mínimo por ruta, presupuesto, carga global,
  exclusión de tipos por ruta, reserva de inventario, importancia por tipo.
* Rutas bloqueadas, tipos excluidos y centros inactivos no generan variables.

## Estructura

```
main.py  cli.py  requirements.txt
ayudas/        modelo_datos · carga · validacion · constructor_modelo · solver · resultados · verificador · servicio · generador
gui/           app · pestanas_datos · pestanas_ejecucion · utilidades
instancias/    escenarios JSON y carpeta CSV de ejemplo
experimentos/  benchmark · relajacion · branch_and_bound · figura_arbol · resultados/
tests/         test_sistema.py
informe/       plantilla.tex · generar_informe.py · informe_tecnico.pdf · figuras/
```

## Reproducir experimentos e informe

```bash
python -m experimentos.benchmark            # instancias de referencia, escalabilidad, sensibilidad al gap
python -m experimentos.relajacion           # brecha de la relajación lineal
python -m experimentos.branch_and_bound     # B&B didáctico (instancia reducida)
python -m experimentos.figura_arbol
python informe/generar_informe.py           # requiere pdflatex
```
