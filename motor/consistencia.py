"""Por que o jogador vai bem numa partida e mal na outra: quanto o rating oscila e o que acompanha essa oscilação.

Com poucas partidas é fácil achar coincidência. Por isso só entra a causa que acompanha tanto o rating quanto os kills por round,
no sentido esperado e com força que raramente sai por acaso; e a oscilação é comparada com a que a sorte dos rounds já produz sozinha.
"""
import statistics

from motor import dicas

MINIMO = 8  # partidas
# chave: (nome, unidade, casas, se maior é melhor, o que quer dizer, o que fazer, para onde o botão leva)
CAUSAS = {
    "parado": ("Parar antes de atirar de rifle", "%", 0, True, "Nas partidas ruins, você atira mais vezes ainda andando, e a bala não vai para onde você mirou.",
               "Antes de jogar, aqueça com counter-strafe: corra, toque na tecla oposta e só atire depois de parar.", "treino:Aquecimento/Counter-strafe"),
    "vingadas": ("Mortes que um companheiro vingou", "%", 0, True, "Nas partidas ruins, você morre onde ninguém consegue vingar.",
                 "Quando o jogo começar mal, pare de ir sozinho: jogue perto de um companheiro até se acertar.", "raiox:2"),
    "primeira": ("Ser a primeira morte do round", "%", 0, False, "Nas partidas ruins, você deixa o time com um a menos logo no começo do round.",
                 "Se morrer primeiro em dois rounds seguidos, deixe outro companheiro abrir o próximo.", "raiox:2"),
    "cedo": ("Morrer no começo do round", "%", 0, False, "Nas partidas ruins, você disputa cedo demais.",
             "Quando o jogo começar mal, segure a posição e espere o adversário vir ou o time chegar.", "raiox:2"),
    "gratis": ("Mortes de graça", "%", 0, False, "Nas partidas ruins, você morre mais vezes sozinho, recarregando ou com granada na mão.",
               "Antes de avançar, confira: arma na mão, pente cheio e companheiro por perto.", "raiox:2"),
    "ajuste": ("Correção da mira antes do tiro", "°", 1, False, "Nas partidas ruins, sua mira começa mais longe do adversário.",
               "Antes de sair da cobertura, leve a mira para onde a cabeça vai aparecer.", "treino:Peek"),
    "granadas": ("Dano de granada por round", "", 1, True, "Nas partidas ruins, suas granadas quase não machucam.",
                 "Jogue a HE e o molotov onde o time viu alguém, e não só no começo do round.", "raiox:3"),
    "seguidas": ("Partidas já jogadas na sessão", "", 1, False, "Suas partidas piores são as do fim da sessão.",
                 "Pare ou descanse quando o rating começar a cair de uma partida para a outra.", "raiox:4"),
}

RIFLES = {"ak47", "m4a1", "m4a1_silencer", "galilar", "famas", "aug", "sg556"}  # pistola e submetralhadora se usam andando: misturadas, enganam
COMECO = 4           # rounds do começo da partida
AQUECEU = 3 * 3600   # treino até este tempo antes da partida conta como aquecimento
AQUECER = ("Faça uns 10 minutos de counter-strafe antes da primeira partida do dia. Nos primeiros rounds, só atire depois de parar.", "treino:Aquecimento/Counter-strafe")
# momento em que o jogador para menos antes de atirar: (título, o que fazer, para onde o botão leva)
MOMENTOS = {
    "comeco": ("Você começa o jogo frio", *AQUECER),
    "perdendo": ("Você para menos quando está perdendo", "É sinal de pressa. Entre os rounds, respire e combine a jogada com o time antes de sair.", "raiox:4"),
    "morreu": ("Você para menos depois de morrer", "É sinal de pressa. No round seguinte, espere o adversário vir em vez de ir atrás dele.", "raiox:4"),
    "ganhando": ("Você relaxa quando está ganhando", "Com vantagem no placar, jogue igual ao começo: pare, mire e só então atire.", "treino:Aquecimento/Counter-strafe"),
    "viveu": ("Você relaxa depois de um round bom", "Depois de sobreviver, jogue o round seguinte com a mesma calma: pare, mire e só então atire.", "treino:Aquecimento/Counter-strafe"),
}


def _postos(valores):
    """Posição de cada valor na ordem; empatados dividem a posição."""
    ordem = sorted(valores)
    return [ordem.index(v) + (ordem.count(v) - 1) / 2 for v in valores]


def _acompanha(a, b):
    """De -1 a 1: o quanto um sobe quando o outro sobe, pela ordem, para uma partida fora da curva não decidir sozinha."""
    return statistics.correlation(_postos(a), _postos(b)) if len(set(a)) > 1 and len(set(b)) > 1 else 0


def _dos_duelos(m, por_round):
    """(round, se o primeiro tiro saiu parado, saldo de rounds antes dele, se morreu no anterior) de cada duelo de rifle."""
    saldo = [0]
    for r in por_round:
        saldo.append(saldo[-1] + (1 if r["venceu"] else -1))
    return [(d[0], d[2] <= d[3], saldo[d[0]], d[0] > 0 and bool(por_round[d[0] - 1]["d"])) for d in m["eu"]["duelos"] or () if d[4] in RIFLES]


def _da_partida(pasta, m, sid, treinos=()):
    x = next(j for j in dicas._abrir(pasta)["jogadores"] if j["sid"] == sid)
    mortes, rounds, mira = m["eu"]["mortes"], x["rounds"], x["mira"] or {}

    def parte(chave):
        return 100 * sum(bool(d[chave]) for d in mortes) / len(mortes) if len(mortes) >= 5 else None
    firme = (mira.get("tiros") or 0) >= 15
    impactos = [r["impacto"] for r in x["por_round"]]
    inicio = m["data"] - 60 * m["minutos"]
    return {"data": m["data"], "duelos": _dos_duelos(m, x["por_round"]), "abriu": m["ordem"] == 1, "treinou": any(0 <= inicio - t <= AQUECEU for t in treinos), "mapa": m["mapa"], "rating": x["rating"], "kills": x["kills"] / rounds,
            "tr": x["rating_lado"].get("2"), "ct": x["rating_lado"].get("3"), "impacto": statistics.fmean(impactos),
            # o quanto a média da partida variaria só por sortear rounds como os dela
            "acaso": statistics.variance(impactos) / len(impactos),
            "causas": {"parado": mira.get("parado") if firme else None, "ajuste": mira.get("angulo") if firme else None,
                       "vingadas": parte("trocada"), "cedo": parte("cedo"), "gratis": parte("motivos"),
                       "primeira": 100 * x["abertura_perdida"] / rounds, "granadas": x["dano_util"] / rounds, "seguidas": m["ordem"] - 1}}


def _metades(pares):
    """Médias do valor nas partidas de rating mais alto e nas de mais baixo. Em número ímpar, a do meio fica fora."""
    ordem, n = [v for v, _ in sorted(pares, key=lambda p: -p[1])], len(pares) // 2
    return statistics.fmean(ordem[:n]), statistics.fmean(ordem[-n:]), n


def _causas(partidas):
    """(as causas que acompanham o rating, da mais forte para a mais fraca; os nomes das que foram medidas e não mudam com ele)."""
    saida, fora = [], []
    for k, (nome, unidade, casas, maior, quer_dizer, fazer, ir) in CAUSAS.items():
        com = [p for p in partidas if p["causas"][k] is not None]
        if len(com) < MINIMO:
            continue
        valores, sinal = [p["causas"][k] for p in com], 1 if maior else -1
        # o rating já inclui a morte vingada e a sobrevivência; os kills por round, não
        forca = min(sinal * _acompanha(valores, [p[r] for p in com]) for r in ("rating", "kills"))
        if forca < 2 / (len(com) - 1) ** .5:
            if abs(_acompanha(valores, [p["rating"] for p in com])) < .3:
                fora.append(nome)
            continue
        boas, ruins, n = _metades([(v, p["rating"]) for v, p in zip(valores, com)])
        if round(boas, casas) != round(ruins, casas):
            saida.append({"chave": k, "nome": nome, "unidade": unidade, "casas": casas, "boas": f"{boas:.{casas}f}".replace(".", ",") + unidade, "ruins": f"{ruins:.{casas}f}".replace(".", ",") + unidade,
                          "de": n, "quer_dizer": quer_dizer, "fazer": fazer, "ir": ir, "forca": forca})
    return sorted(saida, key=lambda c: -c["forca"])[:3], fora


def _mesmo_mapa(partidas):
    """O mapa em que o rating mais variou, se é quase tanto quanto no conjunto: aí o mapa não explica a oscilação."""
    def distancia(l):
        return max(l) - min(l)
    mapas = {m: [p["rating"] for p in partidas if p["mapa"] == m] for m in {p["mapa"] for p in partidas}}
    mapa, notas = max(mapas.items(), key=lambda x: distancia(x[1]))
    return {"mapa": mapa, "partidas": len(notas), "min": min(notas), "max": max(notas)} if len(notas) >= 3 and distancia(notas) >= .6 * distancia([p["rating"] for p in partidas]) else None


def _parte(duelos):
    return [round(100 * sum(d[1] for d in duelos) / len(duelos)), len(duelos)] if duelos else [None, 0]


def _pior(a, b):
    """Quanto a taxa de `a` fica abaixo da de `b`, em erros padrão: de 2 para cima raramente é acaso. 0 com poucos duelos."""
    if min(len(a), len(b)) < 10:
        return 0
    pa, pb = (sum(d[1] for d in l) / len(l) for l in (a, b))
    junto = (pa * len(a) + pb * len(b)) / (len(a) + len(b))
    return (pb - pa) / (junto * (1 - junto) * (1 / len(a) + 1 / len(b))) ** .5 if pb - pa >= .1 else 0


def _momentos(partidas):
    """Em que momento o jogador atira andando: começo do jogo, placar, round anterior e aquecimento. None com poucos duelos."""
    com = [p for p in partidas if p["duelos"]]
    duelos = [d for p in com for d in p["duelos"]]
    if len(com) < 3 or len(duelos) < 30:
        return None
    comeco, depois = [d for d in duelos if d[0] < COMECO], [d for d in duelos if d[0] >= COMECO]
    # placar e round anterior só do resto do jogo: no começo, o que pesa é o começo
    placar = {k: [d for d in depois if f(d[2])] for k, f in (("perdendo", lambda s: s <= -3), ("equilibrado", lambda s: -3 < s < 3), ("ganhando", lambda s: s >= 3))}
    morreu, viveu = [d for d in depois if d[3]], [d for d in depois if not d[3]]
    provas = {"comeco": (comeco, depois), "perdendo": (placar["perdendo"], placar["equilibrado"] + placar["ganhando"]),
              "ganhando": (placar["ganhando"], placar["equilibrado"] + placar["perdendo"]), "morreu": (morreu, viveu), "viveu": (viveu, morreu)}
    forca = {k: _pior(a, b) for k, (a, b) in provas.items()}
    pior = max(forca, key=forca.get)
    destaque = None
    if forca[pior] >= 2:
        titulo, fazer, ir = MOMENTOS[pior]
        destaque = {"chave": pior, "titulo": titulo, "fazer": fazer, "ir": ir}

    def por_partida(chave):
        # as partidas sem duelo a duelo também têm a porcentagem da partida inteira
        medidas = [(p[chave], p["causas"]["parado"]) for p in partidas if p["causas"]["parado"] is not None]
        return [[round(statistics.fmean(l)) if len(l) >= 3 else None, len(l)] for v in (True, False) for l in [[x for k, x in medidas if k == v]]]
    return {"partidas": len(com), "duelos": len(duelos), "destaque": destaque, "claras": [k for k, v in forca.items() if v >= 2], "comeco": [_parte(comeco), _parte(depois)],
            "placar": [_parte(placar[k]) for k in ("perdendo", "equilibrado", "ganhando")], "anterior": [_parte(morreu), _parte(viveu)],
            "abriu": por_partida("abriu"), "treinou": por_partida("treinou")}


def analisar(partidas):
    """`partidas`: saída de _da_partida, da mais antiga para a mais nova."""
    if len(partidas) < MINIMO:
        return {"partidas": len(partidas), "faltam": MINIMO - len(partidas)}
    notas = [p["rating"] for p in partidas]
    vezes = statistics.stdev(p["impacto"] for p in partidas) / (statistics.fmean(p["acaso"] for p in partidas) ** .5 or 1)
    lados = {}
    for lado in ("tr", "ct"):
        pares = [(p[lado], p["rating"]) for p in partidas if p[lado] is not None]
        if len(pares) >= MINIMO:
            lados[lado] = _metades(pares)[:2]
    causas, fora = _causas(partidas)
    melhor, pior = ({k: p[k] for k in ("data", "mapa", "rating")} for p in (max(partidas, key=lambda p: p["rating"]), min(partidas, key=lambda p: p["rating"])))
    return {"partidas": len(partidas), "faltam": 0, "media": statistics.fmean(notas), "melhor": melhor, "pior": pior,
            "nivel": 0 if vezes < 1.3 else 1 if vezes < 1.7 else 2, "metade": len(partidas) // 2, "lados": lados, "mapa": _mesmo_mapa(partidas), "causas": causas, "fora": fora, "momentos": _momentos(partidas),
            "lista": [{**{k: p[k] for k in ("data", "mapa", "rating")}, "causa": p["causas"][causas[0]["chave"]] if causas else None} for p in partidas]}


def montar(analises, sid, minhas, treinos=()):
    """`minhas`: partidas do conjunto, como em raiox._minhas. `treinos`: a hora em que cada treino terminou."""
    pastas, partidas = {a[0]: a[2] for a in analises}, []
    for m in minhas:
        try:
            partidas.append(_da_partida(pastas[m["id"]], m, sid, treinos))
        except (OSError, ValueError, KeyError, StopIteration, IndexError, ZeroDivisionError):
            continue  # análise antiga ou apagada no meio da conta
    return analisar(partidas)
