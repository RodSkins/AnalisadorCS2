import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from motor import conta, historico
from testes import falso
from testes.test_historico import EU, partida


class Tarefas:
    def jogador(self):
        return EU

    def analises(self):
        return []


class Conta(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.s = falso.subir()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)
        for alvo, nome, valor in ((conta, "URL", self.s.url), (conta, "CHAVE", "sb_publishable_x"), (conta, "configurada", lambda: True),
                                  (conta.Conta, "_acompanhar", lambda _: None), (historico, "BANCO", None), (conta, "ARQUIVO", None)):
            self.enterContext(patch.object(alvo, nome, valor))

    def pc(self, nome):
        """Troca de "computador": outro banco e outra sessão guardada."""
        historico.BANCO, conta.ARQUIVO = self.pasta / f"{nome}.db", self.pasta / f"{nome}.bin"
        return conta.Conta(Tarefas())

    def entrar(self, c, email="a@b.co", criar=False):
        c.entrar(email, "senha-boa1", criar)
        falso.ate(lambda: c.quando or c.erro)
        falso.ate(lambda: not c.copiando.locked())
        self.assertFalse(c.erro, c.texto)

    def test_dois_computadores(self):
        a = self.pc("a")
        for i in range(5):
            historico.registrar(f"{i}.dem", f"2026-01-0{i + 1} 10:00", partida(), EU)
        tudo = historico.exportar(EU)
        self.entrar(a, criar=True)
        self.assertEqual(len(self.s.registros), 5)
        b = self.pc("b")
        self.entrar(b)
        self.assertEqual(historico.exportar(EU), tudo)
        pedidos = self.s.pedidos
        b._copiar(so_novidade=True)
        self.assertEqual(self.s.pedidos, pedidos, "sem novidade, não usa a rede")

    def test_treino_apagado_some_no_outro_computador(self):
        a = self.pc("a")
        historico.guardar_treino("sessoes", EU, 1, 10.0, {"tiros": 5})
        historico.guardar_treino("gravacoes", EU, "treino_1.dem", 11.0, {"tiros": 5})
        self.entrar(a, criar=True)
        b = self.pc("b")
        self.entrar(b)
        self.assertEqual(historico.treinos("gravacoes", EU)[0][2], {"tiros": 5})
        historico.apagar_treino(EU, ["treino_1.dem"], 1)
        b._copiar()
        a = self.pc("a")
        self.entrar(a)
        self.assertEqual(historico.treinos("gravacoes", EU)[0][2], {})
        self.assertEqual(list(historico.sessoes_apagadas(EU)), [1])

    def test_outra_conta_nao_ve(self):
        a = self.pc("a")
        historico.registrar("a.dem", "2026-01-01 10:00", partida(), EU)
        self.entrar(a, criar=True)
        self.entrar(self.pc("b"), "outra@b.co", criar=True)
        self.assertEqual(historico.exportar(EU), {})

    def test_sessao(self):
        c = self.pc("a")
        self.entrar(c, criar=True)
        self.assertNotIn(b"renovar", conta.ARQUIVO.read_bytes())
        self.assertEqual(conta.Conta(Tarefas()).estado()["email"], "a@b.co")
        c.sessao["expira"] = 0
        self.s.renovar.clear()
        c._copiar()
        self.assertIn("expirou", c.texto)
        self.assertFalse(conta.ARQUIVO.exists())

    def test_sem_internet_tenta_de_novo(self):
        c = self.pc("a")
        self.entrar(c, criar=True)
        with patch.object(conta, "URL", "http://127.0.0.1:9"):
            c._copiar()
        self.assertTrue(c.erro)
        c._copiar(so_novidade=True)
        self.assertFalse(c.erro)

    def test_recusas(self):
        c = self.pc("a")
        for email, senha, criar in (("ab", "senha-boa1", False), ("a@b.co", "curta", True), ("a@b.co", "errada", False)):
            with self.assertRaises(conta.Falha):
                c.entrar(email, senha, criar)

    def test_chave_secreta(self):
        for chave, secreta in (("sb_secret_1", True), ("a.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.b", True), ("sb_publishable_1", False), ("a.eyJyb2xlIjoiYW5vbiJ9.b", False)):
            self.assertEqual(conta.chave_secreta(chave), secreta)
        self.assertFalse(conta.chave_secreta(conta.CHAVE))
