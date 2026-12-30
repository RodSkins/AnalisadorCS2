"""O que treinar, pelas partidas: python -m unittest discover -s testes -t ."""
import unittest

from motor import raiox, sugestoes


def medida(chave, peso, vezes=(3, 4, False)):
    return {"peso": peso, "titulo": sugestoes.TITULOS[chave][0], "mira": chave in sugestoes.DE_MIRA, "quem": "outros", "vezes": vezes, "mede": (chave, 50., 60.)}


class Treinar(unittest.TestCase):
    def test_as_duas_piores_de_mira(self):
        l = sugestoes._treinar([medida("parado", .5), medida("gratis", 3), medida("recuo", .9), medida("mira", .4), {"peso": 5, "titulo": "mapa"}])
        self.assertEqual([x["chave"] for x in l], ["recuo", "parado"])
        self.assertEqual((l[0]["eu"], l[0]["deles"]), ("50%", "60%"))

    def test_diferenca_pequena_nao_vira_treino(self):
        self.assertEqual(sugestoes._treinar([medida("parado", .2), medida("hs", -1)]), [])

    def test_so_o_que_se_repete(self):
        self.assertEqual(sugestoes._treinar([medida("recuo", 2, None)]), [])
        self.assertEqual(sugestoes._repete([True, True, False]), (2, 3, False))
        self.assertIsNone(sugestoes._repete([True, False]))                # poucas partidas
        self.assertIsNone(sugestoes._repete([True, False, True, False]))   # metade não é regular

    def test_problema_das_ultimas(self):
        # a mais nova vem primeiro: ruim nas 5 últimas e bom nas 7 antigas
        self.assertEqual(sugestoes._repete([True] * 5 + [False] * 7), (5, 5, True))
        self.assertIsNone(sugestoes._repete([False] * 7 + [True] * 5))  # já corrigido

    def test_uma_partida_pessima_nao_vira_sugestao(self):
        # nas outras três ele está igual à referência; a média das quatro, puxada por uma, fica atrás
        def jogador(parado):
            return {"amostras": {k: parado if k == "parado" else [] for k in raiox.MEDIDAS}}
        minhas = [{"eu": jogador(l)} for l in ([100, 0] * 8, [100, 0] * 8, [100, 0] * 8, [0] * 40)]
        outros = {str(i): jogador([100] * i + [0] * (10 - i)) for i in range(2, 9)}
        original, raiox._partida = raiox._partida, lambda _: {"jogadores": outros}
        try:
            (k, peso, *_, vezes), = sugestoes._das_medidas({"metas": None}, minhas, [(0, 0, 0)], "eu")
        finally:
            raiox._partida = original
        self.assertEqual((k, vezes), ("parado", None))
        self.assertGreater(peso, sugestoes.MINIMO)

    def test_toda_medida_de_mira_existe(self):
        self.assertLessEqual(sugestoes.DE_MIRA, set(raiox.MEDIDAS))


if __name__ == "__main__":
    unittest.main()
