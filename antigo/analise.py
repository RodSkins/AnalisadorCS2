import pandas as pd
from demoparser2 import DemoParser

JANELA_TROCA = 5 * 64  # 5 s em ticks
GRANADAS = "grenade|flashbang|molotov|incgrenade|decoy"


def evento(parser, nome, colunas, **kw):
    df = parser.parse_event(nome, **kw)
    if not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame(columns=colunas)
    return df


def rounds_validos(p):
    """Início dos rounds que valem e os trechos (de, até) que devem ser ignorados.

    Ficam de fora o aquecimento, o que veio antes do começo oficial da partida,
    o round de faca, rounds reiniciados sem vencedor e o que vem após o fim da partida.
    """
    inicio = evento(p, "round_freeze_end", ["tick", "is_warmup_period"], other=["is_warmup_period"])
    if "is_warmup_period" in inicio:
        inicio = inicio[inicio["is_warmup_period"] != True]
    ticks = sorted(int(t) for t in inicio["tick"])
    comeco = evento(p, "round_announce_match_start", ["tick"])["tick"]
    if len(comeco):
        depois = [t for t in ticks if t >= int(comeco.max()) - 64]
        # trava: um aviso repetido no meio do jogo não pode apagar a partida
        if len(depois) >= len(ticks) - 6:
            ticks = depois
    tiros = evento(p, "weapon_fire", ["tick", "weapon"])
    fins = evento(p, "round_end", ["tick", "winner"])
    vencidos = fins[fins["winner"].astype(str).isin(["2", "3", "T", "CT"])]["tick"]
    validos, cortes = [], []
    for i, de in enumerate(ticks):
        ate = ticks[i + 1] if i + 1 < len(ticks) else float("inf")
        armas = tiros[(tiros["tick"] >= de) & (tiros["tick"] < ate)]["weapon"].astype(str)
        faca = len(armas) > 0 and armas.str.contains("knife|bayonet").all()
        sem_fim = len(vencidos) > 0 and i + 1 < len(ticks) and not ((vencidos > de) & (vencidos < ate)).any()
        if faca or sem_fim:
            cortes.append((de, ate))
        else:
            validos.append(de)
    # o que acontece depois do fim da partida não conta
    final = evento(p, "cs_win_panel_match", ["tick"])["tick"]
    if len(final):
        cortes.append((int(final.max()), float("inf")))
    return validos, cortes


def limpar(df, cortes):
    for de, ate in cortes:
        df = df[~((df["tick"] >= de) & (df["tick"] < ate))]
    return df


def carregar(caminho):
    p = DemoParser(caminho)
    mortes = evento(p, "player_death",
                    ["tick", "attacker_steamid", "user_steamid", "assister_steamid", "headshot", "assistedflash",
                     "attacker_team_num", "user_team_num", "attacker_X", "attacker_Y", "user_X", "user_Y",
                     "attacker_Z", "user_Z", "user_name", "attacker_name", "weapon", "user_last_place_name"],
                    player=["X", "Y", "Z", "team_num", "last_place_name"])
    dano = evento(p, "player_hurt",
                  ["tick", "attacker_steamid", "user_steamid", "dmg_health", "weapon",
                   "attacker_team_num", "user_team_num"], player=["team_num"])
    cegos = evento(p, "player_blind",
                   ["tick", "attacker_steamid", "user_steamid", "blind_duration",
                    "attacker_team_num", "user_team_num"], player=["team_num"])
    tiros = evento(p, "weapon_fire", ["tick", "user_steamid", "weapon"])
    inicios, cortes = rounds_validos(p)
    mapa = p.parse_header().get("map_name", "?")
    return (mapa, inicios, *(limpar(df, cortes) for df in (mortes, dano, cegos, tiros)))


def por_round(df, inicios):
    df = df.copy()
    df["round"] = pd.Series(inicios, dtype="int64").searchsorted(df["tick"].astype("int64"), side="right") - 1
    return df[df["round"] >= 0]


def jogadores(mortes):
    nomes = {}
    for lado in ("user", "attacker"):
        for sid, nome in zip(mortes[f"{lado}_steamid"], mortes[f"{lado}_name"]):
            if pd.notna(sid) and pd.notna(nome):
                nomes[sid] = nome
    return nomes


def achar_trocas(m):
    """(round, vítima, vingador) de cada morte trocada. `m` já vem com round e ordenado por tick."""
    rounds = {}
    for x in m[["round", "tick", "attacker_steamid", "user_steamid",
                "attacker_team_num", "user_team_num"]].to_dict("records"):
        rounds.setdefault(x["round"], []).append(x)
    saida = []
    for rodada, lista in rounds.items():
        for d in lista:
            if d["attacker_team_num"] == d["user_team_num"]:
                continue
            for v in lista:
                if (v["user_steamid"] == d["attacker_steamid"] and 0 <= v["tick"] - d["tick"] <= JANELA_TROCA
                        and v["attacker_team_num"] == d["user_team_num"]):
                    saida.append((rodada, d["user_steamid"], v["attacker_steamid"]))
                    break
    return saida


def estatisticas(eu, inicios, mortes, dano, cegos, tiros, jogou=None):
    """`jogou`: rounds em que o jogador estava na partida (todos, se não informado)."""
    jogou = set(range(len(inicios))) if jogou is None else set(jogou)
    rounds = len(jogou)
    if not rounds:
        raise ValueError("Nenhum round encontrado nesta demo.")
    m = por_round(mortes, inicios).sort_values("tick")
    inimigo = m["attacker_team_num"] != m["user_team_num"]
    kills = m[(m["attacker_steamid"] == eu) & inimigo]
    deaths = m[m["user_steamid"] == eu]
    assists = m[(m["assister_steamid"] == eu) & inimigo]

    trocadas, trocas = set(), 0
    for rodada, vitima, vingador in achar_trocas(m):
        if vitima == eu:
            trocadas.add(rodada)
        if vingador == eu:
            trocas += 1

    morri = set(deaths["round"])
    kast = set(kills["round"]) | set(assists["round"]) | (jogou - morri) | trocadas
    primeiras = m[inimigo].groupby("round").head(1)

    h = por_round(dano, inicios).sort_values("tick")
    h["dmg_health"] = pd.to_numeric(h["dmg_health"])
    # limita o dano a 100 de vida por vítima em cada round
    antes = h.groupby(["round", "user_steamid"])["dmg_health"].cumsum() - h["dmg_health"]
    h["real"] = h["dmg_health"].clip(upper=(100 - antes).clip(lower=0))
    meu = h[(h["attacker_steamid"] == eu) & (h["attacker_team_num"] != h["user_team_num"])]

    c = por_round(cegos, inicios)
    c = c[(c["attacker_steamid"] == eu) & (c["attacker_team_num"] != c["user_team_num"])
          & (c["blind_duration"] > 1)]
    t = por_round(tiros, inicios)
    granadas = t[(t["user_steamid"] == eu) & t["weapon"].astype(str).str.contains(GRANADAS)]

    k, d = len(kills), len(deaths)
    resumo = {
        "rounds": rounds, "kills": k, "mortes": d, "assist": len(assists),
        "kd": round(k / max(d, 1), 2),
        "adr": round(float(meu["real"].sum()) / rounds, 1),
        "hs": round(100 * float(kills["headshot"].astype(float).sum()) / max(k, 1), 1),
        "kast": round(100 * len(kast) / rounds, 1),
        "trocas_feitas": trocas,
        "mortes_trocadas": len(trocadas),
        "abertura_ganha": int((primeiras["attacker_steamid"] == eu).sum()),
        "abertura_perdida": int((primeiras["user_steamid"] == eu).sum()),
        "granadas": len(granadas),
        "inimigos_cegados": len(c),
        "dano_util": int(meu[meu["weapon"].astype(str).str.contains("grenade|inferno|molotov")]["real"].sum()),
    }
    return resumo, kills, deaths


def dicas(r):
    lista = []
    if r["mortes"] and r["mortes_trocadas"] / r["mortes"] < 0.2:
        lista.append("Poucas das suas mortes são trocadas: jogue mais perto de um colega.")
    if r["abertura_perdida"] > r["abertura_ganha"]:
        lista.append("Você perde mais duelos de abertura do que ganha: peça flash antes do primeiro peek.")
    if r["granadas"] / r["rounds"] < 1:
        lista.append("Menos de 1 granada por round: compre e use mais utilitárias.")
    if r["kast"] < 65:
        lista.append("KAST baixo: priorize sobreviver ou ser trocado.")
    if r["kills"] >= 5 and r["hs"] < 35:
        lista.append("HS% baixo: treine a mira na altura da cabeça.")
    return lista or ["Nenhum alerta nesta partida. Compare com as próximas."]


def detalhar(inicios, mortes, dano):
    """Uma linha por jogador e round: kills, assistências, morte, dano, abertura, troca."""
    m = por_round(mortes, inicios).sort_values("tick")
    inimigas = m[m["attacker_team_num"] != m["user_team_num"]]
    linhas = {}

    def linha(sid, n):
        return linhas.setdefault((str(sid), int(n)), {"k": 0, "a": 0, "d": 0, "hs": 0, "dano": 0.0,
                                                     "abriu": 0, "caiu_primeiro": 0, "trocado": 0})

    for x in m.to_dict("records"):
        linha(x["user_steamid"], x["round"])["d"] = 1
    for x in inimigas.to_dict("records"):
        if pd.notna(x["attacker_steamid"]):
            atacante = linha(x["attacker_steamid"], x["round"])
            atacante["k"] += 1
            atacante["hs"] += int(bool(x["headshot"]))
        if pd.notna(x["assister_steamid"]):
            linha(x["assister_steamid"], x["round"])["a"] += 1
    for rodada, vitima, _ in achar_trocas(m):
        linha(vitima, rodada)["trocado"] = 1
    for x in inimigas.groupby("round").head(1).to_dict("records"):
        if pd.notna(x["attacker_steamid"]):
            linha(x["attacker_steamid"], x["round"])["abriu"] = 1
        linha(x["user_steamid"], x["round"])["caiu_primeiro"] = 1
    for (sid, n), valor in dano_real(dano, inicios).groupby(["attacker_steamid", "round"])["real"].sum().items():
        linha(sid, n)["dano"] = float(valor)
    return linhas


def dano_real(dano, inicios):
    """Dano em inimigos, limitado aos 100 de vida de cada vítima no round."""
    h = por_round(dano, inicios).sort_values("tick")
    h["dmg_health"] = pd.to_numeric(h["dmg_health"])
    antes = h.groupby(["round", "user_steamid"])["dmg_health"].cumsum() - h["dmg_health"]
    h["real"] = h["dmg_health"].clip(upper=(100 - antes).clip(lower=0))
    return h[h["attacker_team_num"] != h["user_team_num"]]


def impacto(x):
    """Nota simples do round, criada para este app."""
    return round(x["k"] + 0.5 * x["a"] + x["dano"] / 200 + 0.5 * x["abriu"]
                 - x["d"] + 0.5 * x["trocado"] - 0.5 * x["caiu_primeiro"], 2)


def duelo(eu, rival, inicios, mortes, dano):
    m = por_round(mortes, inicios)
    h = dano_real(dano, inicios)
    saida = []
    for a, v in ((eu, rival), (rival, eu)):
        k = m[(m["attacker_steamid"] == a) & (m["user_steamid"] == v)
              & (m["attacker_team_num"] != m["user_team_num"])]
        saida.append({"kills": len(k), "hs": int(k["headshot"].astype(int).sum()),
                      "dano": int(h[(h["attacker_steamid"] == a) & (h["user_steamid"] == v)]["real"].sum()),
                      "armas": k["weapon"].value_counts().to_dict()})
    return saida


GRANADAS_INV = {"Smoke Grenade", "Flashbang", "High Explosive Grenade", "Molotov", "Incendiary Grenade",
                "Decoy Grenade"}


def granadas_na_morte(caminho, mortes):
    """{(tick, jogador): granadas que ainda estavam no inventário ao morrer}."""
    ticks = sorted({int(t) - 1 for t in mortes["tick"]})
    if not ticks:
        return {}
    df = DemoParser(caminho).parse_ticks(["inventory"], ticks=ticks)
    inv = {(int(t), str(s)): i for t, s, i in zip(df["tick"], df["steamid"], df["inventory"])}
    saida = {}
    for tick, sid in zip(mortes["tick"], mortes["user_steamid"]):
        itens = inv.get((int(tick) - 1, str(sid)))
        if itens is not None:
            saida[(int(tick), str(sid))] = sum(i in GRANADAS_INV for i in itens)
    return saida


def utilitarias(jogadores, inicios, mortes, dano, cegos, tiros, perdidas):
    t, c, m = por_round(tiros, inicios), por_round(cegos, inicios), por_round(mortes, inicios)
    h = dano_real(dano, inicios)
    saida = {}
    for sid in jogadores:
        armas = t[t["user_steamid"] == sid]["weapon"].astype(str)
        meus = c[c["attacker_steamid"] == sid]
        inimigos = meus[meus["attacker_team_num"] != meus["user_team_num"]]
        aliados = meus[(meus["attacker_team_num"] == meus["user_team_num"]) & (meus["user_steamid"] != sid)]
        dele = h[h["attacker_steamid"] == sid]
        arma_dano = dele["weapon"].astype(str)
        flash = m[(m["assister_steamid"] == sid) & (m["attacker_team_num"] != m["user_team_num"])
                  & (m["assistedflash"] == True)]
        saida[sid] = {
            "flashes": int(armas.str.contains("flashbang").sum()),
            "smokes": int(armas.str.contains("smoke").sum()),
            "hes": int(armas.str.contains("hegrenade").sum()),
            "molotovs": int(armas.str.contains("molotov|incgrenade").sum()),
            "cegados": int((inimigos["blind_duration"] > 1).sum()),
            "tempo_cego": round(float(inimigos["blind_duration"].sum()), 1),
            "aliados_cegados": int((aliados["blind_duration"] > 1).sum()),
            "assist_flash": len(flash),
            "dano_he": int(dele[arma_dano.str.contains("hegrenade")]["real"].sum()),
            "dano_fogo": int(dele[arma_dano.str.contains("inferno|molotov")]["real"].sum()),
            "perdidas": sum(v for (_, s), v in perdidas.items() if s == sid),
        }
    return saida


def momentos(eu, inicios, mortes, cegos, detalhes, perdidas):
    """Lances para rever: [(round, segundo, texto)]."""
    saida = []
    m = por_round(mortes, inicios).sort_values("tick")
    for x in m[m["user_steamid"] == eu].to_dict("records"):
        n, seg = int(x["round"]), (x["tick"] - inicios[x["round"]]) / 64
        lugar = x.get("user_last_place_name")
        onde = f" em {lugar}" if isinstance(lugar, str) and lugar else ""
        d = detalhes.get((eu, n), {})
        if d.get("caiu_primeiro") and not d.get("trocado"):
            saida.append((n, seg, f"Primeira morte do round{onde}, sem troca."))
        guardadas = perdidas.get((int(x["tick"]), eu), 0)
        if guardadas >= 2:
            saida.append((n, seg, f"Morreu{onde} com {guardadas} granadas sem usar."))
    c = por_round(cegos, inicios)
    c = c[(c["attacker_steamid"] == eu) & (c["user_steamid"] != eu)
          & (c["attacker_team_num"] == c["user_team_num"]) & (c["blind_duration"] > 1)]
    for (n, tick), grupo in c.groupby(["round", "tick"]):
        saida.append((int(n), (tick - inicios[n]) / 64, f"Sua flash cegou {len(grupo)} aliado(s)."))
    return sorted(saida)
