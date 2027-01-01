import unittest
from motor import balanco, granadas


def _partida(eu, outros):
    base = {k: (0, 0) for k in balanco.MEDIDAS}
    return {"eu": {**base, **eu}, "outro": {**base, **outros}}


class Balanco(unittest.TestCase):
    def test_compara_com_os_outros_e_aponta_o_melhor_e_o_pior(self):
        p = _partida({"cegar": (10, 40), "aliado": (4, 40), "he": (100, 10)}, {"cegar": (40, 40), "aliado": (20, 40), "he": (100, 10)})
        linhas = {x["chave"]: x["estado"] for x in balanco._comparar([p], "eu", .15, 4)}
        self.assertEqual(linhas, {"aliado": "bom", "he": "igual", "cegar": "ruim"})
        d = balanco._montar(balanco._comparar([p], "eu", .15, 4), {"smoke": None, "aprender": None, "flash": None})
        self.assertEqual((d["bom"]["chave"], d["ruim"]["chave"]), ("aliado", "cegar"))
        self.assertTrue(d["fazer"] and d["treino"])

    def test_com_poucas_granadas_nao_compara(self):
        p = _partida({"cegar": (0, 3)}, {"cegar": (40, 40)})
        self.assertEqual(balanco._comparar([p], "eu", .15, 4), [])
        self.assertIsNone(balanco._montar([], {"smoke": None, "aprender": None, "flash": None})["ruim"])

    def test_toda_medida_ruim_tem_o_que_fazer(self):
        self.assertEqual(set(balanco.MEDIDAS), set(balanco.FAZER))

    def test_o_treino_cita_a_smoke_e_o_lugar(self):
        alvos = {"smoke": {"nome": "base CT", "de": "caverna TR", "mapa": "de_mirage", "certas": 7, "fugiram": 8}, "aprender": None, "flash": ("tapete", 4, 6, "de_mirage")}
        self.assertIn("Smoke base CT, jogada de caverna TR, na Mirage: caiu no ponto em 7 de 15", granadas.treinos("smoke", alvos)[0])
        self.assertIn("Flash jogada de tapete, na Mirage: 4 de 6", granadas.treinos("cegar", alvos)[0])
        for chave in ("", "he", "cegar"):
            self.assertTrue(granadas.treinos(chave, {"smoke": None, "aprender": None, "flash": None}))
