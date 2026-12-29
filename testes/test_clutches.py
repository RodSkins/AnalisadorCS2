"""Clutches: python -m unittest discover -s testes -t ."""
import unittest

from motor import avancado, clutches


FIM = lambda _: 60


def morte(n, seg, de, em):
    return {"round": n, "seg": seg, "de": de, "em": em, "inimigo": de is not None and (de < "5") != (em < "5")}


def partida(mortes, dele):
    jogadores = [{"sid": s, "time": int(s >= "5"), "economia": [{"round": 0, "lado": 2}], "clutches": []} for s in "1256"]
    jogadores[0]["clutches"] = dele
    return {"jogadores": jogadores, "mortes": mortes}


class Clutches(unittest.TestCase):
    def test_conta_so_as_kills_depois_de_ficar_sozinho(self):
        p = partida([morte(0, 5, "1", "5"), morte(0, 9, "6", "2"), morte(0, 20, "1", "6")], [{"round": 0, "contra": 1, "venceu": True}])
        self.assertEqual(clutches.da_partida(p, "1", FIM),
                         [{"round": 0, "contra": 1, "venceu": True, "lado": 2, "seg": 9, "kills": 1, "vivo": True}])

    def test_perdeu_e_morreu(self):
        p = partida([morte(0, 9, "6", "2"), morte(0, 20, "6", "1")], [{"round": 0, "contra": 2, "venceu": False}])
        self.assertEqual([(c["kills"], c["vivo"]) for c in clutches.da_partida(p, "1", FIM)], [(0, False)])

    def test_sozinho_depois_do_fim_nao_e_clutch(self):
        p = partida([morte(0, 65, "6", "2")], [{"round": 0, "contra": 1, "venceu": False}])
        self.assertEqual(clutches.da_partida(p, "1", FIM), [])

    def test_motor_ignora_mortes_depois_do_fim(self):
        comeco = [{"1": (2, 4000), "2": (2, 4000), "5": (3, 4000)}]
        for valendo, esperado in ((True, 1), (False, 0)):
            achados = avancado.economia("1", comeco, [[("5", "2", 2, valendo)]], {0: 3}, {0})[1]
            self.assertEqual(len(achados), esperado)

    def test_quem_nao_jogou(self):
        self.assertIsNone(clutches.da_partida(partida([], []), "9", FIM))


if __name__ == "__main__":
    unittest.main()
