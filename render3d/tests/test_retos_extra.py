"""Pruebas de los formatos de reto añadidos como módulos aparte («¿Qué provincia falta?», «Ordena de mayor a menor»).

Comprueban que el motor de siempre (`retos.py`) no cambia y que los formatos nuevos cumplen lo mismo que los demás:
primera pregunta antes de 2 s, 35-45 s de duración y todo dentro de la zona segura.
"""
import json
import os
import sys
import unittest

AQUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "simula")
sys.path.insert(0, AQUI)
os.chdir(AQUI)

import formatos  # noqa: E402
import retos_extra  # noqa: E402  (carga retos.py tal cual y le añade los formatos)
import zona_segura as ZS  # noqa: E402

R = retos_extra.retos


class RetosExtra(unittest.TestCase):
    def test_motor_original_sin_cambios(self):
        src = open("retos.py", encoding="utf-8").read()
        self.assertNotIn("retos_nuevos", src)          # retos.py no sabe nada de los formatos nuevos
        self.assertTrue(hasattr(R.Video, "f_falta") and hasattr(R.Video, "f_ordenar"))

    def _video(self, nombre):
        path = f"retos/{nombre}.json"
        r = json.load(open(path, encoding="utf-8"))
        os.environ["RETO"] = path
        return R.Video(formatos.narracion_sintetica(R.guion(r)), path)

    def test_tiempos_y_zona_segura(self):
        for nombre in ("falta-1", "ordenar-1"):
            v = self._video(nombre)
            with self.subTest(nombre):
                self.assertLess(v.L["q1"]["start"], 2.0)
                self.assertTrue(35 <= v.duration * 0.94 <= 45, v.duration)
                self.assertEqual(ZS.fuera_de_zona(v, paso=0.5), [])

    def test_ordenar_coherente(self):
        r = json.load(open("retos/ordenar-1.json", encoding="utf-8"))
        for q in r["preguntas"]:
            km = q["km2"]
            self.assertEqual(q["orden"], sorted(q["opciones"], key=lambda m: -km[m]))   # el orden sale de los km²


if __name__ == "__main__":
    unittest.main(verbosity=2)
