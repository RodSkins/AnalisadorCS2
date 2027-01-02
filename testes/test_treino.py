"""Modos do 5e_aimhub numa gravação: python -m unittest discover -s testes -t ."""
import json, os, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch

from motor import gravador, historico, perfil, tarefas, treino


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

    def test_segundo_tiro_com_o_bot_ja_morto_nao_conta(self):
        # três toques de dois tiros: a 1ª bala mata; a 1ª erra e a 2ª mata; as duas erram
        tiros = [(t, "ak47") for t in (100, 106, 200, 206, 300, 306)]
        eventos = [(100, "player_death", {"userid": 10}), (119, "player_spawn", {"userid": 10}), (206, "player_death", {"userid": 10}),
                   (225, "player_spawn", {"userid": 10})]
        vazios, surgiu = treino.sem_bots(eventos, 0)
        self.assertEqual((vazios, surgiu), ([(100, 119), (206, 225)], [119, 225]))
        mortes = [(t, {"weapon": "ak47", "headshot": True, "distance": 15}) for t in (100, 206)]
        d = treino.medir(tiros, {100: 1, 206: 1}, mortes, {}, {}, set(), {106})
        self.assertEqual((d["tiros"], d["sobra"], d["acerto"], d["por_kill"], d["toques"]), (6, 1, 40., 2.5, [3, 2, 1, 1]))
        self.assertEqual(d["balas"], [["1ª bala", 3, 33.3], ["2ª e 3ª", 2, 50.]])
        self.assertEqual(d["armas"], [["ak47", 6, 40., 2, 100., 2.5]])

    def test_com_dois_bots_um_sempre_continua_vivo(self):
        eventos = [(t + x, n, {"userid": b}) for b, t in ((10, 0), (11, 50)) for x, n in ((100, "player_death"), (119, "player_spawn"))]
        self.assertEqual(treino.sem_bots(sorted(eventos, key=lambda e: e[0]), 0), ([], []))

    def test_tempo_de_resposta(self):
        # a cada 200 ticks o bot surge; o mouse sai 12 ticks depois, o tiro vem com 48 e a kill, com 64
        mira = {t: (max(0, min(t % 200 - 111, 20)) * 1., 0.) for t in range(2200)}
        kills = [(100 + 200 * i, 164 + 200 * i) for i in range(10)]
        r = treino.resposta(kills, [a + 48 for a, _ in kills], mira)
        self.assertEqual((r["q"], r["mouse"], r["tiro"], r["kill"], r["lento"]), (10, 188, 750, 1000, 1000))
        self.assertEqual(r["giros"], [["Médio, 10 a 30°", 10, 1000]])
        # com o mouse já andando quando o bot surge, só a reação fica de fora
        self.assertIsNone(treino.resposta(kills, [a + 48 for a, _ in kills], {t: (t * 1. % 360, 0.) for t in range(2200)})["mouse"])
        self.assertIsNone(treino.resposta(kills[:9], [148], mira))

    def treinar(self, acerta, espera=lambda m: 60, minutos=12, modo=lambda m: "Aquecimento"):
        """Um tiro por kill possível: `acerta(minuto, i)` diz se pegou e `espera(minuto)`, os ticks até o próximo."""
        t, i, tiros, danos, mortes, modos = 0, 0, [], {}, [], {}
        while t < minutos * 3840:
            m = t / 3840
            tiros.append((t, "AK-47"))
            modos[t] = modo(m)
            if acerta(m, i):
                danos[t] = 1
                mortes.append((t, {}))
            t, i = t + espera(m) + i % 5, i + 1
        return treino.mudanca(tiros, danos, mortes, modos, {})

    def test_aqueceu(self):
        r = self.treinar(lambda m, i: i % 5 < (2 if m < 3 else 4))
        self.assertEqual(([round(v, -1) if k != "minuto" else v for k, v in r["aqueceu"]["acerto"].items()], r["caiu"]), ([3, 40, 80], None))
        self.assertLess(r["trechos"][0][1], r["trechos"][-1][1])

    def test_aqueceu_so_na_rapidez(self):
        r = self.treinar(lambda m, i: i % 5 < 4, lambda m: 90 if m < 3 else 60)
        self.assertEqual(({k: v["minuto"] for k, v in r["aqueceu"].items()}), {"tempo": 3})

    def test_cada_medida_tem_o_seu_minuto(self):
        r = self.treinar(lambda m, i: i % 5 < (2 if m < 2 else 4), lambda m: 90 if m < 5 else 50, minutos=16)
        self.assertEqual({k: v["minuto"] for k, v in r["aqueceu"].items()}, {"acerto": 2, "tempo": 5})

    def test_caiu_no_fim(self):
        r = self.treinar(lambda m, i: i % 5 < (4 if m < 8 else 2))
        self.assertEqual((r["aqueceu"], r["caiu"]["acerto"]["minuto"]), (None, 8))

    def test_treino_parelho_nao_aqueceu(self):
        r = self.treinar(lambda m, i: i % 5 < 4)
        self.assertEqual((r["aqueceu"], r["caiu"]), (None, None))

    def test_trocar_de_modo_nao_e_aquecer(self):
        r = self.treinar(lambda m, i: i % 5 < (2 if m < 4 else 4), modo=lambda m: "Peek" if m < 4 else "Aquecimento")
        self.assertEqual((r["aqueceu"], r["caiu"]), (None, None))

    def test_atirar_mais_rapido_errando_mais_nao_e_aquecer(self):
        r = self.treinar(lambda m, i: i % 5 < (4 if m < 3 else 2), lambda m: 200 if m < 3 else 40)
        self.assertIsNone(r["aqueceu"])

    def test_treino_curto_nao_responde(self):
        self.assertIsNone(self.treinar(lambda m, i: True, minutos=4))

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

    def test_gravacao_automatica_ganha_nome_com_data(self):
        f = self.pasta / tarefas.TREINO_AUTO
        with patch.object(tarefas.Tarefas, "__init__", lambda s: None):
            t = tarefas.Tarefas()
        t.pasta = self.pasta
        f.write_bytes(b"x")
        self.assertEqual((t.treinos(), f.exists()), ([], True))  # mexida agora: ainda está gravando
        os.utime(f, (time.time() - 60,) * 2)
        [(nova, _)] = t.treinos()
        self.assertRegex(nova.name, r"^treino_\d{4}-\d\d-\d\d_\d\dh\d\d\.dem$")
        self.assertFalse(f.exists())
        self.assertEqual([d for d, _ in t.treinos()], [nova])

    def test_gravacao_que_parou_antes_do_fim(self):
        for i, (aberta, durou) in {4: (114, 51), 5: (109, 109), 6: (150, 40)}.items():
            historico.guardar_treino("gravacoes", self.EU, f"treino_{i}.dem", 100. * i, {"tiros": 9, "aberta": aberta, "duracao": durou})
        # a 6 "começou" antes de a 5 acabar: a data de criação veio do arquivo anterior
        self.assertEqual([g["cortada"] for g in perfil.treino(self.EU)["gravacoes"]], [False, False, True, False, False])


    def test_descarta_so_gravacao_automatica_curta(self):
        nomes = {"treino_2026-12-31_19h39.dem": 1, "treino_2026-12-31_19h50.dem": 179, "treino_2026-12-31_20h00.dem": 180, "treino_05.dem": 60}
        for i, (nome, durou) in enumerate(nomes.items()):
            (self.pasta / nome).write_bytes(b"x")
            os.utime(self.pasta / nome, (100, 100))
            historico.guardar_treino("gravacoes", self.EU, nome, 1000. + i, {"tiros": 9, "duracao": durou})
        with patch.object(tarefas.Tarefas, "__init__", lambda s: None), patch.object(tarefas.Tarefas, "jogador", staticmethod(lambda: self.EU)):
            t = tarefas.Tarefas()
            t.pasta, t.trava, t.lendo, t.fila, t.avulsa, t.resumos = self.pasta, tarefas.threading.RLock(), None, [], None, {}
            t.guardadas, t.descartados = lambda: [], []
            t._descartar_curtos()
            t._descartar_curtos()  # a segunda vez não acha mais nada
        self.assertEqual(sorted(f.name for f in self.pasta.glob("*.dem")), ["treino_05.dem", "treino_2026-12-31_20h00.dem"])
        self.assertEqual([d["quando"] for d in t.descartados], [1000., 1001.])
        self.assertEqual(self.ver()[1], ["treino_2.dem", "treino_3.dem", "treino_2026-12-31_20h00.dem", "treino_05.dem"])

    def test_sessao_curta_nao_conta(self):
        historico.guardar_treino("sessoes", self.EU, 4, 400., {"minutos": 62, "tiros": 700, "kills": 350, "acertos": 350, "armas": {"ak47": 700}, "sem_dispersao": False})
        self.assertEqual([s for s, _ in self.ver()[0]], [1, 2, 3])


class Gravador(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.csgo = Path(pasta.name)
        (self.csgo / "cfg").mkdir()

    def test_liga_e_desliga(self):
        cfg = gravador.pasta_cfg(self.csgo / "replays")
        self.assertFalse(gravador.ligado(cfg))
        gravador.ligar(cfg)
        self.assertTrue(gravador.ligado(cfg))
        gravador.desligar(cfg)
        self.assertEqual([f for f in cfg.rglob("*") if f.is_file()], [])
        self.assertIsNone(gravador.pasta_cfg(self.csgo / "outra"))

    def test_aviso_quando_a_gravacao_para(self):
        cfg, arq, outro = self.csgo / "cfg", self.csgo / "treino_auto.dem", self.csgo / "replays/treino_auto.dem"
        gravador.ligar(cfg)
        v, aviso = gravador.Vigia(), lambda: (cfg / gravador.AVISO).read_text(encoding="utf-8")
        olhar = lambda agora: v.olhar(cfg, [arq, outro], agora)
        self.assertEqual((olhar(0), aviso()), (gravador.PARAR,) * 2)
        with open(arq, "wb", buffering=0) as jogo:
            jogo.write(b"x")
            self.assertEqual((olhar(4), aviso()), (gravador.SEGUIR,) * 2)
            self.assertEqual(olhar(43), gravador.SEGUIR)
            jogo.write(b"x")  # cresceu: a conta recomeça
            self.assertEqual((olhar(47), olhar(86)), (gravador.SEGUIR,) * 2)
            self.assertEqual((olhar(87), aviso()), (gravador.PAROU,) * 2)
        self.assertEqual((olhar(91), aviso()), (gravador.PARAR,) * 2)  # saiu do mapa: nada pode ir para o chat de outra partida
        self.assertTrue(aviso().startswith(gravador.MARCA))

    def test_versao_antiga_com_dois_arquivos_continua_ligada(self):
        cfg = self.csgo / "cfg"
        gravador.ligar(cfg)
        (cfg / gravador.AVISO).unlink(); (cfg / "analisador_vigia.cfg").unlink()
        self.assertTrue(gravador.ligado(cfg))

    def test_nao_mexe_no_arquivo_do_jogador(self):
        cfg = self.csgo / "cfg"
        (cfg / "maps").mkdir()
        dele = cfg / "maps/5e_aimhub.cfg"
        dele.write_text("bot_kick")
        self.assertRaises(ValueError, gravador.ligar, cfg)
        gravador.desligar(cfg)
        self.assertEqual((dele.read_text(), len([f for f in cfg.rglob("*.cfg")])), ("bot_kick", 1))


if __name__ == "__main__":
    unittest.main()
