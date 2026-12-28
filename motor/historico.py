"""Histórico das partidas abertas e dos treinos, em historico.db (SQLite)."""
import gzip, json, re, sqlite3, time
from contextlib import closing
from motor import DADOS

BANCO = DADOS / "historico.db"
DATA = "%Y-%m-%d %H:%M"
_sem_ele = set()  # (demo, jogador) de quem não jogou a partida, para não abrir a análise de novo
COLUNAS = ("demo", "jogador", "data", "mapa", "kd", "adr", "hs", "kast", "kills", "rating", "dano_util", "venceu",
           "rating_tr", "rating_ct")


def resumir(partida):
    """Resumo curto para a lista: mapa, placar e [time, K, A, D] de cada jogador."""
    return {"mapa": partida["mapa"], "pontos": partida["pontos"],
            "jogadores": {x["sid"]: [x["time"], x["kills"], x["assist"], x["mortes"]] for x in partida["jogadores"]}}


def registrar(demo, data, partida, jogador):
    """Guarda a partida do jogador e devolve todas as dele, da mais antiga para a mais nova."""
    x = next(j for j in partida["jogadores"] if j["sid"] == jogador)
    meus, deles = partida["pontos"][x["time"]], partida["pontos"][1 - x["time"]]
    linha = {**x, "demo": demo, "jogador": jogador, "data": data, "mapa": partida["mapa"],
             "venceu": 1 if meus > deles else 0 if meus < deles else 0.5,
             "rating_tr": x["rating_lado"].get("2"), "rating_ct": x["rating_lado"].get("3")}
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        db.execute("create table if not exists partidas (demo text, jogador text, data text, mapa text,"
                   " kd real, adr real, hs real, kast real, primary key (demo, jogador))")
        existentes = {c[1] for c in db.execute("pragma table_info(partidas)")}
        for coluna in COLUNAS[8:]:
            if coluna not in existentes:
                db.execute(f"alter table partidas add column {coluna} real")
        db.execute(f"insert or replace into partidas ({','.join(COLUNAS)}) values ({','.join('?' * len(COLUNAS))})",
                   [linha[c] for c in COLUNAS])
    return listar(jogador)


def completar(analises, jogador):
    """Registra as partidas já analisadas que o usuário ainda não abriu. `analises`: [(id, data, pasta)]."""
    feitas = {h["demo"] for h in listar(jogador)}
    for ident, quando, pasta in analises:
        nome = re.split(r"[\\/]", ident)[-1]
        if nome in feitas or (nome, jogador) in _sem_ele:
            continue
        try:
            partida = json.loads(gzip.decompress((pasta / "partida.json.gz").read_bytes()))
        except OSError:
            continue  # apagada agora mesmo
        if any(j["sid"] == jogador for j in partida["jogadores"]):
            registrar(nome, time.strftime(DATA, time.localtime(quando)), partida, jogador)
        else:
            _sem_ele.add((nome, jogador))


def listar(jogador):
    """Todas as partidas guardadas do jogador, da mais antiga para a mais nova."""
    if not BANCO.exists():
        return []
    with closing(sqlite3.connect(BANCO, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        return [dict(l) for l in db.execute(f"select {','.join(COLUNAS)} from partidas where jogador=? order by data",
                                            (jogador,))]


# ---- treino: totais salvos pelo 5e_aimhub a cada sessão e medidas das gravações

def _treinos(db):
    db.execute("create table if not exists treino_sessoes (jogador text, sessao integer, quando real, dados text,"
               " primary key (jogador, sessao))")
    db.execute("create table if not exists treino_gravacoes (jogador text, arquivo text, quando real, dados text,"
               " primary key (jogador, arquivo))")
    # à parte das sessões, que são regravadas enquanto o mapa está aberto
    db.execute("create table if not exists treino_modos (jogador text, sessao integer, modo text, primary key (jogador, sessao))")


def guardar_treino(tabela, jogador, chave, quando, dados):
    """`tabela`: "sessoes" (chave = número da sessão) ou "gravacoes" (chave = nome do arquivo)."""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        db.execute(f"insert or replace into treino_{tabela} values (?,?,?,?)", (jogador, chave, quando, json.dumps(dados)))


def marcar_modo(jogador, sessao, modo):
    """Modo treinado na sessão; vazio desmarca."""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        if modo:
            db.execute("insert or replace into treino_modos values (?,?,?)", (jogador, sessao, modo))
        else:
            db.execute("delete from treino_modos where jogador=? and sessao=?", (jogador, sessao))


def modos(jogador):
    """{sessão: modo}"""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        return dict(db.execute("select sessao, modo from treino_modos where jogador=?", (jogador,)))


def treinos(tabela, jogador):
    """[(chave, quando, dados)] do mais antigo para o mais novo."""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        coluna = "sessao" if tabela == "sessoes" else "arquivo"
        return [(c, q, json.loads(d)) for c, q, d in db.execute(
            f"select {coluna}, quando, dados from treino_{tabela} where jogador=? order by quando", (jogador,))]
