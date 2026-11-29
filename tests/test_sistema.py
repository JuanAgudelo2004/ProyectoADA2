"""Pruebas del sistema.  Ejecutar:  python -m unittest discover -s tests -v"""
import copy
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ayudas import carga                                                      # noqa: E402
from ayudas.constructor_modelo import construir_modelo                        # noqa: E402
from ayudas.generador import (INSTANCIAS_ESTANDAR, escenario_conceptual,      # noqa: E402
                              escenario_reducido, generar_escenario)
from ayudas.modelo_datos import Centro, Escenario, Ruta, TipoAyuda, Zona      # noqa: E402
from ayudas.servicio import ejecutar                                          # noqa: E402
from ayudas.validacion import ErrorValidacion, validar                        # noqa: E402
from ayudas.verificador import verificar                                      # noqa: E402


def mini(**kw):
    """Escenario mínimo: 1 centro, 2 zonas, 1 tipo divisible."""
    e = Escenario(nombre="mini")
    e.prioridades = {"Alta": 3.0, "Baja": 1.0}
    e.tipos = [TipoAyuda("Agua", "litro", True, 1.0, 1.0)]
    e.centros = [Centro("C", True, None, {"Agua": 100})]
    e.zonas = [Zona("A", 100, "Alta", {"Agua": 100}), Zona("B", 100, "Baja", {"Agua": 100})]
    e.rutas = [Ruta("C", "A", True, 1, None), Ruta("C", "B", True, 1, None)]
    for k, v in kw.items():
        setattr(e, k, v)
    return e


class TestValidacion(unittest.TestCase):
    def test_escenario_valido(self):
        self.assertTrue(validar(escenario_conceptual()).es_valido)

    def test_detecta_errores(self):
        e = mini()
        e.zonas[0].prioridad = "Inexistente"
        e.rutas.append(Ruta("C", "Z-fantasma", True, 1, 5))
        e.centros[0].inventario["Agua"] = -5
        e.zonas[1].cobertura_minima = 1.5
        textos = " ".join(validar(e).errores)
        for frag in ("prioridad", "Z-fantasma", "inventario", "cobertura mínima"):
            self.assertIn(frag, textos)

    def test_indivisible_exige_enteros(self):
        e = mini()
        e.tipos[0].divisible = False
        e.zonas[0].demanda["Agua"] = 2.5
        self.assertTrue(any("indivisible" in m for m in validar(e).errores))

    def test_optimizar_con_errores_lanza_excepcion(self):
        e = mini()
        e.zonas = []
        with self.assertRaises(ErrorValidacion):
            ejecutar(e)


class TestModelo(unittest.TestCase):
    def test_conceptual_optimo_y_factible(self):
        r = ejecutar(escenario_conceptual())
        self.assertTrue(r.estado.startswith("Óptima"))
        self.assertEqual(r.violaciones, [])
        self.assertLess(r.cobertura_global, 100)
        self.assertGreater(r.no_atendida_total, 0)

    def test_ruta_bloqueada_no_se_usa(self):
        e = escenario_conceptual()
        r = ejecutar(e)
        self.assertNotIn(("Centro Sur", "Barrio El Retiro"), {(u["origen"], u["destino"]) for u in r.rutas_usadas})
        e2 = copy.deepcopy(e)
        for ruta in e2.rutas:
            ruta.disponible = ruta.origen != "Centro Norte"          # se bloquean todas las del Norte
        r2 = ejecutar(e2)
        self.assertNotIn("Centro Norte", {x["centro"] for x in r2.envios})

    def test_prioridad_decide_en_escasez(self):
        r = ejecutar(mini())
        cob = {z["zona"]: z["cobertura"] for z in r.por_zona}
        self.assertAlmostEqual(cob["A"], 100.0, places=4)        # zona de prioridad Alta recibe todo
        self.assertAlmostEqual(cob["B"], 0.0, places=4)

    def test_cambiar_prioridad_cambia_solucion_sin_tocar_codigo(self):
        e = mini()
        e.zonas[0].prioridad, e.zonas[1].prioridad = "Baja", "Alta"
        cob = {z["zona"]: z["cobertura"] for z in ejecutar(e).por_zona}
        self.assertAlmostEqual(cob["B"], 100.0, places=4)

    def test_demanda_no_se_excede_y_inventario_se_respeta(self):
        e = mini()
        e.centros[0].inventario["Agua"] = 1000                    # sobra recurso
        r = ejecutar(e)
        self.assertAlmostEqual(r.cobertura_global, 100.0, places=4)
        self.assertAlmostEqual(sum(i["restante"] for i in r.inventario), 800.0, places=4)

    def test_indivisible_produce_enteros(self):
        e = mini()
        e.tipos[0].divisible = False
        e.centros[0].inventario["Agua"] = 7
        e.zonas[0].demanda["Agua"], e.zonas[1].demanda["Agua"] = 5, 5
        e.centros[0].despacho_max = 7.0
        r = ejecutar(e)
        for env in r.envios:
            self.assertAlmostEqual(env["cantidad"], round(env["cantidad"]), places=6)

    def test_reserva_minima(self):
        e = mini()
        e.centros[0].reserva["Agua"] = 30
        r = ejecutar(e)
        self.assertAlmostEqual(r.atendida_total, 70.0, places=4)

    def test_capacidad_de_ruta_y_despacho(self):
        e = mini()
        e.rutas[0].capacidad = 20
        e.centros[0].despacho_max = 50
        r = ejecutar(e)
        self.assertLessEqual(r.atendida_total, 50 + 1e-6)
        envio_a = sum(x["cantidad"] for x in r.envios if x["zona"] == "A")
        self.assertLessEqual(envio_a, 20 + 1e-6)

    def test_centro_inactivo(self):
        e = mini()
        e.centros[0].activo = False
        r = ejecutar(e)
        self.assertEqual(r.envios, [])
        self.assertTrue(r.estado.startswith("Óptima"))

    def test_presupuesto(self):
        e = mini()
        e.parametros.presupuesto_transporte = 40
        r = ejecutar(e)
        self.assertLessEqual(r.costo_total, 40 + 1e-6)

    def test_envio_minimo_activa_binarias(self):
        e = mini()
        e.rutas[1].envio_minimo = 30
        m = construir_modelo(e)
        self.assertEqual(m.estadisticas.n_binarias, 1)
        self.assertEqual(m.estadisticas.tipo_modelo, "PLEM")
        self.assertEqual(ejecutar(e).violaciones, [])

    def test_cobertura_minima_y_relajacion_automatica(self):
        e = mini()
        e.zonas[1].cobertura_minima = 0.4                         # B (Baja) debe recibir al menos 40
        r = ejecutar(e)
        cob = {z["zona"]: z["cobertura"] for z in r.por_zona}
        self.assertGreaterEqual(cob["B"], 40 - 1e-6)
        e.zonas[0].cobertura_minima = 0.9                         # 40 + 90 > 100 → imposible
        r = ejecutar(e)
        self.assertTrue(r.minimos_relajados)
        self.assertTrue(r.estado.startswith("Óptima"))

    def test_tipo_de_modelo(self):
        self.assertEqual(construir_modelo(mini()).estadisticas.tipo_modelo, "PL")
        self.assertEqual(construir_modelo(escenario_reducido()).estadisticas.tipo_modelo, "PLE")
        self.assertEqual(construir_modelo(escenario_conceptual()).estadisticas.tipo_modelo, "PLEM")

    def test_instancias_estandar_factibles(self):
        for kw in INSTANCIAS_ESTANDAR.values():
            r = ejecutar(generar_escenario(**kw))
            self.assertTrue(r.estado.startswith("Óptima"), kw)
            self.assertEqual(r.violaciones, [], kw)


class TestVerificador(unittest.TestCase):
    def test_detecta_violaciones(self):
        e = mini()
        e.rutas[1].disponible = False
        e.centros[0].despacho_max = 50
        malo = {("C", "A", "Agua"): 80, ("C", "B", "Agua"): 10}
        texto = " ".join(verificar(e, malo))
        self.assertIn("bloqueada", texto)
        self.assertIn("despacho", texto)

    def test_detecta_exceso_de_demanda_e_inventario(self):
        e = mini()
        malo = {("C", "A", "Agua"): 150}
        texto = " ".join(verificar(e, malo))
        self.assertIn("demanda", texto)
        self.assertIn("dispone", texto)


class TestCarga(unittest.TestCase):
    def test_json_ida_y_vuelta(self):
        e = escenario_conceptual()
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "e.json")
            carga.guardar_json(e, ruta)
            e2 = carga.cargar_json(ruta)
        self.assertEqual(e.a_dict(), e2.a_dict())

    def test_csv_ida_y_vuelta(self):
        e = escenario_conceptual()
        with tempfile.TemporaryDirectory() as d:
            carga.guardar_csv(e, d)
            e2 = carga.cargar_csv(d)
        r1, r2 = ejecutar(e), ejecutar(e2)
        self.assertAlmostEqual(r1.valor_objetivo, r2.valor_objetivo, places=5)
        self.assertEqual(len(e.rutas), len(e2.rutas))

    def test_errores_comprensibles(self):
        with tempfile.TemporaryDirectory() as d:
            carga.guardar_csv(escenario_conceptual(), d)
            with open(os.path.join(d, "rutas.csv"), "a", encoding="utf-8") as f:
                f.write("Centro Norte,Comuna Norte,si,abc,10,0,\n")
            with self.assertRaises(carga.ErrorCarga) as cm:
                carga.cargar_csv(d)
            self.assertIn("rutas.csv", str(cm.exception))
            self.assertIn("abc", str(cm.exception))
        with self.assertRaises(carga.ErrorCarga):
            carga.cargar_json("no_existe.json")

    def test_json_mal_formado(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "x.json")
            with open(ruta, "w") as f:
                f.write("{ no es json")
            with self.assertRaises(carga.ErrorCarga):
                carga.cargar_json(ruta)


class TestBranchAndBound(unittest.TestCase):
    def test_bb_didactico_coincide_con_software(self):
        from experimentos.branch_and_bound import branch_and_bound, extraer_lp
        e = escenario_reducido()
        _, c, A, b, lb, ub, ent, _ = extraer_lp(construir_modelo(e))
        nodos, z, _ = branch_and_bound(c, A, b, lb, ub, ent)
        self.assertAlmostEqual(z, 170.0, places=6)
        self.assertAlmostEqual(ejecutar(e).valor_objetivo, 170.0, places=6)
        self.assertEqual(len(nodos), 9)


if __name__ == "__main__":
    unittest.main()
