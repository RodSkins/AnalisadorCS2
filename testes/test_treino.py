"""Modos do 5e_aimhub numa gravação: python -m unittest discover -s testes -t ."""
import json, os, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch

from motor import historico, perfil, tarefas, treino


class Modos(unittest.TestCase):
    def test_sala_de_cada_modo(self):
        # onde o mapa põe o jogador em cada modo, com os olhos 64 acima do chão
        for modo, x, chao in (("Aquecimento", 96, 0), ("Recoil", 376, -320), ("Peek", -256, -736), ("Flick", 32, -640),
                              ("Cravada", -192, -1472), ("Áudio", 512, -2346), ("Prática", -768, -2240), ("Minigames", 840, 288)):
            for olhos in (46, 64, 110):  # agachado, em pé e pulando
                self.assertEqual(treino.sala(x, 0, chao + olhos), modo)

    def test_aquecimento_parado_e_depois_correndo(self):
        tiros = list(range(0, 6000, 100))
        r = treino.separar_aquecimento(tiros, {t: t >= 3000 for t in tiros})
        self.assertEqual((r[0], r[2500], r[3500], r[5900]), ("Parado",) * 2 + ("Counter-strafe",) * 2)

    def test_pausa_curta_nao_vira_outro_modo(self):
        tiros = list(range(0, 6000, 100))
        r = treino.separar_aquecimento(tiros, {t: not 2000 <= t < 3000 for t in tiros})
        self.assertEqual(set(r.values()), {"Counter-strafe"})

    def test_aquecimento_sem_medida_de_movimento(self):
        self.assertEqual(treino.separar_aquecimento([5], {}), {5: "Parado"})

    def test_recuo_conta_a_partir_da_primeira_bala(self):
        tiros = [(i * 6, "AK-47") for i in range(6)] + [(500, "AK-47")]
        r = treino.recuo(tiros, {t: (10. - (t > 0 and t < 500) * 2, 0.) for t, _ in tiros})  # as outras saem 2° acima
        self.assertEqual((r["rajadas"], r["desvio"], r["faixas"]), (1, 2., [["2ª à 5ª", 4, 2., 2., 100.], ["6ª à 10ª", 1, 2., 2., 100.]]))
        # 2° acima do peito: a 10 m ainda pega na cabeça; a 20 m passa por cima
        self.assertEqual((r["corpo"], r["seguidas"], r["melhor"], r["caminho"]), ([[10, 100.], [20, 0.], [30, 0.]], 6, [6, 6], [[0., 2.]] * 5))
        self.assertIsNone(treino.recuo(tiros[-1:], {500: (0., 0.)}))

    def test_bala_no_corpo(self):
        for lado, sobe, pega in ((0, 0, True), (1.1, 0, True), (-1.1, 0, True), (1.3, 0, False), (.9, 2, False), (0, 3, False), (0, -6, True), (0, -7, False)):
            self.assertEqual(treino.no_corpo(lado, sobe, 10), pega, (lado, sobe))

    def test_rajada_que_escapa_no_meio(self):
        tiros = [(i * 6, "AK-47") for i in range(10)]
        r = treino.recuo(tiros, {t: (0., 5. if i in (4, 5) else 0.) for i, (t, _) in enumerate(tiros)})
        self.assertEqual((r["seguidas"], r["melhor"], r["caminho"][3]), (4, [8, 10], [5., 0.]))

    def test_troca_de_arma_no_mesmo_modo(self):
        # 20 tiros de AK-47 parado, 20 de Glock parado e 20 de AK-47 na sala do Recoil
        tiros = [(i * 100, "glock" if 20 <= i < 40 else "ak47") for i in range(60)]
        danos = {t: 1 for t, a in tiros[:40] if a == "glock" or t % 200 == 0}
        mortes = [(t, {"weapon": dict(tiros)[t], "headshot": True, "distance": 15}) for t in danos]
        modo = {t: "Aquecimento" if i < 40 else "Recoil" for i, (t, _) in enumerate(tiros)}
        d = treino.separar(tiros, danos, mortes, {}, {}, {}, modo, {t: "Parado" for t, _ in tiros[:40]})
        aquecimento, recoil = d["modos"]
        self.assertEqual({a["arma"]: (a["tiros"], a["kills"], a["acerto"]) for a in aquecimento["por_arma"]}, {"ak47": (20, 10, 50.), "glock": (20, 20, 100.)})
        self.assertEqual([e["modo"] for e in aquecimento["exercicios"]], ["Parado"])
        self.assertEqual((recoil["por_arma"], recoil["acerto"], d["tiros"]), ([], None, 40))

    def test_cabe_na_copia_da_nuvem(self):
        parte = lambda q: {"tiros": q, "por_arma": [{"x": "y" * 3000}]}
        d = historico.caber({**parte(90), "modos": [{**parte(q), "exercicios": []} for q in range(10, 80, 10)]})
        self.assertLessEqual(len(json.dumps(d)), historico.LIMITE)
        self.assertEqual([bool(m["por_arma"]) for m in d["modos"]], [False] * 3 + [True] * 4)


class Apagar(unittest.TestCase):
    EU = "76561190000000001"

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.enterContext(patch.object(historico, "BANCO", self.pasta / "h.db"))
        for i, tiros in enumerate((0, 100, 300, 600)):  # totais do mapa ao fim de cada sessão
            historico.guardar_treino("sessoes", self.EU, i, 100. * i, {"minutos": tiros / 10, "tiros": tiros, "kills": tiros // 2, "acertos": tiros // 2, "armas": {"ak47": tiros}, "sem_dispersao": False})
        for i in (2, 3):
            historico.guardar_treino("gravacoes", self.EU, f"treino_{i}.dem", 100. * i - 50, {"tiros": i})

    def ver(self):
        d = perfil.treino(self.EU)
        return [(s["sessao"], s["tiros"]) for s in d["sessoes"]], [g["arquivo"] for g in d["gravacoes"]]

    def test_apagar_nao_muda_o_treino_seguinte(self):
        self.assertEqual(perfil.treino(self.EU)["sessoes"][1]["gravacoes"], ["treino_2.dem"])
        historico.apagar_treino(self.EU, ["treino_2.dem"], 2)
        self.assertEqual(self.ver(), ([(1, 100), (3, 300)], ["treino_3.dem"]))
        self.assertNotIn(2, historico.modos(self.EU))

    def test_apagado_nao_volta(self):
        nuvem = historico.exportar(self.EU)
        historico.apagar_treino(self.EU, ["treino_2.dem"], 2)
        historico.guardar_treino("gravacoes", self.EU, "treino_2.dem", 150., {"tiros": 2})  # releitura do mesmo arquivo
        aqui = historico.exportar(self.EU)
        self.assertEqual(aqui["gravacao", "treino_2.dem"]["dados"], {})
        # a regra do conta.py: só chega o que falta ou é mais novo
        self.assertFalse([k for k, d in nuvem.items() if k not in aqui or d["quando"] > aqui[k]["quando"]])
        # e no outro computador, que ainda tem o treino, a marca é mais nova
        self.assertGreater(aqui["gravacao", "treino_2.dem"]["quando"], nuvem["gravacao", "treino_2.dem"]["quando"])
        historico.guardar_treino("gravacoes", self.EU, "treino_2.dem", time.time() + 1, {"tiros": 9})  # outro treino com o mesmo nome
        self.assertIn("treino_2.dem", self.ver()[1])

    def test_apaga_so_a_gravacao_pedida(self):
        for n in (2, 3):
            f = self.pasta / f"treino_{n}.dem"
            f.write_bytes(b"x")
            os.utime(f, (100, 100))
        with patch.object(tarefas.Tarefas, "__init__", lambda s: None), patch.object(tarefas.Tarefas, "jogador", staticmethod(lambda: self.EU)):
            t = tarefas.Tarefas()
            t.pasta, t.trava, t.lendo, t.fila, t.avulsa, t.resumos = self.pasta, tarefas.threading.RLock(), None, [], None, {}
            t.guardadas = lambda: []
            t.apagar_treino("treino_2.dem", 2)
        self.assertEqual([f.name for f in self.pasta.glob("*.dem")], ["treino_3.dem"])
        self.assertEqual(self.ver()[1], ["treino_3.dem"])


if __name__ == "__main__":
    unittest.main()
