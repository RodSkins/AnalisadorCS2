import json, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from motor import meta

DIA = 86400
TR = {"chave": "lado:2", "antes": .7, "alvo": 1.0, "folga": .09}


class Meta(unittest.TestCase):
    def setUp(self):
        pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(meta, "ARQUIVO", pasta / "metas.json"))
        # a "pasta" de cada análise de mentira já é a partida: (rating de TR, rounds de TR)
        self.enterContext(patch.object(meta.dicas, "_partidas", lambda pastas, _: [
            {"rating": {2: r}, "lados": [(2, True)] * n, "duelos": []} for r, n in pastas]))
        self.analises = [("velha", time.time() - 30 * DIA, (.7, 12))]

    def jogar(self, *partidas):
        self.analises += [("nova", time.time() + 1, p) for p in partidas]

    def passar(self, dias):
        dados = json.loads(meta.ARQUIVO.read_text(encoding="utf-8"))
        dados["1"]["atual"]["inicio"] -= dias * DIA
        meta.ARQUIVO.write_text(json.dumps(dados), encoding="utf-8")

    def ver(self, proxima=TR):
        return meta.acompanhar(self.analises, "1", proxima)

    def test_so_conta_partida_nova(self):
        a = self.ver()["atual"]
        self.assertEqual((a["nome"], a["antes"], a["agora"], a["alvo"], a["estado"]), ("Rating de TR", "0,70", None, "1,00", "espera"))
        self.jogar((.9, 12))
        self.assertEqual(self.ver()["atual"]["estado"], "cedo")
        self.jogar((.9, 12))
        a = self.ver({**TR, "antes": .8})["atual"]  # o "antes" não muda no meio da semana
        self.assertEqual((a["antes"], a["agora"], a["partidas"], a["estado"]), ("0,70", "0,90", 2, "melhor"))

    def test_estados(self):
        for nota, estado in ((1.0, "cumprida"), (.75, "igual"), (.5, "pior")):
            self.assertEqual(meta._situacao({**TR, "inicio": 0}, [("x", 1, (nota, 24))], "1")["estado"], estado)

    def test_fecha_com_a_semana_e_partidas(self):
        self.ver()
        self.passar(8)
        self.assertIsNone(self.ver()["anterior"], "sem jogar, a semana espera")
        self.jogar((.9, 12), (.9, 12), (.9, 12))
        proxima = {**TR, "chave": "abertura", "antes": 40, "alvo": 50}
        d = self.ver(proxima)
        self.assertEqual((d["anterior"]["agora"], d["anterior"]["estado"], d["atual"]["nome"]), ("0,90", "melhor", "Duelos de abertura vencidos"))

    def test_desiste_sem_partidas(self):
        self.ver()
        self.passar(22)
        self.assertEqual(self.ver(None)["atual"], None)

    def test_toda_medida_tem_ficha(self):
        for chave in (*meta.raiox.MEDIDAS, *meta.OUTRAS):
            self.assertEqual(len(meta._ficha(chave)), 5)
