"""As granadas do jogador contra as dos outros nas mesmas partidas: o que está bom, o que melhorar e o que treinar, pelo nome."""
from motor import dicas, granadas, raiox

# chave: (nome, menor é melhor, casas, unidade, mínimo de amostras no conjunto, mínimo em uma partida, frase quando está bom, frase quando está ruim)
MEDIDAS = {
    "uso": ("Flashes por round", False, 2, "", 60, 10, "Você joga bastante flash", "Você joga poucas flashes"),
    "cegar": ("Adversários cegados por flash", False, 2, "", 20, 4, "Suas flashes cegam bem os adversários", "Suas flashes cegam poucos adversários"),
    "aliado": ("Companheiros cegados por flash", True, 2, "", 20, 4, "Suas flashes poupam o seu time", "Suas flashes cegam demais o seu time"),
    "he": ("Dano por HE", False, 1, "", 10, 2, "Suas HEs tiram bastante vida", "Suas HEs tiram pouca vida"),
    "fogo": ("Dano por molotov", False, 1, "", 10, 2, "Seus molotovs tiram bastante vida", "Seus molotovs tiram pouca vida"),
    "smoke": ("Smokes que caem num ponto conhecido", False, 0, "%", 20, 4, "Suas smokes caem no lugar certo", "Suas smokes caem fora dos pontos conhecidos"),
    "sobra": ("Granadas na mão ao morrer", True, 1, "", 30, 5, "Você usa as granadas antes de morrer", "Você morre com granadas na mão"),
    "perdida": ("Granadas perdidas", True, 0, "%", 30, 6, "Você desperdiça poucas granadas", "Muitas granadas suas não rendem nada"),
}
FOLGA = .15       # diferença, em proporção, que já conta no conjunto das partidas
FOLGA_UMA = .3    # numa partida só há poucos lances: a diferença precisa ser maior
FAZER = {
    "uso": "Compre flash em todo round que der e jogue uma antes de o time entrar.",
    "cegar": "Jogue a flash logo antes de alguém do time aparecer, para estourar na frente do adversário.",
    "smoke": "Encoste no lugar exato e só solte depois de achar o ponto da mira.",
    "perdida": "Só jogue a granada se ela for abrir espaço, tirar vida ou segurar alguém.",
    "aliado": "Avise antes de jogar e não jogue por cima de quem já disputa o ângulo.",
    "he": "Jogue a HE onde o time acabou de ver alguém, de preferência em dois juntos.",
    "fogo": "Jogue o molotov no canto em que o adversário se esconde, para ele ter que sair.",
    "sobra": "Jogue pelo menos uma granada antes do primeiro duelo.",
}


def _somas(pasta):
    """{jogador: {medida: (soma, quantos)}} de uma partida."""
    p, saida = dicas._abrir(pasta), {}
    cruzado, (mapa, jogadas) = raiox._partida(pasta)["jogadores"], granadas._da_partida(pasta)
    smokes = {}
    if granadas.referencia(mapa):
        for g in jogadas:
            if g["tipo"] == "smoke":
                smokes.setdefault(g["sid"], []).append(100 * (granadas.conferir(granadas.referencia(mapa), g)[0] == "certa"))
    for j in p["jogadores"]:
        u, sid = j["util"], j["sid"]
        certas, perdidas = smokes.get(sid, []), cruzado[sid]["amostras"]["granadas"] if sid in cruzado else []
        saida[sid] = {"uso": (u["flashes"], j["rounds"]), "cegar": (u["cegados"], u["flashes"]), "aliado": (u["aliados_cegados"], u["flashes"]),
                      "he": (u["dano_he"], u["hes"]), "fogo": (u["dano_fogo"], u["molotovs"]), "sobra": (u["perdidas"], j["mortes"]),
                      "smoke": (sum(certas), len(certas)), "perdida": (sum(perdidas), len(perdidas))}
    return saida


def _comparar(partidas, sid, folga, minimo):
    """[{chave, nome, eu, outros, estado}], da medida em que o jogador mais se destaca para a pior. `minimo`: posição dele em MEDIDAS."""
    linhas = []
    for k, m in MEDIDAS.items():
        meus, deles = [0, 0], [0, 0]
        for p in partidas:
            for s, x in p.items():
                alvo = meus if s == sid else deles
                alvo[0] += x[k][0]
                alvo[1] += x[k][1]
        if meus[1] < m[minimo] or not deles[0] or deles[1] < m[minimo]:
            continue
        eu, outros = meus[0] / meus[1], deles[0] / deles[1]
        peso = (outros - eu if m[1] else eu - outros) / outros
        linhas.append({"chave": k, "nome": m[0], "menor": m[1], "eu": _texto(k, eu), "outros": _texto(k, outros), "peso": round(peso, 2),
                       "estado": "bom" if peso >= folga else "ruim" if peso <= -folga else "igual"})
    return sorted(linhas, key=lambda x: -x["peso"])


def _texto(k, v):
    return f"{v:.{MEDIDAS[k][2]}f}".replace(".", ",") + MEDIDAS[k][3]


def _montar(linhas, alvos):
    def destaque(x, frase):
        return {**x, "frase": MEDIDAS[x["chave"]][frase]}
    bom = next((destaque(x, 6) for x in linhas if x["estado"] == "bom"), None)
    ruim = next((destaque(x, 7) for x in reversed(linhas) if x["estado"] == "ruim"), None)
    return {"bom": bom, "ruim": ruim, "fazer": FAZER.get(ruim["chave"], "") if ruim else "", "treino": granadas.treinos(ruim["chave"] if ruim else "", alvos)[0], "todas": linhas}


def da_partida(pasta, analises, padrao):
    """{jogador: comparação com os outros 9 nesta partida}. O treino do jogador padrão sai de todas as partidas dele neste mapa."""
    somas, saida = _somas(pasta), {}
    for sid in somas:
        alvos = granadas.alvos(analises if sid == padrao else [("", 0, pasta)], sid, granadas.mapa_de(pasta))
        saida[sid] = _montar(_comparar([somas], sid, FOLGA_UMA, 5), alvos)
    return saida


def do_conjunto(analises, sid):
    partidas = []
    for _, _, pasta in analises:
        try:
            somas = _somas(pasta)
        except (OSError, ValueError, KeyError):
            continue
        if sid in somas:
            partidas.append(somas)
    return {**_montar(_comparar(partidas, sid, FOLGA, 4), granadas.alvos(analises, sid)), "partidas": len(partidas)}
