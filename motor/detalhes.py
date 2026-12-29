"""O que as abas Detalhes, Utilitárias e Duelos mostram dos 10 jogadores de uma partida, além do que já está em `partida.json.gz`.

Tiros, trocas e granadas que sobraram saem dos dados do replay e existem em toda análise. Mira e flashes por dupla vêm de
`raiox.json.gz` e faltam nas análises antigas, cuja demo já foi apagada.
"""
import math, statistics
from functools import lru_cache
from motor import raiox
from motor.raiox import _ler, _quadro

PRECOS = {"Smoke Grenade": 300, "Flashbang": 200, "High Explosive Grenade": 300, "Molotov": 400, "Incendiary Grenade": 500, "Decoy Grenade": 50}
PRAZO = 4    # segundos para vingar; com 4, e não 5, as contas batem com as do Leetify
ANTES = 2    # ver o assassino até 2 s antes também conta
PERTO = 315  # 8 m
MINIMO = {"a_vista": 40, "cabeca": 15, "acerto": 40, "ate_acertar": 8}  # abaixo disso o número é só indício


def trocas(p, rounds, vistos=None):
    """{jogador: {vingar: [chances, tentou, conseguiu], vingado: [chances, tentaram, conseguiram]}}.

    Chance: ele viu o assassino pouco antes da morte do companheiro ou nos segundos seguintes. `vistos`: {(round, quem, adversário):
    [(desde, até) que segundo o teve à vista]}; sem isso, nas análises antigas, vale quem estava perto do companheiro. Tentou: atirou com o assassino ainda vivo."""
    time = {j["sid"]: j["time"] for j in p["jogadores"]}
    saida = {s: {"vingar": [0, 0, 0], "vingado": [0, 0, 0]} for s in time}
    for i, m in enumerate(p["mortes"]):
        if not m["inimigo"] or not m["de"] or m["em"] not in time:
            continue
        n, seg = m["round"], m["seg"]
        vivos = _quadro(rounds[n], seg)
        caiu = vivos.get(m["em"])
        if not caiu:
            continue
        queda = next((v for v in p["mortes"][i + 1:] if v["round"] == n and v["em"] == m["de"] and v["seg"] - seg <= PRAZO), None)
        fim, vingou = (queda["seg"], queda["de"] if queda["inimigo"] else None) if queda else (seg + PRAZO, None)
        aliados = [s for s in vivos if s != m["em"] and time.get(s) == time[m["em"]]]
        podiam = {s for s in aliados if s == vingou or (any(de <= fim and ate >= seg - ANTES for de, ate in vistos.get((n, s, m["de"]), ())) if vistos is not None
                                                        else math.dist(vivos[s][1:4], caiu[1:4]) <= PERTO)}
        if not podiam:
            continue
        tentaram = {s for t, s in rounds[n]["disparos"] if seg <= t <= fim + .02 and s in podiam} | ({vingou} & podiam)
        for s in podiam:
            for k, vale in enumerate((True, s in tentaram, s == vingou)):
                saida[s]["vingar"][k] += vale
        for k, vale in enumerate((True, bool(tentaram), vingou in podiam)):
            saida[m["em"]]["vingado"][k] += vale
    return saida


def sobras(p, rounds):
    """{jogador: dinheiro em granadas que ele ainda carregava, em média, ao morrer}."""
    gastos = {}
    for m in p["mortes"]:
        rodada = rounds[m["round"]]
        eu = _quadro(rodada, m["seg"]).get(m["em"])
        if eu:
            gastos.setdefault(m["em"], []).append(sum(PRECOS.get(i, 0) for i in rodada["inventarios"][eu[12]]))
    return {s: round(statistics.fmean(v)) for s, v in gastos.items()}


def _pct(parte, total):
    return round(100 * parte / total, 1) if total else None


def mira(x, base):
    """{jogador: {medida: [valor, amostras, mínimo para valer]}}. `base`: as medidas do Raio-X nesta partida."""
    saida = {}
    for sid, j in x["jogadores"].items():
        tiros, acertos, cabeca, vistos, certos = j["balas"]
        tempos = [c[11] for c in j["contatos"] if c[11] is not None]
        novas = {"a_vista": (_pct(certos, vistos), vistos), "acerto": (_pct(acertos, tiros), tiros), "cabeca": (_pct(cabeca, acertos), acertos),
                 "ate_acertar": (round(statistics.median(tempos), 2) if tempos else None, len(tempos))}
        saida[sid] = {**base.get(sid, {}), **{k: [*v, MINIMO[k]] for k, v in novas.items()}}
    return saida


def contra(x):
    """{jogador: {adversário: {tiros, acertos, mira, ate_acertar, cegou, tempo_cego, cego_morreu}}}: só entre os dois."""
    saida = {}

    def par(a, b):
        return saida.setdefault(a, {}).setdefault(b, {"tiros": 0, "acertos": 0, "mira": None, "ate_acertar": None, "cegou": 0, "tempo_cego": 0, "cego_morreu": 0})
    for sid, j in x["jogadores"].items():
        for rival, (tiros, acertos) in j["contra"].items():
            par(sid, rival).update(tiros=tiros, acertos=acertos)
        graus, tempos = {}, {}
        for c in j["contatos"]:
            graus.setdefault(c[2], []).append(math.hypot(c[4], c[5]))
            if c[11] is not None:
                tempos.setdefault(c[2], []).append(c[11])
        for rival, v in graus.items():
            par(sid, rival)["mira"] = round(statistics.median(v), 1)
        for rival, v in tempos.items():
            par(sid, rival)["ate_acertar"] = round(statistics.median(v), 2)
    for _, _, quem, alvo, dura, morreu in x["cegueiras"]:
        d = par(quem, alvo)
        d["cegou"] += 1
        d["tempo_cego"] = round(d["tempo_cego"] + dura, 1)
        d["cego_morreu"] += morreu
    return saida


@lru_cache(maxsize=8)
def montar(pasta):
    p = _ler(pasta / "partida.json.gz")
    rounds = [_ler(pasta / f"round_{n}.json.gz") for n in range(len(p["inicios"]))]
    try:
        x = _ler(pasta / "raiox.json.gz")
    except FileNotFoundError:
        x = None
    tiros = {}
    for r in rounds:
        for _, s in r["disparos"]:
            tiros[s] = tiros.get(s, 0) + 1
    # as análises feitas antes destas medidas têm o Raio-X, mas não os acertos
    novo, vistos = bool(x) and "cegueiras" in x, None
    if novo:
        vistos = {}
        for s, j in x["jogadores"].items():
            for c in j["contatos"]:
                vistos.setdefault((c[0], s, c[2]), []).append((c[1], c[12]))
    return {"tiros": tiros, "trocas": trocas(p, rounds, vistos), "completa": novo, "sobras": sobras(p, rounds),
            "mira": mira(x, raiox.mira(pasta)) if novo else raiox.mira(pasta) if x else {}, "contra": contra(x) if novo else {}}
