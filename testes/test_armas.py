"""Desempenho por arma: python -m unittest discover -s testes -t ."""
import unittest

from motor import armas

EU, ELE = "1", "2"
P = {"jogadores": [{"sid": EU}, {"sid": ELE}], "mortes": []}


def morte(de, em, arma, seg, metros=5, inimigo=True, n=0):
    return {"round": n, "seg": seg, "de": de, "em": em, "arma": arma, "hs": True, "inimigo": inimigo, "pde": [0, 0, 0], "pem": [metros / .0254, 0, 0]}


def quadro(sid, arma):
    return [[sid, 0, 0, 0, 0, 2, 100, 100, 1, 0, 0, arma, 0]]


class PorArma(unittest.TestCase):
    def contar(self, mortes, quadros, duelos=None):
        return armas.da_partida({**P, "mortes": mortes}, lambda n: {"passo": .25, "quadros": quadros}, duelos or {})

    def test_kill_e_morte_com_a_arma_na_mao(self):
        # no quadro da morte ele já não aparece: vale o último em que estava vivo
        d = self.contar([morte(EU, ELE, "ak47", .1, 15), morte(ELE, EU, "awp", 1., 25)],
                        [quadro(ELE, "M4A1-S"), quadro(EU, "AK-47"), quadro(EU, "Desert Eagle"), quadro(EU, "Desert Eagle"), []])
        self.assertEqual((d[EU]["ak47"]["kills"], d[EU]["ak47"]["hs"], d[EU]["ak47"]["distancias"]), (1, 1, [[0, 0], [1, 0], [0, 0]]))
        self.assertEqual((d[EU]["deagle"]["mortes"], d[EU]["deagle"]["distancias"][2]), (1, [0, 1]))
        self.assertEqual(d[ELE]["m4a1_silencer"]["mortes"], 1)

    def test_faca_e_granada_na_mao(self):
        d = self.contar([morte(ELE, EU, "ak47", .1)], [quadro(EU, "Smoke Grenade")])
        self.assertEqual(d[EU], {"sem_arma": {**armas._nova(), "mortes": 1, "distancias": [[0, 1], [0, 0], [0, 0]]}})

    def test_fora_da_conta(self):
        # fogo amigo, granada e morte sem posição de quem matou
        m = {**morte(None, EU, "world", .1), "pde": [None] * 3}
        d = self.contar([morte(EU, ELE, "ak47", .1, inimigo=False), morte(EU, ELE, "hegrenade", .1), m], [quadro(EU, "AK-47") + quadro(ELE, "knife")])
        self.assertNotIn("hegrenade", d[EU])
        self.assertEqual((d[EU]["ak47"]["kills"], d[EU]["ak47"]["mortes"], d[EU]["ak47"]["distancias"]), (0, 1, [[0, 0]] * 3))

    def test_tiro_parado(self):
        d = self.contar([], [], {EU: [[0, 1., 50, 73, "ak47", 10, True], [0, 1., 150, 73, "ak47", 10, None]], "sumiu": [[0, 1., 0, 73, "ak47", 1, True]]})
        self.assertEqual(d[EU]["ak47"]["parado"], [1, 2])


if __name__ == "__main__":
    unittest.main()
