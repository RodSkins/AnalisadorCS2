"""Medidas finas de cada jogador, que só a demo permite: tiro em movimento, rajadas, mira no contato visual,
reação e o que cada granada rendeu. Vai para `raiox.json.gz`; quem junta as partidas é motor/raiox.py."""
import math
import pandas as pd
from motor import analise

# velocidade máxima correndo com cada arma. Até 34% dela o tiro sai com a precisão de quem está parado
VELOCIDADE = {
    "ak47": 215, "m4a1": 225, "m4a1_silencer": 225, "galilar": 215, "famas": 220, "aug": 220, "sg556": 210,
    "awp": 200, "ssg08": 230, "scar20": 215, "g3sg1": 215, "glock": 240, "hkp2000": 240, "usp_silencer": 240,
    "p250": 240, "fiveseven": 240, "tec9": 240, "cz75a": 240, "elite": 240, "deagle": 230, "revolver": 180,
    "mp9": 240, "mac10": 240, "mp7": 220, "mp5sd": 235, "ump45": 230, "p90": 230, "bizon": 240, "m249": 195, "negev": 150}
FRACAO_PRECISA = .34
AUTOMATICAS = {"ak47", "m4a1", "m4a1_silencer", "galilar", "famas", "aug", "sg556", "mp9", "mac10", "mp7", "mp5sd",
               "ump45", "p90", "bizon", "m249", "negev", "cz75a"}
PAUSA = 16           # ticks sem atirar que encerram uma rajada
MESMO_DUELO = 3 * 64  # danos entre os mesmos dois jogadores com intervalo menor que isso são um duelo só
PASSO = 4            # o contato visual é procurado 16 vezes por segundo
ANTES = 12           # 0,2 s antes do contato, no passo acima
NOVO_CONTATO = 2 * 64  # só conta de novo se ele ficou esse tempo sem ver o adversário
CAMPOS = ["X", "Y", "Z", "yaw", "pitch", "duck_amount", "is_alive", "team_num", "last_place_name", "approximate_spotted_by"]
SEM_BALA = "grenade|inferno|molotov|knife|bayonet|flash|smoke|decoy|c4|taser|world|planted"
EVENTOS = ["weapon_reload", "rank_update"]
ATE_ACERTAR = 2 * 64  # depois disso, o acerto já é de outro momento do duelo
RAIO_SMOKE = 144
BRECHA = (120, 200)  # distância do centro da smoke em que a linha de visão passa pela beirada, e não longe dela


def _nome(arma):
    return str(arma).removeprefix("weapon_")


# ---- contato visual

def contatos(parser, inicios, fim):
    """(momentos em que um jogador passa a ver um adversário, {jogador: {tick: adversários à vista}}), pelo próprio jogo
    (é o que acende o radar).

    Momentos: [{round, tick, quem, alvo, dist, lado, altura, de, em, pde, pem}]; `lado` e `altura` são os graus que faltavam
    para a cabeça 0,2 s antes (altura positiva: mira abaixo dela)."""
    ticks = [t for a, (b, _) in zip(inicios, fim) for t in range(a, b + 1, PASSO)]
    q = parser.parse_ticks(CAMPOS, ticks=ticks)
    q = q[q["is_alive"] == True]
    pos, vistos = {}, []
    colunas = ("tick", "steamid", "team_num", "last_place_name", "X", "Y", "Z", "yaw", "pitch", "duck_amount")
    for (t, s, *r), por in zip(zip(*(q[c].tolist() for c in colunas)), q["approximate_spotted_by"].tolist()):
        pos[t, str(s)] = r
        if por is not None and len(por):
            vistos.append((t, str(s), [str(x) for x in por]))
    del q
    saida, ultimo, vendo, aberto = [], {}, {}, {}
    comeco = pd.Series(inicios, dtype="int64")
    for t, alvo, por in sorted(vistos, key=lambda v: v[0]):
        for quem in por:
            eu, ele = pos.get((t, quem)), pos.get((t, alvo))
            if not eu or not ele or eu[0] == ele[0]:
                continue
            vendo.setdefault(quem, {}).setdefault(t, []).append(alvo)
            novo = t - ultimo.get((quem, alvo), -NOVO_CONTATO) >= NOVO_CONTATO
            ultimo[quem, alvo] = t
            if novo:
                aberto.pop((quem, alvo), None)
            elif (quem, alvo) in aberto:
                aberto[quem, alvo]["ate"] = t
            antes, dele = pos.get((t - ANTES, quem)), pos.get((t - ANTES, alvo))
            if not novo or not antes or not dele:
                continue
            lado, altura, dist = _falta(antes, dele)
            saida.append({"round": int(comeco.searchsorted(t, side="right")) - 1, "tick": t, "quem": quem, "alvo": alvo,
                          "dist": dist, "lado": lado, "altura": altura, "de": eu[1], "em": ele[1],
                          "pde": eu[2:5], "pem": ele[2:5], "ate": t})
            aberto[quem, alvo] = saida[-1]
    return saida, vendo


def _falta(eu, ele):
    """(graus na horizontal, graus abaixo da cabeça, distância) da mira de `eu` até a cabeça de `ele`."""
    x, y = ele[2] - eu[2], ele[3] - eu[3]
    z = ele[4] + 62 - 18 * ele[7] - (eu[4] + 64 - 18 * eu[7])  # os dois agachados ou não
    dist = math.sqrt(x * x + y * y + z * z) or 1
    lado = (math.degrees(math.atan2(y, x)) - eu[5] + 180) % 360 - 180
    return lado, eu[6] + math.degrees(math.asin(z / dist)), dist


# ---- duelos, tiros e rajadas

def achar_duelos(inicios, dano, mortes):
    """Trocas de tiro entre dois adversários: [{round, a, b, de, ate, perdeu}]."""
    h = analise.por_round(dano, inicios).sort_values("tick")
    h = h[(h["attacker_team_num"] != h["user_team_num"]) & h["attacker_steamid"].notna()
          & ~h["weapon"].astype(str).str.contains(SEM_BALA)]
    caiu = {(n, str(s)): int(t) for n, s, t in zip(*(analise.por_round(mortes, inicios)[c] for c in ("round", "user_steamid", "tick")))}
    abertos, saida = {}, []
    for n, t, a, b in zip(h["round"], h["tick"], h["attacker_steamid"], h["user_steamid"]):
        par = (n, *sorted((str(a), str(b))))
        d = abertos.get(par)
        if not d or t - d["ate"] > MESMO_DUELO:
            d = abertos[par] = {"round": int(n), "a": par[1], "b": par[2], "de": int(t), "ate": int(t)}
            saida.append(d)
        d["ate"] = int(t)
    for d in saida:
        d["perdeu"] = next((s for s in (d["a"], d["b"]) if caiu.get((d["round"], s), -1) in range(d["de"], d["ate"] + 1)), None)
    return saida


def rajadas(tiros, inicios):
    """{jogador: [[(tick, arma), ...], ...]}: tiros seguidos da mesma arma."""
    t = analise.por_round(tiros, inicios).sort_values("tick")
    t = t[~t["weapon"].astype(str).str.contains(SEM_BALA)]
    saida = {}
    for tick, s, arma in zip(t["tick"], t["user_steamid"], t["weapon"]):
        lista = saida.setdefault(str(s), [])
        if not lista or tick - lista[-1][-1][0] > PAUSA or lista[-1][-1][1] != _nome(arma):
            lista.append([])
        lista[-1].append((int(tick), _nome(arma)))
    return saida


def lances(inicios, tiros, dano, mortes):
    """Um item por jogador e duelo em que ele atirou: o duelo, a rajada usada e o adversário."""
    todas, saida = rajadas(tiros, inicios), []
    for d in achar_duelos(inicios, dano, mortes):
        for eu, rival in ((d["a"], d["b"]), (d["b"], d["a"])):
            # a rajada que ele começou no duelo; se já vinha atirando, a que estava em curso
            perto = [r for r in todas.get(eu, []) if r[0][0] <= d["ate"] + 32 and r[-1][0] >= d["de"] - 64]
            if perto:
                saida.append({**d, "eu": eu, "rival": rival, "rajadas": perto})
    return saida


def ticks_dos_lances(lista):
    return {t for x in lista for t in (x["rajadas"][0][0][0], x["rajadas"][0][0][0] - 2, x["de"])}


def _dos_duelos(lista, pos, dano):
    """Por jogador: `duelos` [round, segundo..., velocidade, limite, arma, metros, resultado] e `balas` por distância e posição na rajada."""
    acertos = {(int(t), str(s)) for t, s, a, b, w in zip(*(dano[c] for c in ("tick", "attacker_steamid", "attacker_team_num", "user_team_num", "weapon")))
               if a != b and not analise.pd.isna(s)}
    saida, usadas = {}, set()
    for x in lista:
        eu, (tick, arma) = x["eu"], x["rajadas"][0][0]
        meu = saida.setdefault(eu, {"duelos": [], "rajadas": []})
        a, b = pos.get((tick - 2, eu)), pos.get((tick, eu))
        c, d = pos.get((x["de"], eu)), pos.get((x["de"], x["rival"]))
        metros = round(math.dist(c[:3], d[:3]) * .0254, 1) if c and d else None
        if a and b and arma in VELOCIDADE:
            venceu = None if not x["perdeu"] else x["perdeu"] != eu
            meu["duelos"].append([x["round"], tick, round(math.hypot(b[0] - a[0], b[1] - a[1]) * 32),
                                  round(VELOCIDADE[arma] * FRACAO_PRECISA), arma, metros, venceu])
        for r in x["rajadas"]:
            # a mesma rajada pode estar em dois duelos: conta uma vez
            if r[0][1] in AUTOMATICAS and (eu, r[0][0]) not in usadas and metros is not None:
                usadas.add((eu, r[0][0]))
                meu["rajadas"].append([x["round"], metros, "".join("1" if (t, eu) in acertos else "0" for t, _ in r)])
    return saida


# ---- granadas

def granadas(eventos, inicios, fim, quadros, cegos, dano, vistos):
    """[tipo, round, segundo, x, y, z, quem, motivo do desperdício ou "", detalhe]."""
    lado, por_tick = {}, {}
    q = quadros[quadros["is_alive"] == True]
    for t, s, l, x, y, z in zip(*(q[c].tolist() for c in ("tick", "steamid", "team_num", "X", "Y", "Z"))):
        por_tick.setdefault(t, []).append((s, l, x, y, z))
    h = dano[(dano["attacker_team_num"] != dano["user_team_num"]) & dano["attacker_steamid"].notna()]
    feridas = [(int(t), str(a), str(w), int(d)) for t, a, w, d in zip(h["tick"], h["attacker_steamid"], h["weapon"], h["dmg_health"])
               if "inferno" in str(w) or "grenade" in str(w) or "molotov" in str(w)]
    cegas = [(int(t), str(a), str(v), la == lv, d) for t, a, v, la, lv, d in zip(*(cegos[c] for c in (
        "tick", "attacker_steamid", "user_steamid", "attacker_team_num", "user_team_num", "blind_duration"))) if d > 1]
    saida = []
    for n, (de, (ate, _)) in enumerate(zip(inicios, fim)):
        for s, l, *_ in por_tick.get(de, []):
            lado[n, s] = l
        for nome, tipo in (("flashbang_detonate", "flash"), ("hegrenade_detonate", "he"), ("inferno_startburn", "fogo"),
                           ("smokegrenade_detonate", "smoke")):
            e = eventos.get(nome)
            if e is None or e.empty:
                continue
            for g in e[e["tick"].between(de, ate)].to_dict("records"):
                quem, t = str(g["user_steamid"]), int(g["tick"])
                meu = lado.get((n, quem))
                if meu is None:
                    continue
                local = (g["x"], g["y"], g["z"])
                if tipo == "flash":
                    motivo, detalhe = _flash([c for c in cegas if c[1] == quem and abs(c[0] - t) <= 2])
                elif tipo == "he":
                    feriu = sum(d for a, s, w, d in feridas if s == quem and "hegrenade" in w and abs(a - t) <= 4)
                    motivo, detalhe = ("", f"{min(feriu, 100)} de dano") if feriu else ("sem dano", "Não feriu ninguém")
                else:
                    acaba = eventos.get("inferno_expire" if tipo == "fogo" else "smokegrenade_expired")
                    cair = [] if acaba is None or acaba.empty else [int(x) for x, i in zip(acaba["tick"], acaba["entityid"])
                                                                    if i == g["entityid"] and x >= t]
                    final = min([*cair, t + (7 if tipo == "fogo" else 22) * 64])
                    if tipo == "fogo":
                        feriu = sum(d for a, s, w, d in feridas if s == quem and t <= a <= final + 8 and ("inferno" in w or "molotov" in w))
                        motivo, detalhe = _fogo(local, t, min(final, ate), meu, feriu, por_tick, de)
                    else:
                        motivo, detalhe = _smoke(local, t, final, meu, vistos, lado, n)
                saida.append([tipo, n, round((t - de) / 64, 1), *(round(c) for c in local), quem, motivo, detalhe])
    return saida


def _flash(cegas):
    rivais = sum(not mesmo for *_, mesmo, _ in cegas)
    aliados = len(cegas) - rivais  # quem jogou também conta
    texto = f"Cegou {rivais} do outro time e {aliados} do seu"
    return "cegou mais o seu time" if aliados > rivais else "não cegou ninguém" if not rivais else "", texto


def _fogo(local, t, final, meu, feriu, por_tick, comeco):
    if feriu:
        return "", f"{feriu} de dano"
    perto = saiu = False
    dentro = set()
    # os quadros do replay existem a cada 16 ticks a partir do começo do round
    for tick in range(comeco + (t - comeco) // 16 * 16, final + 1, 16):
        for s, l, x, y, z in por_tick.get(tick, []):
            if l == meu or abs(z - local[2]) > 150:
                continue
            d = math.hypot(x - local[0], y - local[1])
            perto |= d < 600  # estava chegando e não passou: a molotov segurou
            if d < 200:
                dentro.add(s)
            elif s in dentro and d > 250:
                saiu = True
    return ("", "Tirou um adversário da posição") if saiu else ("", "Segurou a passagem de um adversário") if perto else (
        "não afetou ninguém", "Ninguém do outro time chegou perto")


def _smoke(local, t, final, meu, vistos, lado, n):
    """Brecha só com prova: um adversário avistou alguém do seu time por uma linha que passa pela beirada da smoke."""
    for v in vistos:
        # ela leva 1 s para abrir e some aos poucos no final
        if v["round"] != n or not t + 64 < v["tick"] < final - 128 or lado.get((n, v["quem"])) in (meu, None):
            continue
        (ax, ay, az), (bx, by, bz) = v["pde"], v["pem"]
        dx, dy = bx - ax, by - ay
        f = ((local[0] - ax) * dx + (local[1] - ay) * dy) / ((dx * dx + dy * dy) or 1)
        if not .05 < f < .95:
            continue
        d = math.hypot(ax + f * dx - local[0], ay + f * dy - local[1])
        if BRECHA[0] < d < BRECHA[1] and abs(az + f * (bz - az) - local[2]) < 100:
            return "deixou brecha", "Um adversário viu alguém do seu time pela beirada"
    return "", "Nenhuma brecha vista"


# ---- tudo junto

def _reacoes(vistos, tiros):
    """Segundos entre ver o adversário e o primeiro tiro. Quem já vinha atirando ou não atirou em 1,5 s fica de fora."""
    de = {}
    for t, s, w in zip(tiros["tick"], tiros["user_steamid"], tiros["weapon"]):
        if _nome(w) in VELOCIDADE:
            de.setdefault(str(s), []).append(int(t))
    for v in vistos:
        meus = de.get(v["quem"], [])
        depois = next((t for t in sorted(meus) if t > v["tick"]), None)
        antes = any(v["tick"] - 32 <= t <= v["tick"] for t in meus)
        v["reacao"] = round((depois - v["tick"]) / 64, 2) if not antes and depois and depois - v["tick"] <= 96 else None


def acertos(inicios, tiros, dano, vistos, vendo):
    """{jogador: {balas: [tiros, acertos, acertos na cabeça, tiros com adversário à vista, acertos desses], contra: {adversário: [tiros
    com ele à vista, acertos]}}}. Também anota em cada contato quanto demorou até a primeira bala acertar aquele adversário."""
    h = dano[(dano["attacker_team_num"] != dano["user_team_num"]) & dano["attacker_steamid"].notna()
             & ~dano["weapon"].astype(str).str.contains(SEM_BALA)]
    feridos, por_par = {}, {}
    for t, a, v, parte in zip(h["tick"], h["attacker_steamid"], h["user_steamid"], h["hitgroup"]):
        # a escopeta fere várias vezes no mesmo tiro: vale um acerto, na cabeça se algum chumbo pegou nela
        alvo, cabeca = feridos.get((int(t), str(a)), (str(v), False))
        feridos[int(t), str(a)] = alvo, cabeca or parte == "head"
        por_par.setdefault((str(a), str(v)), []).append(int(t))
    saida, comeco = {}, pd.Series(inicios, dtype="int64")
    t = tiros[~tiros["weapon"].astype(str).str.contains(SEM_BALA)]
    for tick, s in zip(t["tick"].astype(int), t["user_steamid"].astype(str)):
        n = int(comeco.searchsorted(tick, side="right")) - 1
        if n < 0:
            continue
        x = saida.setdefault(s, {"balas": [0] * 5, "contra": {}})
        alvo, cabeca = feridos.get((tick, s), (None, False))
        antes = tick - (tick - inicios[n]) % PASSO
        vendo_ele = vendo.get(s, {})
        a_vista = vendo_ele.get(antes) or vendo_ele.get(antes + PASSO) or []
        for i, vale in enumerate((True, alvo, cabeca, a_vista, a_vista and alvo)):
            x["balas"][i] += bool(vale)
        # sem acertar, só dá para saber em quem ele atirava quando havia um só à vista
        em = alvo if alvo in a_vista else a_vista[0] if len(a_vista) == 1 and not alvo else None
        if em:
            par = x["contra"].setdefault(em, [0, 0])
            par[0] += 1
            par[1] += alvo is not None
    for v in vistos:
        meus = por_par.get((v["quem"], v["alvo"]), [])
        ja_atirava = any(v["tick"] - 32 <= t <= v["tick"] for t in meus)
        depois = min((t for t in meus if t > v["tick"]), default=None)
        v["acerto"] = round((depois - v["tick"]) / 64, 2) if depois and not ja_atirava and depois - v["tick"] <= ATE_ACERTAR else None
    return saida


def cegueiras(cegos, mortes, inicios):
    """[round, segundo, quem jogou, adversário cegado, por quantos segundos, se ele morreu ainda cego] de cada flash que pegou um adversário."""
    c = analise.por_round(cegos, inicios)
    c = c[(c["attacker_team_num"] != c["user_team_num"]) & c["attacker_steamid"].notna() & (c["blind_duration"] > 1)]
    caiu = [(int(t), str(s)) for t, s, a, v in zip(*(mortes[k] for k in ("tick", "user_steamid", "attacker_team_num", "user_team_num"))) if a != v]
    return [[int(n), round((t - inicios[n]) / 64, 2), str(a), str(v), round(float(d), 2),
             any(s == str(v) and 0 <= m - t <= d * 64 for m, s in caiu)]
            for n, t, a, v, d in zip(*(c[k] for k in ("round", "tick", "attacker_steamid", "user_steamid", "blind_duration")))]


def pontuacao(quadros, inicios, eventos):
    """{jogador: {tipo, antes, depois, vitorias}}. Tipo 11 é o Premier; `depois` pode faltar se ele saiu antes do fim."""
    primeiro = quadros[quadros["tick"].isin(inicios)].drop_duplicates("steamid")
    saida = {s: {"tipo": int(t), "antes": int(r), "depois": None, "vitorias": int(v)} for s, t, r, v in zip(
        *(primeiro[c] for c in ("steamid", "comp_rank_type", "rank", "comp_wins"))) if pd.notna(t) and pd.notna(r) and pd.notna(v)}
    e = analise.evento(eventos, "rank_update", ["user_steamid", "rank_new", "rank_old", "rank_type_id", "num_wins"])
    for s, novo, velho, tipo, v in zip(*(e[c] for c in ("user_steamid", "rank_new", "rank_old", "rank_type_id", "num_wins"))):
        if pd.notna(novo) and pd.notna(velho):
            saida[str(s)] = {"tipo": int(tipo), "antes": int(velho), "depois": int(novo), "vitorias": int(v)}
    return saida


def montar(eventos, inicios, fim, quadros, mortes, dano, cegos, tiros, lista, vistos, vendo):
    ticks = ticks_dos_lances(lista)
    q = quadros[quadros["tick"].isin(ticks)]
    pos = {(t, s): (x, y, z) for t, s, x, y, z in zip(*(q[c].tolist() for c in ("tick", "steamid", "X", "Y", "Z"))) if x == x}
    dos_duelos = _dos_duelos(lista, pos, dano)
    _reacoes(vistos, tiros)
    balas_de = acertos(inicios, tiros, dano, vistos, vendo)
    q = quadros[quadros["tick"].isin(inicios)]
    gastos = [{} for _ in inicios]
    indice = {t: n for n, t in enumerate(inicios)}
    for t, s, g in zip(q["tick"], q["steamid"], q["cash_spent_this_round"]):
        if pd.notna(g):
            gastos[indice[t]][s] = int(g)
    balas = {}
    for t, s, w in zip(tiros["tick"], tiros["user_steamid"], tiros["weapon"]):
        balas.setdefault(str(s), []).append(int(t))
    recargas = {}
    r = analise.evento(eventos, "weapon_reload", ["tick", "user_steamid"])
    for t, s in zip(r["tick"], r["user_steamid"]):
        recargas.setdefault(str(s), []).append(int(t))
    m = analise.por_round(mortes, inicios)
    # recarregou há menos de 2,5 s e não atirou mais
    recarregando = [[int(n), str(s)] for n, t, s in zip(m["round"], m["tick"], m["user_steamid"])
                    if any(0 <= t - x <= 160 and not any(x < b <= t for b in balas.get(str(s), [])) for x in recargas.get(str(s), []))]

    def limpo(v):
        return [v["round"], round((v["tick"] - inicios[v["round"]]) / 64, 2), v["alvo"], round(v["dist"] * .0254, 1), round(v["lado"], 1),
                round(v["altura"], 1), v["reacao"], v["de"], v["em"], [round(c) for c in v["pde"]], [round(c) for c in v["pem"]], v["acerto"],
                round((v["ate"] - inicios[v["round"]]) / 64, 2)]
    por_quem = {}
    for v in vistos:
        por_quem.setdefault(v["quem"], []).append(limpo(v))
    for d in dos_duelos.values():
        for x in d["duelos"]:
            x[1] = round((x[1] - inicios[x[0]]) / 64, 2)
    return {"pontuacao": pontuacao(quadros, inicios, eventos), "gastos": gastos, "recarregando": recarregando,
            "jogadores": {s: {**dos_duelos.get(s, {"duelos": [], "rajadas": []}), "contatos": por_quem.get(s, []),
                              **balas_de.get(s, {"balas": [0] * 5, "contra": {}})} for s in {*dos_duelos, *por_quem, *balas_de}},
            "cegueiras": cegueiras(cegos, mortes, inicios),
            "granadas": granadas(eventos, inicios, fim, quadros, cegos, dano, vistos)}
