"""Números gerais do jogador para a tela inicial. Tudo é lido deste computador, nada vem da internet:
as partidas já analisadas, os totais de carreira que a Steam guarda e o que o mapa 5e_aimhub salva."""
import gzip, json, re, struct, winreg
from pathlib import Path
from motor import clutches, historico

BASE_ID = 76561197960265728  # SteamID64 - BASE_ID = número da conta, usado nas pastas da Steam
AIMHUB = 3086023598          # 5e_aimhub na Oficina
RECENTES = 20                # quantas partidas entram na média
_lidas = {}                  # (análise, jogador) -> números da partida


def _pasta_steam():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as chave:
            return Path(winreg.QueryValueEx(chave, "SteamPath")[0])
    except OSError:
        return None


def conta():
    """SteamID64 de quem está na Steam deste computador, ou de quem entrou por último. None se não achar."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam\ActiveProcess") as chave:
            ativa = winreg.QueryValueEx(chave, "ActiveUser")[0]
        if ativa:
            return str(BASE_ID + ativa)
    except OSError:
        pass
    try:
        texto = (_pasta_steam() / "config" / "loginusers.vdf").read_text(encoding="utf-8", errors="replace")
    except (OSError, TypeError):
        return None
    contas = re.findall(r'"(7656119\d{10})"\s*\{[^}]*?"timestamp"\s*"(\d+)"', texto, re.I)
    return max(contas, key=lambda c: int(c[1]))[0] if contas else None


def pasta_das_demos():
    """Pasta `replays` do CS2, em qualquer biblioteca da Steam. None se o jogo não estiver instalado."""
    steam = _pasta_steam()
    if not steam:
        return None
    try:
        texto = (steam / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
    except OSError:
        texto = ""
    for biblioteca in [str(steam), *(p.replace("\\\\", "\\") for p in re.findall(r'"path"\s*"([^"]+)"', texto))]:
        csgo = Path(biblioteca) / "steamapps/common/Counter-Strike Global Offensive/game/csgo"
        if csgo.is_dir():
            return csgo / "replays"
    return None


def amigos(sid):
    """SteamID64 dos amigos que a Steam deste computador conhece para a conta; None se não der para saber."""
    try:
        texto = (_pasta_steam() / "userdata" / str(int(sid) - BASE_ID) / "config" / "localconfig.vdf").read_text(encoding="utf-8", errors="replace")
    except (OSError, TypeError, ValueError):
        return None
    # o recuo com tabulações diz onde a seção começa e termina
    secao = re.search(r'^\t"friends"\s*\n\t\{\n(.*?)^\t\}', texto, re.M | re.S)
    achados = {str(BASE_ID + int(n)) for n in re.findall(r'^\t\t"(\d+)"\s*\n\t\t\{', secao[1], re.M)} if secao else set()
    return achados - {str(sid)} or None


def foto(sid):
    """Caminho da foto de perfil que a Steam já baixou, ou None."""
    steam = _pasta_steam()
    arq = steam and steam / "config" / "avatarcache" / f"{sid}.png"
    return arq if arq and arq.is_file() else None


# ---- partidas

def _da_partida(pasta, sid):
    chave = (str(pasta), sid)
    if chave not in _lidas:
        partida = json.loads(gzip.decompress((pasta / "partida.json.gz").read_bytes()))
        x = next((j for j in partida["jogadores"] if j["sid"] == sid), None)
        if x:
            meus, deles = partida["pontos"][x["time"]], partida["pontos"][1 - x["time"]]
            sozinho = clutches.ler(partida, pasta, sid)
            x = {**{k: x[k] for k in ("nome", "rounds", "kills", "mortes", "adr", "hs", "kast", "rating", "mira",
                                      "abertura_ganha", "abertura_perdida")},
                 "clutches": len(sozinho), "clutches_ganhos": sum(c["venceu"] for c in sozinho),
                 "resultado": (meus > deles) - (meus < deles)}
        _lidas[chave] = x
    return _lidas[chave]


def partidas(pastas, sid):
    """Média das últimas partidas; `pastas` são as análises prontas, da mais nova para a mais antiga."""
    lista = []
    for pasta in pastas:
        try:
            x = _da_partida(pasta, sid)
        except (OSError, ValueError, KeyError):
            continue
        if x:
            lista.append(x)
        if len(lista) == RECENTES:
            break
    if not lista:
        return None

    def soma(k):
        return sum(x[k] for x in lista)

    def media(k, peso, de=lista):
        total = sum(x[peso] for x in de)
        return sum(x[k] * x[peso] for x in de) / total if total else None
    miras = [x["mira"] for x in lista if x["mira"]["parado"] is not None]
    angulos = [x["mira"]["angulo"] for x in lista if x["mira"]["angulo"] is not None]
    aberturas = soma("abertura_ganha") + soma("abertura_perdida")
    return {"nome": lista[0]["nome"], "total": len(lista), "vitorias": sum(x["resultado"] > 0 for x in lista),
            "derrotas": sum(x["resultado"] < 0 for x in lista),
            # o rating é uma soma de médias por round, então a média com peso nos rounds é exata
            "rating": media("rating", "rounds"), "adr": media("adr", "rounds"), "kast": media("kast", "rounds"),
            "kd": soma("kills") / max(soma("mortes"), 1), "hs": media("hs", "kills"),
            "parado": media("parado", "tiros", miras), "angulo": sum(angulos) / len(angulos) if angulos else None,
            "aberturas": 100 * soma("abertura_ganha") / aberturas if aberturas else None,
            "clutches": soma("clutches"), "clutches_ganhos": soma("clutches_ganhos")}


# ---- carreira: os totais que a Steam guarda em appcache/stats

def _ler_kv(b, i=0):
    """KeyValues binário da Steam: devolve (dicionário, posição final)."""
    def texto(i):
        j = b.index(b"\0", i)
        return b[i:j].decode("utf-8", "replace"), j + 1
    saida = {}
    while i < len(b):
        tipo = b[i]
        i += 1
        if tipo in (8, 11):
            break
        nome, i = texto(i)
        if tipo == 0:
            saida[nome], i = _ler_kv(b, i)
        elif tipo == 1:
            saida[nome], i = texto(i)
        elif tipo in (2, 3, 4, 6, 7, 10):
            formato = {3: "<f", 7: "<Q", 10: "<q"}.get(tipo, "<i")
            saida[nome] = struct.unpack_from(formato, b, i)[0]
            i += struct.calcsize(formato)
        else:
            raise ValueError(f"tipo {tipo} desconhecido")
    return saida, i


def carreira(sid):
    steam = _pasta_steam()
    if not steam:
        return None
    try:
        pasta = steam / "appcache" / "stats"
        nomes = _ler_kv((pasta / "UserGameStatsSchema_730.bin").read_bytes())[0]["730"]["stats"]
        valores = _ler_kv((pasta / f"UserGameStats_{int(sid) - BASE_ID}_730.bin").read_bytes())[0]["cache"]
        t = {x.get("name"): valores[k]["data"] for k, x in nomes.items()
             if isinstance(valores.get(k), dict) and "data" in valores[k]}
        kills, tiros = t["total_kills"], t["total_shots_fired"]
        # só armas de fogo têm contagem de tiros
        armas = {k[12:]: v for k, v in t.items() if k and k.startswith("total_kills_") and f"total_shots_{k[12:]}" in t}
        arma = max(armas, key=armas.get, default=None)
        return {"kills": kills, "kd": kills / max(t["total_deaths"], 1), "hs": 100 * t["total_kills_headshot"] / max(kills, 1),
                "precisao": 100 * t["total_shots_hit"] / max(tiros, 1), "mvps": t.get("total_mvps", 0),
                "horas": t["total_time_played"] / 3600, "rounds": t.get("total_rounds_played", 0),
                "arma": arma, "arma_kills": armas.get(arma, 0),
                "armas": {k: [v, t.get(f"total_hits_{k}", 0), t[f"total_shots_{k}"]] for k, v in armas.items()}}
    except (OSError, ValueError, KeyError, TypeError, struct.error):
        return None


# ---- treino

# o mapa não informa o modo treinado: sem gravação, quem marca é o jogador, na tela Treino. Os nomes são os da gravação (treino.py)
MODOS = ("Aquecimento", "Counter-strafe", "Recoil", "Peek", "Cravada", "Flick", "Áudio", "Minigames", "Prática", "Misto")
ANTIGOS = {"Atirando parado": "Aquecimento", "Spray": "Recoil", "Seguir o alvo": "Minigames", "Prefire": "Prática"}
_anotado = {}  # jogador -> data do arquivo já guardado


def _salvo_do_mapa(sid):
    steam = _pasta_steam()
    return steam and steam / "userdata" / str(int(sid) - BASE_ID) / "730/remote/cfg/workshop_saves" / f"save_{AIMHUB}.txt"


def anotar_treino(sid):
    """O 5e_aimhub só salva totais. Guardar uma cópia por sessão permite saber o que foi feito em cada uma."""
    try:
        arq = _salvo_do_mapa(sid)
        if not arq or _anotado.get(sid) == (data := arq.stat().st_mtime_ns):
            return
        d = json.loads(arq.read_text(encoding="utf-8"))
        if d["shootNum"]:
            usos = {**d.get("primaryWeaponUsedTimes", {}), **d.get("secondaryWeaponUsedTimes", {})}
            historico.guardar_treino("sessoes", sid, d["openTimes"], d["time_saveLatest"] / 1000, {
                "minutos": d["liveTime"] / 60000, "tiros": d["shootNum"], "kills": d["killNum"], "acertos": d["hurtNum"],
                "armas": {k.removeprefix("weapon_"): v for k, v in usos.items() if v},
                "sem_dispersao": bool(d.get("accuracyNospread"))})
        _anotado[sid] = data
    except (OSError, ValueError, KeyError, TypeError):
        pass  # sem treino salvo, ou o jogo está gravando o arquivo agora: tenta na próxima consulta


def sensibilidade(sid):
    """A sensibilidade do mouse que está no CS2 agora, ou None."""
    try:
        texto = (_pasta_steam() / "userdata" / str(int(sid) - BASE_ID) / "730/local/cfg/cs2_user_convars_0_slot0.vcfg").read_text(
            encoding="utf-8", errors="replace")
        return float(re.search(r'"sensitivity"\s+"([\d.]+)"', texto)[1])
    except (OSError, TypeError, ValueError):
        return None


def _medidas(d):
    return {**d, "acerto": 100 * min(d["acertos"] / d["tiros"], 1) if d["tiros"] else None,
            "por_kill": d["tiros"] / d["kills"] if d["kills"] else None,
            "ritmo": d["kills"] / d["minutos"] if d["minutos"] >= 1 else None,
            "arma": max(d["armas"], key=d["armas"].get, default="")}


TREINO_CURTO = 5  # minutos: menos que isso é teste ou gravação que parou, e não entra nas contas


def treino(sid):
    """{total, sessoes, gravacoes}: as sessões são a diferença entre uma cópia dos totais e a seguinte."""
    linhas, modos, apagadas = historico.treinos("sessoes", sid), historico.modos(sid), historico.sessoes_apagadas(sid)
    gravacoes = [{**d, "arquivo": arq, "quando": quando} for arq, quando, d in historico.treinos("gravacoes", sid) if d]  # sem dados: apagada
    for g in gravacoes:
        # o CS2 congela a gravação quando entram bots, e o arquivo continua aberto até sair do mapa. O Windows pode dar a um
        # arquivo novo a data de criação do anterior com o mesmo nome: se outra gravação acabou nesse meio-tempo, não vale
        aberta, durou = g.get("aberta", 0), g.get("duracao")
        g["cortada"] = durou is not None and aberta - durou > 20 and not any(g["quando"] - aberta < o["quando"] < g["quando"] for o in gravacoes)
    sessoes = []
    for (n0, desde, a), (n1, quando, b) in zip(linhas, linhas[1:]):
        if apagadas.get(n1, 0) >= quando:  # quem apagou e continuou treinando na mesma sessão a vê de novo
            continue
        d = {k: b[k] - a[k] for k in ("minutos", "tiros", "kills", "acertos")}
        # totais menores que os anteriores: o treino salvo foi zerado. Menos de 20 tiros não mede nada
        if min(d.values()) < 0 or d["tiros"] < 20 or d["minutos"] < TREINO_CURTO:
            continue
        d["armas"] = {k: v - a["armas"].get(k, 0) for k, v in b["armas"].items() if v > a["armas"].get(k, 0)}
        sessoes.append({**_medidas(d), "sessao": n1, "modo": ANTIGOS.get(m := modos.get(n1, ""), m), "quando": quando,
                        # o mesmo treino, quando também foi gravado
                        "gravacoes": [g["arquivo"] for g in gravacoes if desde < g["quando"] <= quando], "juntas": max(n1 - n0, 1), "sem_dispersao": b["sem_dispersao"]})
    return {"total": {**_medidas(linhas[-1][2]), "ultima": linhas[-1][1], "sessoes": linhas[-1][0]} if linhas else None,
            "sessoes": sessoes, "modos": MODOS,
            "gravacoes": gravacoes}


def tiros_treinados(sid):
    """{arma: tiros} somados nas gravações de treino, com o Recoil."""
    soma = {}
    for g in treino(sid)["gravacoes"]:
        for parte in g.get("modos") or [g]:
            for arma, tiros, *_ in parte["armas"]:
                soma[arma] = soma.get(arma, 0) + tiros
    return soma


def resumo(pastas, sid):
    return {"jogador": sid, "foto": bool(sid and foto(sid)), "partidas": partidas(pastas, sid) if sid else None,
            "carreira": carreira(sid) if sid else None, "treino": treino(sid) if sid else None}
