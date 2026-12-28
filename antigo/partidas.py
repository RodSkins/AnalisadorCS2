"""Resumo curto de cada demo (mapa, placar, K/A/D) para a lista de partidas."""
import json, time
from pathlib import Path
from demoparser2 import DemoParser
import analise
import placar

ARQUIVO = Path(__file__).with_name("resumos.json")


def chave(demo):
    info = demo.stat()
    return f"{demo}|{info.st_mtime}|{info.st_size}|2"


def carregar():
    try:
        return json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def salvar(resumos):
    ARQUIVO.write_text(json.dumps(resumos), encoding="utf-8")


def resumir(demo):
    """Lê só o necessário da demo, bem menos que a análise completa."""
    try:
        caminho = str(demo)
        p = DemoParser(caminho)
        mapa = p.parse_header().get("map_name", "?")
        inicios, cortes = analise.rounds_validos(p)
        nomes, times, pontos, *_ = placar.escalar(caminho, inicios)
        mortes = analise.por_round(analise.limpar(analise.evento(
            p, "player_death", ["tick", "attacker_steamid", "user_steamid", "assister_steamid",
                                "attacker_team_num", "user_team_num"], player=["team_num"]), cortes), inicios)
        inimigas = mortes[mortes["attacker_team_num"] != mortes["user_team_num"]]
        kills = inimigas["attacker_steamid"].value_counts()
        assist = inimigas["assister_steamid"].value_counts()
        quedas = mortes["user_steamid"].value_counts()
        return {"mapa": mapa, "pontos": pontos,
                "jogadores": {s: [times[s], int(kills.get(s, 0)), int(assist.get(s, 0)), int(quedas.get(s, 0))]
                              for s in nomes}}
    except Exception:
        return {"erro": True}


def rotulo(demo, resumo, eu):
    """(título, detalhe) de uma partida na lista."""
    data = time.strftime("%d/%m/%Y %H:%M", time.localtime(demo.stat().st_mtime))
    nome = demo.stem if len(demo.stem) <= 22 else demo.stem[:21] + "…"
    if not resumo or resumo.get("erro"):
        return nome, data
    mapa = resumo["mapa"].replace("de_", "").title()
    a, b = resumo["pontos"]
    jogador = resumo["jogadores"].get(eu)
    if not jogador:
        return f"{mapa} · {a}:{b}", data
    time_eu, k, assist, mortes = jogador
    if time_eu:
        a, b = b, a
    bola = "🟢" if a > b else "🔴" if a < b else "🟡"
    return f"{bola} {mapa} · {a}:{b}", f"{data} · {k}/{assist}/{mortes}"
