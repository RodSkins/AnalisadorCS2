"""Sugestões da tela Evolução: junta tudo o que o aplicativo mede e escolhe o que mais vale corrigir agora.

Cada candidata tem um peso na mesma escala: 1 é ficar atrás da referência o tanto que os jogadores costumam variar entre si.
Só entra o que se repete: a conta é do conjunto das últimas partidas, e o problema precisa aparecer em mais da metade delas ou em quase todas as últimas.
"""
import statistics
import time
from collections import Counter
from motor import confianca, consistencia, dicas, granadas, historico, perfil, pontos, raiox

MINIMO = .3      # peso abaixo disso é diferença pequena demais para virar sugestão
QUANTAS = 4
RECENTES = 5     # partidas da tendência
CONJUNTO = 20    # últimas partidas que entram na conta: o que já foi corrigido há tempo sai sozinho
# medida do Raio-X: (título, aba do Raio-X em que ela está, como aparece entre os pontos fortes)
TITULOS = {
    "parado": ("Pare antes de atirar", 1, "Atirar parado"), "inicio": ("Acerte as primeiras balas", 1, "Acerto das primeiras balas"), "recuo": ("Controle o recuo", 1, "Controle do recuo"),
    "mira": ("Chegue com a mira pronta", 1, "Mira perto da cabeça"), "reacao": ("Atire mais rápido ao ver o adversário", 1, "Primeiro tiro rápido"), "hs": ("Mire na cabeça", 1, "Kills na cabeça"),
    "troca": ("Vingue mais os companheiros", 2, "Companheiros vingados em 3 s"), "gratis": ("Evite as mortes de graça", 2, "Poucas mortes de graça"), "granadas": ("Faça a granada render", 3, "Poucas granadas perdidas"),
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


def _repete(partidas, minimo=3):
    """`partidas`: um sim ou não por partida em que deu para medir, da mais nova para a mais antiga.
    Devolve (em quantas foi ruim, quantas, se são só as últimas) ou None se não é regular."""
    ruins, total, novas = sum(partidas), len(partidas), partidas[:RECENTES]
    if total >= minimo and 2 * ruins > total:
        return ruins, total, False
    # metade ou menos no conjunto, mas quase sempre nas últimas: é o problema de hoje
    return (sum(novas), RECENTES, True) if len(novas) == RECENTES and sum(novas) >= RECENTES - 1 else None


def _em_quantas(vezes):
    if vezes[0] == vezes[1]:
        return f"nas {'últimas ' if vezes[2] else ''}{vezes[1]} partidas"
    return f"em {vezes[0]} das {'últimas ' if vezes[2] else ''}{vezes[1]} partidas"



def _barras(*itens):
    """[nome, texto, largura em %, classe] de cada (nome, valor, texto, classe): a tela desenha uma barra por item."""
    teto = max(v for _, v, _, _ in itens) or 1
    return [[nome, texto, round(100 * max(v, 0) / teto), classe] for nome, v, texto, classe in itens]


def _das_medidas(r, minhas, analises, sid):
    """(chave, peso, meu valor, referência, quem é a referência, em quantas partidas se repete ou None) de cada medida com amostra que chegue."""
    outros = []
    for _, _, pasta in analises:
        try:
            outros += [j["amostras"] for s, j in raiox._partida(pasta)["jogadores"].items() if s != sid]
        except (OSError, ValueError, KeyError, IndexError):
            continue
    base, acima = raiox._faixa_acima(analises, sid, r["metas"]["pontos"])[:2] if r["metas"] else (0, [])
    for k, (_, _, menor, _, minimo) in raiox.MEDIDAS.items():
        meu, deles, quem = raiox._somar(minhas, k), [v for a in acima for v in a[k]], f"jogadores de {base // 1000} a {base // 1000 + 5} mil pontos"
        if len(acima) < 5 or len(deles) < minimo:
            deles, quem = [v for a in outros for v in a[k]], "outros jogadores das suas partidas"
        cada = [raiox._valor(k, a[k]) for a in outros if len(a[k]) >= 5]
        desvio = statistics.pstdev(cada) if len(cada) > 5 else 0
        if len(meu) < minimo or not deles or not desvio:
            continue
        b = raiox._valor(k, deles)

        def atraso(v):
            return ((v - b) if menor else (b - v)) / desvio
        a = raiox._valor(k, meu)
        # partida com poucas amostras não diz se foi boa ou ruim
        por_partida = [atraso(raiox._valor(k, l)) >= MINIMO for m in reversed(minhas) if len(l := m["eu"]["amostras"][k]) >= minimo / 2]
        yield k, atraso(a), a, b, quem, _repete(por_partida)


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



def _mapas_ruins(kills, mortes):
    """[mapa, quantos lugares para rever], do mapa com o pior lugar em diante; como na tela Mapas, TR e CT contam separados."""
    return [list(x) for x in Counter(mapa for mapa, *_ in dicas.piores(kills, mortes)).items()]


def _do_jogo(partidas, vantagem_ct):
    """Candidatas que saem do lado, do lugar no mapa e dos duelos de abertura."""
    notas = {}
    for lado in (2, 3):
        nota, rounds = nota_do_lado(partidas, lado)
        if rounds >= 24:
            notas[lado] = nota
    # em cada partida, a diferença entre os lados já sem a vantagem normal de CT
    sobras = [x["rating"][3] - x["rating"][2] - vantagem_ct for x in partidas if 2 in x["rating"] and 3 in x["rating"]]
    if len(notas) == 2 and (vezes := _repete([(v > 0) == (notas[3] - notas[2] > vantagem_ct) for v in sobras])):
        sobra = notas[3] - notas[2] - vantagem_ct
        pior, melhor = (2, 3) if sobra > 0 else (3, 2)
        yield {"peso": abs(sobra) / .3, "teste": (confianca.metade(piores := sum((v > 0) == (sobra > 0) for v in sobras), len(sobras)), f"{dicas.LADOS[pior]} foi o seu lado mais fraco em {piores} de {len(sobras)} partidas."), "mede": (f"lado:{pior}", notas[pior], notas[pior] + abs(sobra)), "chave": "lado", "eu": f"{dicas.LADOS[pior]} {_n(notas[pior], 2)}", "treino": ["Mapa vazio: treine 2 smokes e 1 flash para a entrada que você mais usa (8 min)." if pior == 2 else "Mapa vazio: treine 1 smoke e 1 molotov que atrasem a entrada no bomb que você defende (8 min)."],
               "titulo": f"Melhore seu lado {dicas.LADOS[pior]}", "vezes": vezes,
               "barras": _barras(*((f"Rating de {dicas.LADOS[l]}", notas[l], _n(notas[l], 2), "ruim" if l == pior else "bom") for l in (2, 3))),
               "porque": f"Seu rating é {_n(notas[pior], 2)} de {dicas.LADOS[pior]} e {_n(notas[melhor], 2)} de {dicas.LADOS[melhor]}, e {"o normal é ir só um pouco melhor de CT" if pior == 2 else "o normal é ir um pouco melhor de CT do que de TR"}. Aconteceu {_em_quantas(vezes)}.",
               "fazer": ["De TR, entre junto com um companheiro e jogue uma flash ou smoke antes de aparecer para o adversário.",
                         "Reveja no replay 2D os rounds de TR em que você morreu primeiro."] if pior == 2 else
                        ["De CT, use granadas para atrasar o ataque e recue vivo, em vez de disputar sozinho.",
                         "Troque de posição entre os rounds, para não ser esperado no mesmo ângulo."], "ir": "mapas:"}
    duelos = [(x["mapa"], d) for x in partidas for d in x["duelos"]]
    kills, mortes = (Counter((m, d["lugar"]) for m, d in duelos if d["matou"] == v and d["lugar"]) for v in (True, False))
    pior = max(mortes, key=lambda o: (mortes[o] - kills[o]) / (mortes[o] + kills[o]) ** .5, default=None)
    saldos = [sum(1 if not d["matou"] else -1 for d in x["duelos"] if d["lugar"] == pior[1]) for x in partidas
              if x["mapa"] == pior[0] and any(d["lugar"] == pior[1] for d in x["duelos"])] if pior else []
    if pior and mortes[pior] >= 6 and (vezes := _repete([v > 0 for v in saldos], 2)):
        k, m, mapa = kills[pior], mortes[pior], pior[0].removeprefix("de_").capitalize()
        caiu = [d for o, d in duelos if not d["matou"] and (o, d["lugar"]) == pior]
        lado = dicas.lado_das_mortes(caiu)
        de_que_lado = f"{'todas' if all(d['lado'] == lado for d in caiu) else 'a maioria'} jogando de {dicas.LADOS[lado]}" if lado else "tanto de TR quanto de CT"
        lugares = sum(mortes[o] + kills[o] >= 6 for o in mortes)  # é o pior de vários: em algum deles a sorte seria ruim
        yield {"peso": (m - k) / (m + k) ** .5 / 2, "teste": (min(1, lugares * confianca.metade(k, m + k)), f"Foram {k} vitórias em {m + k} duelos, no pior dos {lugares} lugares em que você teve 6 duelos ou mais."), "chave": "lugar", "eu": mapa, "mapas": _mapas_ruins(*(Counter((m, d["lugar"], d["lado"]) for m, d in duelos if d["matou"] == v and d["lugar"] and d["lado"] in dicas.LADOS) for v in (True, False))), "treino": ["Mapa vazio: passe por esse lugar com a mira em cada canto de onde já atiraram em você (5 min)."],
               "titulo": f"{mapa}, {dicas.lugar(pior[1], pior[0])}: jogue de outro jeito", "vezes": vezes,
               "barras": _barras(("Suas kills ali", k, str(k), "bom"), ("Suas mortes ali", m, str(m), "ruim")),
               "porque": f"No mapa {mapa}, você perde mais duelos neste lugar: {dicas.lugar(pior[1], pior[0])}, com {dicas._s(k, 'kill')} e {m} mortes, {de_que_lado}. Você morreu mais do que matou ali {_em_quantas(vezes)} desse mapa.",
               "fazer": [dicas.como_jogar(lado),
                         "Na tela Mapas, veja de onde vieram os tiros que mataram você ali."], "ir": f"mapas:{pior[0]}"}
    aberturas = [d["matou"] for _, d in duelos if d["abertura"]]
    if len(aberturas) >= 20 and (taxa := 100 * sum(aberturas) / len(aberturas)) < 50 and (
            vezes := _repete([2 * sum(l) < len(l) for x in partidas if (l := [d["matou"] for d in x["duelos"] if d["abertura"]])])):
        yield {"peso": (50 - taxa) / 10, "teste": (confianca.metade(sum(aberturas), len(aberturas)), f"Foram {sum(aberturas)} vitórias em {len(aberturas)} duelos; o esperado seria a metade."), "mede": ("abertura", taxa, 50), "chave": "abertura", "eu": f"{_n(taxa)}%", "treino": ["Mata-mata: dispute só de ângulos em que dê para recuar, e recue depois de cada tentativa (5 min)."], "titulo": "Escolha melhor o primeiro duelo do round", "vezes": vezes,
               "barras": _barras(("Venceu", sum(aberturas), str(sum(aberturas)), "bom"), ("Perdeu", len(aberturas) - sum(aberturas), str(len(aberturas) - sum(aberturas)), "ruim")),
               "porque": f"Você disputou o primeiro duelo de {len(aberturas)} rounds e venceu {sum(aberturas)} ({_n(taxa)}%). Perdeu mais do que venceu {_em_quantas(vezes)}.",
               "fazer": ["Só dispute o primeiro contato com flash de um companheiro ou de um ângulo em que dê para recuar."], "ir": ""}


def _das_compras(minhas):
    compras = [c for m in minhas for c in m["eu"]["compras"]]
    erros = [c["texto"] for c in compras if c["erro"]]
    if len(compras) >= 40 and len(erros) / len(compras) >= .05 and (
            vezes := _repete([any(c["erro"] for c in m["eu"]["compras"]) for m in reversed(minhas) if m["eu"]["compras"]])):
        yield {"peso": len(erros) / len(compras) / .1, "mede": ("compras", 100 * len(erros) / len(compras), 0), "chave": "compras", "eu": f"{len(erros)} para rever", "treino": [], "titulo": "Compre junto com o time", "vezes": vezes,
               "barras": _barras(("Rounds com compra certa", len(compras) - len(erros), str(len(compras) - len(erros)), "bom"), ("Compras para rever", len(erros), str(len(erros)), "ruim")),
               "porque": f"{len(erros)} compras para rever em {len(compras)} rounds. A última: {erros[-1]}. Aconteceu {_em_quantas(vezes)}.",
               "fazer": ["Olhe o dinheiro do time antes de comprar e siga a decisão da maioria."], "ir": "raiox:2"}


def _tendencia(sid, demos=None):
    """Média das últimas partidas contra a das anteriores, incluindo as que só existem no histórico."""
    lista = historico.listar(sid, demos)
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


def _treinar(candidatas):
    """As duas medidas de mira em que as partidas mostram o maior atraso: a tela Início diz que treino corrige cada uma."""
    piores = sorted((c for c in candidatas if c.get("mira") and c["vezes"] and c["peso"] >= MINIMO), key=confianca.ordem)[:2]
    return [{"chave": k, "titulo": c["titulo"], "nome": raiox.MEDIDAS[k][0], "eu": _medida(k, eu), "deles": _medida(k, deles), "quem": c["quem"],
             "vezes": c["vezes"], "confianca": c.get("confianca")}
            for c in piores for k, eu, deles in [c["mede"]]]


def _estado(c):
    """ruim: atrás e se repete; olho: atrás, mas só em algumas partidas; bom: à frente da referência; medio: na média."""
    return ("ruim" if c.get("vezes", True) else "olho") if c["peso"] >= MINIMO else "bom" if c["peso"] <= -MINIMO else "medio"


def _candidata(chave, titulo, nome, peso, meu, deles, quem, vezes, texto, menor, fazer, treino, ir, motivo=""):
    c = {"chave": chave, "nome": nome, "peso": peso, "titulo": titulo, "fazer": fazer, "treino": treino, "ir": ir, "quem": quem, "vezes": vezes, "eu": texto(chave, meu),
         "porque": f"{nome}: você, {texto(chave, meu)}; {quem}, {texto(chave, deles)}.{motivo}" + (f" Você ficou atrás {_em_quantas(vezes)} que têm essa medida." if vezes and peso >= MINIMO else ""),
         "nota": f"{'Menos' if menor else 'Mais'} é melhor."}
    c["barras"] = _barras(("Você", meu, texto(chave, meu), {"olho": "medio"}.get(_estado(c), _estado(c))), (quem[0].upper() + quem[1:], deles, texto(chave, deles), "neutro"))
    return c


NOMES = {"lugar": "Mapas em que você mais perde duelos", "lado": "Equilíbrio entre TR e CT", "abertura": "Primeiro duelo do round", "compras": "Compra junto com o time"}
TEM_DADOS = {"compras": lambda minhas: any(m["eu"]["compras"] for m in minhas)}


def _pontos(candidatas, minhas):
    """Tudo o que o aplicativo analisa, por grupo, com a situação de cada ponto: a tela mostra também o que vai bem."""
    achadas = {c["chave"]: c for c in candidatas}
    grupos = []
    for grupo, chaves in pontos.GRUPOS:
        itens = []
        for k in chaves:
            if c := achadas.get(k):
                itens.append({**{x: c.get(x, "") for x in ("titulo", "porque", "fazer", "treino", "ir", "barras", "vezes", "nota", "eu", "mapas", "confianca")}, "nome": c.get("nome") or NOMES[k], "estado": _estado(c)})
            elif k in NOMES and TEM_DADOS.get(k, lambda _: True)(minhas):
                itens.append({"nome": NOMES[k], "estado": "medio", "eu": "", "porque": "Nada aqui se repete o bastante para ser um problema."})
            else:
                itens.append({"nome": raiox.MEDIDAS[k][0] if k in raiox.MEDIDAS else NOMES.get(k) or pontos.PONTOS[k][0], "estado": "sem", "eu": "",
                              "porque": "Ainda faltam dados: esta medida precisa de mais partidas" + (" lidas com a demo no computador." if k in raiox.MEDIDAS else ".")})
        grupos.append({"nome": grupo, "itens": itens})
    return grupos


def montar(analises, sid, conjunto=CONJUNTO, demos=None):
    """`demos`: as que entram na tendência; None para todas. Devolve {lista, treinar, fortes, medivel, tendencia, partidas, treino, pausa, oscila, pontos} para a tela Evolução."""
    minhas = raiox._minhas(analises, sid)[-conjunto:]
    if not minhas:
        return {"lista": [], "treinar": [], "fortes": [], "medivel": None, "tendencia": _tendencia(sid, demos), "partidas": 0, "treino": None, "pausa": None, "oscila": None, "pontos": []}
    r = raiox.resumo(analises, sid)
    candidatas, fortes = [], []
    for k, peso, meu, deles, quem, vezes in _das_medidas(r, minhas, analises, sid):
        titulo, aba, forte = TITULOS[k]
        porque, fazer = "", [pontos.NO_JOGO.get(k, "")]
        treino = [f"{texto.rstrip('.')} ({minutos} min)." for minutos, texto in raiox.TREINOS[k]]
        if k == "gratis":
            fazer = ["Antes de avançar, confira: arma na mão, pente cheio e companheiro por perto."]
            motivo, quantas, total = _das_mortes(minhas)
            if motivo:
                porque += f" O motivo mais comum foi morrer {MOTIVOS[motivo][0]}: {quantas} das {total} mortes."
                fazer = [MOTIVOS[motivo][1]]
        if peso <= -MINIMO:
            fortes.append((k, f"{forte}: {_medida(k, meu)}"))
        candidatas.append({**_candidata(k, titulo, raiox.MEDIDAS[k][0], peso, meu, deles, quem, vezes, _medida, raiox.MEDIDAS[k][2], fazer, treino, f"raiox:{aba}", porque),
                           "mira": k in DE_MIRA, "mede": (k, meu, deles)})
    pastas = [a[2] for a in analises]  # da mais nova para a mais antiga
    candidatas += [*_do_jogo(dicas._partidas(pastas, sid)[:conjunto], _vantagem_ct(pastas, sid)), *_das_compras(minhas)]
    for k, peso, meu, deles, quem, vezes in pontos.medir(pastas[:conjunto], sid, _repete, MINIMO):
        nome, _, _, menor, *_ = pontos.PONTOS[k]
        titulo, forte, jogo, treino, ir = pontos.DICAS[k]
        candidatas.append(_candidata(k, titulo, nome, peso, meu, deles, quem, vezes, pontos.texto, menor, [jogo], treino, ir))
        if peso <= -MINIMO:
            fortes.append((k, f"{forte}: {pontos.texto(k, meu)}"))
    confianca.selar(candidatas, confianca.medir(pastas[:conjunto], sid), MINIMO)
    # granada se treina pelo nome: a smoke que mais foge do ponto, o lugar de onde a flash mais falha
    de_granada = {"granadas": "", "smoke": "smoke", "sobra": "smoke", "cegar": "cegar", "aliado": "aliado"}
    if any(c["chave"] in de_granada for c in candidatas):
        alvos = granadas.alvos(analises[:conjunto], sid)
        for c in candidatas:
            if c["chave"] in de_granada and any(alvos.values()):
                c["treino"] = granadas.treinos(de_granada[c["chave"]], alvos)
    lista = []
    for c in sorted(candidatas, key=confianca.ordem):
        # no máximo duas de mira: a lista precisa caber num treino e num jogo
        if c["peso"] >= MINIMO and c.get("vezes", True) and not (c.get("mira") and sum(x.get("mira", False) for x in lista) == 2):
            lista.append(c)
    achadas = {c["chave"]: c for c in candidatas}
    fortes = sorted(fortes, key=lambda x: confianca.ordem(achadas[x[0]]))[:3]
    treinos = perfil.treino(sid)
    ultimo = (treinos["total"] or {}).get("ultima")
    # para a meta da semana (motor/meta.py): a primeira que dá para medir de novo com poucas partidas. A folga é a menor diferença que conta
    medivel = next((c for c in lista if "mede" in c), None)
    return {"pontos": _pontos(candidatas, minhas),
            "lista": [{**{k: c[k] for k in ("titulo", "porque", "fazer", "treino", "ir", "barras", "vezes", "confianca")}, "nota": c.get("nota", ""), "forte": c["peso"] >= 1} for c in lista[:QUANTAS]],
            "treinar": _treinar(candidatas),
            "medivel": medivel and {"chave": medivel["mede"][0], "antes": medivel["mede"][1], "alvo": medivel["mede"][2],
                                    "folga": MINIMO * abs(medivel["mede"][2] - medivel["mede"][1]) / medivel["peso"]},
            "fortes": [{"texto": t, "confianca": achadas[k]["confianca"]} for k, t in fortes], "tendencia": _tendencia(sid, demos), "partidas": len(minhas),
            "treino": None if ultimo is None else max(0, int((time.time() - ultimo) // 86400)), "pausa": r["cansaco"]["alerta"],
            "oscila": consistencia.montar(analises, sid, minhas, [x["quando"] for x in treinos["sessoes"] + treinos["gravacoes"]])}
