"""Por que oscila de uma partida para a outra: python -m unittest discover -s testes -t ."""
import unittest

from motor import consistencia


def partida(rating, kills=None, mapa="de_mirage", acaso=.1, **causas):
    return {"data": 0, "mapa": mapa, "rating": rating, "kills": rating if kills is None else kills, "tr": rating - .2, "ct": rating + .2,
            "impacto": rating, "acaso": acaso, "duelos": causas.pop("duelos", []), "abriu": True, "treinou": causas.pop("treinou", False), "causas": {k: causas.get(k) for k in consistencia.CAUSAS}}


NOTAS = [.4, 1.5, .5, 1.4, .6, 1.3, .7, 1.2, .8, 1.1]


class Oscila(unittest.TestCase):
    def test_poucas_partidas(self):
        self.assertEqual(consistencia.analisar([partida(1)] * 6), {"partidas": 6, "faltam": 2})

    def test_acha_o_que_muda(self):
        r = consistencia.analisar([partida(n, parado=50 + 20 * n, cedo=30) for n in NOTAS])
        self.assertEqual([c["chave"] for c in r["causas"]], ["parado"])
        self.assertEqual((r["causas"][0]["boas"], r["causas"][0]["ruins"], r["causas"][0]["de"]), ("76%", "62%", 5))
        self.assertEqual(r["fora"], [consistencia.CAUSAS["cedo"][0]])
        self.assertEqual((r["melhor"]["rating"], r["pior"]["rating"]), (1.5, .4))

    def test_sentido_contrario_nao_e_causa(self):
        # atirar menos parado nas partidas boas não explica nada
        self.assertEqual(consistencia.analisar([partida(n, parado=90 - 20 * n) for n in NOTAS])["causas"], [])

    def test_precisa_acompanhar_os_kills(self):
        # a morte vingada já entra na conta do rating: sozinha, não prova nada
        self.assertEqual(consistencia.analisar([partida(n, kills=i % 2, vingadas=20 * n) for i, n in enumerate(sorted(NOTAS))])["causas"], [])

    def test_oscilacao_normal_ou_nao(self):
        self.assertEqual(consistencia.analisar([partida(n, acaso=.2) for n in NOTAS])["nivel"], 0)
        self.assertEqual(consistencia.analisar([partida(n, acaso=.01) for n in NOTAS])["nivel"], 2)

    def test_tudo_igual(self):
        r = consistencia.analisar([partida(1, acaso=0, parado=80)] * 8)
        self.assertEqual((r["nivel"], r["causas"], r["mapa"]["max"]), (0, [], 1))


def duelo(rodada, parado, saldo=0, morreu=False):
    return rodada, parado, saldo, morreu


class Momentos(unittest.TestCase):
    def test_comeca_frio(self):
        # nos 4 primeiros rounds, 1 de 4 parado; depois, sempre
        m = consistencia._momentos([partida(1, duelos=[duelo(i, i == 0 or i >= 4) for i in range(12)]) for _ in range(4)])
        self.assertEqual((m["destaque"]["chave"], m["comeco"], m["duelos"]), ("comeco", [[25, 16], [100, 32]], 48))

    def test_para_menos_perdendo(self):
        m = consistencia._momentos([partida(1, duelos=[duelo(8, i % 3 == 0, -4) for i in range(6)] + [duelo(8, True)] * 6) for _ in range(4)])
        self.assertEqual((m["destaque"]["chave"], m["claras"]), ("perdendo", ["perdendo"]))
        self.assertEqual(m["placar"], [[33, 24], [100, 24], [None, 0]])

    def test_sem_diferenca_ou_poucos_duelos(self):
        igual = [partida(1, duelos=[duelo(i, i % 2) for i in range(12)]) for _ in range(4)]
        self.assertIsNone(consistencia._momentos(igual)["destaque"])
        self.assertIsNone(consistencia._momentos(igual[:2]))

    def test_treinou_antes(self):
        m = consistencia._momentos([partida(1, parado=90 if t else 70, treinou=t, duelos=[duelo(5, True)] * 10) for t in (True, True, True, False, False)])
        self.assertEqual(m["treinou"], [[90, 3], [None, 2]])

    def test_duelos_so_de_rifle(self):
        m = {"eu": {"duelos": [[0, 5., 10, 82, "usp_silencer", 9., True], [1, 5., 10, 73, "ak47", 9., True], [2, 5., 200, 73, "ak47", 9., False]]}}
        rounds = [{"venceu": False, "d": 1}, {"venceu": True, "d": 0}, {"venceu": True, "d": 0}]
        self.assertEqual(consistencia._dos_duelos(m, rounds), [(1, True, -1, True), (2, False, 0, False)])
        self.assertEqual(consistencia._dos_duelos({"eu": {"duelos": None}}, rounds), [])


if __name__ == "__main__":
    unittest.main()
