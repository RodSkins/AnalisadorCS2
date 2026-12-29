"""Preparo para um jogo: o que se repete no histórico de cada jogador no mapa, o plano do grupo e o básico do mapa."""
import gzip, json, re
from collections import Counter
from functools import lru_cache
from itertools import combinations
from motor.mapas import MAPAS

CEDO = 20  # segundos de round
TROCA = 5  # segundos para vingar um companheiro (o mesmo de analise.py)
LADOS = {2: "TR", 3: "CT"}
LUGARES = {
    "BombsiteA": "bomb A", "BombsiteB": "bomb B", "CTSpawn": "base CT", "TSpawn": "base TR", "Middle": "meio", "Mid": "meio",
    "TopofMid": "topo do meio", "LowerMid": "baixo do meio", "SecondMid": "segundo meio", "Apartments": "apartamento",
    "PalaceInterior": "palácio", "PalaceAlley": "beco do palácio", "Connector": "conector", "SnipersNest": "janela",
    "Stairs": "escada", "Truck": "caminhão", "Shop": "mercado", "Ladder": "escada de mão", "BackAlley": "beco de trás",
    "TRamp": "rampa TR", "Ramp": "rampa", "Balcony": "varanda", "Library": "biblioteca", "Garage": "garagem", "Lobby": "lobby",
    "Outside": "lado de fora", "Tunnels": "túneis", "Vents": "dutos", "Bridge": "ponte", "Ruins": "ruínas", "Alley": "beco",
    "SideEntrance": "entrada lateral", "SideHall": "corredor lateral", "MainHall": "corredor principal", "House": "casa",
    "TSideUpper": "lado TR de cima", "TSideLower": "lado TR de baixo", "CTSideUpper": "lado CT de cima", "BackofB": "fundo do B",
    "OutsideLong": "saída do fundo", "Street": "rua", "MidDoors": "portas do meio", "OutsideA": "fora do A",
}
# o básico, válido em qualquer nível: [de TR], [de CT]
GERAIS = {
    "de_mirage": (["O meio decide: com ele você ataca o A pelo conector e o B pelo caminho curto. Smokes na janela e no conector ajudam a tomá-lo.",
                   "Para entrar no A, feche com smoke a base CT, a escada e o jungle antes de sair da rampa e do palácio."],
                  ["Não entregue o meio: quem segura janela e conector ajuda os dois bombs.",
                   "No B, atrase com molotov no apartamento e espere ajuda em vez de disputar sozinho."]),
    "de_inferno": (["Tome a Banana com molotov e flash antes de decidir o bomb; sem ela, o B fica fechado.",
                    "Para entrar no A, isole com smoke a biblioteca e o pit e saia do meio e do apartamento ao mesmo tempo."],
                   ["Use granadas cedo na Banana, mas recue vivo: retomar o B é difícil.",
                    "No apartamento e no meio, jogue em dupla, para a sua morte ser vingada."]),
    "de_nuke": (["Do lado de fora, atravesse só com uma parede de smokes; correr no aberto entrega o round.",
                 "No lobby, ameace o A pelo hut e pela squeaky ao mesmo tempo para dividir a defesa."],
                ["Os bombs ficam um em cima do outro: espere saber onde os TRs estão e troque de bomb rápido.",
                 "Avise cedo quando os TRs passarem pelo lado de fora; perder o secret deixa o B exposto."]),
    "de_ancient": (["O controle do meio permite dividir qualquer um dos bombs. Tome-o com smoke e flash, nunca sem granadas.",
                    "No B, entre pela rampa e pela lateral juntos; por um lado só, a defesa inteira mira no mesmo lugar."],
                   ["Dispute o meio com granadas e recue; perder um jogador ali cedo abre o mapa.",
                    "Na rampa do B, uma molotov no começo atrasa a entrada até a ajuda chegar."]),
    "de_anubis": (["Meio e canal dão acesso aos dois bombs: controle um deles antes de executar.",
                   "Entre no bomb por dois lados ao mesmo tempo; os ângulos longos punem quem vai sozinho."],
                  ["Segure o meio com ajuda: por ali os TRs dividem os dois bombs.",
                   "Guarde smoke e molotov para atrasar a entrada quando ouvir a execução."]),
    "de_dust2": (["No fundo (long), saia da porta com flash e em dupla.",
                  "Feche a porta do meio com smoke antes de atravessar para o caminho do A."],
                 ["No fundo, jogue com um companheiro ou flash; sozinho, recue e defenda de dentro do bomb.",
                  "No B, atrase o túnel com molotov e smoke e peça ajuda cedo."]),
    "de_overpass": (["Tome os banheiros e o conector antes de decidir: eles ligam o A ao B.",
                     "No B, entre pelo monster e pelo caminho curto juntos, com smoke na ponte e no fundo."],
                    ["Avance nos banheiros só com flash e com um caminho para recuar; perder alguém ali abre o A.",
                     "No B, molotov no caminho curto e no monster atrasa bem a entrada."]),
    "de_train": (["Os corredores entre os trens são longos: corte-os com smoke antes de atravessar.",
                  "Ataque o A por mais de uma entrada; por uma só, a defesa fica com a mira parada."],
                 ["Use os trens como cobertura e mude de posição depois de cada kill.",
                  "Troque de bomb pelo conector só quando souber onde os TRs estão; os dois bombs ficam longe um do outro, e um giro errado custa o round."]),
    "de_vertigo": (["Ganhe a rampa do A aos poucos, com granadas, antes de executar.",
                    "Ameace a escada do B quando a defesa gastar tudo na rampa."],
                   ["Guarde granadas para a rampa do A durante o round todo, não só no começo.",
                    "No B, jogue para atrasar a subida da escada: a ajuda chega rápido."]),
    "de_cache": (["O meio abre os dutos para o B e a highway para o A: tome-o com smoke e flash.",
                  "No A, saia do principal e da squeaky ao mesmo tempo."],
                 ["Segure o meio com ajuda: perdê-lo divide a defesa.",
                  "No B, jogue molotov na entrada principal e recue; não dispute sem cobertura."]),
}
_lidas = {}  # (análise, jogador) -> o que interessa da partida


def lugar(nome):
    return LUGARES.get(nome) or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", nome)


@lru_cache(maxsize=1)  # vários jogadores da mesma partida em seguida
def _abrir(pasta):
    return json.loads(gzip.decompress((pasta / "partida.json.gz").read_bytes()))


@lru_cache(maxsize=None)
def _plantadas(pasta):
    """Segundo em que a C4 foi plantada em cada round, ou None. Fica nos dados do replay, um arquivo por round."""
    segundos = []
    for n in range(len(_abrir(pasta)["inicios"])):
        planta = json.loads(gzip.decompress((pasta / f"round_{n}.json.gz").read_bytes()))["bomba"]["plantada"]
        segundos.append(planta and planta[0])
    return segundos


def _duelos(p, sid, lados):
    """Kills e mortes contra inimigos, com a posição dos dois."""
    saida, aberto = [], set()
    for m in p["mortes"]:
        if not m["inimigo"] or not m["de"]:  # queda, C4 ou fogo amigo
            continue
        abertura = m["round"] not in aberto
        aberto.add(m["round"])
        if sid not in (m["de"], m["em"]):
            continue
        matou = m["de"] == sid
        troca = None if matou else next((v["de"] for v in p["mortes"] if v["round"] == m["round"] and v["em"] == m["de"]
                                         and v["inimigo"] and v["de"] and 0 <= v["seg"] - m["seg"] <= TROCA), None)
        eu, ele = ("de", "em") if matou else ("em", "de")
        saida.append({"round": m["round"], "seg": m["seg"], "lado": lados.get(m["round"], (0,))[0], "matou": matou, "abertura": abertura,
                      "troca": troca, "arma": m["arma"], "hs": m["hs"], "rival": m[ele],
                      "lugar": m["l" + eu] or "", "lugar_rival": m["l" + ele] or "", "pos": m["p" + eu], "pos_rival": m["p" + ele]})
    return saida


def _da_partida(pasta, sid):
    chave = (str(pasta), sid)
    if chave not in _lidas:
        p = _abrir(pasta)
        x = next((j for j in p["jogadores"] if j["sid"] == sid), None)
        dados = None
        if x:
            lados = {r["round"]: (int(r["lado"]), r["venceu"]) for r in x["economia"]}
            dados = {"mapa": p["mapa"], "saldo": p["pontos"][x["time"]] - p["pontos"][1 - x["time"]], "lados": list(lados.values()),
                     "rating": {int(k): v for k, v in x["rating_lado"].items()}, "nome": x["nome"], "util": x["util"], "compras": {r["round"]: r["compra"] for r in x["economia"]},
                     "time": {j["sid"] for j in p["jogadores"] if j["time"] == x["time"]}, "duelos": _duelos(p, sid, lados)}
        _lidas[chave] = dados
    return _lidas[chave]


def _partidas(pastas, sid, mapa=None):
    saida = []
    for pasta in pastas:
        try:
            x = _da_partida(pasta, sid)
        except (OSError, ValueError, KeyError):
            continue
        if x and mapa in (None, x["mapa"]):
            saida.append(x)
    return saida


def mapas_e_colegas(pastas, sid, amigos=None):
    """O que dá para escolher: os mapas (jogados há menos tempo primeiro) e os amigos com histórico neste computador.
    `amigos` None: a lista da Steam não foi achada e entram todos os que jogaram com ele."""
    jogados, nomes, juntos, partidas = Counter(), {}, Counter(), Counter()
    for pasta in pastas:
        try:
            p = _abrir(pasta)
        except (OSError, ValueError):
            continue
        meu = next((j["time"] for j in p["jogadores"] if j["sid"] == sid), None)
        jogados[p["mapa"]] += meu is not None
        for j in p["jogadores"]:
            # adversários ficam de fora; numa demo sem mim (a que um colega mandou), entram todos
            if j["sid"] != sid and (meu in (None, j["time"]) if amigos is None else j["sid"] in amigos):
                nomes.setdefault(j["sid"], j["nome"])
                juntos[j["sid"]] += meu == j["time"]
                partidas[j["sid"]] += 1
    colegas = [{"sid": s, "nome": n, "juntos": juntos[s], "partidas": partidas[s]} for s, n in nomes.items()]
    return {"mapas": [{"mapa": m, "partidas": jogados[m]} for m in dict.fromkeys([*jogados, *MAPAS])],
            "so_amigos": amigos is not None,
            "colegas": sorted(colegas, key=lambda c: (-c["juntos"], -c["partidas"], c["nome"].lower()))}


def duelos_no_mapa(analises, sid, mapa):
    """Todos os duelos do jogador no mapa; `demo` diz de qual partida é cada um."""
    saida = []
    for ident, data, pasta in analises:
        for x in _partidas([pasta], sid, mapa):
            nomes = {j["sid"]: j["nome"] for j in _abrir(pasta)["jogadores"]}
            planta, compras = _plantadas(pasta), x["compras"]
            saida += [{**d, "demo": ident, "data": data, "rival": nomes.get(d["rival"], "?"), "compra": compras.get(d["round"], ""),
                       "plantada": planta[d["round"]] is not None and d["seg"] >= planta[d["round"]]} for d in x["duelos"]]
    return saida


# ---- cada jogador

def _s(n, palavra):
    return f"{n} {palavra}{'' if n == 1 else 's'}"


def _do_lado(partidas, lado, com_lugar=True):
    """(números, dicas) do jogador em um lado do mapa."""
    rounds = [v for x in partidas for l, v in x["lados"] if l == lado]
    duelos = [d for x in partidas for d in x["duelos"] if d["lado"] == lado]
    mortes, kills = [d for d in duelos if not d["matou"]], [d for d in duelos if d["matou"]]
    caiu, matou = (Counter(d["lugar"] for d in v if d["lugar"] and com_lugar) for v in (mortes, kills))
    notas = [(x["rating"][lado], sum(l == lado for l, _ in x["lados"])) for x in partidas if lado in x["rating"]]
    peso = sum(n for _, n in notas)
    dicas = []
    for onde, n in caiu.most_common(1):
        if n >= 3 and n >= .15 * len(mortes):
            k = matou[onde]
            dicas.append(["ruim" if k < n else "bom", f"Onde mais morre: {lugar(onde)}, com {n} das {len(mortes)} mortes e {_s(k, 'kill')} nesse lugar."
                          + (" Mude o ângulo ou espere ajuda." if k < n else " Mesmo assim, o lugar compensa.")])
    bons = [(k - caiu[o], k, o) for o, k in matou.items() if k >= 3 and k > caiu[o]]
    if bons:
        _, k, onde = max(bons)
        dicas.append(["bom", f"Onde mais rende: {lugar(onde)}, {k} kills e {_s(caiu[onde], 'morte')}."])
    abertas = [d for d in mortes if d["abertura"]]
    if len(abertas) >= 3 and len(abertas) >= .2 * len(rounds):
        onde, n = max(Counter(d["lugar"] for d in abertas if d["lugar"] and com_lugar).items(), key=lambda x: x[1], default=("", 0))
        dicas.append(["ruim", f"Foi a primeira morte do round em {len(abertas)} de {len(rounds)} rounds" + (f", {n} deles neste ponto: {lugar(onde)}." if n >= 2 else ".")
                      + (" Entre com flash ou deixe um companheiro ir na frente." if lado == 2 else " Não dispute o primeiro contato sozinho.")])
    cedo = sum(d["seg"] < CEDO for d in mortes)
    if cedo >= 3 and cedo >= .25 * len(mortes):
        dicas.append(["ruim", f"{cedo} de {len(mortes)} mortes foram nos primeiros {CEDO} s. Espere mais antes do primeiro duelo."])
    return {"rounds": len(rounds), "vencidos": sum(map(bool, rounds)), "kills": len(kills), "mortes": len(mortes),
            "rating": sum(r * n for r, n in notas) / peso if peso else None, "dicas": dicas}


def _jogador(todas, mapa, sid, nome):
    aqui = [x for x in todas if x["mapa"] == mapa]
    base = aqui or todas  # sem histórico no mapa, vale o geral, sem falar de lugares
    tr, ct = (_do_lado(base, lado, bool(aqui)) for lado in (2, 3))
    dicas = []
    if min(tr["rounds"], ct["rounds"]) >= 8 and None not in (tr["rating"], ct["rating"]) and abs(tr["rating"] - ct["rating"]) >= .2:
        fraco, a, b = ("TR", tr, ct) if tr["rating"] < ct["rating"] else ("CT", ct, tr)
        menor, maior = (f"{d['rating']:.2f}".replace(".", ",") for d in (a, b))
        dicas.append(["ruim", f"Lado mais fraco: {fraco}, com rating {menor} contra {maior} no outro."])
    mortes, sobras = tr["mortes"] + ct["mortes"], sum(x["util"]["perdidas"] for x in base)
    if mortes >= 8 and sobras >= .7 * mortes:
        dicas.append(["ruim", f"{sobras} granadas ficaram sem usar em {mortes} mortes. Jogue as granadas antes do duelo."])
    return {"sid": sid, "nome": nome, "partidas": len(aqui), "vitorias": sum(x["saldo"] > 0 for x in aqui), "total": len(todas),
            "dicas": dicas, "lados": [tr, ct]}


# ---- o grupo

def _plano(jogadores, historicos, mapa):
    """Quem faz o quê, comparando os jogadores escolhidos. `historicos`: as partidas de cada um."""
    nomes = [j["nome"] for j in jogadores]
    aqui = [[x for x in h if x["mapa"] == mapa] for h in historicos]
    plano = []

    # o grupo inteiro no mesmo time
    ids = {j["sid"] for j in jogadores}
    juntos = [x for x in aqui[0] if ids <= x["time"]]
    if juntos:
        lados = {l: [v for x in juntos for m, v in x["lados"] if m == l] for l in LADOS}
        texto = f"Juntos neste mapa: {_s(len(juntos), 'partida')}, {_s(sum(x['saldo'] > 0 for x in juntos), 'vitória')}."
        pct = {l: 100 * sum(map(bool, v)) / len(v) for l, v in lados.items() if len(v) >= 8}
        if len(pct) == 2:
            fraco = min(pct, key=pct.get)
            texto += f" Vocês venceram {pct[2]:.0f}% dos rounds de TR e {pct[3]:.0f}% dos de CT" + (f": combinem melhor o lado {LADOS[fraco]}." if abs(pct[2] - pct[3]) >= 15 else ".")
        plano.append(["", texto])

    # quem abre: no mapa se houver duelos suficientes, senão no geral
    for lado in LADOS:
        contas = []
        for nome, h, m in zip(nomes, historicos, aqui):
            for base, onde in ((m, "aqui"), (h, "em todos os mapas")):
                v = [d["matou"] for x in base for d in x["duelos"] if d["abertura"] and d["lado"] == lado]
                if len(v) >= 4:
                    contas.append((sum(v) / len(v), sum(v), len(v), nome, onde))
                    break
        if contas:
            taxa, g, n, nome, onde = max(contas)
            if taxa >= .5:
                plano.append(["bom", f"{'Quem vai na frente' if lado == 2 else 'Quem disputa o primeiro contato'} de {LADOS[lado]}: {nome}, que ganhou {g} de {n} primeiros duelos do round {onde}."])
            taxa, g, n, nome, onde = min(contas)
            if taxa <= .35:
                plano.append(["ruim", f"De {LADOS[lado]}, {nome} não deve ir na frente: ganhou {g} de {n} primeiros duelos do round {onde}. Melhor entrar logo atrás, para vingar quem for na frente."])

    # onde cada um rende mais no mapa
    for lado in LADOS:
        pontos = {}
        for nome, m in zip(nomes, aqui):
            saldo, kills = Counter(), Counter()
            for d in (d for x in m for d in x["duelos"] if d["lado"] == lado and d["lugar"]):
                saldo[d["lugar"]] += 1 if d["matou"] else -1
                kills[d["lugar"]] += d["matou"]
            bons = [(saldo[l], kills[l], l) for l in kills if kills[l] >= 3 and saldo[l] > 0]
            if bons:
                pontos.setdefault(max(bons)[2], []).append(nome)
        if sum(map(len, pontos.values())) >= 2:
            if len(pontos) == 1:
                (onde, quem), = pontos.items()
                plano.append(["", f"De {LADOS[lado]}, {' e '.join(quem)} rendem mais no mesmo ponto ({lugar(onde)}). Combinem quem fica lá."])
            else:
                plano.append(["bom", f"Posições de {LADOS[lado]}: " + "; ".join(f"{' e '.join(q)} em {lugar(o)}" for o, q in pontos.items()) + ". É onde cada um rende mais."])

    awp = [(sum(d["matou"] and d["arma"] == "awp" for x in h for d in x["duelos"]), nome, len(h)) for nome, h in zip(nomes, historicos)]
    kills, nome, n = max(awp)
    if kills >= 5:
        plano.append(["bom", f"AWP: {nome}, com {kills} kills de AWP em {_s(n, 'partida')}."])

    com = [(sum(x["util"]["dano_he"] + x["util"]["dano_fogo"] for x in h) / len(h), sum(x["util"]["cegados"] for x in h) / len(h), nome)
           for nome, h in zip(nomes, historicos) if len(h) >= 2]
    if len(com) >= 2:
        dano, cegos, nome = max(com, key=lambda x: x[0] + 10 * x[1])
        plano.append(["bom", f"Granadas de apoio: {nome}, com média de {dano:.0f} de dano e {str(round(cegos, 1)).replace('.', ',')} adversários cegados por partida."])

    # trocas entre cada dupla, em qualquer mapa, contra o que caberia a cada companheiro se fosse igual para todos
    mortas = [(d, len(x["time"]) - 1) for h in historicos for x in h for d in x["duelos"] if not d["matou"] and len(x["time"]) > 1]
    esperado = 100 * sum((d["troca"] is not None) / n for d, n in mortas) / len(mortas) if mortas else 0
    for (a, ha), (b, hb) in combinations(zip(jogadores, historicos), 2):
        mortes = trocas = 0
        for h, outro in ((ha, b), (hb, a)):
            for d in (d for x in h if outro["sid"] in x["time"] for d in x["duelos"] if not d["matou"]):
                mortes += 1
                trocas += d["troca"] == outro["sid"]
        taxa = 100 * trocas / mortes if mortes else 0
        if mortes >= 40 and esperado and not .6 * esperado < taxa < 1.4 * esperado:
            pouco = taxa < esperado
            plano.append(["ruim" if pouco else "bom", f"{a['nome']} e {b['nome']} vingam a morte um do outro {'menos' if pouco else 'mais'} que o normal: {taxa:.0f}% das vezes, contra {esperado:.0f}% esperados entre companheiros."
                          + (" Joguem mais perto." if pouco else "")])
    return plano


def preparo(pastas, mapa, sids):
    """Dicas de cada jogador no mapa e o plano do grupo; `sids` começa pelo dono do aplicativo."""
    historicos = [_partidas(pastas, s) for s in sids]
    dados = [(s, h) for s, h in zip(sids, historicos) if h]
    jogadores = [_jogador(h, mapa, s, h[0]["nome"]) for s, h in dados]
    return {"mapa": mapa, "gerais": GERAIS.get(mapa, ([], [])), "jogadores": jogadores,
            "plano": _plano(jogadores, [h for _, h in dados], mapa) if len(jogadores) > 1 else []}
