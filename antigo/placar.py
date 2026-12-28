import pandas as pd
from demoparser2 import DemoParser
import analise


def rating2(x):
    """Aproximação da comunidade para o Rating 2.0 (não é a fórmula oficial da HLTV)."""
    n = x["rounds"]
    kpr, dpr, apr = x["kills"] / n, x["mortes"] / n, x["assist"] / n
    impacto = 2.13 * kpr + 0.42 * apr - 0.41
    return round(0.0073 * x["kast"] + 0.3591 * kpr - 0.5329 * dpr + 0.2372 * impacto
                 + 0.0032 * x["adr"] + 0.1587, 2)


def escalar(caminho, inicios):
    """Nomes, time (0 ou 1) de cada jogador e placar, lidos no começo de cada round."""
    p = DemoParser(caminho)
    df = p.parse_ticks(["team_num"], ticks=[int(i) for i in inicios])
    df = df[df["team_num"].isin([2, 3])]
    nomes, times, lados, presentes = {}, {}, [], {}
    for n, tick in enumerate(inicios):
        agora = {str(l["steamid"]): l for l in df[df["tick"] == tick].to_dict("records")}
        conhecidos = [(times[s], l["team_num"]) for s, l in agora.items() if s in times]
        if conhecidos:
            lado0 = max((2, 3), key=lambda n: sum((t == 0) == (num == n) for t, num in conhecidos))
        else:
            lado0 = 3
        for sid, l in agora.items():
            nomes[sid] = str(l["name"])
            presentes.setdefault(sid, set()).add(n)
            times.setdefault(sid, 0 if l["team_num"] == lado0 else 1)
        lados.append(lado0)
    pontos, vencedores = [0, 0], {}
    fins = p.parse_event("round_end")
    if isinstance(fins, pd.DataFrame) and not fins.empty:
        for l in analise.por_round(fins, inicios).to_dict("records"):
            v = {"CT": 3, "3": 3, "T": 2, "2": 2}.get(str(l["winner"]))
            if v:
                vencedores.setdefault(int(l["round"]), v)
        for n, v in vencedores.items():
            pontos[0 if v == lados[n] else 1] += 1
    return nomes, times, pontos, lados, vencedores, presentes
