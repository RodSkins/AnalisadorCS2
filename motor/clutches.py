"""Aba Clutches: todo round em que um jogador ficou sozinho contra um ou mais, na partida aberta e em todas as analisadas."""
import gzip, json

_lidos = {}  # pasta -> {jogador: clutches da partida}; a análise pronta não muda


def da_partida(p, sid, decidido):
    """Um item por clutch. `decidido(n)`: segundo em que o round acabou de verdade. `kills` conta só o que ele fez já sozinho; `seg`, quando ficou sozinho."""
    x = next((j for j in p["jogadores"] if j["sid"] == sid), None)
    if not x:
        return None
    time = {j["sid"]: j["time"] for j in p["jogadores"]}
    lados = {e["round"]: e["lado"] for e in x["economia"]}
    saida = []
    for c in x["clutches"]:
        mortes = [m for m in p["mortes"] if m["round"] == c["round"]]
        # sem companheiros, nenhum morre depois: a última morte deles é o começo do clutch
        comeco = max((i for i, m in enumerate(mortes) if m["em"] != sid and time.get(m["em"]) == x["time"]), default=-1)
        # as análises antigas contavam quem ficou sozinho com o round já decidido
        if comeco >= 0 and mortes[comeco]["seg"] >= decidido(c["round"]):
            continue
        saida.append({**c, "lado": lados.get(c["round"]), "seg": mortes[comeco]["seg"] if comeco >= 0 else 0,
                      "kills": sum(m["de"] == sid and m["inimigo"] for m in mortes[comeco + 1:]),
                      "vivo": all(m["em"] != sid for m in mortes)})
    return saida


def ler(p, pasta, sid):
    """O mesmo, com o fim de cada round tirado dos dados do replay."""
    return da_partida(p, sid, lambda n: json.loads(gzip.decompress((pasta / f"round_{n}.json.gz").read_bytes()))["decidido"])


def de_todos(pasta):
    """{jogador: clutches} dos 10 jogadores de uma partida."""
    chave = str(pasta)
    if chave not in _lidos:
        p = json.loads(gzip.decompress((pasta / "partida.json.gz").read_bytes()))
        do_mapa = {"mapa": p["mapa"], "radar": bool(p["radar"])}
        _lidos[chave] = {j["sid"]: [{**c, **do_mapa} for c in ler(p, pasta, j["sid"])] for j in p["jogadores"]}
    return _lidos[chave]


def montar(analises, sid):
    """Os de um jogador em todas as partidas. `analises`: [(id, data, pasta)] da mais nova para a mais antiga."""
    lista, partidas = [], 0
    for ident, quando, pasta in analises:
        try:
            dele = de_todos(pasta).get(sid)
        except (OSError, ValueError, KeyError):
            continue
        if dele is not None:
            partidas += 1
            lista += [{**c, "id": ident, "quando": quando} for c in dele]
    return {"partidas": partidas, "lista": lista}
