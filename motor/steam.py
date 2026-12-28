"""Busca as últimas partidas na Steam aberta neste computador e baixa as demos que faltam.

A Valve só informa o endereço da demo pelo Game Coordinator do CS2. Quem conversa com ele é o
boiler-writter (o mesmo programa usado pelo CS Demo Manager), que aproveita a Steam já logada:
não pede senha nem chave. Não funciona com o CS2 aberto, porque a Steam só aceita uma conexão.
"""
import bz2, hashlib, io, os, re, subprocess, tempfile, zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from motor import DADOS

VERSAO = "1.7.0"
PACOTE = f"https://github.com/akiver/boiler-writter/releases/download/v{VERSAO}/boiler-writter-win-{VERSAO}.zip"
# o programa só é usado se for exatamente o arquivo conferido
SHA256 = "eda6ce361215c4c0427332e55811ffd621755b264ae7df0f5385ef5916331141"
PASTA = DADOS / "ferramentas" / f"boiler-writter-{VERSAO}"
ENDERECO = re.compile(r"http://replay\d{1,4}\.valve\.net/730/(\d+)_(\d+)\.dem\.bz2")
NOME = re.compile(r"match730_(\d+)_(\d+)_\d+")
FALHAS = {
    3: "Não consegui falar com a Steam. Tente de novo em instantes.",
    4: "A Steam não respondeu. Se o CS2 estiver aberto, feche o jogo e tente de novo.",
    5: "A Steam precisa ser reiniciada.",
    6: "Abra a Steam e entre na sua conta para buscar as partidas.",
    7: "A Steam está em modo offline. Entre na sua conta para buscar as partidas.",
    8: "A Steam não tem partidas recentes nesta conta.",
}


class Falha(Exception):
    """Problema já explicado em português para o usuário."""


def _programa():
    """Baixa e confere o boiler-writter na primeira vez."""
    exe = next(PASTA.rglob("boiler-writter.exe"), None)
    if exe:
        return exe
    try:
        with urlopen(PACOTE, timeout=60) as r:
            dados = r.read()
    except OSError as erro:
        raise Falha(f"Não consegui baixar o programa que conversa com a Steam: {erro}")
    if hashlib.sha256(dados).hexdigest() != SHA256:
        raise Falha("O programa que conversa com a Steam veio diferente do esperado e não foi usado.")
    PASTA.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PASTA.parent) as parte:
        zipfile.ZipFile(io.BytesIO(dados)).extractall(Path(parte) / "x")
        os.rename(Path(parte) / "x", PASTA)
    return next(PASTA.rglob("boiler-writter.exe"))


# ---- leitura mínima de protobuf: a resposta é um CMsgGCCStrike15_v2_MatchList

def _varint(b, i):
    valor = desloca = 0
    while True:
        x = b[i]
        i += 1
        valor |= (x & 127) << desloca
        desloca += 7
        if x < 128:
            return valor, i


def _campos(b):
    """{número do campo: [valores]}."""
    saida, i = {}, 0
    while i < len(b):
        chave, i = _varint(b, i)
        tipo = chave & 7
        if tipo == 0:
            v, i = _varint(b, i)
        else:
            if tipo == 2:
                tam, i = _varint(b, i)
            elif tipo in (1, 5):
                tam = 8 if tipo == 1 else 4
            else:
                raise ValueError("resposta da Steam em formato desconhecido")
            v = b[i:i + tam]
            i += tam
        saida.setdefault(chave >> 3, []).append(v)
    return saida


def ler_lista(dados):
    """[{url, arquivo, data}] das partidas de uma MatchList, da mais nova para a mais antiga."""
    partidas = []
    for bruto in _campos(dados).get(4, []):
        partida = _campos(bruto)
        servidor = _campos(partida.get(3, [b""])[0])
        final = _campos((partida.get(5) or partida.get(4) or [b""])[-1])
        host, ficha = servidor.get(1, [0])[0], servidor.get(2, [0])[0]
        url = final.get(3, [b""])[0].decode("ascii", "replace")
        achado = ENDERECO.fullmatch(url)
        if achado:
            reserva, ficha = int(achado[1]), int(achado[2])
        else:
            # sem o endereço pronto, ele é montado com os mesmos números
            reserva = final.get(1, [0])[0]
            url = f"http://replay{host}.valve.net/730/{reserva:021d}_{ficha:010d}.dem.bz2"
            if not (reserva and host and ENDERECO.fullmatch(url)):
                continue
        # mesmo nome que o CS2 usa, para o jogo também reconhecer a demo
        partidas.append({"url": url, "arquivo": f"match730_{reserva:021d}_{ficha:010d}_{host}.dem",
                         "data": partida.get(2, [0])[0]})
    return sorted(partidas, key=lambda p: -p["data"])


def cs2_aberto():
    saida = subprocess.run(["tasklist", "/FI", "IMAGENAME eq cs2.exe", "/NH"], capture_output=True, stdin=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW).stdout
    return b"cs2.exe" in saida.lower()


def recentes():
    # para a Steam, o boiler-writter se apresenta como o próprio CS2: não pode rodar junto com o jogo
    if cs2_aberto():
        raise Falha("Feche o CS2 para buscar as partidas.")
    exe = _programa()
    with tempfile.TemporaryDirectory() as pasta:
        saida = Path(pasta) / "partidas.bin"
        try:
            codigo = subprocess.run([str(exe), str(saida)], cwd=exe.parent, timeout=60, stdin=subprocess.DEVNULL,
                                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW).returncode
        except subprocess.TimeoutExpired:
            raise Falha("A Steam demorou demais para responder.")
        if codigo:
            raise Falha(FALHAS.get(codigo, f"A busca na Steam falhou (código {codigo})."))
        return ler_lista(saida.read_bytes())


def faltando(partidas, pasta, dispensadas=()):
    """As que ainda não estão na pasta (o CS2 pode ter salvo com outro final no nome) nem foram apagadas no app."""
    nomes = [*(a.name for a in Path(pasta).glob("match730_*.dem")), *dispensadas]
    tenho = {m.groups() for m in map(NOME.match, nomes) if m}
    return [p for p in partidas if NOME.match(p["arquivo"]).groups() not in tenho]


class _Contador:
    """Repassa a leitura e avisa quanto já chegou."""

    def __init__(self, origem, total, avisar):
        self.origem, self.total, self.avisar, self.lido = origem, total, avisar, 0

    def read(self, n=-1):
        dados = self.origem.read(n)
        self.lido += len(dados)
        if self.total:
            self.avisar(self.lido / self.total)
        return dados


def baixar(partida, pasta, avisar=lambda fracao: None):
    """Baixa e descompacta uma demo. Devolve o caminho, ou None se ela já expirou na Valve."""
    destino = Path(pasta) / partida["arquivo"]
    parte = destino.with_suffix(".parte")
    try:
        with urlopen(partida["url"], timeout=30) as r, open(parte, "wb") as f:
            origem = bz2.BZ2File(_Contador(r, int(r.headers.get("Content-Length") or 0), avisar))
            bloco = origem.read(1 << 20)
            if not bloco.startswith(b"PBDEMS2"):
                raise Falha("O arquivo recebido da Valve não é uma demo do CS2.")
            while bloco:
                f.write(bloco)
                bloco = origem.read(1 << 20)
        # a data do arquivo é a da partida: é ela que ordena a lista
        if partida["data"]:
            os.utime(parte, (partida["data"], partida["data"]))
        os.replace(parte, destino)
        return destino
    except HTTPError as erro:
        if erro.code in (403, 404):
            return None
        raise Falha(f"A Valve recusou o download da demo (erro {erro.code}).")
    except (OSError, EOFError) as erro:
        raise Falha(f"O download da demo falhou: {erro}")
    finally:
        parte.unlink(missing_ok=True)
