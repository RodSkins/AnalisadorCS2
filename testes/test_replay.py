"""Dados do replay 2D: python -m unittest discover -s testes -t ."""
import unittest

import pandas as pd

from motor import replay


class Cegos(unittest.TestCase):
    def test_so_do_round_e_acima_do_limite(self):
        e = {"player_blind": pd.DataFrame({"tick": [50, 164, 228, 900], "user_steamid": ["1", "2", "3", "4"],
                                           "blind_duration": [3.0, 2.504, 0.4, 3.0]})}
        self.assertEqual(replay.cegos_do_round(e, 100, 800), [[1.0, "2", 2.5]])

    def test_partida_sem_flash(self):
        self.assertEqual(replay.cegos_do_round({}, 0, 800), [])


if __name__ == "__main__":
    unittest.main()
