"""Tela Raio-X: junta as partidas do jogador e responde onde ele perde duelos, granadas e dinheiro.

Usa `raiox.json.gz` (motor/mecanica.py) e o que já havia em `partida.json.gz` e nos rounds do replay. As análises
feitas antes do Raio-X e cuja demo foi apagada não têm o primeiro arquivo: entram só no que dá para calcular sem ele.
"""
import gzip, json, math, os, statistics, time, zlib
from functools import lru_cache
from motor import RAIZ, lugares

PERTO = 1000             # 25 m: distância em que um companheiro consegue cobrir ou vingar
PRAZO_TROCA = 5          # segundos em que ainda é uma troca (o mesmo de analise.py)
TROCA_BOA = 3
CEDO = 25                # segundos de round
LONGE = 20               # metros
SESSAO = 3 * 3600        # intervalo entre partidas que começa outra sessão
FAIXA = 5000             # as faixas (cores) do Premier vão de 5.000 em 5.000
PREMIER = 11
COMPRAR = 20              # segundos de round em que ainda dá para comprar
VERSAO = format(zlib.crc32((RAIZ / "motor" / "raiox.py").read_bytes()), "08x")  # refaz o cruzamento quando o cálculo muda
GRANADAS = {"Smoke Grenade", "Flashbang", "High Explosive Grenade", "Molotov", "Incendiary Grenade", "Decoy Grenade"}
FORTES = {"AK-47", "M4A4", "M4A1-S", "Galil AR", "FAMAS", "AUG", "SG 553", "AWP", "SCAR-20", "G3SG1"}

# medida: (nome, unidade, menor é melhor, usa mediana, mínimo de amostras para valer)
MEDIDAS = {
    "parado": ("Tiro parado", "%", False, False, 15),
    "inicio": ("Acerto nas balas 1 a 3", "%", False, False, 40),
    "recuo": ("Acerto nas balas 4 a 10", "%", False, False, 40),
    "mira": ("Distância da mira até a cabeça", "°", True, True, 20),
    "reacao": ("Tempo até o primeiro tiro", " s", True, True, 15),
    "hs": ("Kills de headshot", "%", False, False, 10),
    "gratis": ("Mortes de graça", "%", True, False, 10),
    "troca": ("Companheiros vingados em 3 s", "%", False, False, 8),
    "granadas": ("Granadas perdidas", "%", True, False, 15),
}
# o que treinar para cada medida: (minutos, exercício)
TREINOS = {
    "parado": [(5, "No 5e_aimhub com bots parados: ande de lado, toque a tecla contrária e só então dê 1 tiro. Se errar, é provável que ainda estivesse andando."),
               (3, "Mata-mata só com AK ou M4: proibido atirar com a tecla de andar apertada.")],
    "inicio": [(5, "No 5e_aimhub: rajadas de 3 balas na cabeça, a 15–20 m, soltando o botão entre elas."),
               (3, "Mata-mata só com toques de 1 a 3 balas.")],
    "recuo": [(5, "Mapa de recuo ou parede: 10 balas de AK e 10 de M4 num ponto só, 10 vezes cada."),
              (3, "No 5e_aimhub: rajadas de 7 a 10 balas em bots a até 15 m. Mais longe que isso, solte e recomece.")],
    "mira": [(5, "No mapa que você mais joga, vazio: ande pelas entradas com a mira na altura da cabeça, já no canto que vai abrir."),
             (3, "Mapa de prefire: pare a mira no canto antes de aparecer, sem corrigir depois.")],
    "reacao": [(4, "No 5e_aimhub, modo de reação: dê 1 tiro só em cada bot que surgir."),
               (4, "Mata-mata segurando um ângulo só, de rifle, sem sair do lugar.")],
    "hs": [(5, "Mata-mata só headshot, de AK ou USP."), (3, "No 5e_aimhub: 50 bots só na cabeça, sem pressa.")],
    "gratis": [(3, "Antes de jogar: reveja no replay 2D as suas 3 últimas mortes de graça."),
               (5, "Mata-mata: depois de cada kill, volte para trás de algo antes de recarregar.")],
    "troca": [(3, "Reveja no replay 2D as mortes que você não vingou: onde você estava quando o companheiro caiu?"),
              (5, "Mata-mata: mire sempre onde alguém acabou de morrer, para se acostumar a vingar rápido.")],
    "granadas": [(8, "Mapa vazio com sv_cheats 1 e sv_grenade_trajectory_prac_pipreview 1: 2 smokes, 2 flashes e 1 molotov do mapa que você mais joga.")],
}


def _ler(arq):
    return json.loads(gzip.decompress(arq.read_bytes()))


# ---- uma partida

@lru_cache(maxsize=None)
def _partida(pasta):
    """Os lugares são ajustados aqui, e não no que fica guardado, porque o jogador pode redesenhá-los."""
    dados = _guardada(pasta)
    for j in dados["jogadores"].values():
        for m in j["mortes"]:
            m["lugar"] = lugares.onde(dados["mapa"], m["lugar"], m["pos"])
    return dados


def _guardada(pasta):
    """Números de uma partida. O cálculo leva perto de 1 s, então fica guardado ao lado da análise."""
    arq = pasta / f"cruzado-{VERSAO}.json.gz"
    try:
        return _ler(arq)
    except (FileNotFoundError, EOFError, ValueError):
        pass
    dados = _cruzar(pasta)
    try:
        for velho in pasta.glob("cruzado-*"):
            velho.unlink()
        parte = arq.with_name(f"{arq.name}.{os.urandom(4).hex()}.parte")
        parte.write_bytes(gzip.compress(json.dumps(dados).encode("utf-8"), 5))
        os.replace(parte, arq)
    except OSError:
        pass  # sem gravar, só fica mais lento na próxima vez
    return dados


def _cruzar(pasta):
    """{jogadores: {jogador: números}} de todos: os outros servem para a comparação por faixa."""
    p = _ler(pasta / "partida.json.gz")
    try:
        x = _ler(pasta / "raiox.json.gz")
    except FileNotFoundError:
        x = None
    rounds = [_ler(pasta / f"round_{n}.json.gz") for n in range(len(p["inicios"]))]
    lados = [{j[0]: j[5] for q in r["quadros"][:1] for j in q} for r in rounds]
    compras = [_depois_da_compra(r) for r in rounds]
    valores = [{} for _ in rounds]  # equipamento de todos, com o que compraram já com o round rolando
    for j in p["jogadores"]:
        for e in j["economia"]:
            valores[e["round"]][j["sid"]] = e["valor"] + compras[e["round"]].get(j["sid"], (0, 0))[1]
    trocas = _trocas(p, rounds, lados)
    saida = {}
    for j in p["jogadores"]:
        sid = j["sid"]
        meu = {"nome": j["nome"], "mortes": _mortes(p, x, rounds, lados, sid), "trocas": trocas.get(sid, []),
               "compras": _compras(p, x, rounds, lados, valores, compras, j), "kills": [[m["round"], m["hs"]] for m in p["mortes"]
                                                                               if m["de"] == sid and m["inimigo"]],
               "duelos": None, "rajadas": None, "contatos": None, "granadas": None, "pontuacao": None}
        if x:
            meu.update(x["jogadores"].get(sid, {"duelos": [], "rajadas": [], "contatos": []}))
            meu["granadas"] = [g[:6] + g[7:] for g in x["granadas"] if g[6] == sid]
            meu["pontuacao"] = x["pontuacao"].get(sid)
        meus, deles = p["pontos"][j["time"]], p["pontos"][1 - j["time"]]
        meu["placar"] = [meus, deles]
        meu["resultado"] = (meus > deles) - (meus < deles)
        meu["amostras"] = _amostras(meu)
        saida[sid] = meu
    return {"mapa": p["mapa"], "radar": p["radar"], "pontos": p["pontos"], "completa": bool(x), "rounds": len(rounds), "jogadores": saida,
            "minutos": round((p["inicios"][-1] - p["inicios"][0]) / 64 / 60 + rounds[-1]["fim"] / 60)}


def _amostras(j):
    """Listas que podem ser somadas entre partidas: 100/0 para as de porcentagem, o valor medido para as outras."""
    def sim_nao(lista):
        return [100 if v else 0 for v in lista]

    def balas(de, ate):
        return sim_nao(b == "1" for r in j["rajadas"] or () for b in r[2][de:ate])
    return {"parado": sim_nao(d[2] <= d[3] for d in j["duelos"] or ()), "inicio": balas(0, 3), "recuo": balas(3, 10),
            "mira": [math.hypot(c[4], c[5]) for c in j["contatos"] or ()],
            "reacao": [c[6] for c in j["contatos"] or () if c[6] is not None],
            "hs": sim_nao(hs for _, hs in j["kills"]), "gratis": sim_nao(m["motivos"] for m in j["mortes"]),
            "troca": sim_nao(t["segundos"] is not None and t["segundos"] <= TROCA_BOA for t in j["trocas"]),
            "granadas": sim_nao(g[6] for g in j["granadas"] or ())}


def mira(pasta):
    """{jogador: {medida: [valor, amostras, amostras para valer]}} de todos, numa partida só; vazio na análise antiga, sem a demo."""
    p = _partida(pasta)
    if not p["completa"]:
        return {}
    return {sid: {k: [_valor(k, j["amostras"][k]), len(j["amostras"][k]), MEDIDAS[k][4]] for k in ("parado", "mira", "reacao", "inicio", "recuo")}
            for sid, j in p["jogadores"].items()}


def _quadro(rodada, seg):
    """Jogadores vivos logo antes do instante: {sid: [sid, x, y, z, ...]}."""
    i = min(max(math.ceil(seg / rodada["passo"]) - 1, 0), len(rodada["quadros"]) - 1)
    return {j[0]: j for j in rodada["quadros"][i]}


def _mortes(p, x, rounds, lados, sid):
    """Toda morte do jogador, com os motivos que a tornam evitável."""
    recarregando = {tuple(r) for r in x["recarregando"]} if x else set()
    saida = []
    for i, m in enumerate(p["mortes"]):
        if m["em"] != sid or not m["inimigo"]:
            continue
        n, seg = m["round"], m["seg"]
        vivos = _quadro(rounds[n], seg)
        eu, lado = vivos.get(sid), lados[n].get(sid)
        aliados = [j for s, j in vivos.items() if s != sid and lados[n].get(s) == lado]
        perto = min((math.dist(j[1:4], eu[1:4]) for j in aliados), default=None) if eu else None
        trocada = any(v["em"] == m["de"] and v["inimigo"] and 0 <= v["seg"] - seg <= PRAZO_TROCA for v in p["mortes"][i + 1:] if v["round"] == n)
        motivos = []
        if eu and eu[11] in GRANADAS:
            motivos.append("granada")
        if (n, sid) in recarregando:
            motivos.append("recarga")
        # sozinho por escolha: havia companheiro vivo, mas ninguém perto, e a morte ficou sem troca
        if perto is not None and perto > PERTO and not trocada:
            motivos.append("sozinho")
        saida.append({"round": n, "seg": seg, "motivos": motivos, "trocada": trocada, "lugar": m["lem"], "pos": m["pem"],
                      "aliado": None if perto is None else round(perto * .0254), "cedo": seg < CEDO})
    return saida


def _trocas(p, rounds, lados):
    """{jogador: [companheiros que caíram perto dele e quanto ele demorou para vingar]}."""
    saida = {}
    for i, m in enumerate(p["mortes"]):
        if not m["inimigo"] or not m["de"]:
            continue
        n, vivos = m["round"], _quadro(rounds[m["round"]], m["seg"])
        caiu = vivos.get(m["em"])
        if not caiu:
            continue
        vinganca = next((v for v in p["mortes"][i + 1:] if v["round"] == n and v["em"] == m["de"] and v["seg"] - m["seg"] <= PRAZO_TROCA), None)
        for s, j in vivos.items():
            if s == m["em"] or lados[n].get(s) != lados[n].get(m["em"]) or math.dist(j[1:4], caiu[1:4]) > PERTO:
                continue
            outro = vinganca and vinganca["de"] != s
            if outro and vinganca["seg"] - m["seg"] <= TROCA_BOA:
                continue  # um companheiro vingou primeiro: não faltou nada
            saida.setdefault(s, []).append({
                "round": n, "seg": m["seg"], "quem": m["em"], "metros": round(math.dist(j[1:4], caiu[1:4]) * .0254),
                "segundos": round(vinganca["seg"] - m["seg"], 2) if vinganca and not outro else None})
    return saida


def _depois_da_compra(rodada):
    """{jogador: (como ele estava depois da última compra, quanto gastou desde o começo do round)}."""
    primeiro, menor = {}, {}
    for q in rodada["quadros"][:int(COMPRAR / rodada["passo"])]:
        for j in q:
            primeiro.setdefault(j[0], j[10])
            if j[0] not in menor or j[10] < menor[j[0]][10]:
                menor[j[0]] = j
    return {s: (j, primeiro[s] - j[10]) for s, j in menor.items()}


def _grana(v):
    return f"${v:,.0f}".replace(",", ".")


def _compras(p, x, rounds, lados, valores, compras, jogador):
    """Compra de cada round e o que nela não valeu a pena. `erro` vazio: nada a apontar."""
    sid, saida = jogador["sid"], []
    trocou = next((n for n in range(1, len(lados)) if lados[n].get(sid) and lados[n - 1].get(sid) and lados[n][sid] != lados[n - 1][sid]), None)
    pistolas = {0, trocou}
    for e in jogador["economia"]:
        n, lado = e["round"], e["lado"]
        if sid not in compras[n]:
            continue
        eu, depois = compras[n][sid]
        valor = valores[n][sid]
        time_ = [v for s, v in valores[n].items() if s != sid and lados[n].get(s) == lado]
        do_time = statistics.median(time_) if time_ else valor
        itens = rounds[n]["inventarios"][eu[12]]
        sobra, colete = eu[10], eu[7]
        gasto = x["gastos"][n].get(sid) if x else None
        gasto = None if gasto is None else gasto + depois
        sobreviveu = n - 1 not in pistolas and n > 0 and not jogador["por_round"][n - 1]["d"]
        guardou = gasto < 1500 if gasto is not None else sobreviveu  # a arma veio do round anterior
        ganhou_dois = n - 2 in pistolas and n >= 2 and all(p["vencedores"][k] == lado for k in (n - 1, n - 2))
        erro = texto = ""
        if n not in pistolas:
            if do_time < 1800 and valor >= 2500 and not guardou:
                erro, texto = "forcou", f"Comprou {_grana(valor)} com o time em eco ({_grana(do_time)})"
            elif do_time >= 3500 and valor < 2000 and sobra >= 2500:
                erro, texto = "faltou", f"Jogou com só {_grana(valor)} em equipamento e {_grana(sobra)} guardados, com o time todo armado"
            elif ganhou_dois and gasto is not None and gasto >= 2700:
                erro, texto = "bonus", f"Gastou {_grana(gasto)} no round bônus, em vez de seguir com a arma que já tinha"
            elif FORTES & set(itens) and not colete and sobra >= 650:
                erro, texto = "colete", f"Rifle sem colete, com {_grana(sobra)} sobrando"
            elif valor >= 3500 and sobra >= 1000 and not GRANADAS & set(itens):
                erro, texto = "utilitaria", f"Nenhuma granada, com {_grana(sobra)} sobrando"
        saida.append({"round": n, "valor": valor, "time": round(do_time), "gasto": gasto, "sobra": sobra, "tipo": e["compra"],
                      "venceu": e["venceu"], "kills": e["kills"], "erro": erro, "texto": texto})
    return saida


# ---- várias partidas

def _valor(chave, lista):
    if not lista:
        return None
    return round(statistics.median(lista) if MEDIDAS[chave][3] else statistics.fmean(lista), 2)


def _somar(partidas, chave):
    return [v for m in partidas for v in m["eu"]["amostras"][chave]]


def _minhas(analises, sid):
    """Partidas do jogador, da mais antiga para a mais nova, com a sessão de cada uma."""
    lista = []
    for ident, data, pasta in reversed(analises):
        try:
            m = _partida(pasta)
        except (OSError, ValueError, KeyError, IndexError):
            continue
        if sid in m["jogadores"]:
            lista.append({**m, "id": ident, "data": data, "eu": m["jogadores"][sid]})
    sessao, derrotas = 0, 0
    for i, m in enumerate(lista):
        intervalo = m["data"] - lista[i - 1]["data"] if i else SESSAO + 1
        # a data é a do fim da partida; se esta não cabe no intervalo, é a hora do download de demos baixadas juntas
        nova = intervalo > SESSAO or intervalo < m["minutos"] * 40
        sessao += nova
        derrotas = 0 if nova else derrotas
        m.update(sessao=sessao, ordem=1 if nova else lista[i - 1]["ordem"] + 1, derrotas_antes=derrotas)
        derrotas = derrotas + 1 if m["eu"]["resultado"] < 0 else 0
    return lista


def _evolucao(minhas):
    """Um ponto por sessão e medida; amostra pequena demais não vira ponto."""
    sessoes = {}
    for m in minhas:
        sessoes.setdefault(m["sessao"], []).append(m)
    saida = []
    for grupo in sessoes.values():
        medidas = {}
        for k, (*_, minimo) in MEDIDAS.items():
            lista = _somar(grupo, k)
            medidas[k] = _valor(k, lista) if len(lista) >= minimo / 2 else None
        saida.append({"quando": grupo[0]["data"], "partidas": len(grupo), "medidas": medidas})
    return saida


def _faixa_acima(analises, sid, pontos):
    """Amostras por medida dos jogadores da faixa seguinte que apareceram nas partidas deste computador."""
    todos = []
    for _, _, pasta in analises:
        try:
            m = _partida(pasta)
        except (OSError, ValueError, KeyError, IndexError):
            continue
        todos += [(j["pontuacao"]["antes"], j["amostras"]) for s, j in m["jogadores"].items()
                  if s != sid and j["pontuacao"] and j["pontuacao"]["tipo"] == PREMIER and j["pontuacao"]["antes"]]
    base = (pontos // FAIXA + 1) * FAIXA
    acima = [a for p, a in todos if base <= p < base + FAIXA]
    return base, acima, [a for _, a in todos]


def _metas(minhas, analises, sid):
    premier = [m for m in minhas if m["eu"]["pontuacao"] and m["eu"]["pontuacao"]["tipo"] == PREMIER]
    pontos = next((m["eu"]["pontuacao"]["depois"] or m["eu"]["pontuacao"]["antes"] for m in reversed(premier)
                   if m["eu"]["pontuacao"]["depois"] or m["eu"]["pontuacao"]["antes"]), None)
    if not pontos:
        return None
    base, acima, todos = _faixa_acima(analises, sid, pontos)
    semana = [m for m in minhas if m["completa"] and m["data"] > minhas[-1]["data"] - 7 * 86400]
    linhas = []
    for k, (nome, unidade, menor, _, minimo) in MEDIDAS.items():
        meu, deles = _somar(semana, k), [v for a in acima for v in a[k]]
        if len(meu) < minimo or len(deles) < minimo or len(acima) < 5:
            continue
        # quanto essa medida costuma variar entre jogadores: sem isso, graus e porcentagens não se comparam
        cada = [_valor(k, a[k]) for a in todos if len(a[k]) >= 5]
        desvio = statistics.pstdev(cada) if len(cada) > 2 else 0
        a, b = _valor(k, meu), _valor(k, deles)
        atraso = ((a - b) if menor else (b - a)) / desvio if desvio else 0
        linhas.append({"chave": k, "nome": nome, "unidade": unidade, "menor": menor, "eu": a, "faixa": b, "atraso": round(atraso, 2)})
    piores = [l for l in sorted(linhas, key=lambda l: -l["atraso"]) if l["atraso"] > 0][:2]
    return {"pontos": pontos, "base": base, "falta": base - pontos, "jogadores": len(acima), "partidas": len(semana), "linhas": linhas,
            "gargalos": [{**l, "treino": TREINOS[l["chave"]]} for l in piores]}


def _cansaco(minhas):
    """Compara as partidas com a cabeça fresca às jogadas depois de derrotas seguidas ou já na terceira da sessão."""
    def resumo(grupo):
        mortes = [m["cedo"] for x in grupo for m in x["eu"]["mortes"]]
        return {"partidas": len(grupo), "reacao": _valor("reacao", _somar(grupo, "reacao")), "hs": _valor("hs", _somar(grupo, "hs")),
                "cedo": round(100 * sum(mortes) / len(mortes)) if mortes else None,
                "vitorias": sum(x["eu"]["resultado"] > 0 for x in grupo)}

    def pesada(m):
        return m["derrotas_antes"] >= 2 or m["ordem"] >= 3
    linhas = [{"id": m["id"], "quando": m["data"], "mapa": m["mapa"], "sessao": m["sessao"], "ordem": m["ordem"], "minutos": m["minutos"],
               "derrotas_antes": m["derrotas_antes"], "resultado": m["eu"]["resultado"], **{k: v for k, v in resumo([m]).items() if k in ("reacao", "hs", "cedo")}}
              for m in minhas]
    # dentro das partidas longas: o último terço contra o resto
    partes = [[], []]
    for m in minhas:
        if m["minutos"] >= 35:
            corte = m["rounds"] * 2 / 3
            for d in m["eu"]["mortes"]:
                partes[d["round"] >= corte].append(d["cedo"])
    longas = [round(100 * sum(x) / len(x)) if len(x) >= 10 else None for x in partes]
    return {"linhas": linhas, "fresca": resumo([m for m in minhas if not pesada(m)]), "pesada": resumo([m for m in minhas if pesada(m)]),
            "longas": longas, "alerta": _alerta(minhas, linhas)}


def _alerta(minhas, linhas):
    """Texto se a última partida mostra queda junto com um motivo para ela; senão, None."""
    if len(minhas) < 4:
        return None
    ultima, antes = minhas[-1], minhas[:-1]
    derrotas = ultima["derrotas_antes"] + (ultima["eu"]["resultado"] < 0)
    tempo = sum(m["minutos"] for m in minhas if m["sessao"] == ultima["sessao"])
    motivo = f"{derrotas} derrotas seguidas" if derrotas >= 2 else f"{tempo // 60}h{tempo % 60:02d} de jogo na mesma sessão" if tempo >= 120 else ""
    if not motivo:
        return None
    quedas = []
    a, b = linhas[-1], {"reacao": _valor("reacao", _somar(antes, "reacao")), "hs": _valor("hs", _somar(antes, "hs"))}
    if a["reacao"] and b["reacao"] and a["reacao"] > b["reacao"] * 1.2:
        quedas.append(f"reação de {a['reacao']:.2f} s (sua média: {b['reacao']:.2f} s)".replace(".", ","))
    if a["hs"] is not None and b["hs"] is not None and a["hs"] < b["hs"] - 12:
        quedas.append(f"headshot em {a['hs']:.0f}% (sua média: {b['hs']:.0f}%)")
    cedo = [d["cedo"] for m in antes for d in m["eu"]["mortes"]]
    if a["cedo"] is not None and cedo and a["cedo"] > 100 * sum(cedo) / len(cedo) + 12:
        quedas.append(f"{a['cedo']}% das mortes no começo do round (sua média: {100 * sum(cedo) / len(cedo):.0f}%)")
    if derrotas < 3 and len(quedas) < 2:
        return None
    return {"quando": ultima["data"], "motivo": motivo, "quedas": quedas}


def pausa(analises, sid):
    """O alerta da última sessão, só enquanto ela ainda é recente."""
    minhas = _minhas(analises, sid) if sid else []
    alerta = _cansaco(minhas)["alerta"] if minhas else None
    return alerta if alerta and time.time() - alerta["quando"] < SESSAO else None


def _pontuacao(minhas):
    return [{"quando": m["data"], "mapa": m["mapa"], **m["eu"]["pontuacao"]} for m in minhas
            if m["eu"]["pontuacao"] and m["eu"]["pontuacao"]["tipo"] == PREMIER]


def atual(analises, sid):
    """Última pontuação Premier conhecida: {pontos, mudou, vitorias, quando}, ou None."""
    for m in reversed(_minhas(analises, sid) if sid else []):
        x = m["eu"]["pontuacao"]
        if x and x["tipo"] == PREMIER:
            return {"pontos": x["depois"] or x["antes"], "mudou": x["depois"] - x["antes"] if x["depois"] and x["antes"] else None,
                    "vitorias": x["vitorias"], "quando": m["data"]}
    return None


def resumo(analises, sid, escopo=""):
    """`escopo`: "" para todas, "sessao" para a última sessão ou o id de uma partida."""
    minhas = _minhas(analises, sid) if sid else []
    if not minhas:
        return {"partidas": []}
    lista = [{"id": m["id"], "quando": m["data"], "mapa": m["mapa"], "pontos": m["eu"]["placar"], "completa": m["completa"]} for m in reversed(minhas)]
    sel = [m for m in minhas if not escopo or m["id"] == escopo or (escopo == "sessao" and m["sessao"] == minhas[-1]["sessao"])] or minhas

    def juntar(k):
        """Cada item ganha a partida de onde veio, para o botão do replay."""
        return [{"partida": i, "d": d} for i, m in enumerate(sel) for d in (m["eu"][k] or [])]
    return {"partidas": lista, "nome": minhas[-1]["eu"]["nome"],
            "sel": [{"id": m["id"], "quando": m["data"], "mapa": m["mapa"], "radar": m["radar"], "completa": m["completa"], "rounds": m["rounds"]} for m in sel],
            "medidas": {k: {"nome": v[0], "unidade": v[1], "menor": v[2], "minimo": v[4], "valor": _valor(k, a := _somar(sel, k)), "n": len(a)}
                        for k, v in MEDIDAS.items()},
            "nomes": {s: j["nome"] for m in sel for s, j in m["jogadores"].items()},
            **{k: juntar(k) for k in ("duelos", "rajadas", "contatos", "mortes", "trocas", "compras", "granadas")},
            "evolucao": _evolucao(minhas), "pontuacao": _pontuacao(minhas), "metas": _metas(minhas, analises, sid), "cansaco": _cansaco(minhas)}
