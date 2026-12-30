"""Desempenho com cada arma: na partida aberta e em todas as analisadas. A arma de quem morre vem dos quadros do replay."""
import gzip, json, math

# nome do inventário (nos quadros) -> nome interno (nas mortes)
INTERNO = {
    "AK-47": "ak47", "M4A4": "m4a1", "M4A1-S": "m4a1_silencer", "Galil AR": "galilar", "FAMAS": "famas", "AUG": "aug", "SG 553": "sg556",
    "AWP": "awp", "SSG 08": "ssg08", "SCAR-20": "scar20", "G3SG1": "g3sg1", "Glock-18": "glock", "USP-S": "usp_silencer", "P2000": "hkp2000",
    "P250": "p250", "Five-SeveN": "fiveseven", "Tec-9": "tec9", "CZ75-Auto": "cz75a", "Dual Berettas": "elite", "Desert Eagle": "deagle",
    "R8 Revolver": "revolver", "MP9": "mp9", "MAC-10": "mac10", "MP7": "mp7", "MP5-SD": "mp5sd", "UMP-45": "ump45", "P90": "p90",
    "PP-Bizon": "bizon", "Nova": "nova", "XM1014": "xm1014", "MAG-7": "mag7", "Sawed-Off": "sawedoff", "M249": "m249", "Negev": "negev"}
ARMAS = set(INTERNO.values())
DISTANCIAS = (10, 20, math.inf)  # metros: perto, média e longe

_lidos = {}  # pasta -> {jogador: {arma: medidas}}; a análise pronta não muda


def _nova():
    return {"kills": 0, "hs": 0, "mortes": 0, "distancias": [[0, 0] for _ in DISTANCIAS], "parado": [0, 0]}


def da_partida(p, rodada, duelos):
    """`rodada(n)`: os dados do replay do round. `duelos`: {jogador: duelos medidos pela demo}, vazio nas análises antigas.
    Quem morre com faca, granada ou C4 na mão conta em "sem_arma"."""
    saida = {j["sid"]: {} for j in p["jogadores"]}
    lida, quadros, passo = None, [], 1
    for m in p["mortes"]:
        if not m["inimigo"]:
            continue
        faixa = None
        if m["pde"] and m["pem"] and None not in (*m["pde"], *m["pem"]):
            metros = math.dist(m["pde"], m["pem"]) * .0254
            faixa = next(i for i, ate in enumerate(DISTANCIAS) if metros <= ate)
        if m["arma"] in ARMAS and m["de"] in saida:
            x = saida[m["de"]].setdefault(m["arma"], _nova())
            x["kills"] += 1
            x["hs"] += bool(m["hs"])
            if faixa is not None:
                x["distancias"][faixa][0] += 1
        if m["em"] not in saida:
            continue
        if m["round"] != lida:
            lida, r = m["round"], rodada(m["round"])
            quadros, passo = r["quadros"], r["passo"]
        # o último quadro em que ele ainda estava vivo; dois segundos antes já seria outra situação
        fim = min(int(m["seg"] / passo), len(quadros) - 1)
        na_mao = next((q[11] for k in range(fim, max(fim - int(2 / passo), -1), -1) for q in quadros[k] if q[0] == m["em"]), None)
        x = saida[m["em"]].setdefault(INTERNO.get(na_mao, "sem_arma"), _nova())
        x["mortes"] += 1
        if faixa is not None:
            x["distancias"][faixa][1] += 1
    for sid, lista in duelos.items():
        for _, _, velocidade, limite, arma, *_ in lista if sid in saida else ():
            x = saida[sid].setdefault(arma, _nova())
            x["parado"][0] += velocidade <= limite
            x["parado"][1] += 1
    return saida


def _ler(arq):
    return json.loads(gzip.decompress(arq.read_bytes()))


def de_todos(pasta):
    """{jogador: {arma: medidas}} dos 10 jogadores de uma partida."""
    chave = str(pasta)
    if chave not in _lidos:
        fino = pasta / "raiox.json.gz"
        duelos = {s: j["duelos"] for s, j in _ler(fino)["jogadores"].items()} if fino.exists() else {}
        _lidos[chave] = da_partida(_ler(pasta / "partida.json.gz"), lambda n: _ler(pasta / f"round_{n}.json.gz"), duelos)
    return _lidos[chave]


def montar(analises, sid):
    """As de um jogador somadas em todas as partidas. `analises`: [(id, data, pasta)]."""
    soma, partidas = {}, 0
    for _, _, pasta in analises:
        try:
            dele = de_todos(pasta).get(sid)
        except (OSError, ValueError, KeyError):
            continue
        if dele is None:
            continue
        partidas += 1
        for arma, x in dele.items():
            y = soma.setdefault(arma, {**_nova(), "partidas": 0})
            y["partidas"] += 1
            for k in ("kills", "hs", "mortes"):
                y[k] += x[k]
            y["parado"] = [a + b for a, b in zip(y["parado"], x["parado"])]
            y["distancias"] = [[a + b for a, b in zip(*par)] for par in zip(y["distancias"], x["distancias"])]
    return {"partidas": partidas, "armas": soma}
