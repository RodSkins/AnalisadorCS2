import json, re, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from motor import dicas, lugares, tarefas


class Nomes(unittest.TestCase):
    def setUp(self):
        self.arquivo = Path(self.enterContext(tempfile.TemporaryDirectory())) / "nomes.json"
        self.enterContext(patch.object(lugares, "ARQUIVO", self.arquivo))
        self.enterContext(patch.object(lugares, "_meus", None))
        self.enterContext(patch.object(lugares, "AREAS", self.arquivo.with_name("regioes.json")))
        self.enterContext(patch.object(lugares, "_areas", None))
        self.enterContext(patch.object(lugares, "_donos", {}))

    def chao(self, mapa, lugar):
        """Os quadradinhos padrão de um lugar, como a tela manda."""
        return [[cx, cy, i] for (cx, cy), pisos in lugares._colunas(mapa).items() for i, (_, nome) in enumerate(pisos) if nome == lugar]

    def test_padrao_nunca_repete_nome_no_mapa(self):
        for mapa in lugares.POSICOES:
            nomes = [l["padrao"].casefold() for l in lugares.no_mapa(mapa)]
            self.assertEqual(len(nomes), len(set(nomes)), mapa)

    def test_troca_vale_no_app_e_fica_guardada(self):
        lugares.renomear("de_mirage", "SnipersNest", "  janela   do meio ")
        lugares._meus = None  # como se o aplicativo abrisse de novo
        self.assertEqual(lugares.lugar("SnipersNest", "de_mirage"), "janela do meio")
        self.assertEqual(lugares.todos()["de_mirage"]["SnipersNest"], "janela do meio")
        self.assertIn("janela do meio", " ".join(sum(dicas.preparo([], "de_mirage", [])["gerais"], [])))
        self.assertNotEqual(lugares.lugar("SnipersNest", "de_anubis"), "janela do meio")

    def test_voltar_ao_padrao(self):
        lugares.renomear("de_mirage", "SnipersNest", "vidraça")
        lugares.renomear("de_mirage", "SnipersNest", "")
        lugares.renomear("de_nuke", "Lobby", "saguão")
        lugares.restaurar("de_nuke")
        self.assertEqual(json.loads(self.arquivo.read_text(encoding="utf-8")), {})
        self.assertEqual(lugares.lugar("SnipersNest", "de_mirage"), "janelão")

    def test_recusa_nome_ruim(self):
        for mapa, onde, nome in (("de_mirage", "SnipersNest", "Tapete"), ("de_mirage", "SnipersNest", "x" * 25), ("de_mirage", "SnipersNest", "<b>"),
                                 ("de_mirage", "NaoExiste", "a"), ("de_outro", "Lobby", "a")):
            with self.assertRaises(ValueError):
                lugares.renomear(mapa, onde, nome)
        self.assertFalse(self.arquivo.exists())

    def test_altura_separa_o_que_fica_embaixo(self):
        for nome, pos, certo in (("PalaceInterior", [70, -2000, -40], "Scaffolding"), ("BombsiteA", [70, -2000, -168], "UnderPalace"),
                                 ("PalaceInterior", [80, -1500, -170], "Tetris"), ("PalaceInterior", [300, -1540, -170], "TRamp"), ("Underpass", [-1000, 200, -368], "Underpass"),
                                 ("Underpass", [-1000, 200, -167], "Catwalk"), ("BombsiteA", [-400, -2100, -170], "BombsiteA"), ("Underpass", None, "Underpass"), (None, [300, -460, -164], "TopofMid"), (None, None, None)):
            self.assertEqual(lugares.onde("de_mirage", nome, pos), certo)
        self.assertEqual(lugares.onde("de_nuke", "BombsiteA", [70, -2000, -168]), "BombsiteA")

    def test_areas_proprias_do_aplicativo(self):
        for mapa in lugares.DO_CHAO:
            com_chao = {n for pisos in lugares._colunas(mapa).values() for _, n in pisos}
            self.assertEqual(com_chao, set(lugares.POSICOES[mapa]), mapa)  # nenhum nome no minimapa sem área, nem área sem nome
            for lugar, pos in lugares.POSICOES[mapa].items():
                self.assertEqual(lugares.onde(mapa, "BombsiteA", pos), lugar)
        self.assertEqual([lugares.lugar(i, "de_inferno") for i in ("Ruins", "Xuxa", "MidCT")], ["igreja", "Xuxa", "meio CT"])

    def test_regiao_nova_separa_os_pisos(self):
        rato, em_cima = [-1040, 200, -368], [-1040, 200, -167]
        novo = lugares.desenhar("de_mirage", None, "toca do rato", self.chao("de_mirage", "Underpass"))
        lugares._areas = lugares._meus = None  # como se o aplicativo abrisse de novo
        self.assertEqual(novo, "meu_1")
        self.assertEqual([lugares.onde("de_mirage", "Underpass", p) for p in (rato, em_cima)], ["meu_1", "Catwalk"])
        self.assertEqual(lugares.lugar("meu_1", "de_mirage"), "toca do rato")
        self.assertIn("meu_1", [l["id"] for l in lugares.no_mapa("de_mirage")])
        lugares.restaurar("de_mirage")
        self.assertEqual(lugares.lugar("meu_1", "de_mirage"), "toca do rato")
        lugares.apagar("de_mirage", "meu_1")
        self.assertEqual(lugares.onde("de_mirage", "Underpass", rato), "Underpass")
        self.assertEqual((lugares.areas(), lugares.meus()), ({}, {}))

    def test_encolher_um_lugar_passa_o_resto_ao_vizinho(self):
        area = self.chao("de_mirage", "BombsiteA")
        fora = min(area)
        lugares.desenhar("de_mirage", "BombsiteA", "", [q for q in area if q[0] > fora[0] + 6])
        pos = [fora[0] * 32 + 16, fora[1] * 32 + 16, lugares._colunas("de_mirage")[tuple(fora[:2])][fora[2]][0]]
        self.assertNotEqual(lugares.onde("de_mirage", "BombsiteA", pos), "BombsiteA")
        self.assertEqual(lugares.onde("de_mirage", "BombsiteA", [-300, -2050, -170]), "BombsiteA")

    def test_apagar_e_trazer_de_volta(self):
        rato = [-1040, 200, -368]
        lugares.renomear("de_mirage", "Underpass", "toca")
        lugares.apagar("de_mirage", "Underpass")
        lugares._areas = None  # como se o aplicativo abrisse de novo
        vizinho = lugares.onde("de_mirage", "Underpass", rato)
        self.assertNotEqual(vizinho, "Underpass")
        self.assertNotIn("Underpass", [l["id"] for l in lugares.no_mapa("de_mirage")])
        self.assertEqual(lugares.apagados("de_mirage"), [{"id": "Underpass", "nome": "toca"}])
        self.assertNotEqual(lugares.onde("de_mirage", "Underpass", [9000, 9000, 0]), "Underpass")
        # outro desenho não traz o apagado de volta, e o nome dele fica livre
        novo = lugares.desenhar("de_mirage", None, "toca", self.chao("de_mirage", "Shop")[:9])
        self.assertEqual(lugares.areas()["de_mirage"]["Underpass"], [])
        with self.assertRaises(ValueError):
            lugares.voltar_area("de_mirage", "Underpass")
        lugares.apagar("de_mirage", novo)
        lugares.voltar_area("de_mirage", "Underpass")
        self.assertEqual((lugares.onde("de_mirage", "Underpass", rato), lugares.lugar("Underpass", "de_mirage"), lugares.areas()), ("Underpass", "toca", {}))

    def test_nao_apaga_o_ultimo_lugar(self):
        ids = [l["id"] for l in lugares.no_mapa("de_mirage")]
        for i in ids[1:]:
            lugares.apagar("de_mirage", i)
        self.assertEqual(lugares.onde("de_mirage", "Underpass", [-1040, 200, -368]), ids[0])
        with self.assertRaises(ValueError):
            lugares.apagar("de_mirage", ids[0])

    def test_beirada_do_l_nao_e_rato(self):
        for z, nome in ((-167, "Catwalk"), (-364, "Underpass")):
            x, y, i = lugares._piso("de_mirage", [-976, 300, z])
            self.assertEqual(lugares._colunas("de_mirage")[x, y][i][1], nome)

    def test_desenho_mais_novo_fica_com_o_chao(self):
        area = self.chao("de_mirage", "Shop")
        lugares.desenhar("de_mirage", None, "um", area)
        self.assertEqual(lugares.desenhar("de_mirage", None, "dois", area), "meu_2")
        self.assertEqual((list(lugares.areas()["de_mirage"]), lugares.meus()["de_mirage"]), (["meu_2"], {"meu_2": "dois"}))

    def test_recusa_desenho_ruim(self):
        bom = self.chao("de_mirage", "Shop")[:5]
        for onde, nome, celulas in ((None, "", bom), (None, "tapete", bom), (None, "x", []), (None, "x", [[0, 0, 9]]), (None, "x", [[True, 0, 0]]), ("NaoExiste", "x", bom)):
            with self.assertRaises(ValueError):
                lugares.desenhar("de_mirage", onde, nome, celulas)
        self.assertEqual(lugares.areas(), {})

    def test_chao_de_todos_os_mapas(self):
        for mapa in lugares.POSICOES:
            nomes = {n for pisos in lugares._colunas(mapa).values() for _, n in pisos}
            self.assertEqual(nomes - set(lugares.POSICOES[mapa]), set(), mapa)

    def test_topo_de_caixa_tem_chao(self):
        for mapa in ("de_ancient", "de_anubis", "de_cache", "de_mirage", "de_inferno", "de_dust2", "de_overpass"):
            colunas = lugares._colunas(mapa)
            buracos = [q for q in {(x + 1, y) for x, y in colunas} - set(colunas)
                       if all((q[0] + a, q[1] + b) in colunas for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
            self.assertEqual(buracos, [], mapa)

    def test_dicas_sem_marcador_sobrando(self):
        for mapa in dicas.GERAIS:
            texto = " ".join(sum(dicas.preparo([], mapa, [])["gerais"], []))
            self.assertNotRegex(texto, r"[{}]")
            for nome in re.findall(r"\{(\w+)\}", str(dicas.GERAIS[mapa])):
                self.assertIn(nome, lugares.POSICOES[mapa])


class Preferencias(unittest.TestCase):
    def test_guarda_sem_perder_o_resto_e_recusa_valor_estranho(self):
        arquivo = Path(self.enterContext(tempfile.TemporaryDirectory())) / "opcoes.json"
        t = object.__new__(tarefas.Tarefas)
        t.trava, t.opcoes = threading.RLock(), {"apagar_dias": 30}
        with patch.object(tarefas, "ARQ_OPCOES", arquivo):
            t.preferir("conjunto", 10)
            t.preferir("maximizada", False)
            for chave, valor in (("maximizada", 0), ("velocidade", True), ("conjunto", 11), ("tela", ["inicio"]), ("outra", 1)):
                with self.assertRaises(ValueError):
                    t.preferir(chave, valor)
        guardado = json.loads(arquivo.read_text(encoding="utf-8"))
        self.assertEqual(guardado, {"apagar_dias": 30, "preferencias": {"conjunto": 10, "maximizada": False}})
        self.assertEqual(t.preferencias()["tela"], "inicio")


if __name__ == "__main__":
    unittest.main()
