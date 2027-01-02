"""Histórico das partidas abertas e dos treinos, em historico.db (SQLite)."""
import gzip, json, re, sqlite3, time
from contextlib import closing
from motor import DADOS

BANCO = DADOS / "historico.db"
DATA = "%Y-%m-%d %H:%M"
_sem_ele = set()  # (demo, jogador) de quem não jogou a partida, para não abrir a análise de novo
COLUNAS = ("demo", "jogador", "data", "mapa", "kd", "adr", "hs", "kast", "kills", "rating", "dano_util", "venceu",
           "rating_tr", "rating_ct")


def jogada_em(nome, data):
    """Hora do fim da partida. `data`, a do arquivo, pode ser só a do download; o número que a Valve põe no nome da
    demo traz o horário nos bits de cima (conferido em 10 demos). Sem esse número, vale a do arquivo."""
    achado = re.search(r"match730_(\d+)_", nome)
    fim = int(achado[1]) >> 31 if achado else 0
    return fim if 1.6e9 < fim < time.time() + 86400 else data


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
        _gravar_partida(db, linha)
    return listar(jogador)


def _colunas(db, tabela, novas):
    """Acrescenta a um banco de versão anterior as colunas que faltam."""
    def faltam():
        existentes = {c[1] for c in db.execute(f"pragma table_info({tabela})")}
        return [c for c in novas if c not in existentes]
    if not faltam():
        return
    if not db.in_transaction:
        db.execute("begin immediate")  # a página faz vários pedidos ao abrir: só um pode acrescentar
    for coluna in faltam():
        db.execute(f"alter table {tabela} add column {coluna} {novas[coluna]}")


def _partidas(db):
    db.execute("create table if not exists partidas (demo text, jogador text, data text, mapa text,"
               " kd real, adr real, hs real, kast real, primary key (demo, jogador))")
    _colunas(db, "partidas", {c: "real" for c in COLUNAS[8:]})


def _gravar_partida(db, linha):
    _partidas(db)
    db.execute(f"insert or replace into partidas ({','.join(COLUNAS)}) values ({','.join('?' * len(COLUNAS))})",
               [linha.get(c) for c in COLUNAS])


def completar(analises, jogador):
    """Registra as partidas já analisadas que o usuário ainda não abriu. `analises`: [(id, data, pasta)]."""
    feitas = {h["demo"]: h["data"] for h in listar(jogador)}
    # as registradas antes de o aplicativo saber a hora real ficaram com a do download
    certas = [(time.strftime(DATA, time.localtime(fim)), nome) for nome in feitas if (fim := jogada_em(nome, 0))]
    if erradas := [x for x in certas if feitas[x[1]] != x[0]]:
        with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
            db.executemany("update partidas set data=? where demo=?", erradas)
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


def listar(jogador, demos=None):
    """As partidas guardadas do jogador, da mais antiga para a mais nova; com `demos`, só as que têm esses nomes."""
    if not BANCO.exists():
        return []
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _partidas(db)  # o banco pode ter nascido por um treino, sem partida nenhuma
        db.row_factory = sqlite3.Row
        return [dict(l) for l in db.execute(f"select {','.join(COLUNAS)} from partidas where jogador=? order by data",
                                            (jogador,)) if demos is None or l["demo"] in demos]


# ---- treino: totais salvos pelo 5e_aimhub a cada sessão e medidas das gravações

def _treinos(db):
    db.execute("create table if not exists treino_sessoes (jogador text, sessao integer, quando real, dados text,"
               " primary key (jogador, sessao))")
    db.execute("create table if not exists treino_gravacoes (jogador text, arquivo text, quando real, dados text,"
               " primary key (jogador, arquivo))")
    # à parte das sessões, que são regravadas enquanto o mapa está aberto
    db.execute("create table if not exists treino_modos (jogador text, sessao integer, modo text, primary key (jogador, sessao))")
    _colunas(db, "treino_modos", {"quando": "real not null default 0"})  # a marcação mais nova vale (conta.py)


def guardar_treino(tabela, jogador, chave, quando, dados):
    """`tabela`: "sessoes" (chave = número da sessão) ou "gravacoes" (chave = nome do arquivo)."""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        if tabela == "gravacoes" and db.execute("select 1 from treino_gravacoes where jogador=? and arquivo=? and dados='{}' and quando>=?",
                                                (jogador, chave, quando)).fetchone():
            return  # o jogador apagou esta gravação: reler o arquivo não a traz de volta
        db.execute(f"insert or replace into treino_{tabela} values (?,?,?,?)", (jogador, chave, quando, json.dumps(dados)))


APAGADO = "(apagado)"  # no lugar do modo da sessão


def apagar_treino(jogador, arquivos=(), sessao=None):
    """Tira treinos da tela. A gravação perde os números e fica só o nome, para não voltar da nuvem nem de uma releitura.
    A sessão é só marcada: a cópia dos totais dela ainda é a base da conta da sessão seguinte."""
    for arquivo in arquivos:
        guardar_treino("gravacoes", jogador, arquivo, time.time(), {})
    if sessao is not None:
        marcar_modo(jogador, sessao, APAGADO)


def marcar_modo(jogador, sessao, modo):
    """Modo treinado na sessão; vazio desmarca."""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        # desmarcar guarda o vazio, senão a marcação antiga voltaria da nuvem
        db.execute("insert or replace into treino_modos values (?,?,?,?)", (jogador, sessao, modo, time.time()))


def sessoes_apagadas(jogador):
    """{sessão: quando foi apagada}"""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        return dict(db.execute("select sessao, quando from treino_modos where jogador=? and modo=?", (jogador, APAGADO)))


def modos(jogador):
    """{sessão: modo}"""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        return dict(db.execute("select sessao, modo from treino_modos where jogador=? and modo not in ('', ?)", (jogador, APAGADO)))


def treinos(tabela, jogador):
    """[(chave, quando, dados)] do mais antigo para o mais novo."""
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        coluna = "sessao" if tabela == "sessoes" else "arquivo"
        return [(c, q, json.loads(d)) for c, q, d in db.execute(
            f"select {coluna}, quando, dados from treino_{tabela} where jogador=? order by quando", (jogador,))]


# ---- cópia na nuvem (motor/conta.py): {(tipo, chave): dados}

LIMITE = 18000  # a nuvem recusa registro com mais de 20 mil caracteres (nuvem/supabase.sql)


def caber(dados):
    """Num treino com muitos modos e armas, a cópia vai sem a separação por arma de onde houve menos tiros."""
    if len(json.dumps(dados)) <= LIMITE:
        return dados
    dados = json.loads(json.dumps(dados))
    lugares = [y for m in dados.get("modos", []) for y in (m, *m.get("exercicios", []))]
    for y in [*sorted(lugares, key=lambda y: y["tiros"]), dados]:
        y["por_arma"] = []
        if len(json.dumps(dados)) <= LIMITE:
            break
    return dados


def exportar(jogador):
    tudo = {("partida", h["demo"]): {c: h[c] for c in COLUNAS if c not in ("demo", "jogador")} for h in listar(jogador)}
    for tipo, tabela in (("sessao", "sessoes"), ("gravacao", "gravacoes")):
        tudo.update({(tipo, str(c)): {"quando": q, "dados": caber(d)} for c, q, d in treinos(tabela, jogador)})
    with closing(sqlite3.connect(BANCO, timeout=10)) as db:
        for sessao, modo, quando in db.execute("select sessao, modo, quando from treino_modos where jogador=?", (jogador,)):
            tudo["modo", str(sessao)] = {"quando": quando, "modo": modo}
    return tudo


def importar(jogador, registros):
    with closing(sqlite3.connect(BANCO, timeout=10)) as db, db:
        _treinos(db)
        for (tipo, chave), d in registros.items():
            if tipo == "partida":
                _gravar_partida(db, {**d, "demo": chave, "jogador": jogador})
            elif tipo == "sessao":
                db.execute("insert or replace into treino_sessoes values (?,?,?,?)", (jogador, int(chave), d["quando"], json.dumps(d["dados"])))
            elif tipo == "gravacao":
                db.execute("insert or replace into treino_gravacoes values (?,?,?,?)", (jogador, chave, d["quando"], json.dumps(d["dados"])))
            elif tipo == "modo":
                db.execute("insert or replace into treino_modos values (?,?,?,?)", (jogador, int(chave), d["modo"], d["quando"]))
