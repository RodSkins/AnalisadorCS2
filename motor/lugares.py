"""Nome de cada lugar do mapa como os jogadores brasileiros falam. O jogo usa o mesmo nome para lugares diferentes, então a lista é por mapa.
Mirage, Inferno e Dust2 têm também áreas e nomes próprios do aplicativo (Forest, Xuxa, carro...), escolhidos pelo dono do projeto.
Fontes (12/2026): guias de mapa da MIBR (mibr.gg) e callouts em português do cs2util.com. Onde elas não cobrem, vale a tradução do nome do jogo."""
import gzip, json, math, re, threading
from functools import lru_cache
from motor import DADOS, RAIZ
from motor.posicoes import POSICOES
from motor.tarefas import _gravar, _ler_json

ARQUIVO = DADOS / "nomes_lugares.json"  # os que o jogador trocou: {mapa: {lugar: nome}}
AREAS = DADOS / "regioes.json"  # o chão que o jogador desenhou: {mapa: {lugar: [[coluna, linha, piso], ...]}}; os que ele criou são "meu_1", "meu_2"...
MAXIMO = 24
PASSO = 32  # lado de cada quadradinho do chão, na medida do jogo

GERAIS = {
    "BombsiteA": "bomb A", "BombsiteB": "bomb B", "CTSpawn": "base CT", "TSpawn": "base TR", "Middle": "meio", "Mid": "meio",
    "TopofMid": "topo do meio", "LowerMid": "baixo do meio", "SecondMid": "segundo meio", "Apartments": "apartamento",
    "PalaceInterior": "palácio", "PalaceAlley": "beco do palácio", "Connector": "ligação", "SnipersNest": "janelão",
    "Stairs": "escada", "Truck": "caminhão", "Shop": "mercado", "Ladder": "escada de mão", "BackAlley": "beco de trás",
    "TRamp": "rampa TR", "Ramp": "rampa", "Balcony": "varanda", "Library": "biblioteca", "Garage": "garagem", "Lobby": "lobby",
    "Outside": "lado de fora", "Tunnels": "túneis", "Vents": "duto", "Bridge": "ponte", "Ruins": "ruínas", "Alley": "beco",
    "SideEntrance": "entrada lateral", "SideHall": "corredor lateral", "MainHall": "corredor principal", "House": "casa",
    "TSideUpper": "lado TR de cima", "TSideLower": "lado TR de baixo", "CTSideUpper": "lado CT de cima", "BackofB": "fundo do B",
    "OutsideLong": "saída do fundo", "Street": "rua", "MidDoors": "portas do meio", "OutsideA": "fora do A", "Heaven": "céu",
    "Water": "água", "Tunnel": "túnel", "Kitchen": "cozinha", "Arch": "arco", "Scaffolding": "andaime", "Jungle": "jungle",
    "Fountain": "fonte", "Walkway": "passarela", "Restroom": "banheiro", "Playground": "parquinho", "Construction": "construção",
    "StorageRoom": "depósito", "Elevator": "elevador", "Entrance": "entrada", "TStairs": "escada TR",
    "BackofA": "fundo do A", "LowerPark": "parque de baixo", "UpperPark": "parque de cima", "Pipe": "cano", "SideAlley": "beco lateral", "UnderA": "embaixo do A",
    "ElectricalBox": "caixa de luz", "Dumpster": "lixeira", "TMain": "entrada TR", "APlatform": "plataforma do A", "BPlatform": "plataforma do B",
    "ARamp": "rampa do A", "BackDoor": "porta dos fundos", "Crane": "guindaste", "LadderBottom": "pé da escada", "LadderTop": "topo da escada",
    "TCorridorUp": "corredor TR de cima", "Upstairs": "andar de cima",
}
POR_MAPA = {
    "de_mirage": {"Catwalk": "L", "Apartments": "tapete", "TRamp": "caverna", "PalaceAlley": "caverna TR", "Underpass": "rato",
                  "Truck": "van", "Stairs": "cabecinha", "SideAlley": "meio falso", "BackAlley": "entrada do tapete", "House": "TV",
                  "Ladder": "Moscow", "UnderPalace": "areia", "Scaffolding": "em cima da areia", "TopofMid": "carroça", "Forest": "Forest",
                  "Chair": "cadeira", "Corner": "esquina", "Tetris": "tetris", "Sandwich": "sanduíche", "Firebox": "caixa de fogo",
                  "Ninja": "ninja", "Newba": "newba"},
    "de_inferno": {"Apartments": "tapete", "TRamp": "caverna", "SecondMid": "meio falso", "Pit": "areia", "Balcony": "varanda do tapete",
                   "Ruins": "igreja", "Underpass": "rato", "BackAlley": "beco do tapete", "Coffins": "caixão", "Headshot": "cabecinha",
                   "Xuxa": "Xuxa", "NIP": "NIP", "MidCT": "meio CT", "BellTower": "campanário"},
    "de_nuke": {"Outside": "fora", "Lobby": "miolo", "Mini": "terra", "Squeaky": "metal", "Hut": "casinha", "HutRoof": "em cima da casinha",
                "Trophy": "troféu", "Control": "controle", "Silo": "montanha", "Rafters": "passarela", "Catwalk": "cat", "Hell": "inferno",
                "Roof": "telhado", "Observation": "vidro", "Crane": "guindaste", "Vending": "máquinas", "LockerRoom": "vestiário"},
    "de_ancient": {"SideHall": "rosquinha", "MainHall": "fundo", "Outside": "rampa do fundo", "SideEntrance": "escuro", "Alley": "CT do B"},
    "de_anubis": {"OutsideLong": "fundo", "Ruins": "fundo TR", "Canal": "água", "TStairs": "escadão", "MidDoors": "porta do meio",
                  "PalaceInterior": "tumba", "Connector": "liga", "Main": "entrada do A", "BackofB": "fundo do bomb B", "SnipersNest": "B de cima", "Bricks": "tijolos",
                  "Water": "água do CT", "LowerTunnel": "túnel de baixo", "TunnelStairs": "escada do túnel"},
    "de_cache": {"AMain": "galpão", "BMain": "miolo", "BHalls": "vazio", "Checkers": "xadrez", "Highway": "rua", "Sandbags": "cimento",
                 "Boost": "lona", "MidRoof": "telhado", "Connector": "liga CT", "Truck": "Toyota", "Corner": "escanteio", "Quad": "tripla",
                 "ForkLift": "empilhadeira", "Rafters": "goteira", "Catwalk": "plataforma", "Cubby": "sem saída", "Toxic": "tóxico",
                 "Squeaky": "porta do A", "AStairs": "escada do A", "AHalls": "corredor do A", "LongA": "fundo do A", "CTLane": "corredor CT",
                 "TreeRoom": "sala da árvore", "ElectricalBox": "caixa de luz", "SunRoom": "sala do sol", "Bear": "urso"},
    "de_dust2": {"LongA": "fundo", "LongDoors": "portas do fundo", "OutsideLong": "fora do fundo", "Pit": "bunker", "Catwalk": "varanda",
                 "Car": "carro", "UpperTunnel": "escuro alto", "LowerTunnel": "escuro baixo", "OutsideTunnel": "fora do escuro",
                 "TunnelStairs": "escada do escuro", "BDoors": "porta do B", "Hole": "buraco", "ARamp": "rampa do A", "UnderA": "embaixo do A",
                 "Side": "canto do bunker"},
}


# Mapas com as áreas desenhadas para o aplicativo (em chao.json.gz): vale o chão em que o jogador estava, e não o nome que o jogo deu,
# que erra onde um lugar fica em cima do outro e não conhece estas áreas.
DO_CHAO = {"de_mirage", "de_inferno", "de_dust2"}


def _do_chao(mapa, pos, q):
    return _colunas(mapa)[q[:2]][q[2]][1] if q else min(POSICOES[mapa], key=lambda i: math.dist(POSICOES[mapa][i], pos))


def em(mapa, pos):
    """O lugar de `pos` quando não se tem o nome que o jogo deu."""
    return onde(mapa, _do_chao(mapa, pos, _piso(mapa, pos)), pos)


def onde(mapa, nome, pos):
    """O lugar de quem estava em `pos` e que o jogo chamou de `nome`. O que o jogador desenhou vale mais que tudo."""
    if not pos or None in pos:
        return nome
    minhas = areas().get(mapa, {})
    if not minhas and mapa not in DO_CHAO:
        return nome
    q = _piso(mapa, pos)
    if q in _donos.get(mapa, ()):
        return _donos[mapa][q]
    if mapa in DO_CHAO:
        nome = _do_chao(mapa, pos, q)
    if nome not in minhas:
        return nome
    if not q and not minhas[nome]:  # longe do chão, num lugar apagado
        q = _piso(mapa, POSICOES[mapa][nome])
    return _vizinho(mapa, q, nome) if q else nome  # a área mudou e este ponto saiu dela


def corrigir(partida):
    """Ajusta os lugares das mortes. É feito ao ler, para valer também nas partidas cuja demo já foi apagada."""
    for m in partida["mortes"]:
        m["lde"], m["lem"] = onde(partida["mapa"], m["lde"], m["pde"]), onde(partida["mapa"], m["lem"], m["pem"])
    return partida


# ---- o chão e as áreas desenhadas

@lru_cache(maxsize=1)
def _chaos():
    return json.loads(gzip.decompress((RAIZ / "mapas" / "chao.json.gz").read_bytes()))


@lru_cache(maxsize=None)
def _colunas(mapa):
    """{(coluna, linha): [(altura, lugar padrão) de cada piso, de baixo para cima]}"""
    saida, d = {}, _chaos()[mapa]
    for cx, cy, z, i in d["celulas"]:
        saida.setdefault((cx, cy), []).append((z, d["lugares"][i]))
    return saida


def _piso(mapa, pos):
    """O quadradinho (coluna, linha, piso) embaixo do pé; o mais perto, se ele estava em cima de algo fora do chão. None longe de tudo."""
    colunas, cx, cy = _colunas(mapa), int(pos[0] // PASSO), int(pos[1] // PASSO)
    perto = [(a * a + b * b, (cx + a, cy + b)) for a in range(-2, 3) for b in range(-2, 3) if (cx + a, cy + b) in colunas]
    if not perto:
        return None
    onde_ = min(perto)[1]
    i = max((i for i, (z, _) in enumerate(colunas[onde_]) if z <= pos[2] + 24), default=0)
    if pos[2] - colunas[onde_][i][0] > 72:  # mais alto que um pulo: está na beirada de um piso vizinho
        beirada = [(d, *q, k) for d, q in perto for k, (z, _) in enumerate(colunas[q]) if abs(z - pos[2]) <= 24]
        if beirada:
            return min(beirada)[1:]
    return (*onde_, i)


@lru_cache(maxsize=4096)
def _vizinho(mapa, q, menos):
    """O lugar mais perto de um piso, já com as áreas do jogador, que não seja `menos`."""
    colunas, minhas, donos = _colunas(mapa), areas().get(mapa, {}), _donos.get(mapa, {})
    z = colunas[q[:2]][q[2]][0]
    longe = {}
    for (cx, cy), pisos in colunas.items():
        for i, (altura, nome) in enumerate(pisos):
            nome = donos.get((cx, cy, i)) or (None if nome in minhas else nome)
            if nome and nome != menos:
                d = (cx - q[0]) ** 2 + (cy - q[1]) ** 2 + ((altura - z) / PASSO) ** 2
                if d < longe.get(nome, 1e9):
                    longe[nome] = d
    return min(longe, key=longe.get, default=menos)


def chao(mapa):
    return {"passo": PASSO, **_chaos()[mapa], "minhas": areas().get(mapa, {})}


_trava = threading.Lock()
_areas, _donos = None, {}


def _usar(novas):
    global _areas, _donos
    _donos = {m: {tuple(q): lugar_ for lugar_, l in a.items() for q in l} for m, a in novas.items()}
    _areas = novas
    _vizinho.cache_clear()


def areas():
    if _areas is None:
        _usar(_ler_json(AREAS, {}))
    return _areas


def _guardar_areas(mapa, minhas):
    novas = {m: a for m, a in {**areas(), mapa: minhas}.items() if a}
    _gravar(AREAS, json.dumps(novas, separators=(",", ":")))
    _usar(novas)


def _criado(onde_):
    return onde_.startswith("meu_")


def _ids(mapa):
    minhas = areas().get(mapa, {})
    return [*(i for i in POSICOES[mapa] if minhas.get(i) != []), *(i for i in minhas if _criado(i))]  # área vazia: apagado


def desenhar(mapa, onde_, nome, celulas):
    """Guarda a área de um lugar; sem `onde_`, cria um lugar novo. ValueError com o motivo se não puder."""
    if mapa not in POSICOES or (onde_ and onde_ not in _ids(mapa)):
        raise ValueError("Lugar desconhecido.")
    colunas = _colunas(mapa)
    novas = {(cx, cy, i) for cx, cy, i in celulas if type(cx) is type(cy) is type(i) is int and 0 <= i < len(colunas.get((cx, cy), ()))}
    if not novas or len(novas) != len(celulas):
        raise ValueError("Desenhe a região em cima do chão do mapa.")
    with _trava:
        minhas = areas().get(mapa, {})
        onde_ = onde_ or f"meu_{max((int(i[4:]) for i in minhas if _criado(i)), default=0) + 1}"
        nomes = _com_nome(mapa, onde_, nome)
        # o desenho mais novo fica com o chão que estava em outro
        apagados = {i: [] for i, l in minhas.items() if not l}
        minhas = {i: [q for q in l if tuple(q) not in novas] for i, l in minhas.items() if i != onde_}
        minhas = {**apagados, **{i: l for i, l in minhas.items() if l}}
        _guardar_areas(mapa, {**minhas, onde_: sorted(map(list, novas))})
        _guardar(mapa, {i: n for i, n in nomes.items() if not _criado(i) or i == onde_ or i in minhas})
    return onde_


def apagar(mapa, onde_):
    """Tira o lugar do mapa; o chão dele passa ao vizinho. Os que vêm no aplicativo podem voltar (`voltar_area`)."""
    if mapa not in POSICOES or onde_ not in _ids(mapa):
        raise ValueError("Lugar desconhecido.")
    if len(_ids(mapa)) == 1:
        raise ValueError("Deixe pelo menos um lugar no mapa.")
    with _trava:
        minhas = {i: l for i, l in areas().get(mapa, {}).items() if i != onde_}
        _guardar_areas(mapa, minhas if _criado(onde_) else {**minhas, onde_: []})
        if _criado(onde_):
            _guardar(mapa, {i: n for i, n in meus().get(mapa, {}).items() if i != onde_})


def voltar_area(mapa, onde_):
    """Volta à área padrão um lugar que vem no aplicativo, mudado ou apagado."""
    if onde_ not in POSICOES.get(mapa, ()):
        raise ValueError("Lugar desconhecido.")
    with _trava:
        _com_nome(mapa, onde_, lugar(onde_, mapa))  # outro lugar pode ter ficado com o nome dele
        _guardar_areas(mapa, {i: l for i, l in areas().get(mapa, {}).items() if i != onde_})


def apagados(mapa):
    return [{"id": i, "nome": lugar(i, mapa)} for i, l in areas().get(mapa, {}).items() if not l]


# ---- os nomes

_meus = None


def meus():
    global _meus
    if _meus is None:
        _meus = _ler_json(ARQUIVO, {})
    return _meus


def padrao(nome, mapa=""):
    return POR_MAPA.get(mapa, {}).get(nome) or GERAIS.get(nome) or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", nome)


def lugar(nome, mapa=""):
    return meus().get(mapa, {}).get(nome) or padrao(nome, mapa)


def todos():
    """O que a página usa: {mapa: {lugar: nome}}; '' vale para qualquer mapa."""
    return {"": GERAIS, **{m: {**POR_MAPA.get(m, {}), **meus().get(m, {})} for m in {*POR_MAPA, *meus()}}}


def _centro(mapa, celulas):
    x, y = (sum(q[i] for q in celulas) / len(celulas) for i in (0, 1))
    cx, cy, i = min(celulas, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
    return [cx * PASSO + PASSO // 2, cy * PASSO + PASSO // 2, _colunas(mapa)[cx, cy][i][0]]


def no_mapa(mapa):
    minhas = areas().get(mapa, {})
    return [{"id": o, "pos": _centro(mapa, minhas[o]) if o in minhas else POSICOES[mapa][o], "nome": lugar(o, mapa), "padrao": padrao(o, mapa),
             "desenhado": o in minhas, "criado": _criado(o)} for o in _ids(mapa)]


def _guardar(mapa, nomes):
    global _meus
    novos = {**meus(), mapa: nomes}
    novos = {m: n for m, n in novos.items() if n}
    _gravar(ARQUIVO, json.dumps(novos, ensure_ascii=False))
    _meus = novos


def _com_nome(mapa, onde_, nome):
    """Os nomes trocados deste mapa, já com `nome` em `onde_`."""
    nome = " ".join(nome.split())
    if len(nome) > MAXIMO:
        raise ValueError(f"Use até {MAXIMO} letras.")
    if nome and not re.fullmatch(r"[\w .,'/()+-]+", nome):
        raise ValueError("Use só letras, números e pontuação simples.")
    if not nome and _criado(onde_):
        raise ValueError("Dê um nome para a região.")
    nomes = {k: v for k, v in meus().get(mapa, {}).items() if k != onde_}
    novo = nome or padrao(onde_, mapa)
    # com nomes iguais, não daria para saber de qual lugar o aplicativo está falando
    if any(novo.casefold() == (nomes.get(o) or padrao(o, mapa)).casefold() for o in _ids(mapa) if o != onde_):
        raise ValueError(f'Já existe um lugar chamado "{novo}" neste mapa.')
    if novo != padrao(onde_, mapa):
        nomes[onde_] = novo
    return nomes


def renomear(mapa, onde_, nome):
    """Troca o nome de um lugar; vazio, ou igual ao padrão, volta ao padrão. ValueError com o motivo se não puder."""
    if mapa not in POSICOES or onde_ not in _ids(mapa):
        raise ValueError("Lugar desconhecido.")
    with _trava:
        _guardar(mapa, _com_nome(mapa, onde_, nome))


def restaurar(mapa):
    """Volta aos nomes padrão; os lugares que o jogador criou não têm um e ficam como estão."""
    with _trava:
        _guardar(mapa, {i: n for i, n in meus().get(mapa, {}).items() if _criado(i)})
