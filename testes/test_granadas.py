import gzip, io, json, re, tempfile, unittest, unittest.mock
from pathlib import Path
from motor import csutil, granadas, lugares


def _g(**k):
    return {"id": "a", "tipo": "smoke", "lado": 2, "de": [0, 0, 0], "para": [1000, 0, 0], **k}


class Guia(unittest.TestCase):
    def test_todas_estao_completas(self):
        ids = []
        for mapa, lista in granadas.guia().items():
            for x in lista:
                ids.append(x["id"])
                self.assertEqual(x["tipo"], "smoke")
                self.assertIn(x["lado"], (2, 3))
                self.assertEqual((len(x["de"]), len(x["para"])), (3, 3))
                for lugar in re.findall(r"\{(\w+)\}", x["nome"]):
                    self.assertIn(lugar, lugares._ids(mapa))
        self.assertEqual(len(ids), len(set(ids)))


class Contas(unittest.TestCase):
    def test_so_e_do_guia_se_saiu_do_lugar_e_caiu_perto(self):
        jogada = {"tipo": "smoke", "lado": 2, "de": [50, 0], "para": [1100, 0]}
        self.assertEqual(granadas.do_guia([_g()], jogada)[1], 100)
        for muda in ({"lado": 3}, {"tipo": "flash"}, {"de": [500, 0]}, {"para": [3000, 0]}):
            self.assertIsNone(granadas.do_guia([_g()], {**jogada, **muda}))

    def test_confere_com_os_pontos_conhecidos(self):
        for muda, espera in (({}, "certa"), ({"para": [1300, 0]}, "perto"), ({"de": [900, 900]}, "certa"), ({"de": [900, 900], "para": [1130, 0]}, "fora"),
                             ({"para": [3000, 0]}, "fora"), ({"lado": 3}, "fora")):
            self.assertEqual(granadas.conferir([_g()], {"tipo": "smoke", "lado": 2, "de": [0, 0], "para": [1000, 0], **muda})[0], espera)
        self.assertEqual(granadas.conferir([_g(lado=0)], {"tipo": "smoke", "lado": 3, "de": [0, 0], "para": [1000, 0]})[0], "certa")
        self.assertEqual(granadas.conferir([], {"tipo": "smoke", "lado": 3, "de": [0, 0], "para": [1000, 0]})[0], "fora")

    def test_junta_as_do_jogador_e_mostra_o_que_falta_aprender(self):
        a, b = granadas.guia()["de_mirage"][:2]
        def joga(x, sid, erro=0):
            return {"sid": sid, "tipo": "smoke", "lado": x["lado"], "de": x["de"][:2], "pes": x["de"], "para": [x["para"][0] + erro, x["para"][1]], "cegou": None}
        jogadas = [joga(a, "eu"), joga(a, "eu", 300), joga(b, "outro"), joga(b, "outro")]
        with unittest.mock.patch.object(granadas, "_da_partida", return_value=("de_mirage", jogadas)), \
                unittest.mock.patch.object(csutil, "lista", return_value=[]), unittest.mock.patch.dict(granadas._juntas, clear=True):
            d = granadas.no_mapa([("x", 1, None)], "eu", "de_mirage")
        self.assertEqual(sum(s["certas"] for s in d["smokes"]), 1)
        self.assertEqual([x["vezes"] for x in d["aprender"]], [2])

    def test_consulta_que_termina_no_meio_ainda_aparece_como_buscando(self):
        def chega(mapa):
            csutil._pedidos.discard(mapa)
            return []
        csutil._pedidos.add("de_mirage")
        with unittest.mock.patch.object(csutil, "lista", side_effect=chega):
            self.assertTrue(granadas.no_mapa([], "eu", "de_mirage")["buscando"])

    def test_le_a_partida_e_separa_quem_a_flash_cegou(self):
        quadro = [["eu", 0, 0, 0, 0, 2], ["rival", 900, 0, 0, 0, 3], ["amigo", 10, 0, 0, 0, 2]]
        r = {"passo": 1, "quadros": [quadro] * 9, "voos": [["flash", "Eu", [[1, 0, 0], [3, 900, 0]]], ["flash", "Eu", [[4, 0, 0], [6, 900, 0]]]],
             "efeitos": [["flash", 3, 0, 900, 0, "Eu"], ["flash", 6, 0, 900, 0, "Eu"]], "cegos": [[3, "rival", 2], [3, "amigo", 2], [3, "eu", 2]]}
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            (p / "partida.json.gz").write_bytes(gzip.compress(json.dumps({"mapa": "de_mirage", "inicios": [0], "jogadores": [{"sid": "eu", "nome": "Eu"}]}).encode()))
            (p / "round_0.json.gz").write_bytes(gzip.compress(json.dumps(r).encode()))
            mapa, lista = granadas._da_partida(p)
            self.assertEqual((mapa, [g["cegou"] for g in lista]), ("de_mirage", [[1, 1], [0, 0]]))
            self.assertEqual([(g["round"], g["situacao"]) for g in granadas.de_todos(p)["eu"]], [(0, "adversario"), (0, "ninguem")])
            f = granadas.no_mapa([("x", 1, p)], "eu", "de_mirage")["flashes"]
            self.assertEqual((f["total"], f["adversario"], f["ninguem"]), (2, 1, 1))


def _pagina(quantas):
    uma = ('{"id":"%08d-0000-0000-0000-000000000000","positionId":"smoke-%d","type":"smoke","team":"t",'
           '"releasePosition":{"x":%d,"y":0,"z":1},"effectPosition":{"x":5,"y":6.04,"z":7}}')
    return "<html>" + ",".join(uma % (i, i, i) for i in range(quantas)).replace('"', '\\"') + "</html>"


class CS2Util(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.pasta = Path(t.name) / "csutil"
        for p in (unittest.mock.patch.object(csutil, "PASTA", self.pasta), unittest.mock.patch.object(csutil, "INTERVALO", 0),
                  unittest.mock.patch.dict(csutil._guardadas, clear=True), unittest.mock.patch.dict(csutil._falhas, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def test_le_a_pagina(self):
        lista = csutil.ler(_pagina(2) + r'{\"id\":\"quebrada')
        self.assertEqual(lista[1], {"url": "smoke-1", "tipo": "smoke", "lado": 2, "de": [1.0, 0.0, 1.0], "para": [5.0, 6.0, 7.0]})
        self.assertEqual(csutil.ler("<html></html>"), [])

    def test_guarda_e_nao_perde_o_que_tinha_se_a_consulta_falhar(self):
        mudou = unittest.mock.Mock()
        with unittest.mock.patch.object(csutil, "urlopen", return_value=io.BytesIO(_pagina(6).encode())) as abrir:
            csutil._buscar("de_mirage", mudou)
            self.assertTrue(abrir.call_args[0][0].full_url.endswith("/pt/mirage"))
        self.assertEqual((len(csutil.lista("de_mirage")), mudou.call_count), (6, 1))
        for resposta in ({"side_effect": OSError("sem internet")}, {"return_value": io.BytesIO(_pagina(1).encode())}):
            with unittest.mock.patch.object(csutil, "urlopen", **resposta), unittest.mock.patch("builtins.print"):
                csutil._buscar("de_mirage", mudou)
            self.assertEqual((len(csutil.lista("de_mirage")), csutil.situacao("de_mirage")["falhou"], mudou.call_count), (6, True, 1))
        csutil._guardadas.clear()  # como ao abrir o app de novo
        self.assertEqual(len(csutil.lista("de_mirage")), 6)

    def test_so_consulta_quando_precisa(self):
        with unittest.mock.patch.object(csutil.threading, "Thread") as thread:
            csutil._guardadas["de_nuke"] = {"quando": csutil.time.time(), "lista": []}
            csutil._falhas["de_train"] = csutil.time.time()
            csutil.pedir("de_nuke")
            csutil.pedir("de_train")
            thread.assert_not_called()
            csutil.pedir("de_mirage")
            csutil.pedir("de_mirage")
            self.assertEqual(thread.call_count, 1)
        csutil._pedidos.clear()


if __name__ == "__main__":
    unittest.main()
