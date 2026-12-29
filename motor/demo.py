"""Lê uma demo e grava a análise pronta em cache/.

O arquivo é percorrido uma vez para os eventos, uma para o contato visual, uma para as posições e uma para as granadas;
todo o resto (10 jogadores, todos os rounds do replay) sai dessas quatro leituras.
Roda em processo próprio: `python -m motor.demo <demo> <pasta de saída>`.
"""
import gzip, json, os, shutil, sys
from pathlib import Path
import pandas as pd
from demoparser2 import DemoParser
from motor import analise, avancado, mapas, mecanica, placar, replay
from motor.historico import resumir

EVENTOS = ["round_freeze_end", "round_announce_match_start", "round_end", "cs_win_panel_match", "weapon_fire",
           "player_death", "player_hurt", "player_blind", *mecanica.EVENTOS, *replay.EVENTOS]
CAMPOS = ["X", "Y", "Z", "yaw", "pitch", "team_num", "is_alive", "health", "armor_value", "has_helmet",
          "has_defuser", "balance", "active_weapon_name", "inventory", "current_equip_value",
          "is_defusing", "cash_spent_this_round", "rank", "comp_rank_type", "comp_wins"]
VAZIO = {"k": 0, "a": 0, "d": 0, "hs": 0, "dano": 0.0, "abriu": 0, "caiu_primeiro": 0, "trocado": 0}


def nulo(v):
    return None if pd.isna(v) else v


def lista_mortes(m, inicios):
    def inteiro(v):
        return None if pd.isna(v) else round(v)
    return [{"round": int(l["round"]), "seg": round((l["tick"] - inicios[l["round"]]) / 64, 2),
             "de": nulo(l["attacker_steamid"]), "em": str(l["user_steamid"]), "assist": nulo(l["assister_steamid"]),
             "arma": str(l["weapon"]), "hs": bool(l["headshot"]),
             "inimigo": bool(l["attacker_team_num"] != l["user_team_num"]),
             "pde": [inteiro(l[f"attacker_{c}"]) for c in "XYZ"], "pem": [inteiro(l[f"user_{c}"]) for c in "XYZ"],
             "lde": nulo(l["attacker_last_place_name"]), "lem": nulo(l["user_last_place_name"])}
            for l in m.to_dict("records")]


def rating_por_lado(meus, lado_de, presente):
    saida = {}
    for lado in (2, 3):
        sel = [x for n, x in enumerate(meus) if n in presente and lado_de(n) == lado]
        if sel:
            soma = {k: sum(x[k] for x in sel) for k in VAZIO}
            saida[lado] = placar.rating2({
                "rounds": len(sel), "kills": soma["k"], "mortes": soma["d"], "assist": soma["a"],
                "adr": soma["dano"] / len(sel),
                "kast": 100 * sum(bool(x["k"] or x["a"] or not x["d"] or x["trocado"]) for x in sel) / len(sel)})
    return saida


def analisar(caminho):
    """(partida, [replay de cada round], medidas de motor/mecanica.py)."""
    # uma leitura de cada vez: juntas, elas somavam os picos de memória
    granadas = replay.filtrar_granadas(DemoParser(caminho).parse_grenades())
    p = DemoParser(caminho)
    mapa = p.parse_header().get("map_name", "?")
    eventos = dict(p.parse_events(EVENTOS, player=["X", "Y", "Z", "team_num", "last_place_name"],
                                  other=["is_warmup_period"]))
    inicios, mortes, dano, cegos, tiros = dados = analise.limpos(eventos)
    if not inicios:
        raise ValueError("Nenhum round encontrado nesta demo.")
    fins = analise.evento(eventos, "round_end", ["tick", "winner"])
    fim = replay.fins_dos_rounds(inicios, eventos)

    vistos, vendo = mecanica.contatos(p, inicios, fim)
    lista_duelos = mecanica.lances(inicios, tiros, dano, mortes)
    atiradores = {str(s) for s in [*tiros["user_steamid"], *dano["attacker_steamid"]] if pd.notna(s)}
    lances = {s: avancado.lances(s, inicios, dano, tiros) for s in atiradores}
    ticks_mira = set().union(*(avancado.ticks_de(*l) for l in lances.values()))
    ticks = {*inicios, *ticks_mira, *mecanica.ticks_dos_lances(lista_duelos), *(int(t) - 1 for t in mortes["tick"])}
    for a, (_, b) in zip(inicios, fim):
        ticks.update(replay.ticks_de(a, b))
    quadros = p.parse_ticks(CAMPOS, ticks=sorted(ticks))
    quadros["steamid"] = quadros["steamid"].astype(str)

    nomes, times, pontos, lados, vencedores, presentes = placar.escalar(quadros, fins, inicios)
    detalhes = analise.detalhar(inicios, mortes, dano)
    perdidas = analise.granadas_na_morte(quadros, mortes)
    util = analise.utilitarias(list(nomes), inicios, mortes, dano, cegos, tiros, perdidas)
    m = analise.por_round(mortes, inicios).sort_values("tick")
    lista = lista_mortes(m, inicios)

    q = quadros[quadros["tick"].isin(ticks_mira)]
    pos = {(t, s): v for t, s, *v in zip(*(q[c].tolist() for c in ("tick", "steamid", "X", "Y", "Z", "yaw", "pitch")))}
    comecos = [{} for _ in inicios]
    q = quadros[quadros["tick"].isin(inicios) & quadros["team_num"].isin([2, 3])]
    indice = {t: n for n, t in enumerate(inicios)}
    for t, s, lado, valor in zip(*(q[c].tolist() for c in ("tick", "steamid", "team_num", "current_equip_value"))):
        comecos[indice[t]][s] = (lado, valor)
    quedas = [[] for _ in inicios]
    for n, t, a, v, lado in zip(m["round"], m["tick"], m["attacker_steamid"], m["user_steamid"], m["user_team_num"]):
        quedas[n].append((a, str(v), lado, t < fim[n][0]))

    # pistol: o primeiro round e a primeira troca de lado (13º no competitivo, 9º no Braço Direito)
    pistols = {0, next((n for n, lado in enumerate(lados) if lado != lados[0]), 0)}
    jogadores = []
    for sid, nome in nomes.items():
        x = analise.estatisticas(sid, *dados, jogou=presentes[sid])
        meus = [detalhes.get((sid, n), VAZIO) for n in range(len(inicios))]
        kills = [meus[n]["k"] for n in presentes[sid]]
        rounds, clutches = avancado.economia(sid, comecos, quedas, vencedores, pistols)
        # lado (3 = CT, 2 = TR) do jogador no round
        lado_de = (lambda n: lados[n]) if times[sid] == 0 else (lambda n: 5 - lados[n])
        x.update(
            sid=sid, nome=nome, time=times[sid], rating=placar.rating2(x), saldo=x["kills"] - x["mortes"],
            **{f"m{i}": sum(k == i for k in kills) for i in (2, 3, 4, 5)},
            rating_lado=rating_por_lado(meus, lado_de, presentes[sid]),
            por_round=[{"k": d["k"], "a": d["a"], "d": d["d"], "impacto": analise.impacto(d),
                        "venceu": vencedores.get(n) == lado_de(n)} for n, d in enumerate(meus)],
            util=util[sid], mira=avancado.mira(sid, *lances.get(sid, ((), ())), pos), economia=rounds, clutches=clutches,
            dicas=analise.dicas(x), momentos=analise.momentos(sid, inicios, mortes, cegos, detalhes, perdidas))
        jogadores.append(x)

    partida = {"mapa": mapa, "radar": mapas.radar(mapa), "inicios": inicios, "pontos": pontos,
               "vencedores": [vencedores.get(n) for n in range(len(inicios))],
               "jogadores": jogadores, "mortes": lista, "duelos": analise.duelos(inicios, mortes, dano)}
    medidas = mecanica.montar(eventos, inicios, fim, quadros, mortes, dano, cegos, tiros, lista_duelos, vistos, vendo)
    for x in jogadores:
        x["pontuacao"] = medidas["pontuacao"].get(x["sid"])
    return partida, [replay.montar(quadros, eventos, granadas, a, *b) for a, b in zip(inicios, fim)], medidas


def gravar(caminho, dados):
    def comum(v):
        return v.item()  # números do numpy
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"), default=comum)
    caminho.write_bytes(gzip.compress(texto.encode("utf-8"), 5))


def main(caminho, destino):
    destino = Path(destino)
    partida, rounds, medidas = analisar(caminho)
    # monta ao lado e renomeia: a pasta final só existe completa
    parte = destino.with_name(f"{destino.name}.{os.getpid()}.parte")
    parte.mkdir(parents=True)
    try:
        gravar(parte / "partida.json.gz", partida)
        gravar(parte / "raiox.json.gz", medidas)
        for n, dados in enumerate(rounds):
            gravar(parte / f"round_{n}.json.gz", dados)
        shutil.rmtree(destino, ignore_errors=True)
        parte.rename(destino)
    finally:
        shutil.rmtree(parte, ignore_errors=True)
    sys.stdout.buffer.write(json.dumps(resumir(partida)).encode("utf-8"))


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2])
    except Exception as erro:
        sys.stderr.buffer.write(f"{erro}".encode("utf-8"))
        sys.exit(1)
