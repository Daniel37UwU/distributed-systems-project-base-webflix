import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath("src"))
from local_runner import procesar_archivo
from benchmark import llamar_lote

class TestWebflix(unittest.TestCase):
    def test_01_transformacion_es_determinista(self):
        ruta_muestra = "data/entrada/clip_01_intro.bin"
        self.assertTrue(os.path.exists(ruta_muestra), "Falta generar el lote de prueba")

        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            res1 = procesar_archivo(ruta_muestra, tmp1)
            res2 = procesar_archivo(ruta_muestra, tmp2)

        self.assertEqual(res1["estado"], "COMPLETADO")
        self.assertEqual(res1["sha256_origen"], res2["sha256_origen"])
        self.assertEqual(res1["sha256_resultado"], res2["sha256_resultado"])

    def test_02_lote_distribuido_normal(self):
        status, reporte = llamar_lote(workers=3)
        self.assertEqual(status, 200)
        self.assertEqual(reporte["completados"], 8)
        self.assertEqual(reporte["incompletos"], 0)

    def test_03_fallo_controlado_registra_incompleto(self):
        status, reporte = llamar_lote(workers=3, fallar_en="clip_04_escena2.bin")
        self.assertEqual(status, 207)
        self.assertEqual(reporte["completados"], 7)
        self.assertEqual(reporte["incompletos"], 1)
        fallidos = [r for r in reporte["resultados"] if r["estado"] == "INCOMPLETO"]
        self.assertEqual(len(fallidos), 1)
        self.assertEqual(fallidos[0]["archivo"], "clip_04_escena2.bin")

if __name__ == "__main__":
    unittest.main(verbosity=2)
