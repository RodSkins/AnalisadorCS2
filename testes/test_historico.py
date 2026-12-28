import sqlite3, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
from motor import historico

EU = "1"


def partida(venceu=True):
    jogador = {"sid": EU, "time": 0, "rating_lado": {"2": .8, "3": 1.1}, "kd": 1.2, "adr": 80.5, "hs": 50.0, "kast": 70.0,
               "kills": 18, "rating": 1.05, "dano_util": 12}
    return {"mapa": "de_nuke", "pontos": [13, 7] if venceu else [7, 13], "jogadores": [jogador]}


class Historico(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(historico, "BANCO", self.pasta / "h.db"))

    def test_registrar_e_listar(self):
        historico.registrar("b.dem", "2026-01-02 10:00", partida(False), EU)
        lista = historico.registrar("a.dem", "2026-01-01 10:00", partida(), EU)
        self.assertEqual([(x["demo"], x["venceu"]) for x in lista], [("a.dem", 1), ("b.dem", 0)])

    def test_data_da_partida_e_nao_do_download(self):
        fim = int(time.mktime((2026, 1, 1, 10, 40, 0, 0, 0, -1)))
        nome = f"match730_{fim << 31:021d}_0000000001_201.dem"
        self.assertEqual(historico.jogada_em(nome, 5), fim)
        for sem_hora in ("treino.dem", "match730_000000000000000000123_0000000001_201.dem"):
            self.assertEqual(historico.jogada_em(sem_hora, 5), 5)
        for demo in (nome, "outra.dem"):
            historico.registrar(demo, "2026-01-03 22:00", partida(), EU)
        historico.completar([], EU)
        self.assertEqual({x["demo"]: x["data"] for x in historico.listar(EU)}, {nome: "2026-01-01 10:40", "outra.dem": "2026-01-03 22:00"})

    def test_banco_criado_so_por_treino(self):
        historico.guardar_treino("sessoes", EU, 1, 10.0, {"tiros": 5})
        self.assertEqual(historico.listar(EU), [])

    def test_banco_antigo_com_pedidos_ao_mesmo_tempo(self):
        for i in range(10):
            historico.BANCO = self.pasta / f"{i}.db"
            db = sqlite3.connect(historico.BANCO)
            db.execute("create table partidas (demo text, jogador text, data text, mapa text, kd real, adr real, hs real, kast real, primary key (demo, jogador))")
            db.execute("create table treino_modos (jogador text, sessao integer, modo text, primary key (jogador, sessao))")
            db.commit()
            db.close()
            erros, juntos = [], threading.Barrier(6)

            def pedir(k):
                juntos.wait()
                try:
                    historico.listar(EU) if k % 2 else historico.modos(EU)
                except Exception as erro:
                    erros.append(erro)
            fios = [threading.Thread(target=pedir, args=(k,)) for k in range(6)]
            [f.start() for f in fios]
            [f.join() for f in fios]
            self.assertEqual(erros, [])

    def test_copia_volta_igual(self):
        historico.registrar("a.dem", "2026-01-01 10:00", partida(), EU)
        historico.guardar_treino("sessoes", EU, 1, 10.5, {"tiros": 5})
        historico.guardar_treino("gravacoes", EU, "treino.dem", 11.5, {"hs": 50.5})
        historico.marcar_modo(EU, 1, "Spray")
        tudo = historico.exportar(EU)
        historico.BANCO = self.pasta / "outro.db"
        historico.importar(EU, tudo)
        self.assertEqual(historico.exportar(EU), tudo)
        self.assertEqual(historico.modos(EU), {1: "Spray"})
        historico.marcar_modo(EU, 1, "")
        self.assertEqual(historico.modos(EU), {})
