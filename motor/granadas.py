"""As granadas do jogador: quantas smokes caem num ponto conhecido e quantas flashes cegam alguém.

Os pontos conhecidos são os que o CS2Util publica (motor/csutil.py, consultado pelo app) mais os de mapas/granadas.json, que valem
sem internet: posições oficiais que a Valve põe no CS2 e de github.com/kellran/annotations (licença em mapas/granadas-licenca.txt).
`de` são os pés de quem joga e `para`, onde a smoke abre.
"""
import gzip, json, math, re, statistics
from collections import Counter
from functools import lru_cache
from motor import RAIZ, csutil, lugares

DO_LUGAR = 110  # unidades: folga entre o ponto do guia e a mão de quem jogou, que pula ou anda ao soltar
NO_PONTO = 150  # pouco mais que o raio da smoke (144)
CERTEIRA = 100  # 2,5 m: caiu num ponto conhecido, mesmo jogada de outro lugar
PERTO = 400     # até aqui foi a mesma granada, mal jogada; mais longe, era outra
METRO = .0254
_lidas = {}     # análise -> granadas da partida


@lru_cache(maxsize=1)
def guia():
    return json.loads((RAIZ / "mapas" / "granadas.json").read_text(encoding="utf-8"))


_juntas = {}  # mapa -> (lista do CS2Util usada, resultado)


def referencia(mapa):
    """Smokes conhecidas do mapa: as do CS2Util e, do guia, as que ele não tem. Quem está nos dois fica com o nome do guia."""
    deles, nossas = csutil.lista(mapa), guia().get(mapa, [])
    if mapa not in _juntas or _juntas[mapa][0] is not deles:
        def par(a, b):
            return 0 in (a["lado"], b["lado"]) or a["lado"] == b["lado"]
        def iguais(a, b):
            return par(a, b) and math.dist(a["de"][:2], b["de"][:2]) <= DO_LUGAR and math.dist(a["para"][:2], b["para"][:2]) <= NO_PONTO
        com_nome = []
        for x in deles:
            longe, nome = min(((math.dist(x["para"][:2], g["para"][:2]), g["nome"]) for g in nossas if par(x, g)), default=(math.inf, ""))
            com_nome.append({**x, "nome": nome if longe <= CERTEIRA else ""})
        _juntas[mapa] = deles, com_nome + [g for g in nossas if not any(iguais(x, g) for x in deles)]
    return _juntas[mapa][1]


def _ler(arq):
    return json.loads(gzip.decompress(arq.read_bytes()))


def _da_partida(pasta):
    """(mapa, [{round, seg, tipo, sid, lado, de, para, cegou}]); `cegou` é [adversários, companheiros], ou None se a análise não tem isso."""
    if str(pasta) not in _lidas:
        p = _ler(pasta / "partida.json.gz")
        sids, saida = {j["nome"]: j["sid"] for j in p["jogadores"]}, []
        for n in range(len(p["inicios"])):
            r = _ler(pasta / f"round_{n}.json.gz")
            for tipo, seg, _, x, y, nome in r["efeitos"]:
                sid = sids.get(nome)
                voos = [v for v in r["voos"] if v[0] == tipo and v[1] == nome and v[2][0][0] <= seg]
                if not sid or not voos:
                    continue
                voo = min(voos, key=lambda v: abs(v[2][-1][0] - seg) + math.dist(v[2][-1][1:], (x, y)) / 100)[2]
                def quadro(s):
                    return {q[0]: q for q in r["quadros"][min(len(r["quadros"]) - 1, int(s / r["passo"]))]}
                eu = quadro(voo[0][0]).get(sid)
                if not eu:
                    continue
                cegou = None
                if tipo == "flash" and "cegos" in r:
                    lados = [q[5] for c in r["cegos"] if abs(c[0] - seg) < .06 and (q := quadro(seg).get(c[1])) and c[1] != sid]
                    cegou = [sum(l != eu[5] for l in lados), sum(l == eu[5] for l in lados)]
                saida.append({"round": n, "seg": round(voo[0][0], 1), "tipo": tipo, "sid": sid, "lado": eu[5], "de": voo[0][1:], "pes": eu[1:4], "para": [x, y], "cegou": cegou})
        _lidas[str(pasta)] = p["mapa"], saida
    return _lidas[str(pasta)]


def mapa_de(pasta):
    return _da_partida(pasta)[0]


def do_guia(lista, g):
    """(smoke conhecida, distância em unidades até o ponto dela) de uma jogada do mesmo lugar, ou None se é outra."""
    perto = [(math.dist(g["para"], x["para"][:2]), i) for i, x in enumerate(lista)
             if x["tipo"] == g["tipo"] and x["lado"] in (0, g["lado"]) and math.dist(g["de"], x["de"][:2]) <= DO_LUGAR]
    longe, i = min(perto, default=(math.inf, 0))
    return (lista[i], longe) if longe <= PERTO else None


def conferir(lista, g):
    """(situação, smoke conhecida ou None, distância até o ponto): certa, perto (saiu do lugar certo e fugiu) ou fora (não é conhecida)."""
    achou = do_guia(lista, g)
    if achou and achou[1] <= NO_PONTO:
        return "certa", *achou
    longe, i = min(((math.dist(g["para"], x["para"][:2]), i) for i, x in enumerate(lista) if x["lado"] in (0, g["lado"])), default=(math.inf, 0))
    if longe <= CERTEIRA:
        return "certa", lista[i], longe
    return ("perto", *achou) if achou else ("fora", None, None)


def no_ponto(pasta):
    """{jogador: (100 x quantas caíram no ponto, quantas saíram de um lugar conhecido)}, só smokes."""
    mapa, jogadas = _da_partida(pasta)
    saida = {}
    for g in jogadas:
        if g["tipo"] == "smoke" and (achou := do_guia(referencia(mapa), g)):
            a, n = saida.get(g["sid"], (0, 0))
            saida[g["sid"]] = a + 100 * (achou[1] <= NO_PONTO), n + 1
    return saida


def de_todos(pasta):
    """{jogador: [{tipo, round, seg, nome, situacao}]} das smokes e flashes da partida, para a aba Utilitárias."""
    mapa, jogadas = _da_partida(pasta)
    saida = {}
    for g in sorted(jogadas, key=lambda g: (g["round"], g["seg"])):
        if g["tipo"] == "fogo" or g["tipo"] == "he":
            continue
        alvo = None
        if g["tipo"] == "smoke":
            situacao, alvo, _ = conferir(referencia(mapa), g)
        else:
            situacao = "sem" if g["cegou"] is None else "adversario" if g["cegou"][0] else "companheiro" if g["cegou"][1] else "ninguem"
        onde = _destino(alvo, mapa) if alvo else _lugar(g["pes"], mapa)
        saida.setdefault(g["sid"], []).append({"tipo": g["tipo"], "round": g["round"], "seg": g["seg"], "nome": onde, "situacao": situacao})
    return saida


def _lugar(pos, mapa):
    return lugares.lugar(lugares.em(mapa, pos), mapa) if mapa in lugares.POSICOES else ""


def _destino(x, mapa):
    """Nome de onde a smoke abre: o do guia, se houver, ou o lugar do mapa."""
    nome = re.sub(r", d[aeo] .*", "", x["nome"])  # "caverna, da base CT": de onde saiu aparece à parte
    return re.sub(r"\{(\w+)\}", lambda o: lugares.lugar(o[1], mapa), nome) or _lugar(x["para"], mapa)


def _flashes(minhas, mapa):
    com = [g for g in minhas if g["cegou"]]
    if not com:
        return None
    falhas, todas = Counter(), Counter()
    for g in com:
        onde = _lugar(g["pes"], mapa)
        todas[onde] += 1
        falhas[onde] += not g["cegou"][0]
    return {"total": len(com), "adversario": sum(g["cegou"][0] > 0 for g in com), "companheiro": sum(g["cegou"][0] == 0 < g["cegou"][1] for g in com),
            "ninguem": sum(g["cegou"] == [0, 0] for g in com), "onde": [[l, n, todas[l]] for l, n in falhas.most_common(3) if n > 1]}


@lru_cache(maxsize=None)
def _so_o_mapa(pasta):
    return _ler(pasta / "partida.json.gz")["mapa"]


def _partidas(analises, mapa):
    """[(data em segundos, mapa, jogadas)] das análises deste mapa que dão para ler."""
    partidas = []
    for _, data, pasta in analises:
        try:
            if pasta and _so_o_mapa(pasta) != mapa:
                continue
            partidas.append((data, *_da_partida(pasta)))
        except (OSError, ValueError, KeyError):
            continue
    return partidas


def _link(x, mapa):
    """Página da smoke no CS2Util; as que só o guia tem levam à página do mapa."""
    return csutil.pagina(mapa) + ("/smoke/" + x["url"] if x.get("url") else "")


def no_mapa(analises, sid, mapa):
    """As smokes e flashes do jogador no mapa. `analises`: [(identificador, data em segundos, pasta)]."""
    consulta = csutil.situacao(mapa)  # antes da lista: se a consulta terminar no meio, a tela ainda pergunta de novo
    lista, minhas, dos_outros = referencia(mapa), [], Counter()
    for _, _, jogadas in _partidas(analises, mapa):
        for g in jogadas:
            if g["sid"] == sid:
                minhas.append(g)
            elif g["tipo"] == "smoke" and (achou := do_guia(lista, g)) and achou[1] <= NO_PONTO:
                dos_outros[next(i for i, x in enumerate(lista) if x is achou[0]), g["lado"]] += 1
    grupos, sei, fora = {}, [], 0
    for g in minhas:
        if g["tipo"] != "smoke":
            continue
        situacao, x, longe = conferir(lista, g)
        if situacao == "fora":
            fora += 1
            continue
        nome, de = _destino(x, mapa), _lugar(g["pes"], mapa)
        c = grupos.setdefault((nome, de, g["lado"]), {"nome": nome, "de": de, "lado": g["lado"], "certas": 0, "fugiram": [], "link": _link(x, mapa)})
        if situacao == "certa":
            c["certas"] += 1
            sei.append((g["lado"], x["para"]))
        else:
            c["fugiram"].append(longe * METRO)
    aprender = []
    for (i, lado), n in dos_outros.most_common():
        x = lista[i]
        if n < 2 or len(aprender) == 3:
            break
        if any(l == lado and math.dist(p[:2], x["para"][:2]) <= NO_PONTO for l, p in sei):
            continue
        sei.append((lado, x["para"]))  # a mesma smoke, de outro lugar, não conta como mais uma
        aprender.append({"nome": _destino(x, mapa), "de": _lugar(x["de"], mapa), "lado": lado, "vezes": n, "link": _link(x, mapa)})
    smokes = [{**c, "fugiram": len(c["fugiram"]), "longe": round(statistics.median(c["fugiram"])) if c["fugiram"] else None} for c in grupos.values()]
    # a que mais foge do ponto, entre as que ele já jogou 3 vezes ou mais
    falham = [c for c in smokes if c["certas"] + c["fugiram"] > 2 and c["certas"] / (c["certas"] + c["fugiram"]) < .7]
    return {"mapa": mapa, "smokes": sorted(smokes, key=lambda c: -c["certas"] - c["fugiram"]), "fora": fora, "aprender": aprender,
            "treinar": max(falham, key=lambda c: c["fugiram"], default=None),
            "flashes": _flashes(minhas, mapa), "pagina": csutil.pagina(mapa), "conhecidas": len(lista), **consulta}


def alvos(analises, sid, mapa=None):
    """O que treinar pelo nome: {"smoke": a que mais foge do ponto, "aprender": a que os outros acertam, "flash": [lugar, falhas, total, mapa]}, ou None em cada."""
    mapas = [mapa] if mapa else list(dict.fromkeys(_so_o_mapa(pasta) for _, _, pasta in analises))
    d = [no_mapa(analises, sid, m) for m in mapas if m in guia()]
    flashes = [(*x["flashes"]["onde"][0], x["mapa"]) for x in d if x["flashes"] and x["flashes"]["onde"]]
    return {"smoke": max(({**x["treinar"], "mapa": x["mapa"]} for x in d if x["treinar"]), key=lambda s: s["fugiram"], default=None),
            "aprender": max(({**a, "mapa": x["mapa"]} for x in d for a in x["aprender"][:1]), key=lambda a: a["vezes"], default=None),
            "flash": max(flashes, key=lambda f: f[1], default=None)}


def treinos(chave, alvos):
    """Os treinos para uma medida, citando a smoke e o lugar que os números apontam. O primeiro é o principal; nunca vem vazio."""
    def smoke(s):
        return f"{s['nome']}{', jogada de ' + s['de'] if s['de'] else ''}, na {_mapa(s['mapa'])}"
    s, a, f = alvos["smoke"], alvos["aprender"], alvos["flash"]
    de_smoke = [f"Smoke {smoke(s)}: caiu no ponto em {s['certas']} de {s['certas'] + s['fugiram']}. Acerte 5 seguidas no mapa vazio."] if s else []
    de_smoke += [f"Aprenda a smoke {smoke(a)}: os outros acertam nas suas partidas e você ainda não joga."] if a else []
    de_flash = [f"Flash jogada de {f[0]}, na {_mapa(f[3])}: {f[1]} de {f[2]} não cegaram adversário. Treine 5 que estourem logo que passam do canto."] if f and f[0] else []
    geral = ["No mapa vazio: 3 flashes que estourem assim que passam do canto, sem dar tempo de virar o rosto."]
    if chave in ("uso", "cegar", "aliado"):
        return (de_flash or geral) + de_smoke[:1]
    return (de_smoke + de_flash or geral)[:2]


def _mapa(m):
    return m.removeprefix("de_").capitalize()
