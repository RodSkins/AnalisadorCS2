"""Contas da partida: python -m unittest discover -s testes -t ."""
import unittest

import pandas as pd

from motor import analise


def tabela(colunas, *linhas):
    return pd.DataFrame(list(linhas), columns=colunas)


class Utilitarias(unittest.TestCase):
    def test_tempo_cego_so_conta_acima_de_um_segundo(self):
        lados = ["tick", "attacker_steamid", "user_steamid", "attacker_team_num", "user_team_num"]
        cegos = tabela([*lados, "blind_duration"],
                       (10, "1", "5", 2, 3, 2.5), (10, "1", "6", 2, 3, .6), (10, "1", "2", 2, 2, 3.), (20, "5", "1", 3, 2, 4.))
        mortes = tabela([*lados, "assister_steamid", "assistedflash"], (30, "5", "1", 3, 2, None, False))
        dano = tabela([*lados, "weapon", "dmg_health"], (30, "5", "1", 3, 2, "ak47", 100))
        tiros = tabela(["tick", "user_steamid", "weapon"], (5, "1", "weapon_flashbang"))
        u = analise.utilitarias(["1"], [0], mortes, dano, cegos, tiros, {})["1"]
        self.assertEqual((u["cegados"], u["tempo_cego"], u["aliados_cegados"]), (1, 2.5, 1))


if __name__ == "__main__":
    unittest.main()
