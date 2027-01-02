"""Selos de confiança das sugestões: o que o aplicativo diz do jogador se repete ou pode ter sido sorte?

Em cada partida, a posição do jogador entre os outros vai de 0 (pior que todos) a 1 (melhor que todos). Se a medida não dissesse
nada sobre ele, essa posição seria a de um jogador qualquer, e a média das partidas ficaria perto de 0,5. `p` é a chance de o acaso
afastar a média tanto assim. São mais de 20 pontos de uma vez, então um ou outro passaria por sorte: a correção de
Benjamini-Hochberg cuida disso, e de cada 10 selos "firme" espera-se no máximo 1 engano.
"""
import math
import statistics
from motor import pontos, raiox

PARTIDAS = 5    # com menos que isso não há selo que se sustente
JOGADORES = 5   # com a medida na mesma partida, para a posição dizer algo
AMOSTRAS = 5    # de uma medida do Raio-X, por jogador e partida
ENGANOS = .1
LIMITE = .05
TEXTOS = {"firme": "É muito difícil ser só sorte.", "provavel": "Não parece sorte, mas ainda falta confirmar em mais partidas.",
          "cedo": "Ainda pode ser só sorte; com mais partidas, dá para confiar mais."}
ORDEM = {"firme": 0, "provavel": 1, None: 1, "cedo": 2}  # sem selo (compras): é contagem de erros, não comparação


def _posicoes(valores, menor):
    """{jogador: parte dos outros que ele supera}; empate vale meio."""
    saida = {}
    for s, x in valores.items():
        outros = [y for t, y in valores.items() if t != s]
        acima = sum((y > x) + .5 * (y == x) for y in outros) / len(outros)
        saida[s] = acima if menor else 1 - acima
    return saida


def _p(minhas, todas):
    """Chance de um jogador qualquer, sorteado em cada partida, ter uma média tão longe do meio."""
    variancia = sum(statistics.pvariance(t) for t in todas)
    return math.erfc(abs(sum(minhas) - len(minhas) / 2) / math.sqrt(2 * variancia)) if variancia else 1


def metade(ganhos, total):
    """Chance de uma moeda dar um resultado tão desigual quanto `ganhos` em `total`."""
    extremo = min(ganhos, total - ganhos)
    return min(1, 2 * sum(math.comb(total, i) for i in range(extremo + 1)) / 2 ** total)


def medir(pastas, sid):
    """{chave: (p, posição média, partidas)} de cada medida do Raio-X e dos pontos. `p` é None com poucas partidas."""
    partidas = []  # de cada uma: {chave: {jogador: valor}}
    for pasta in pastas:
        for abrir in (_do_raiox, _dos_pontos):
            try:
                partidas.append(abrir(pasta))
            except (OSError, ValueError, KeyError, IndexError):
                continue
    saida = {}
    for k in (*raiox.MEDIDAS, *pontos.PONTOS):
        menor = raiox.MEDIDAS[k][2] if k in raiox.MEDIDAS else pontos.PONTOS[k][3]
        posicoes = [_posicoes(v, menor) for x in partidas if sid in (v := x.get(k, {})) and len(v) >= JOGADORES]
        minhas = [x[sid] for x in posicoes]
        saida[k] = (_p(minhas, [[*x.values()] for x in posicoes]) if len(minhas) >= PARTIDAS else None,
                    statistics.fmean(minhas) if minhas else .5, len(minhas))
    return saida


def _do_raiox(pasta):
    jogadores = raiox._partida(pasta)["jogadores"]
    return {k: {s: raiox._valor(k, j["amostras"][k]) for s, j in jogadores.items() if len(j["amostras"][k]) >= AMOSTRAS} for k in raiox.MEDIDAS}


def _dos_pontos(pasta):
    jogadores = pontos._da_partida(pasta)
    return {k: {s: j[k][0] / j[k][1] for s, j in jogadores.items() if j[k][1] >= x[5]} for k, x in pontos.PONTOS.items()}


def _corte(ps):
    """O maior `p` que ainda é firme, descontando quantas coisas foram testadas de uma vez."""
    ps = sorted(ps)
    return min(LIMITE, max((p for i, p in enumerate(ps, 1) if p <= ENGANOS * i / len(ps)), default=0))


def selar(candidatas, medidas, margem):
    """Põe em cada candidata a `confianca` {nivel, texto}, ou None quando ela está na média ou não é uma comparação."""
    testes = {}
    for c in candidatas:
        if c["chave"] in medidas:
            p, posicao, n = medidas[c["chave"]]
            dados = (f"Nas {n} partidas em que deu para comparar, você foi melhor que {100 * posicao:.0f}% dos outros jogadores, em média." if p is not None
                     else f"{'Só 1 partida serve' if n == 1 else f'Só {n} partidas servem' if n else 'Nenhuma partida serve'} para esta comparação, e ela precisa de {PARTIDAS}.")
            testes[c["chave"]] = (p, (posicao < .5) == (c["peso"] > 0), dados)
        elif "teste" in c:
            testes[c["chave"]] = (c["teste"][0], True, c["teste"][1])
    corte = _corte([p for p, _, _ in testes.values() if p is not None])
    for c in candidatas:
        c["confianca"] = None
        if c["chave"] in testes and abs(c["peso"]) >= margem:
            p, concorda, dados = testes[c["chave"]]
            nivel = "cedo" if p is None or not concorda or p >= LIMITE else "firme" if p <= corte else "provavel"
            c["confianca"] = {"nivel": nivel, "texto": f"{TEXTOS[nivel]} {dados}"}


def ordem(c):
    """Para ordenar: primeiro o mais certo, depois o mais urgente."""
    return ORDEM[(c.get("confianca") or {}).get("nivel")], -abs(c["peso"])
