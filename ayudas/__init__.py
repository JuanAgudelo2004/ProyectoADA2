"""Sistema de optimización para la distribución de ayudas humanitarias.

Capas (ver informe, sección de arquitectura):
    modelo_datos       -> entidades del dominio (escenario, centros, zonas, rutas ...)
    carga              -> lectura/escritura de escenarios (JSON y carpeta de CSV)
    validacion         -> validación de la información de entrada
    constructor_modelo -> construcción automática del modelo matemático (PL/PLE/PLEM)
    solver             -> ejecución del solver (CBC o HiGHS)
    resultados         -> interpretación de la solución en indicadores y tablas
    verificador        -> verificación independiente de factibilidad de la solución
    servicio           -> orquestación del flujo completo
    generador          -> generación de escenarios sintéticos de distintos tamaños
"""
