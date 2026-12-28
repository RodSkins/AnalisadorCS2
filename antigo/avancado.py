import numpy as np
import pandas as pd
from demoparser2 import DemoParser
import analise

RIFLES = r"ak47|m4a1|galilar|famas|aug|sg556"
LIMITE = 75  # unidades/s: acima disso o primeiro tiro de rifle perde precisão


def analisar(caminho, eu, inicios, mortes, dano, tiros):
    p = DemoParser(caminho)
    t = analise.por_round(tiros, inicios)
    t = t[(t["user_steamid"] == eu) & t["weapon"].astype(str).str.contains(RIFLES)].sort_values("tick")
    primeiros = [int(x) for x in t[t["tick"].diff().fillna(999) > 16]["tick"]]
    h = analise.por_round(dano, inicios)
    h = h[(h["attacker_steamid"] == eu) & (h["attacker_team_num"] != h["user_team_num"])
          & ~h["weapon"].astype(str).str.contains("grenade|inferno|molotov")].sort_values("tick")
    contatos = [(int(l["tick"]) - 32, str(l["user_steamid"]))
                for l in h.drop_duplicates(["round", "user_steamid"]).to_dict("records")]

    ticks = sorted(set(inicios) | set(primeiros) | {x - 2 for x in primeiros} | {c[0] for c in contatos})
    df = p.parse_ticks(["X", "Y", "Z", "yaw", "pitch", "team_num", "current_equip_value"], ticks=ticks)
    df["steamid"] = df["steamid"].astype(str)
    pos = {(l["tick"], l["steamid"]): l for l in df.to_dict("records")}
    eu = str(eu)

    velocidades = []
    for x in primeiros:
        a, b = pos.get((x - 2, eu)), pos.get((x, eu))
        if a and b:
            velocidades.append(np.hypot(b["X"] - a["X"], b["Y"] - a["Y"]) * 32)

    angulos = []
    for tick, alvo in contatos:
        a, b = pos.get((tick, eu)), pos.get((tick, alvo))
        if a and b:
            v = np.array([b["X"] - a["X"], b["Y"] - a["Y"], b["Z"] - a["Z"]], float)
            yaw, pitch = np.radians(a["yaw"]), np.radians(a["pitch"])
            mira = np.array([np.cos(pitch) * np.cos(yaw), np.cos(pitch) * np.sin(yaw), -np.sin(pitch)])
            angulos.append(np.degrees(np.arccos(np.clip(mira @ v / max(np.linalg.norm(v), 1), -1, 1))))

    fins = p.parse_event("round_end")
    vencedor = {}
    if isinstance(fins, pd.DataFrame) and not fins.empty:
        for l in analise.por_round(fins, inicios).to_dict("records"):
            vencedor.setdefault(l["round"], {"CT": 3, "3": 3, "T": 2, "2": 2}.get(str(l["winner"])))

    m = analise.por_round(mortes, inicios).sort_values("tick")
    rounds, clutches = [], []
    for n, inicio in enumerate(inicios):
        todos = df[(df["tick"] == inicio) & df["team_num"].isin([2, 3])]
        meu = todos[todos["steamid"] == eu]
        if meu.empty:
            continue
        lado = meu.iloc[0]["team_num"]
        valor = float(meu.iloc[0]["current_equip_value"])
        compra = "Pistol" if n in (0, 12) else "Eco" if valor < 1500 else "Forçado" if valor < 3500 else "Completa"
        rounds.append({"Round": n + 1, "Lado": "CT" if lado == 3 else "TR", "Equipamento": int(valor),
                       "Compra": compra, "Kills": int(((m["round"] == n) & (m["attacker_steamid"] == eu)
                                                       & (m["user_team_num"] != lado)).sum()),
                       "Venceu": "✅" if vencedor.get(n) == lado else "❌"})
        aliados = set(todos[todos["team_num"] == lado]["steamid"])
        rivais = set(todos[todos["team_num"] != lado]["steamid"])
        for morto in m[m["round"] == n]["user_steamid"].astype(str):
            aliados.discard(morto)
            rivais.discard(morto)
            if aliados == {eu} and rivais:
                clutches.append({"Round": n + 1, "Situação": f"1v{len(rivais)}",
                                 "Venceu": "✅" if vencedor.get(n) == lado else "❌"})
                break

    return {
        "tiros": len(velocidades),
        "parado": round(100 * sum(v <= LIMITE for v in velocidades) / len(velocidades)) if velocidades else None,
        "angulo": round(float(np.median(angulos)), 1) if angulos else None,
        "rounds": pd.DataFrame(rounds), "clutches": pd.DataFrame(clutches),
    }
