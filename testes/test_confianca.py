"""Selos de confiança e prazo para apagar as demos: python -m unittest discover -s testes -t ."""
import json
import os
import random
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from motor import confianca, tarefas


def partidas(quantas, meu, semente=1):
    """Cada partida: o valor do jogador "eu" e o de outros 9, sorteados entre 0 e 1."""
    r = random.Random(semente)
    return [{"hs": {"eu": meu(r), **{str(i): r.random() for i in range(9)}}} for _ in range(quantas)]


def medir(lista):
    with patch.object(confianca, "_do_raiox", lambda p: p), patch.object(confianca, "_dos_pontos", lambda p: {}):
        return confianca.medir(lista, "eu")["hs"]


def selo(p, posicao, peso, outros=()):
    c = {"chave": "hs", "peso": peso}
    confianca.selar([c, *({"chave": str(i), "peso": 0} for i in range(len(outros)))],
                    {"hs": (p, posicao, 9), **{str(i): (x, .5, 9) for i, x in enumerate(outros)}}, .3)
    return c["confianca"] and c["confianca"]["nivel"]


class Confianca(unittest.TestCase):
    def test_sempre_entre_os_piores_e_firme(self):
        p, posicao, n = medir(partidas(12, lambda r: .1 * r.random()))
        self.assertLess(p, .001)
        self.assertLess(posicao, .2)
        self.assertEqual(n, 12)

    def test_jogador_comum_raramente_passa(self):
        enganos = sum(medir(partidas(15, lambda r: r.random(), s))[0] < .05 for s in range(400))
        self.assertTrue(8 <= enganos <= 33, enganos)  # 5% de 400 são 20

    def test_poucas_partidas_ou_todos_iguais(self):
        self.assertIsNone(medir(partidas(4, lambda r: 0))[0])
        self.assertEqual(medir([{"hs": dict.fromkeys(["eu", *"123456"], 1)}] * 6)[0], 1)

    def test_niveis(self):
        self.assertEqual(selo(.001, .2, 1), "firme")
        self.assertEqual(selo(.04, .2, 1, [.5] * 9), "provavel")  # sozinha passaria; entre dez, não
        self.assertEqual(selo(.3, .4, 1), "cedo")
        self.assertEqual(selo(None, .2, 1), "cedo")
        self.assertEqual(selo(.001, .8, 1), "cedo")     # a média diz que vai mal, e as partidas dizem que vai bem
        self.assertEqual(selo(.001, .8, -1), "firme")
        self.assertIsNone(selo(.001, .2, .1))           # na média

    def test_moeda(self):
        self.assertEqual(confianca.metade(5, 10), 1)
        self.assertAlmostEqual(confianca.metade(0, 10), 2 / 1024)
        self.assertEqual(confianca.metade(2, 10), confianca.metade(8, 10))

    def test_ordem(self):
        l = [{"peso": 2, "confianca": {"nivel": "cedo"}}, {"peso": .5, "confianca": {"nivel": "firme"}}, {"peso": 1, "confianca": None}]
        self.assertEqual([c["peso"] for c in sorted(l, key=confianca.ordem)], [.5, 1, 2])


class Prazo(unittest.TestCase):
    def setUp(self):
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for nome, valor in (("ARQ_OPCOES", raiz / "opcoes.json"), ("GUARDADAS", raiz / "guardadas"), ("CACHE", raiz / "cache")):
            self.enterContext(patch.object(tarefas, nome, valor))
        (raiz / "guardadas").mkdir()
        (raiz / "replays").mkdir()
        self.t = t = object.__new__(tarefas.Tarefas)
        t.trava, t.opcoes, t.pasta, t.avulsa, t.lendo, t.fila, t.resumos, t.erros = threading.RLock(), {}, str(raiz / "replays"), None, None, [], {}, {}
        for nome, dias, lida in (("match730_1", 0, True), ("match730_2", 10, True), ("match730_3", 20, False), ("faceit", 90, True)):
            demo = raiz / "replays" / f"{nome}.dem"
            demo.write_bytes(b"x")
            os.utime(demo, (time.time() - dias * 86400,) * 2)
            if lida:
                pasta = t.cache_de(demo, demo.stat())
                pasta.mkdir(parents=True)
                (pasta / "partida.json.gz").write_bytes(b"x")
                t.resumos[t._chave(demo, demo.stat())] = {"mapa": "de_mirage"}

    def nomes(self, dias):
        return sorted(d.stem for d, _ in self.t.vencidas(dias))

    def test_quais_saem_em_cada_prazo(self):
        self.assertEqual(self.nomes(0), [])
        self.assertEqual(self.nomes(-1), ["match730_1", "match730_2"])  # a não lida e a que não é da Valve ficam
        self.assertEqual(self.nomes(7), ["match730_2"])
        self.assertEqual(self.nomes(14), [])

    def test_apaga_logo_e_guarda_a_analise(self):
        antiga = str(Path(self.t.pasta) / "match730_1.dem")
        self.t.mudar_prazo(-1)
        self.assertEqual(sorted(p.stem for p in Path(self.t.pasta).iterdir()), ["faceit", "match730_3"])
        self.assertEqual(json.loads(tarefas.ARQ_OPCOES.read_text())["apagadas"], ["match730_1.dem", "match730_2.dem"])
        self.assertTrue((self.t.partida(antiga)[2] / "partida.json.gz").exists())  # a tela que estava aberta continua

    def test_prazo_desconhecido(self):
        with self.assertRaises(ValueError):
            self.t.mudar_prazo(3)


if __name__ == "__main__":
    unittest.main()
