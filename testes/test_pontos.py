"""Todos os pontos da Evolução: python -m unittest discover -s testes -t ."""
import unittest
from collections import Counter

from motor import dicas, lugares, pontos, raiox, sugestoes


class Pontos(unittest.TestCase):
    def medir(self, meu, dele, partidas=6, n=10):
        """Eu com a taxa `meu` e outros em volta de `dele`, só em duelos de perto."""
        vazio = {k: (0, 0) for k in pontos.PONTOS}
        dados = {"eu": {**vazio, "perto": (meu * n, n)}, **{str(i): {**vazio, "perto": ((dele + 10 * (i - 4)) * n, n)} for i in range(9)}}
        original, pontos._da_partida = pontos._da_partida, lambda _: dados
        try:
            return list(pontos.medir(range(partidas), "eu", sugestoes._repete, sugestoes.MINIMO))
        finally:
            pontos._da_partida = original

    def test_atras_dos_outros(self):
        (k, peso, eu, ref, _, vezes), = self.medir(30, 50)
        self.assertEqual((k, eu, ref, vezes), ("perto", 30, 50, (6, 6, False)))
        self.assertGreater(peso, sugestoes.MINIMO)

    def test_a_frente_e_poucos_dados(self):
        (_, peso, *_, vezes), = self.medir(70, 50)
        self.assertLess(peso, -sugestoes.MINIMO)
        self.assertIsNone(vezes)
        self.assertEqual(self.medir(30, 50, partidas=1), [])

    def test_estados(self):
        for peso, vezes, estado in ((1, (3, 4, False), "ruim"), (1, None, "olho"), (0, None, "medio"), (-1, None, "bom")):
            self.assertEqual(sugestoes._estado({"peso": peso, "vezes": vezes}), estado)
        self.assertEqual(sugestoes._estado({"peso": 1}), "ruim")

    def test_todo_ponto_aparece_com_dica(self):
        todos = [k for _, l in pontos.GRUPOS for k in l]
        self.assertEqual(len(todos), len(set(todos)))
        self.assertEqual(set(todos), set(raiox.MEDIDAS) | set(pontos.PONTOS) | set(sugestoes.NOMES))
        self.assertEqual(set(pontos.DICAS), set(pontos.PONTOS))
        self.assertEqual(set(pontos.NO_JOGO) | {"gratis"}, set(raiox.MEDIDAS))

    def test_mapas_ruins_do_pior_para_o_menos_ruim(self):
        kills = Counter({("de_mirage", "BombsiteA"): 19, ("de_nuke", "Ramp"): 9})
        mortes = Counter({("de_inferno", "Banana"): 5, ("de_mirage", "BombsiteA"): 36, ("de_nuke", "Ramp"): 6, ("de_nuke", "Lobby"): 2})
        self.assertEqual(sugestoes._mapas_ruins(kills, mortes), [["de_mirage", 1], ["de_inferno", 1]])  # Ramp foi bom e Lobby tem poucos duelos

    def test_lugares_do_mapa_separa_tr_de_ct(self):
        def d(lugar, matou, lado=2, de="Ramp"):
            return {"lugar": lugar, "matou": matou, "lado": lado, "lugar_rival": de, "abertura": False, "demo": "a", "round": 3, "seg": 20, "data": 1}
        l = dicas._lugares([d("BombsiteA", False)] * 3 + [d("BombsiteA", False, de="BombsiteA")] + [d("BombsiteA", True, 3)] * 3 + [d(None, False), d("Middle", False, 0)], "de_mirage")
        self.assertEqual([(x["lado"], x["nome"], x["kills"], x["mortes"], x["ruim"], x["bom"]) for x in l], [(2, "bomb A", 0, 4, True, False), (3, "bomb A", 3, 0, False, True)])
        self.assertEqual((l[0]["tiros"], l[0]["fazer"], l[1]["alvos"]), ([["rampa", 3, False], ["bomb A", 1, True]], dicas.como_jogar(2), [["rampa", 3, False]]))
        self.assertEqual((len(l[0]["rever"]), l[0]["rever"][0], l[1]["rever"]), (4, ["a", 3, 20, "rampa", 1], []))
        self.assertEqual(dicas._lugares([], "de_mirage"), [])

    def test_nome_do_lugar_depende_do_mapa(self):
        self.assertEqual([lugares.padrao("Apartments", m) for m in ("de_mirage", "de_vertigo", "")], ["tapete", "apartamento", "apartamento"])
        self.assertEqual(lugares.padrao("SnipersNest", "de_mirage"), "janelão")
        self.assertEqual(lugares.padrao("NovoLugar", "de_mirage"), "Novo Lugar")

    def test_dois_lugares_do_mapa_nunca_tem_o_mesmo_nome(self):
        no_mapa = {"de_mirage": "Catwalk Middle TopofMid Connector Underpass Truck TRamp Shop Stairs Jungle PalaceAlley PalaceInterior Ladder BackAlley Scaffolding SideAlley House Apartments SnipersNest",
                   "de_inferno": "Banana TopofMid Middle Apartments Ruins TRamp SecondMid Pit Balcony Quad BackAlley Arch Library LowerMid Bridge Underpass Kitchen",
                   "de_nuke": "Outside Lobby Ramp Tunnels Mini Squeaky Vending Hut Trophy Control Rafters Garage Decon HutRoof Silo Vents Crane Heaven Observation Admin Roof Catwalk Secret Hell",
                   "de_ancient": "Middle SideEntrance SideHall Alley Ramp TSideUpper House Outside MainHall TSideLower TopofMid Ruins Water",
                   "de_anubis": "Main Canal OutsideLong Middle Connector BackofB Ruins Bridge Bricks TStairs Heaven MidDoors Street PalaceInterior CTSideUpper Walkway Fountain Alley SnipersNest",
                   "de_cache": "Mid Garage BMain AMain OutsideA BHalls Checkers Highway Headshot Squeaky Corner Connector Boost MidRoof TreeRoom Heaven Sandbags AStairs Catwalk Truck Toxic Vents Quad SunRoom Rafters ForkLift CTLane LongA Bear Ladder Useless AHalls Cubby"}
        for mapa, nomes in no_mapa.items():
            vistos = Counter(lugares.padrao(o, mapa) for o in [*nomes.split(), "BombsiteA", "BombsiteB", "CTSpawn", "TSpawn"])
            self.assertEqual([o for o, q in vistos.items() if q > 1], [], mapa)

    def test_sem_nada_medido(self):
        grupos = sugestoes._pontos([], [])
        self.assertEqual({i["estado"] for g in grupos for i in g["itens"]}, {"sem", "medio"})


if __name__ == "__main__":
    unittest.main()
