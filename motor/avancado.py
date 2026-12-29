"""Mira, economia e clutches de um jogador."""
import numpy as np
from motor import analise

RIFLES = r"ak47|m4a1|galilar|famas|aug|sg556"
LIMITE = 75  # unidades/s: acima disso o primeiro tiro de rifle perde precisão


def lances(eu, inicios, dano, tiros):
    """(ticks do 1º tiro de cada rajada de rifle, [(tick 0,5 s antes do 1º dano, alvo)])."""
    t = analise.por_round(tiros, inicios)
    t = t[(t["user_steamid"] == eu) & t["weapon"].astype(str).str.contains(RIFLES)].sort_values("tick")
    primeiros = [int(x) for x in t[t["tick"].diff().fillna(999) > 16]["tick"]]
    h = analise.por_round(dano, inicios)
    h = h[(h["attacker_steamid"] == eu) & (h["attacker_team_num"] != h["user_team_num"])
          & ~h["weapon"].astype(str).str.contains("grenade|inferno|molotov")].sort_values("tick")
    h = h.drop_duplicates(["round", "user_steamid"])
    return primeiros, [(int(t) - 32, str(s)) for t, s in zip(h["tick"], h["user_steamid"])]


def ticks_de(primeiros, contatos):
    return {*primeiros, *(x - 2 for x in primeiros), *(t for t, _ in contatos)}


def mira(eu, primeiros, contatos, pos):
    """`pos`: {(tick, jogador): (X, Y, Z, yaw, pitch)}."""
    velocidades = []
    for x in primeiros:
        a, b = pos.get((x - 2, eu)), pos.get((x, eu))
        if a and b:
            velocidades.append(np.hypot(b[0] - a[0], b[1] - a[1]) * 32)
    angulos = []
    for tick, alvo in contatos:
        a, b = pos.get((tick, eu)), pos.get((tick, alvo))
        if a and b:
            v = np.array(b[:3], float) - np.array(a[:3], float)
            yaw, pitch = np.radians(a[3]), np.radians(a[4])
            olhar = np.array([np.cos(pitch) * np.cos(yaw), np.cos(pitch) * np.sin(yaw), -np.sin(pitch)])
            angulos.append(np.degrees(np.arccos(np.clip(olhar @ v / max(np.linalg.norm(v), 1), -1, 1))))
    return {
        "tiros": len(velocidades),
        "parado": round(100 * sum(v <= LIMITE for v in velocidades) / len(velocidades)) if velocidades else None,
        "angulo": round(float(np.median(angulos)), 1) if angulos else None,
    }


def economia(eu, comecos, mortes, vencedores, pistols):
    """Compra de cada round e clutches. `comecos`: por round, {jogador: (lado, valor do equipamento)};
    `mortes`: por round, [(quem matou, quem morreu, lado de quem morreu, se o round ainda estava em disputa)] em ordem;
    `pistols`: rounds de pistola."""
    rounds, clutches = [], []
    for n, todos in enumerate(comecos):
        if eu not in todos:
            continue
        lado, valor = todos[eu]
        compra = "Pistol" if n in pistols else "Eco" if valor < 1500 else "Forçado" if valor < 3500 else "Completa"
        venceu = vencedores.get(n) == lado
        rounds.append({"round": n, "lado": lado, "valor": int(valor), "compra": compra, "venceu": venceu,
                       "kills": sum(a == eu and lado_v != lado for a, _, lado_v, _ in mortes[n])})
        aliados = {s for s, (l, _) in todos.items() if l == lado}
        rivais = set(todos) - aliados
        for _, morto, _, valendo in mortes[n]:
            if not valendo:  # ficar sozinho com o round já decidido não é clutch
                break
            aliados.discard(morto)
            rivais.discard(morto)
            if aliados == {eu} and rivais:
                clutches.append({"round": n, "contra": len(rivais), "venceu": venceu})
                break
    return rounds, clutches
