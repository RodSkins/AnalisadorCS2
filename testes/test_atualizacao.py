import hashlib, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from motor import atualizacao
from testes import falso


class Atualizacao(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.s = falso.subir()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)
        self.chamados, self.fechou = [], []
        for nome, valor in (("ULTIMA", self.s.url + "/latest"), ("BAIXAR", self.s.url + "/baixar/"), ("PASTA", self.pasta / "at"),
                            ("DADOS", self.pasta), ("INSTALADO", True), ("VERSAO_APP", "1.1.0")):
            self.enterContext(patch.object(atualizacao, nome, valor))
        self.enterContext(patch.object(atualizacao.subprocess, "Popen", lambda args, **_: self.chamados.append(args)))

    def publicar(self, versao, soma=None, url=None):
        self.s.arquivo = b"MZ" * 1000
        self.s.release = {"tag_name": versao, "assets": [{"name": "Instalar-X.exe", "size": 2000, "browser_download_url": url or self.s.url + "/baixar/i.exe",
                                                          "digest": "sha256:" + (soma or hashlib.sha256(self.s.arquivo).hexdigest())}]}

    def app(self):
        a = atualizacao.Atualizacao(SimpleNamespace(steam={"ativa": False}), lambda: self.fechou.append(1))
        falso.ate(lambda: not a.situacao)
        return a

    def atualizar(self, a):
        a.atualizar()
        falso.ate(lambda: not a.situacao)

    def test_baixa_e_instala(self):
        self.publicar("v1.10.0")
        a = self.app()
        self.assertEqual(a.estado()["nova"], "1.10.0")
        self.atualizar(a)
        self.assertFalse(a.erro, a.texto)
        self.assertEqual(Path(self.chamados[0][0]).read_bytes(), self.s.arquivo)
        self.assertEqual(self.fechou, [1])

    def test_arquivo_diferente_ou_de_outro_lugar(self):
        for extra in ({"soma": "0" * 64}, {"url": "https://exemplo.com/i.exe"}):
            self.publicar("v2.0.0", **extra)
            a = self.app()
            self.atualizar(a)
            self.assertTrue(a.erro)
        self.assertEqual(self.chamados + self.fechou, [])

    def test_recusa_continua_na_tela(self):
        self.publicar("v2.0.0")
        a = self.app()
        a.tarefas.steam["ativa"] = True
        with self.assertRaises(atualizacao.Falha):
            a.atualizar()
        self.assertIn("Steam", a.estado()["texto"])

    def test_nada_novo(self):
        for versao in ("v1.1.0", "v1.0.9"):
            self.publicar(versao)
            self.assertIsNone(self.app().estado()["nova"])
        self.s.codigo = 404
        a = self.app()
        a.procurar()
        falso.ate(lambda: not a.situacao)
        self.assertIn("Nenhuma versão", a.texto)
