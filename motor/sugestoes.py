"""Sugestões da tela Evolução: junta tudo o que o aplicativo mede e escolhe o que mais vale corrigir agora.

Cada candidata tem um peso na mesma escala: 1 é ficar atrás da referência o tanto que os jogadores costumam variar entre si.
"""
import statistics
import time
from collections import Counter
from motor import dicas, historico, perfil, raiox

MINIMO = .3      # peso abaixo disso é diferença pequena demais para virar sugestão
QUANTAS = 4
RECENTES = 5     # partidas da tendência
# medida do Raio-X: (título, aba do Raio-X em que ela está, como aparece entre os pontos fortes)
TITULOS = {
    "parado": ("Pare antes de atirar", 1, "atira parado"), "inicio": ("Acerte as primeiras balas", 1, "acerta as primeiras balas"), "recuo": ("Controle o recuo", 1, "controla o recuo"),
    "mira": ("Chegue com a mira pronta", 1, "chega com a mira perto da cabeça"), "reacao": ("Atire mais rápido ao ver o adversário", 1, "atira rápido"), "hs": ("Mire na cabeça", 1, "mata de headshot"),
    "troca": ("Vingue mais os companheiros", 2, "vinga os companheiros em 3 s"), "gratis": ("Evite as mortes de graça", 2, "morre pouco de graça"), "granadas": ("Faça a granada render", 3, "desperdiça poucas granadas"),
}
DE_MIRA = {"parado", "inicio", "recuo", "mira", "reacao", "hs"}
MOTIVOS = {
    "sozinho": ("longe dos companheiros, sem ninguém vingar", "Antes de avançar, olhe o radar: se ninguém estiver perto, espere ou volte."),
    "granada": ("com granada na mão", "Jogue a granada antes de chegar ao ângulo e troque para a arma ainda protegido."),
    "recarga": ("recarregando", "Recarregue só depois de voltar para trás de algo; com mais de 10 balas, espere."),
}


def _n(v, casas=0):
    return f"{v:.{casas}f}".replace(".", ",")


def _medida(chave, v):
    unidade = raiox.MEDIDAS[chave][1]
    return _n(v, {"%": 0, "°": 1}.get(unidade, 2)) + unidade


def _das_medidas(r, minhas, analises, sid):
    """(chave, peso, meu valor, referência, quem é a referência) de cada medida com amostra que chegue."""
    metas = r["metas"] or {"linhas": []}
    prontas = {l["chave"]: l for l in metas["linhas"]}
    outros = []
    for _, _, pasta in analises:
        try:
            outros += [j["amostras"] for s, j in raiox._partida(pasta)["jogadores"].items() if s != sid]
        except (OSError, ValueError, KeyError, IndexError):
            continue
    for k, (_, _, menor, _, minimo) in raiox.MEDIDAS.items():
        if k in prontas:
            l = prontas[k]
            yield k, l["atraso"], l["eu"], l["faixa"], f"jogadores de {metas['base'] // 1000} a {metas['base'] // 1000 + 5} mil pontos"
            continue
        meu, deles = raiox._somar(minhas, k), [v for a in outros for v in a[k]]
        cada = [raiox._valor(k, a[k]) for a in outros if len(a[k]) >= 5]
        desvio = statistics.pstdev(cada) if len(cada) > 5 else 0
        if len(meu) < minimo or not desvio:
            continue
        a, b = raiox._valor(k, meu), raiox._valor(k, deles)
        yield k, ((a - b) if menor else (b - a)) / desvio, a, b, "outros jogadores das suas partidas"


def _das_mortes(minhas):
    """(motivo mais comum das mortes de graça, quantas, total de mortes)."""
    mortes = [m for x in minhas for m in x["eu"]["mortes"]]
    motivos = Counter(k for m in mortes for k in m["motivos"])
    return (*motivos.most_common(1)[0], len(mortes)) if motivos else (None, 0, len(mortes))


def _vantagem_ct(pastas, sid):
    """Quanto o rating de CT dos outros jogadores costuma passar do de TR: ir pior de TR é, em parte, normal."""
    notas = {"2": [], "3": []}
    for pasta in pastas:
        try:
            jogadores = dicas._abrir(pasta)["jogadores"]
        except (OSError, ValueError):
            continue
        for lado, lista in notas.items():
            lista += [j["rating_lado"][lado] for j in jogadores if j["sid"] != sid and lado in j["rating_lado"]]
    return statistics.fmean(notas["3"]) - statistics.fmean(notas["2"]) if notas["2"] and notas["3"] else 0


def nota_do_lado(partidas, lado):
    """(rating médio do jogador no lado, rounds jogados nele)."""
    pares = [(x["rating"][lado], sum(l == lado for l, _ in x["lados"])) for x in partidas if lado in x["rating"]]
    peso = sum(n for _, n in pares)
    return (sum(v * n for v, n in pares) / peso if peso else None), peso


def _do_jogo(partidas, vantagem_ct):
    """Candidatas que saem do lado, do lugar no mapa e dos duelos de abertura."""
    notas = {}
    for lado in (2, 3):
        nota, rounds = nota_do_lado(partidas, lado)
        if rounds >= 24:
            notas[lado] = nota
    if len(notas) == 2:
        sobra = notas[3] - notas[2] - vantagem_ct
        pior, melhor = (2, 3) if sobra > 0 else (3, 2)
        yield {"peso": abs(sobra) / .3, "mede": (f"lado:{pior}", notas[pior], notas[pior] + abs(sobra)), "titulo": f"Equilibre seu lado {dicas.LADOS[pior]}",
               "porque": f"Seu rating é {_n(notas[pior], 2)} de {dicas.LADOS[pior]} e {_n(notas[melhor], 2)} de {dicas.LADOS[melhor]}, uma diferença maior que a normal entre os dois lados.",
               "fazer": ["De TR, entre junto com um companheiro e jogue flash ou smoke antes do primeiro contato.",
                         "Reveja no replay 2D os rounds de TR em que você morreu primeiro."] if pior == 2 else
                        ["De CT, atrase com granadas e recue vivo em vez de disputar sozinho.",
                         "Troque de posição entre os rounds, para não ser esperado no mesmo ângulo."], "ir": "mapas:"}
    duelos = [(x["mapa"], d) for x in partidas for d in x["duelos"]]
    kills, mortes = (Counter((m, d["lugar"]) for m, d in duelos if d["matou"] == v and d["lugar"]) for v in (True, False))
    pior = max(mortes, key=lambda o: (mortes[o] - kills[o]) / (mortes[o] + kills[o]) ** .5, default=None)
    if pior and mortes[pior] >= 6:
        k, m, mapa = kills[pior], mortes[pior], pior[0].removeprefix("de_").capitalize()
        lado, vezes = Counter(d["lado"] for o, d in duelos if not d["matou"] and (o, d["lugar"]) == pior).most_common(1)[0]
        yield {"peso": (m - k) / (m + k) ** .5 / 2, "titulo": f"Mude o jeito de jogar: {dicas.lugar(pior[1])} na {mapa}",
               "porque": f"É onde você mais perde: {dicas._s(k, 'kill')} e {m} mortes, {'todas' if vezes == m else f'{vezes} delas'} de {dicas.LADOS.get(lado, '?')}.",
               "fazer": ["Entre depois de uma flash ou smoke, ou chegue por outro lado." if lado == 2 else "Segure de outro ângulo, com um companheiro que possa vingar.",
                         "Veja no mapa de onde vieram os tiros e qual ângulo se repete."], "ir": f"mapas:{pior[0]}"}
    aberturas = [d["matou"] for _, d in duelos if d["abertura"]]
    if len(aberturas) >= 20 and (taxa := 100 * sum(aberturas) / len(aberturas)) < 50:
        yield {"peso": (50 - taxa) / 10, "mede": ("abertura", taxa, 50), "titulo": "Escolha melhor o primeiro duelo",
               "porque": f"Você venceu {sum(aberturas)} dos {len(aberturas)} primeiros duelos do round que disputou ({_n(taxa)}%).",
               "fazer": ["Só dispute o primeiro contato com flash de um companheiro ou de um ângulo em que dê para recuar."], "ir": ""}


def _das_compras(minhas):
    compras = [c for m in minhas for c in m["eu"]["compras"]]
    erros = [c["texto"] for c in compras if c["erro"]]
    if len(compras) >= 40 and len(erros) / len(compras) >= .05:
        yield {"peso": len(erros) / len(compras) / .1, "mede": ("compras", 100 * len(erros) / len(compras), 0), "titulo": "Compre junto com o time",
               "porque": f"{len(erros)} compras para rever em {len(compras)} rounds. A última: {erros[-1]}.",
               "fazer": ["Olhe o dinheiro do time antes de comprar e siga a decisão da maioria."], "ir": "raiox:2"}


def _tendencia(sid):
    """Média das últimas partidas contra a das anteriores, incluindo as que só existem no histórico."""
    lista = historico.listar(sid)
    if len(lista) < 2 * RECENTES:
        return []
    saida = []
    for k, nome, casas, unidade, minimo in (("rating", "Rating", 2, "", .08), ("adr", "ADR", 0, "", 6), ("kast", "KAST", 0, "%", 5), ("hs", "Headshot", 0, "%", 6)):
        agora, antes = ([x[k] for x in v if x[k] is not None] for v in (lista[-RECENTES:], lista[:-RECENTES]))
        if agora and antes:
            a, b = statistics.fmean(agora), statistics.fmean(antes)
            saida.append({"nome": nome, "agora": _n(a, casas) + unidade, "antes": _n(b, casas) + unidade,
                          "rumo": 0 if abs(a - b) < minimo else 1 if a > b else -1})
    return saida


def montar(analises, sid):
    """{lista, fortes, tendencia, partidas, treino, pausa} para a tela Evolução."""
    minhas = raiox._minhas(analises, sid)
    if not minhas:
        return {"lista": [], "fortes": [], "medivel": None, "tendencia": _tendencia(sid), "partidas": 0, "treino": None, "pausa": None}
    r = raiox.resumo(analises, sid)
    candidatas, fortes = [], []
    for k, peso, meu, deles, quem in _das_medidas(r, minhas, analises, sid):
        titulo, aba, forte = TITULOS[k]
        porque = f"{raiox.MEDIDAS[k][0]}: você tem {_medida(k, meu)}; {quem} têm {_medida(k, deles)}."
        fazer = [f"{texto} ({minutos} min)" for minutos, texto in raiox.TREINOS[k]]
        if k == "gratis":
            motivo, quantas, total = _das_mortes(minhas)
            if motivo:
                porque += f" O motivo mais comum: {MOTIVOS[motivo][0]}, {quantas} de {total} mortes."
                fazer = [MOTIVOS[motivo][1], raiox.TREINOS[k][0][1]]
        if peso <= -MINIMO:
            fortes.append((peso, f"{forte} ({_medida(k, meu)})"))
        candidatas.append({"peso": peso, "titulo": titulo, "porque": porque, "fazer": fazer, "ir": f"raiox:{aba}", "mira": k in DE_MIRA,
                           "mede": (k, meu, deles)})
    pastas = [a[2] for a in analises]
    candidatas += [*_do_jogo(dicas._partidas(pastas, sid), _vantagem_ct(pastas, sid)), *_das_compras(minhas)]
    lista = []
    for c in sorted(candidatas, key=lambda c: -c["peso"]):
        # no máximo duas de mira: a lista precisa caber num treino e num jogo
        if c["peso"] >= MINIMO and not (c.get("mira") and sum(x.get("mira", False) for x in lista) == 2):
            lista.append(c)
    ultimo = (perfil.treino(sid)["total"] or {}).get("ultima")
    # para a meta da semana (motor/meta.py): a primeira que dá para medir de novo com poucas partidas. A folga é a menor diferença que conta
    medivel = next((c for c in lista if "mede" in c), None)
    return {"lista": [{**{k: c[k] for k in ("titulo", "porque", "fazer", "ir")}, "forte": c["peso"] >= 1} for c in lista[:QUANTAS]],
            "medivel": medivel and {"chave": medivel["mede"][0], "antes": medivel["mede"][1], "alvo": medivel["mede"][2],
                                    "folga": MINIMO * abs(medivel["mede"][2] - medivel["mede"][1]) / medivel["peso"]},
            "fortes": [t for _, t in sorted(fortes)[:3]], "tendencia": _tendencia(sid), "partidas": len(minhas),
            "treino": None if ultimo is None else max(0, int((time.time() - ultimo) // 86400)), "pausa": r["cansaco"]["alerta"]}
