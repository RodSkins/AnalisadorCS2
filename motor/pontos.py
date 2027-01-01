"""Pontos do jogo medidos em qualquer partida analisada, mesmo sem a demo: distância do duelo, começo do round, time e granadas.
A referência são os outros jogadores das mesmas partidas. Também guarda as dicas de cada ponto, inclusive os do Raio-X."""
import math
import statistics
from functools import lru_cache

from motor import dicas, granadas

CEDO = 25  # segundos, como no Raio-X
# chave: (nome, unidade, casas, se menor é melhor, amostra mínima no conjunto, amostra mínima na partida)
PONTOS = {
    "perto": ("Duelos vencidos de perto (até 10 m)", "%", 0, False, 20, 3),
    "media": ("Duelos vencidos a média distância (10 a 20 m)", "%", 0, False, 20, 4),
    "longe": ("Duelos vencidos de longe (mais de 20 m)", "%", 0, False, 20, 4),
    "multi": ("Rounds com 2 kills ou mais", "%", 0, False, 60, 12),
    "primeira": ("Rounds em que você é a primeira morte", "%", 0, True, 60, 12),
    "cedo": ("Mortes nos primeiros 25 s do round", "%", 0, True, 30, 5),
    "vingada": ("Suas mortes que o time vingou", "%", 0, False, 30, 5),
    "sobra": ("Granadas na mão ao morrer", "", 1, True, 30, 5),
    "cegar": ("Adversários cegados por flash", "", 2, False, 20, 4),
    "aliado": ("Companheiros cegados por flash", "", 2, True, 20, 4),
    "dano": ("Dano de granada por round", "", 1, False, 60, 12),
    "smoke": ("Smokes que caem no ponto certo", "%", 0, False, 20, 3),
}
# chave: (título da sugestão, como aparece entre os pontos fortes, dica para o jogo, treinos, para onde o botão leva)
DICAS = {
    "perto": ("Vença mais duelos de perto", "Duelos de perto", "De perto, vence quem já está com a mira no lugar. Pare num canto e deixe o adversário vir, em vez de sair correndo.",
              ["No 5e_aimhub, modo Peek: comece com a mira já no canto em que o bot vai aparecer (5 min)."], "armas:"),
    "media": ("Vença mais duelos a média distância", "Duelos a média distância", "Pare, mire na cabeça e dê de 3 a 5 tiros. Se errar, volte para trás da cobertura antes de tentar de novo.",
              ["No 5e_aimhub, modo Aquecimento: rajadas de 3 a 5 balas na cabeça, a uns 15 m (5 min)."], "armas:"),
    "longe": ("Vença mais duelos de longe", "Duelos de longe", "De longe, dê 1 ou 2 tiros por vez e volte para trás da cobertura. Não segure o botão.",
              ["No 5e_aimhub, modo Aquecimento: afaste-se dos bots e mate só com 1 ou 2 balas por vez, na cabeça (5 min)."], "armas:"),
    "multi": ("Continue vivo depois da primeira kill", "Rounds com 2 kills ou mais", "Depois de matar um, volte para a cobertura e espere o próximo, em vez de avançar sozinho.",
              ["Mata-mata: depois de cada kill, leve a mira na hora para o próximo canto perigoso (5 min)."], ""),
    "primeira": ("Evite ser a primeira morte do round", "Poucas primeiras mortes", "Espere a flash ou a smoke de um companheiro antes de disputar o primeiro ângulo.",
                 ["No replay 2D, reveja os rounds em que você morreu primeiro: dava para esperar alguém?"], "raiox:2"),
    "cedo": ("Segure mais no começo do round", "Poucas mortes no começo do round", "Nos primeiros 25 segundos, fique atrás de uma cobertura e espere a informação do time.",
             ["No replay 2D, veja suas mortes nos primeiros 25 segundos e procure o ângulo que se repete."], "raiox:2"),
    "vingada": ("Jogue onde alguém possa vingar você", "Mortes vingadas pelo time", "Antes de disputar, confira no radar se há um companheiro por perto.",
                ["Com um amigo: um entra e o outro vem logo atrás. Troquem a ordem a cada round."], "raiox:2"),
    "sobra": ("Use as granadas antes de morrer", "Granadas usadas antes de morrer", "Jogue pelo menos uma granada antes do primeiro duelo. Granada na mão quando você morre é dinheiro perdido.",
              ["Tela Mapas, em Suas granadas: aprenda 2 smokes que dê para jogar logo na saída da base (5 min)."], "granadas:"),
    "cegar": ("Faça a flash cegar mais", "Flashes que cegam", "Jogue a flash para estourar na frente do adversário, logo antes de alguém do time aparecer.",
              ["Mapa vazio: 3 flashes que estourem assim que passam do canto, sem dar tempo de virar o rosto (5 min)."], "raiox:3"),
    "aliado": ("Pare de cegar o seu time", "Poucos companheiros cegados", "Avise antes de jogar a flash, e não jogue por cima de quem já está disputando o ângulo.",
               ["No replay 2D, veja onde estavam os companheiros quando suas flashes estouraram."], "raiox:3"),
    "dano": ("Machuque mais com as granadas", "Dano de granada", "Jogue a HE e o molotov onde o time acabou de ver alguém.",
             ["Mapa vazio: 2 molotovs para os cantos em que o adversário mais fica (5 min)."], "raiox:3"),
    "smoke": ("Acerte mais as suas smokes", "Smokes no ponto certo", "Antes de jogar, encoste no lugar exato e só solte depois de achar o ponto da mira. Com pressa, ela abre buraco.",
              ["Tela Mapas, em Suas granadas: escolha a smoke que mais foge do ponto e acerte 5 seguidas no mapa vazio (5 min)."], "granadas:"),
}
# dica para o jogo das medidas do Raio-X; os treinos delas estão em raiox.TREINOS
NO_JOGO = {
    "parado": "Antes de atirar, toque na tecla contrária à que está apertando. Só atire depois de parar.",
    "inicio": "Se a primeira bala errou, não segure o botão: corrija a mira e atire de novo.",
    "recuo": "Até uns 15 m, puxe a mira para baixo durante a rajada. Mais longe, solte o botão depois de 5 balas.",
    "mira": "Ande com a mira na altura da cabeça, já no canto em que o adversário pode aparecer.",
    "reacao": "Segure um ângulo só, com a mira já no lugar, em vez de olhar para vários ao mesmo tempo.",
    "hs": "Suba a mira para a altura da cabeça antes do duelo, e não durante.",
    "troca": "Ande perto de um companheiro, a uns 5 ou 10 m, para conseguir atirar em quem o matar.",
    "granadas": "Antes de jogar, saiba para quê: cegar alguém, tirar a visão ou segurar a passagem. Sem motivo, guarde.",
}
GRUPOS = [("Mira", ("parado", "inicio", "recuo", "mira", "reacao", "hs")), ("Duelos", ("perto", "media", "longe", "multi", "abertura")),
          ("Posição e time", ("lugar", "lado", "primeira", "cedo", "gratis", "vingada", "troca", "compras")), ("Granadas", ("granadas", "sobra", "cegar", "aliado", "dano", "smoke"))]


@lru_cache(maxsize=64)
def _da_partida(pasta):
    """{jogador: {ponto: (soma, quantos)}}."""
    p = dicas._abrir(pasta)
    faixas = {j["sid"]: {"perto": [0, 0], "media": [0, 0], "longe": [0, 0]} for j in p["jogadores"]}
    cedo = {s: [0, 0] for s in faixas}
    for m in p["mortes"]:
        if m["em"] in cedo:
            cedo[m["em"]][0] += 100 * (m["seg"] < CEDO)
            cedo[m["em"]][1] += 1
        if m["inimigo"] and m["pde"] and m["pem"] and None not in (*m["pde"], *m["pem"]):
            metros = math.dist(m["pde"], m["pem"]) * .0254
            faixa = "perto" if metros <= 10 else "media" if metros <= 20 else "longe"
            for sid, ganhou in ((m["de"], 100), (m["em"], 0)):
                if sid in faixas:
                    faixas[sid][faixa][0] += ganhou
                    faixas[sid][faixa][1] += 1
    try:
        smokes = granadas.no_ponto(pasta)
    except (OSError, ValueError, KeyError):  # sem os rounds, os outros pontos continuam valendo
        smokes = {}
    return {j["sid"]: {"smoke": smokes.get(j["sid"], (0, 0)), **faixas[j["sid"]], "cedo": cedo[j["sid"]], "multi": (100 * sum(j[f"m{i}"] for i in range(2, 6)), j["rounds"]),
                       "primeira": (100 * j["abertura_perdida"], j["rounds"]), "vingada": (100 * j["mortes_trocadas"], j["mortes"]),
                       "sobra": (j["util"]["perdidas"], j["mortes"]), "cegar": (j["util"]["cegados"], j["util"]["flashes"]),
                       "aliado": (j["util"]["aliados_cegados"], j["util"]["flashes"]), "dano": (j["dano_util"], j["rounds"])} for j in p["jogadores"]}


def texto(chave, v):
    _, unidade, casas, *_ = PONTOS[chave]
    return f"{v:.{casas}f}".replace(".", ",") + unidade


def medir(pastas, sid, repete, margem):
    """Como sugestoes._das_medidas: (chave, peso, meu valor, referência, quem, em quantas partidas se repete ou None). `pastas`: da mais nova para a mais antiga."""
    minhas, outros = [], []
    for pasta in pastas:
        try:
            todos = _da_partida(pasta)
        except (OSError, ValueError, KeyError):
            continue
        if sid in todos:
            minhas.append(todos[sid])
            outros += [v for s, v in todos.items() if s != sid]
    for k, (_, _, _, menor, minimo, na_partida) in PONTOS.items():
        meus, deles = [x[k] for x in minhas], [x[k] for x in outros]
        cada = [a / n for a, n in deles if n >= na_partida]
        desvio = statistics.pstdev(cada) if len(cada) > 5 else 0
        if sum(n for _, n in meus) < minimo or not desvio:
            continue
        ref = sum(a for a, _ in deles) / sum(n for _, n in deles)

        def atraso(v):
            return ((v - ref) if menor else (ref - v)) / desvio
        eu = sum(a for a, _ in meus) / sum(n for _, n in meus)
        yield k, atraso(eu), eu, ref, "outros jogadores das suas partidas", repete([atraso(a / n) >= margem for a, n in meus if n >= na_partida])
