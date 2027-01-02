"""Premier, Competitivo ou Braço Direito: python -m unittest discover -s testes -t ."""
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from motor import historico, modos


def partida(*tipos):
    return {"jogadores": [{"pontuacao": None if t is None else {"tipo": t}} for t in tipos]}


class Modos(unittest.TestCase):
    def test_pelo_tipo_do_ranque(self):
        for tipo, modo in ((11, "premier"), (12, "competitivo"), (7, "braco")):
            self.assertEqual(modos.de(partida(*[tipo] * 10)), modo)

    def test_um_jogador_diferente_nao_muda(self):
        self.assertEqual(modos.de(partida(0, None, 7, 12, 12, 12)), "competitivo")

    def test_sem_o_ranque(self):
        self.assertIsNone(modos.de(partida(None, None)))   # análise antiga
        self.assertIsNone(modos.de(partida(0, 0)))
        self.assertIsNone(modos.de({"jogadores": [{}]}))

    def test_filtra_as_analises(self):
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        lista = []
        for nome, tipo in (("a", 11), ("b", 12), ("c", None)):
            (raiz / nome).mkdir()
            (raiz / nome / "partida.json.gz").write_bytes(gzip.compress(json.dumps(partida(tipo)).encode()))
            lista.append((nome, 0, raiz / nome))
        lista.append(("apagada", 0, raiz / "d"))
        self.assertEqual([a[0] for a in modos.filtrar(lista, "premier")], ["a"])
        self.assertEqual([a[0] for a in modos.filtrar(lista, "competitivo")], ["b"])
        self.assertEqual(len(modos.filtrar(lista, "todas")), 4)

    def test_historico_so_das_demos_pedidas(self):
        banco = Path(self.enterContext(tempfile.TemporaryDirectory())) / "h.db"
        with patch.object(historico, "BANCO", banco):
            x = {"sid": "1", "time": 0, "rating_lado": {}}
            for nome in ("a.dem", "b.dem"):
                historico.registrar(nome, nome, {"jogadores": [x], "pontos": [13, 5], "mapa": "de_nuke"}, "1")
            self.assertEqual(len(historico.listar("1")), 2)
            self.assertEqual([h["demo"] for h in historico.listar("1", {"b.dem"})], ["b.dem"])
            self.assertEqual(historico.listar("1", set()), [])


if __name__ == "__main__":
    unittest.main()
