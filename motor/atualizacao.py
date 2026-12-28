"""Atualização do aplicativo instalado pela última release do GitHub."""
import hashlib, json, os, re, shutil, subprocess, threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from motor import DADOS, INSTALADO, VERSAO_APP

REPOSITORIO = "RodSkins/AnalisadorCS2"
ULTIMA = f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"
BAIXAR = f"https://github.com/{REPOSITORIO}/releases/download/"
PASTA = DADOS / "atualizacao"
MAXIMO = 600 * 2**20  # bytes; o instalador tem uns 110 MB


class Falha(Exception):
    """Problema já explicado em português para o usuário."""


def numero(versao):
    """"v1.10.0" -> (1, 10, 0), para comparar; None se não for uma versão."""
    achado = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", versao or "")
    return achado and tuple(map(int, achado.groups()))


def _abrir(url):
    return urlopen(Request(url, headers={"User-Agent": "AnalisadorCS2"}), timeout=30)


def consultar():
    """{"versao", "url", "tamanho", "sha256"} da última release, ou None se nada foi publicado."""
    try:
        with _abrir(ULTIMA) as r:
            release = json.load(r)
    except HTTPError as erro:
        if erro.code == 404:
            return None
        raise Falha("O GitHub pediu para esperar. Tente de novo mais tarde." if erro.code in (403, 429) else f"O GitHub respondeu com erro {erro.code}.")
    except (OSError, ValueError):
        raise Falha("Não consegui falar com o GitHub. Confira a internet.")
    versao = numero(release.get("tag_name"))
    if not versao:
        raise Falha("A última versão publicada tem um número que não entendo.")
    achada = {"versao": ".".join(map(str, versao)), "url": None, "tamanho": 0, "sha256": None}
    for a in release.get("assets", ()):
        soma = re.fullmatch(r"sha256:([0-9a-f]{64})", a.get("digest") or "")
        if re.fullmatch(r"Instalar.*\.exe", a["name"]) and a["browser_download_url"].startswith(BAIXAR) and soma:
            achada.update(url=a["browser_download_url"], tamanho=a["size"], sha256=soma[1])
    return achada


class Atualizacao:
    def __init__(self, tarefas, fechar_janela=None):
        self.tarefas, self.fechar_janela = tarefas, fechar_janela
        self.trava = threading.Lock()
        self.achada = None
        self.situacao, self.texto, self.erro, self.progresso = "", "", False, None
        if INSTALADO and fechar_janela:
            shutil.rmtree(PASTA, ignore_errors=True)  # o instalador da vez passada
            self.procurar(calado=True)

    def estado(self):
        nova = self.achada and numero(self.achada["versao"]) > numero(VERSAO_APP)
        return {"versao": VERSAO_APP, "instalado": INSTALADO, "nova": self.achada["versao"] if nova else None,
                "situacao": self.situacao, "texto": self.texto, "erro": self.erro, "progresso": self.progresso}

    def _iniciar(self, situacao, fazer):
        with self.trava:
            if self.situacao:
                return
            self.situacao, self.texto, self.erro, self.progresso = situacao, "", False, None

        def rodar():
            try:
                fazer()
            except Falha as erro:
                self.texto, self.erro = str(erro), True
            except Exception as erro:
                self.texto, self.erro = f"A atualização falhou: {erro}", True
            self.situacao, self.progresso = "", None
        threading.Thread(target=rodar, daemon=True).start()

    def procurar(self, calado=False):
        """`calado`: ao abrir, falta de internet não vira aviso."""
        def fazer():
            try:
                self.achada = consultar()
            except Falha:
                if calado:
                    return
                raise
            if not calado:
                self.texto = ("Nenhuma versão foi publicada ainda." if not self.achada else
                              "" if self.estado()["nova"] else "Você já está na versão mais nova.")
        self._iniciar("procurando", fazer)

    def atualizar(self):
        recusa = ("Esta cópia roda direto do código. O botão só atualiza o aplicativo instalado." if not (INSTALADO and self.fechar_janela) else
                  "Espere a busca na Steam terminar para atualizar." if self.tarefas.steam["ativa"] else "")
        if recusa:
            self.texto, self.erro = recusa, True  # a página relê o estado a toda hora: sem isto o aviso sumiria
            raise Falha(recusa)
        self._iniciar("baixando", self._instalar)

    def _instalar(self):
        self.achada = consultar()
        if not self.estado()["nova"]:
            self.texto = "Você já está na versão mais nova."
            return
        if not self.achada["url"]:
            raise Falha("A versão nova foi publicada sem o instalador. Tente mais tarde.")
        programa = self._baixar(self.achada)
        self.situacao = "instalando"
        # o instalador espera este processo terminar antes de trocar os arquivos e abre o aplicativo no fim (analisador.iss)
        subprocess.Popen([str(programa), "/SILENT", "/SP-", "/SUPPRESSMSGBOXES", "/NORESTART", f"/ESPERAR={os.getpid()}",
                          f"/LOG={DADOS / 'atualizacao.log'}"], cwd=PASTA, close_fds=True)
        self.fechar_janela()

    def _baixar(self, achada):
        """Baixa o instalador e só o aceita se for exatamente o arquivo que o GitHub diz ter."""
        PASTA.mkdir(exist_ok=True)
        destino = PASTA / f"Instalar-{achada['versao']}.exe"
        soma, feito = hashlib.sha256(), 0
        try:
            with _abrir(achada["url"]) as r, destino.open("wb") as f:
                while pedaco := r.read(2**18):
                    feito += len(pedaco)
                    if feito > MAXIMO:
                        raise Falha("O arquivo da versão nova é grande demais e não foi usado.")
                    f.write(pedaco)
                    soma.update(pedaco)
                    self.progresso = round(min(1, feito / (achada["tamanho"] or feito)), 3)
        except OSError as erro:
            raise Falha(f"O download parou no meio: {erro}")
        if soma.hexdigest() != achada["sha256"]:
            destino.unlink()
            raise Falha("O arquivo baixado veio diferente do publicado e não foi usado. Tente de novo.")
        return destino
