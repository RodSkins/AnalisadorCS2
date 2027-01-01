"""Inventário e preços das skins, sem internet: python -m unittest testes.test_skins"""
import json, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from motor import skins

AK, CAIXA, MEDALHA = "AK-47 | Redline (Field-Tested)", "Operation Breakout Weapon Case", "2026 Service Medal"
SID = "76561190000000001"


def descricao(classe, nome, tipo):
    return {"classid": classe, "instanceid": "0", "market_hash_name": nome, "market_name": nome, "icon_url": "abc",
            "tags": [{"category": "Type", "internal_name": tipo}, {"category": "Rarity", "color": "d32ce6"}]}


class Skins(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        for nome, valor in (("PASTA", Path(pasta.name) / "skins"), ("_historicos", {})):
            self.enterContext(patch.object(skins, nome, valor))
        self.enterContext(patch.object(skins.time, "sleep"))
        self.pedidos, self.erro = [], None
        self.enterContext(patch.object(skins, "_pedir", self.pedir))

    def pedir(self, url, corpo=None):
        self.pedidos.append((url, corpo))
        if self.erro:
            raise self.erro
        if "steamcommunity" in url:
            if "start_assetid" not in url:
                return {"assets": [{"classid": "1", "instanceid": "0", "amount": "1"}, {"classid": "2", "instanceid": "0", "amount": "1"}],
                        "descriptions": [descricao("1", AK, "CSGO_Type_Rifle"), descricao("2", CAIXA, "CSGO_Type_WeaponCase")], "more_items": 1, "last_assetid": "9"}
            return {"assets": [{"classid": "2", "instanceid": "0", "amount": "1"}, {"classid": "3", "instanceid": "0", "amount": "1"}],
                    "descriptions": [descricao("2", CAIXA, "CSGO_Type_WeaponCase"), descricao("3", MEDALHA, "CSGO_Type_Collectible")]}
        if "bcb" in url:
            return [{"data": "31/12/2026", "valor": "5.50"}]
        if url.endswith("batch"):
            return {"data": {AK: {"steam": {"ask": 31.3}, "buff": {"ask": 26.1}}, CAIXA: {"steam": {"ask": None, "median": 8.3}}}}
        return {"data": [{"timestamp": "2026-12-30T00:00:00Z", "price": 30}, {"timestamp": "2026-12-29T00:00:00Z", "price": 29}]}

    def test_junta_paginas_e_precos(self):
        d = skins.carregar(SID)
        self.assertEqual([(x["id"], x["quantos"], x["skin"], x["steam"], x["buff"]) for x in d["itens"]],
                         [(AK, 1, True, 31.3, 26.1), (CAIXA, 2, False, 8.3, None), (MEDALHA, 1, False, None, None)])
        self.assertEqual((d["dolar"], d["erro"]), (5.5, ""))
        self.assertFalse([p for p in self.pedidos if SID in str(p) and "steamcommunity" not in p[0]])  # a conta só vai para a Steam
        quantos = len(self.pedidos)
        skins.carregar(SID); skins.carregar(SID, agora=True)  # acabou de consultar
        self.assertEqual(len(self.pedidos), quantos)

    def test_falha_mostra_o_que_ja_se_tinha(self):
        skins.carregar(SID)
        self.erro = URLError("sem internet")
        with patch.object(skins, "VALE", -1), patch.object(skins, "INVENTARIO_VALE", -1):
            d = skins.carregar(SID)
        self.assertEqual(len(d["itens"]), 3)
        self.assertIn("internet", d["erro"])

    def test_steam_recusando_nao_e_insistida(self):
        self.erro = HTTPError("", 429, "", {}, None)
        self.assertIn("recusando", skins.carregar(SID)["erro"])
        self.assertIn("recusando", skins.carregar(SID, agora=True)["erro"])
        self.assertEqual(len(self.pedidos), 1)

    def test_colado_do_navegador(self):
        self.erro = HTTPError("", 429, "", {}, None)
        self.assertTrue(skins.carregar(SID)["recusou"])
        for texto, trecho in (("null", "recusou"), ("{", "inteira"), ('{"assets":[]}', "nenhum"), ("[]", "nenhum"), ('{"assets":[1],"descriptions":[2]}', "nenhum")):
            self.assertRaisesRegex(skins.Falha, trecho, skins.colar, SID, texto)
        self.erro = None
        self.assertEqual(skins.colar(SID, json.dumps(self.pedir("steamcommunity"))), {"itens": 2, "faltou": True})
        self.pedidos.clear()
        d = skins.carregar(SID)
        self.assertEqual(([x["steam"] for x in d["itens"]], d["erro"], d["recusou"]), ([31.3, 8.3], "", False))
        self.assertFalse([p for p in self.pedidos if "steamcommunity" in p[0]])  # a lista é de hoje: não pergunta à Steam

    def test_steam_recusando_ainda_atualiza_os_precos(self):
        skins.carregar(SID)
        with patch.object(skins, "VALE", -1), patch.object(skins, "INVENTARIO_VALE", -1), patch.object(skins, "_inventario", side_effect=skins.Excesso(skins.EXCESSO)):
            self.pedidos.clear()
            d = skins.carregar(SID)
        self.assertIn("recusando", d["erro"])
        self.assertTrue([p for p in self.pedidos if p[0].endswith("batch")])

    def test_inventario_privado(self):
        self.erro = HTTPError("", 403, "", {}, None)
        self.assertIn("privado", skins.carregar(SID)["erro"])

    def test_historico_so_do_inventario(self):
        self.assertRaises(skins.Falha, skins.historico, SID, AK, "steam")
        skins.carregar(SID)
        self.assertEqual(skins.historico(SID, AK, "steam"), [["2026-12-29", 29], ["2026-12-30", 30]])
        self.assertRaises(skins.Falha, skins.historico, SID, AK, "outro")
        self.assertRaises(skins.Falha, skins.historico, SID, "Outra", "buff")


if __name__ == "__main__":
    unittest.main()
