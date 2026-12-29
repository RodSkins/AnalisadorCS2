"""Detalhes dos 10 jogadores: python -m unittest discover -s testes -t ."""
import unittest

import pandas as pd

from motor import detalhes, mecanica


def quadro(**pos):
    """Um quadro do replay com a posição (x) de cada jogador vivo."""
    return [[s[1:], x, 0, 0, 0, 2, 100, 100, 1, 0, 800, "AK-47", 0] for s, x in pos.items()]


def morte(seg, de, em):
    return {"round": 0, "seg": seg, "de": de, "em": em, "inimigo": True}


JOGADORES = [{"sid": s, "time": int(s >= "5")} for s in "1256"]


class Trocas(unittest.TestCase):
    def conta(self, mortes, disparos, vistos, **pos):
        rodada = {"passo": .25, "quadros": [quadro(**pos)] * 100, "disparos": disparos, "inventarios": [["Flashbang", "Molotov", "AK-47"]]}
        return detalhes.trocas({"jogadores": JOGADORES, "mortes": mortes}, [rodada], vistos)

    def test_vingou(self):
        r = self.conta([morte(5, "5", "1"), morte(7, "2", "5")], [[6.5, "2"]], {}, _1=0, _2=100, _5=900, _6=950)
        self.assertEqual((r["2"]["vingar"], r["1"]["vingado"]), ([1, 1, 1], [1, 1, 1]))

    def test_viu_mas_nao_atirou(self):
        r = self.conta([morte(5, "5", "1")], [], {(0, "2", "5"): [(1, 4)]}, _1=0, _2=5000, _5=900)
        self.assertEqual((r["2"]["vingar"], r["1"]["vingado"]), ([1, 0, 0], [1, 0, 0]))

    def test_nao_viu_nao_e_chance(self):
        r = self.conta([morte(5, "5", "1")], [[6, "2"]], {}, _1=0, _2=10, _5=900)
        self.assertEqual(r["2"]["vingar"], [0, 0, 0])

    def test_sem_a_demo_vale_a_distancia(self):
        for x, chances in ((300, 1), (400, 0)):
            r = self.conta([morte(5, "5", "1")], [], None, _1=0, _2=x, _5=900)
            self.assertEqual(r["2"]["vingar"], [chances, 0, 0])

    def test_dinheiro_que_sobrou(self):
        rodada = {"passo": .25, "quadros": [quadro(_1=0)] * 40, "inventarios": [["Flashbang", "Molotov", "AK-47"]]}
        self.assertEqual(detalhes.sobras({"mortes": [morte(5, "5", "1")]}, [rodada]), {"1": 600})


class Acertos(unittest.TestCase):
    def test_conta_tiros_acertos_e_tempo(self):
        tiros = pd.DataFrame({"tick": [100, 110, 120, 130], "user_steamid": ["1"] * 4, "weapon": ["weapon_ak47"] * 3 + ["weapon_flashbang"]})
        dano = pd.DataFrame({"tick": [110, 110, 120], "attacker_steamid": ["1"] * 3, "user_steamid": ["5", "5", "2"], "attacker_team_num": [2] * 3,
                             "user_team_num": [3, 3, 2], "weapon": ["ak47"] * 3, "hitgroup": ["chest", "head", "head"]})
        contato = {"quem": "1", "alvo": "5", "tick": 104}
        r = mecanica.acertos([0], tiros, dano, [contato], {"1": {108: ["5"], 120: ["5"]}})
        # 3 balas (a granada não conta), 1 acerto (dois ferimentos do mesmo tiro; o aliado não conta), 2 com o adversário à vista
        self.assertEqual(r["1"], {"balas": [3, 1, 1, 2, 1], "contra": {"5": [2, 1]}})
        self.assertEqual(contato["acerto"], .09)


if __name__ == "__main__":
    unittest.main()
