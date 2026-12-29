"""Dados do replay 2D de cada round."""
import pandas as pd

PASSO = 16  # 4 amostras por segundo
# evento: (tipo, duração máxima em segundos, evento que marca o fim de verdade)
EFEITOS = {"smokegrenade_detonate": ("smoke", 22, "smokegrenade_expired"), "inferno_startburn": ("fogo", 7, "inferno_expire"),
           "flashbang_detonate": ("flash", 0.5, None), "hegrenade_detonate": ("he", 0.5, None)}
BOMBA = ["bomb_planted", "bomb_defused", "bomb_exploded", "bomb_begindefuse", "bomb_dropped", "bomb_pickup"]
EVENTOS = [*EFEITOS, *(fim for *_, fim in EFEITOS.values() if fim), "round_officially_ended", *BOMBA]
DEPOIS = 7 * 64  # o jogo segue 7 s depois de o round ser decidido
PROJETEIS = {"CSmokeGrenadeProjectile": "smoke", "CFlashbangProjectile": "flash",
             "CHEGrenadeProjectile": "he", "CMolotovProjectile": "fogo", "CDecoyProjectile": "decoy"}
CEGO = 1  # segundos; menos que isso não conta como cegado (o mesmo de analise.py)
SEM_TIRO = "grenade|flashbang|molotov|decoy|knife|bayonet|c4"


def fins_dos_rounds(inicios, eventos):
    """[(tick em que o round foi decidido, último tick mostrado)] de cada round."""
    def ticks(nome):
        e = eventos.get(nome)
        return [] if e is None or e.empty else sorted(int(t) for t in e["tick"])
    fins, trocas, final = ticks("round_end"), ticks("round_officially_ended"), ticks("cs_win_panel_match")
    saida = []
    for n, inicio in enumerate(inicios):
        limite = inicios[n + 1] if n + 1 < len(inicios) else inicio + 64 * 175
        decidido = next((t for t in fins if inicio + 192 < t <= limite), limite)
        # para antes de os jogadores renascerem e, no último round, antes do painel final
        ultimo = min([decidido + DEPOIS - 1, limite, *(t - 1 for t in trocas if t > decidido), *(t for t in final if t >= decidido)])
        saida.append((decidido, max(decidido, ultimo)))
    return saida


def ticks_de(inicio, fim):
    return range(inicio, fim + 1, PASSO)


def trajetos(g, inicio, fim):
    """[tipo, quem, [[segundo, x, y], ...]] de cada granada lançada no round."""
    g = g[g["tick"].between(inicio, fim)].sort_values(["grenade_entity_id", "tick"])
    if g.empty:
        return []
    # o mesmo id é reaproveitado: um intervalo sem dados indica outra granada
    novo = (g["grenade_entity_id"].diff() != 0) | (g["tick"].diff() > 8)
    saida = []
    for _, t in g.groupby(novo.cumsum()):
        pontos = list(zip(t["tick"].tolist(), t["x"].tolist(), t["y"].tolist()))
        # corta o tempo em que ela já está parada no chão (a smoke continua existindo)
        ultimo = len(pontos) - 1
        while ultimo and abs(pontos[ultimo - 1][1] - pontos[-1][1]) + abs(pontos[ultimo - 1][2] - pontos[-1][2]) < 2:
            ultimo -= 1
        caminho = pontos[:ultimo:4] + [pontos[ultimo]]
        saida.append([PROJETEIS[t["grenade_type"].iloc[0]], str(t["name"].iloc[0]),
                      [[round((tk - inicio) / 64, 2), round(x), round(y)] for tk, x, y in caminho]])
    return saida


def quadros_do_round(df, inicio, fim, inventarios):
    """Um quadro a cada PASSO ticks; `inventarios` guarda cada combinação de itens uma vez só."""
    ticks = ticks_de(inicio, fim)
    quadros = {t: [] for t in ticks}
    df = df[df["tick"].between(inicio, fim) & ((df["tick"] - inicio) % PASSO == 0) & df["is_alive"] & df["X"].notna()]
    colunas = ["tick", "steamid", "X", "Y", "Z", "yaw", "team_num", "health", "armor_value", "has_helmet",
               "has_defuser", "balance", "active_weapon_name", "inventory"]
    for t, sid, x, y, z, yaw, lado, vida, colete, capacete, kit, dinheiro, arma, itens in zip(
            *(df[c].tolist() for c in colunas)):
        itens = tuple(str(i) for i in itens) if isinstance(itens, (list, tuple)) or hasattr(itens, "tolist") else ()
        quadros[t].append([sid, round(x), round(y), round(z), round(yaw), int(lado), int(vida), int(colete),
                           int(capacete), int(kit), int(dinheiro), arma if isinstance(arma, str) else "",
                           inventarios.setdefault(itens, len(inventarios))])
    return list(quadros.values())


def recorte(eventos, nome, inicio, fim):
    """Linhas do evento dentro do round, em ordem."""
    e = eventos.get(nome)
    return [] if e is None or e.empty else e[e["tick"].between(inicio, fim)].sort_values("tick").to_dict("records")


def efeitos_do_round(eventos, inicio, fim):
    """[tipo, segundo, duração, x, y, quem] de cada granada que abriu."""
    saida = []
    for nome, (tipo, dura, acaba) in EFEITOS.items():
        fins = recorte(eventos, acaba, inicio, fim) if acaba else []
        for l in recorte(eventos, nome, inicio, fim):
            # o fogo pode ser apagado antes por uma smoke
            apagou = next((f["tick"] for f in fins if f["entityid"] == l["entityid"] and f["tick"] >= l["tick"]), None)
            segundos = dura if apagou is None else round((apagou - l["tick"]) / 64, 2)
            quem = l["user_name"]
            saida.append([tipo, round((l["tick"] - inicio) / 64, 2), segundos, round(l["x"]), round(l["y"]),
                          quem if isinstance(quem, str) else "?"])
    return saida


def cegos_do_round(eventos, inicio, fim):
    """[segundo, quem ficou cego, por quantos segundos] de cada flash que pegou alguém."""
    return [[round((l["tick"] - inicio) / 64, 2), str(l["user_steamid"]), round(float(l["blind_duration"]), 2)]
            for l in recorte(eventos, "player_blind", inicio, fim) if l["blind_duration"] > CEGO]


def bomba_do_round(df, eventos, inicio, fim):
    """Onde a C4 caiu, foi plantada, quem tentou desarmar e como acabou."""
    def seg(tick):
        return round((tick - inicio) / 64, 2)

    def primeiro(nome):
        return next((l for l in recorte(eventos, nome, inicio, fim)), None)
    planta, desarme, explosao = primeiro("bomb_planted"), primeiro("bomb_defused"), primeiro("bomb_exploded")
    pegou = [l["tick"] for l in recorte(eventos, "bomb_pickup", inicio, fim)] + ([planta["tick"]] if planta else [])
    caidas = [[seg(l["tick"]), seg(min((t for t in pegou if t >= l["tick"]), default=fim)), round(l["user_X"]), round(l["user_Y"])]
              for l in recorte(eventos, "bomb_dropped", inicio, fim) if pd.notna(l["user_X"])]
    tentativas = []
    for l in recorte(eventos, "bomb_begindefuse", inicio, fim):
        ate = l["tick"] + (5 if l["haskit"] else 10) * 64
        # a demo não avisa quando ele desiste: vale o estado do jogador nos quadros
        dele = df[(df["steamid"] == str(l["user_steamid"])) & df["tick"].between(l["tick"] + PASSO, min(ate, fim))]
        largou = dele[~(dele["is_defusing"].fillna(False).astype(bool) & dele["is_alive"].astype(bool))]["tick"]
        tentativas.append([seg(l["tick"]), seg(min(int(largou.min()) if len(largou) else ate, ate, fim)), 5 if l["haskit"] else 10])
    return {"caidas": caidas, "desarmes": tentativas,
            "plantada": planta and [seg(planta["tick"]), round(planta["user_X"]), round(planta["user_Y"]),
                                    str(planta["user_last_place_name"]).replace("Bombsite", "")[:1]],
            "desarmada": desarme and seg(desarme["tick"]), "explodiu": explosao and seg(explosao["tick"])}


def montar(df, eventos, granadas, inicio, decidido, fim):
    inventarios = {}
    quadros = quadros_do_round(df, inicio, fim, inventarios)
    disparos = []
    w = eventos.get("weapon_fire")
    if w is not None and not w.empty:
        w = w[w["tick"].between(inicio, fim) & ~w["weapon"].astype(str).str.contains(SEM_TIRO)]
        disparos = [[round((t - inicio) / 64, 2), str(s)] for t, s in zip(w["tick"], w["user_steamid"])]
    motivo = next((str(l.get("reason")) for l in recorte(eventos, "round_end", decidido, decidido)), "")
    return {"passo": PASSO / 64, "fim": (fim - inicio) / 64, "decidido": (decidido - inicio) / 64, "motivo": motivo,
            "quadros": quadros, "inventarios": [list(i) for i in inventarios], "efeitos": efeitos_do_round(eventos, inicio, fim),
            "bomba": bomba_do_round(df, eventos, inicio, fim), "disparos": disparos,
            "cegos": cegos_do_round(eventos, inicio, fim), "voos": trajetos(granadas, inicio, fim)}


def filtrar_granadas(g):
    """Só as granadas conhecidas, em voo."""
    colunas = ["grenade_type", "grenade_entity_id", "x", "y", "tick", "name"]
    if not isinstance(g, pd.DataFrame) or g.empty:
        return pd.DataFrame(columns=colunas)
    return g.loc[g["grenade_type"].isin(list(PROJETEIS)) & g["x"].notna(), colunas]
