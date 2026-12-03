# 1. Descripción del problema

Se aborda el problema de asignación de ayudas humanitarias desde un conjunto de centros de acopio (orígenes) hacia zonas afectadas (destinos), considerando múltiples tipos de ayuda (agua, alimentos, medicinas, etc.). Cada zona tiene una demanda conocida por tipo de ayuda, una población y un nivel de prioridad. Cada centro dispone de inventario, una reserva mínima intocable y, opcionalmente, una capacidad máxima de despacho. Las rutas entre centros y zonas tienen costo, capacidad, disponibilidad, un envío mínimo si se usan y posibles tipos excluidos.

El objetivo es maximizar la cobertura ponderada de las necesidades (ponderando por prioridad de la zona, importancia del tipo de ayuda y población), penalizando el costo de transporte. El modelo soporta restricciones adicionales como coberturas mínimas por zona, envíos mínimos por ruta (con variables binarias), presupuesto global de transporte y límite de carga total.

# 2. Supuestos realizados

- Los centros inactivos no pueden despachar y sus rutas de origen se descartan.
- La disponibilidad despachable de un centro para un tipo es inventario − reserva, truncada a cero.
- La reserva es un mínimo que debe conservarse, por lo que nunca se envía por debajo de ella.
- La demanda se mide en unidades del tipo de ayuda; la carga se mide en unidades de peso (`peso_carga` por unidad).
- Si un tipo es divisible (p. ej. agua en litros), su variable es continua; si no, entera.
- Las rutas no listadas o no disponibles no permiten envío.
- Los tipos excluidos en una ruta no pueden transportarse por ella.
- El envío mínimo solo se activa si la ruta se usa (variable binaria de activación).
- Cuando `peso_costo` (\(\lambda\)) no se especifica, se calcula automáticamente un valor pequeño para que el costo solo desempate entre soluciones de igual cobertura.
- Si las coberturas mínimas son incompatibles con los recursos, se relajan y se reoptimiza, informando al usuario.

# 3. Definición de conjuntos e índices

| Símbolo | Descripción |
|---|---|
| \(C\) | Conjunto de centros de acopio, indexado por \(c\). |
| \(C^{act}\) | Subconjunto de centros activos. |
| \(Z\) | Conjunto de zonas afectadas, indexado por \(z\). |
| \(T\) | Conjunto de tipos de ayuda, indexado por \(t\). |
| \(R\) | Conjunto de rutas disponibles \((c,z)\), con \(c \in C^{act}\). |
| \(N\) | Conjunto de pares \((z,t)\) con demanda \(d_{zt} > 0\). |

# 4. Parámetros

| Símbolo | Descripción |
|---|---|
| \(d_{zt}\) | Demanda del tipo \(t\) en la zona \(z\). |
| \(b_{ct}\) | Disponibilidad despachable: \(\max(0, inv_{ct} - res_{ct})\). |
| \(w_t\) | Peso de carga por unidad del tipo \(t\). |
| \(\alpha_t\) | Importancia del tipo de ayuda \(t\). |
| \(\pi_z\) | Prioridad de la zona \(z\) (mapeada desde Crítica/Alta/Media/Baja). |
| \(n_z\) | Población de la zona \(z\). |
| \(D_c\) | Capacidad máxima de despacho del centro \(c\) (en carga); puede ser \(\infty\). |
| \(K_{cz}\) | Capacidad de la ruta \((c,z)\) (en carga); puede ser \(\infty\). |
| \(costo_{cz}\) | Costo por unidad de carga de la ruta \((c,z)\). |
| \(min_{cz}\) | Envío mínimo de carga si la ruta se usa. |
| \(\theta_z\) | Cobertura mínima exigida a la zona \(z\) (fracción de cada demanda). |
| \(W_{zt}\) | Peso de necesidad: \(\pi_z \cdot \alpha_t \cdot n_z\). |
| \(v_{zt}\) | Valor unitario: \(W_{zt}/d_{zt}\). |
| \(\lambda\) | Peso del costo en la función objetivo. |
| \(B\) | Presupuesto global de transporte (opcional). |
| \(Q\) | Carga total máxima transportada (opcional). |
| \(div_t\) | Indica si el tipo \(t\) es divisible (continua) o entero. |

# 5. Variables de decisión

### Cantidad enviada

\[
x_{czt} \geq 0
\]

Cantidad del tipo \(t\) enviada del centro \(c\) a la zona \(z\).

- Continua si \(div_t\) indica que el tipo es divisible.
- Entera en caso contrario.

Cota superior:

\[
\overline{x}_{czt} =
\min\left(
b_{ct},
d_{zt},
\frac{K_{cz}}{w_t},
\frac{D_c}{w_t}
\right)
\]

### Activación de rutas

\[
u_{cz} \in \{0,1\}
\]

Indica si la ruta \((c,z)\) se utiliza. Solo se crea si:

\[
min_{cz} > 0
\]

# 6. Función objetivo

Maximizar la cobertura ponderada y penalizar el costo de transporte:

\[
\max \quad
\sum_{(c,z,t)} v_{zt}x_{czt}
-
\lambda
\sum_{(c,z,t)} costo_{cz}w_tx_{czt}
\]

El primer término mide la cobertura ponderada (beneficio), el segundo penaliza el costo de transporte.

Si \(\lambda\) no se especifica:

\[
\lambda =
0.01 \cdot
\frac{
\min_{(z,t)} v_{zt}
}{
\max_{(c,z,t)} (costo_{cz}w_t)
}
\]

Garantizando que el costo solo desempate entre soluciones de cobertura equivalente.

# 7. Restricciones

### (1) Inventario despachable

\[
\sum_z x_{czt} \leq b_{ct}
\]

\[
\forall (c,t) \text{ con variables}
\]

### (2) Capacidad de despacho del centro

\[
\sum_{z,t} w_tx_{czt} \leq D_c
\]

\[
\forall c \text{ con } D_c \text{ finito}
\]

### (3) Capacidad de la ruta

\[
\sum_t w_tx_{czt} \leq K_{cz}
\]

\[
\forall (c,z) \text{ con } K_{cz} \text{ finito}
\]

### (5)/(6) No exceder la demanda

\[
\sum_c x_{czt} \leq d_{zt}
\]

\[
\forall (z,t)
\]

### (A) Cobertura mínima por zona

Si \(\theta_z > 0\) y no se relaja:

\[
\sum_c x_{czt} \geq \theta_z d_{zt}
\]

\[
\forall (z,t)
\]

### (B) Envío mínimo por ruta usada

Si \(min_{cz} > 0\):

\[
\sum_t w_tx_{czt} \leq M_{cz}u_{cz}
\]

\[
\sum_t w_tx_{czt} \geq min_{cz}u_{cz}
\]

Donde:

\[
M_{cz} =
\min\left\{
K_{cz},
D_c,
\sum_t w_t\overline{x}_{czt}
\right\}
\]

### (C) Límites globales

Presupuesto global:

\[
\sum_{(c,z,t)} costo_{cz}w_tx_{czt} \leq B
\]

Carga total máxima:

\[
\sum_{(c,z,t)} w_tx_{czt} \leq Q
\]

Estas restricciones se aplican solo si los parámetros están definidos.

# 8. Explicación del modelo

El modelo es un problema lineal (mixto) de asignación con transporte. Las variables \(x_{czt}\) definen cuánto de cada tipo se envía por cada ruta; las variables binarias \(u_{cz}\) activan rutas con envío mínimo.

La función objetivo prioriza cubrir necesidades de zonas críticas y tipos importantes, ponderando además por población, mientras el costo actúa como criterio secundario (o como restricción presupuestaria).

Las restricciones reflejan la física del problema: no se puede enviar más de lo disponible, más de lo que el centro puede despachar, más de lo que la ruta soporta, ni más de lo demandado. Las coberturas mínimas garantizan un piso de servicio por zona; los envíos mínimos evitan usar rutas con cargas insignificantes.

El sistema resuelve, interpreta y verifica de forma independiente la solución. Si las coberturas mínimas son incompatibles, se relajan automáticamente y se reoptimiza, dejando constancia en las advertencias.

Los resultados incluyen:

- Cobertura por zona.
- Cobertura por tipo.
- Matriz zona-tipo.
- Envíos.
- Uso de centros.
- Inventario restante.
- Rutas usadas.
- Una explicación del cuello de botella para cada necesidad no cubierta (inventario agotado, capacidad saturada, presupuesto/carga global agotados, o competencia por mayor valor ponderado).

# 9. Justificación de las decisiones de modelamiento

### Valor unitario

\[
v_{zt} =
\frac{\pi_z\alpha_t n_z}{d_{zt}}
\]

Convierte la cobertura en un beneficio comparable entre zonas y tipos; la división por la demanda normaliza el aporte marginal de cada unidad.

### Tratamiento de la reserva dentro de \(b_{ct}\)

Reduce el espacio de variables sin añadir restricciones, y es equivalente a la restricción explícita de inventario.

### Cota superior previa de variables

\[
\overline{x}_{czt} = \min(\ldots)
\]

Elimina variables nulas y mejora el desempeño del solver sin perder generalidad.

### Divisibilidad por tipo

Modela correctamente ayudas como agua (continua) frente a kits (entera).

### \(\lambda\) automático

Evita que el costo domine la cobertura cuando el usuario no fija prioridades; documentado en las notas del modelo.

### Relajación automática de mínimos

Convierte un escenario infactible en uno informativo, preservando trazabilidad mediante advertencias.

### Verificación independiente

Valida la solución fuera del solver, detectando errores de modelado o numéricos.

### Explicación de faltantes

Aporta valor operativo al identificar el recurso limitante por necesidad.

# 10. Arquitectura del software

El sistema sigue una arquitectura por capas con separación de responsabilidades:

| Módulo | Responsabilidad |
|---|---|
| `modelo_datos.py` | Estructuras de datos (Escenario, TipoAyuda, Centro, Zona, Ruta, Parametros), búsquedas, renombrado/eliminación con propagación y serialización. |
| `validacion.py` | Validación del escenario antes de construir el modelo. |
| `constructor_modelo.py` | Construcción del modelo PuLP: variables, objetivo, restricciones, estadísticas y exportación `.lp`. |
| `solver.py` | Selección y ejecución del solver (HiGHS/CBC), lectura robusta de resultados y estados. |
| `resultados.py` | Interpretación de la solución: coberturas, envíos, centros, inventario, rutas, explicación de faltantes y exportación CSV. |
| `verificador.py` | Verificación independiente de factibilidad de la solución. |
| `servicio.py` | Orquestación del flujo completo (validar → construir → resolver → interpretar → verificar), con callback de progreso y manejo de relajación. |

**Flujo de ejecución:**

```text
ejecutar(esc)
    → validación
    → construcción
    → resolución
    → (relajación si aplica)
    → interpretación
    → verificación
    → ResultadoOptimizacion
```

# 11. Tecnologías utilizadas

- Python 3 con `from __future__ import annotations` y `dataclasses`.
- PuLP como capa de modelado y acceso a solvers.
- HiGHS (vía `highspy`) como solver principal; CBC (COIN-OR) como alternativa.
- CSV y texto plano para exportación de resultados y resumen.
- Formato CPLEX-LP para exportar el modelo (`writeLP`).

# 12. Solver seleccionado

Se selecciona HiGHS por ser el más rápido en las pruebas del proyecto (según el comentario en `solver.py`), con CBC como respaldo si HiGHS no está disponible.

El sistema detecta solvers disponibles con `pulp.listSolvers(onlyAvailable=True)`, respeta `tiempo_limite` y `gap_relativo`, y distingue entre solución óptima y factible (cuando se agota el tiempo o la brecha).

Si el modelo no tiene variables, retorna trivialmente óptimo con mensaje explicativo.

# 13. Conclusiones

El modelo propuesto captura de forma realista la logística de distribución de ayudas humanitarias, combinando cobertura ponderada, costos, capacidades e inventarios en un único marco de optimización lineal/mixta.

La separación modular del software facilita el mantenimiento, la extensión y la auditoría del modelo. La inclusión de relajación automática de mínimos, verificación independiente y explicación de cuellos de botella convierte al sistema en una herramienta robusta y transparente para la toma de decisiones en contextos de emergencia, permitiendo identificar no solo qué enviar, sino también por qué no se cubre cada necesidad.