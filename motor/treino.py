"""Lê uma gravação de treino (servidor local com bots) e mede os tiros do jogador.

O demoparser2 não abre as gravações do 5e_aimhub, então o arquivo é lido aqui mesmo: só os eventos do jogo e os comandos
do jogador (teclas e mira) e, em cada tiro, onde ele estava e para onde a arma apontava. A velocidade não vem: é calculada pelas teclas,
com a física do CS2.
Roda em processo próprio: `python -m motor.treino <demo> <pasta de saída> <jogador>`.
"""
import bisect, json, math, re, statistics, struct, sys
from collections import Counter
from pathlib import Path
from motor import avancado
from motor.demo import gravar
from motor.mecanica import FRACAO_PRECISA, PAUSA, SEM_BALA, VELOCIDADE, _nome

ARQUIVO = "treino_8.json.gz"  # o número muda quando a leitura passa a medir algo novo, para reler as gravações
VAZIA = "A gravação está vazia: o CS2 criou o arquivo, mas não gravou o treino. Ela pode ser apagada em Configurações."
CABECALHO, PACOTE, INICIAL, COMPRIMIDO = 1, 7, 8, 64   # tipos de quadro do arquivo
COMANDOS, LISTA_EVENTOS, EVENTO, SOM, BALA = 76, 205, 207, 208, 452         # mensagens de rede que interessam
AGACHAR, ANDAR = 1 << 2, 1 << 16                       # bits das teclas
ANTES = 32                                             # ticks antes do tiro em que se procura a corrida
CORRENDO = .6                                          # fração da velocidade máxima que já conta como corrida
FAIXAS = [("Até 10 m", 10), ("10 a 20 m", 20), ("20 a 30 m", 30), ("Mais de 30 m", math.inf)]
BALAS = [("1ª bala", 1), ("2ª e 3ª", 3), ("4ª à 10ª", 10), ("11ª em diante", math.inf)]
PERTO = 10  # metros: distância em que se costuma segurar a rajada
RECUO = [("2ª à 5ª", 5), ("6ª à 10ª", 10), ("11ª à 20ª", 20), ("21ª em diante", math.inf)]
PARTES = {1: "Cabeça", 8: "Pescoço", 2: "Peito", 3: "Barriga", 4: "Braços", 5: "Braços", 6: "Pernas", 7: "Pernas"}
OPOSTAS = (1 << 3 | 1 << 4, 1 << 9 | 1 << 10)            # frente e trás, esquerda e direita
MOVIMENTOS = ["Parado", "Counter-strafe", "Teclas opostas juntas", "Só soltou a tecla", "Em movimento"]


# ---- formato do arquivo

def _varint(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 127) << s
        s += 7
        if c < 128:
            return r, i


def _snappy(b):
    _, i = _varint(b, 0)
    o = bytearray()
    while i < len(b):
        t = b[i]
        i += 1
        if t & 3 == 0:
            n = t >> 2
            if n >= 60:
                x = n - 59
                n = int.from_bytes(b[i:i + x], "little")
                i += x
            o += b[i:i + n + 1]
            i += n + 1
            continue
        if t & 3 == 1:
            n, d = ((t >> 2) & 7) + 4, (t >> 5) << 8 | b[i]
            i += 1
        else:
            x = 2 if t & 3 == 2 else 4
            n, d = (t >> 2) + 1, int.from_bytes(b[i:i + x], "little")
            i += x
        de = len(o) - d
        if d >= n:
            o += o[de:de + n]
        else:  # a cópia se sobrepõe ao que ela mesma escreve
            o += (o[de:] * (n // d + 1))[:n]
    return bytes(o)


def _campos(b):
    """[(campo, valor)] de uma mensagem protobuf. Nos comandos, o tipo 7 (fora do padrão) quer dizer "voltou a zero"."""
    i, r = 0, []
    while i < len(b):
        k, i = _varint(b, i)
        tipo = k & 7
        if tipo == 0:
            v, i = _varint(b, i)
        elif tipo == 2:
            n, i = _varint(b, i)
            v = b[i:i + n]
            i += n
        elif tipo == 5:
            v = struct.unpack("<f", b[i:i + 4])[0]
            i += 4
        elif tipo == 1:
            v = b[i:i + 8]
            i += 8
        elif tipo == 7:
            v = None
        else:
            raise ValueError("A gravação tem um formato que o aplicativo não conhece.")
        r.append((k >> 3, v))
    return r


def _mensagens(pacote):
    """Só as mensagens que interessam: o pacote é uma sequência de bits, sem alinhamento em bytes."""
    p, fim = 0, len(pacote) * 8

    def bits(n):
        nonlocal p
        v = int.from_bytes(pacote[p >> 3:(p + n + 7) >> 3], "little") >> (p & 7) & ((1 << n) - 1)
        p += n
        return v
    while fim - p >= 8:
        tipo = bits(6)
        extra = {0: 0, 16: 4, 32: 8, 48: 28}[tipo & 48]
        if extra:
            tipo = tipo & 15 | bits(extra) << 4
        tam = s = 0
        while True:
            c = bits(8)
            tam |= (c & 127) << s
            s += 7
            if c < 128:
                break
        if tipo in (COMANDOS, LISTA_EVENTOS, EVENTO, SOM, BALA):
            yield tipo, bits(tam * 8).to_bytes(tam, "little")
        else:
            p += tam * 8


def miras(comandos):
    """{tick: (giro, altura)} em graus, a partir das diferenças que cada comando traz."""
    altura, giro, saida = 0., 0., {}
    for tick, corpo in comandos:
        for campo, v in _campos(corpo):
            if campo == 4:
                v = dict(_campos(v)) if v is not None else {1: 0., 2: 0.}
                altura, giro = v.get(1, altura) or 0., v.get(2, giro) or 0.
        saida[tick] = giro, altura
    return saida


def ler(caminho):
    """(mapa, [(tick, evento, dados)], {jogador: [(tick, comando)]}, [(tick, quem, (x, y, z) dos olhos, (altura, giro) da arma)],
    [ticks em que o sino do Flick tocou])"""
    b = Path(caminho).read_bytes()
    if b[:8] != b"PBDEMS2\0":
        raise ValueError("O arquivo não é uma gravação do CS2.")
    mapa, nomes, eventos, comandos, balas, sinos, i = "?", {}, [], {}, [], [], 16
    while i < len(b):
        try:
            quadro, i = _varint(b, i)
            tick, i = _varint(b, i)
            n, i = _varint(b, i)
        except IndexError:
            break
        if i + n > len(b):
            break  # o jogo fechou no meio da gravação: vale o que entrou
        dados, i = b[i:i + n], i + n
        tipo = quadro & ~COMPRIMIDO
        if tipo not in (CABECALHO, PACOTE, INICIAL):
            continue
        if quadro & COMPRIMIDO:
            dados = _snappy(dados)
        if tipo == CABECALHO:
            mapa = dict(_campos(dados)).get(5, b"?").decode("utf-8", "replace")
            continue
        for campo, pacote in _campos(dados):
            if campo != 3:
                continue
            for msg, corpo in _mensagens(pacote):
                if msg == COMANDOS:
                    for _, c in _campos(corpo):
                        c = dict(_campos(c))
                        if c.get(6):
                            comandos.setdefault(c.get(3, 0), []).append((tick, dict(_campos(c[6])).get(1) or b""))
                elif msg == BALA:
                    c = dict(_campos(corpo))
                    olhos, arma = dict(_campos(c.get(1) or b"")), dict(_campos(c.get(2) or b""))
                    balas.append((tick, c.get(3), tuple(olhos.get(k, 0.) for k in (1, 2, 3)), (arma.get(1, 0.), arma.get(2, 0.))))
                elif msg == SOM:
                    if SINO in corpo:
                        sinos.append(tick)
                elif msg == LISTA_EVENTOS:
                    for _, d in _campos(corpo):
                        d = _campos(d)
                        chaves = [dict(_campos(v))[2].decode() for c, v in d if c == 3]
                        nomes[dict(d)[1]] = dict(d)[2].decode(), chaves
                else:
                    e = _campos(corpo)
                    nome, chaves = nomes.get(dict(e).get(2), ("", []))
                    if nome in ("weapon_fire", "player_hurt", "player_death", "player_spawn", "item_equip"):
                        valores = [next((v for c, v in _campos(k) if c != 1), None) for c, k in e if c == 3]
                        eventos.append((tick, nome, {c: v.decode("utf-8", "replace") if isinstance(v, bytes) else v
                                                     for c, v in zip(chaves, valores)}))
    return mapa, eventos, comandos, balas, sinos


# ---- movimento

def velocidades(comandos, armas):
    """{tick: (velocidade, freio)}; freio: "contra" (tecla oposta), "juntas" (as duas, que se anulam) ou "". Cada comando só traz o que mudou desde o anterior.
    `armas`: [(tick, arma)] em ordem, porque a velocidade máxima depende da arma na mão."""
    teclas, giro, frente, lado, vx, vy = 0, 0., 0., 0., 0., 0.
    saida, k = {}, 0
    for tick, corpo in comandos:
        for campo, v in _campos(corpo):
            if campo == 3:
                teclas = 0 if v is None else dict(_campos(v)).get(1, teclas) or 0
            elif campo == 4:
                giro = 0. if v is None else dict(_campos(v)).get(2, giro) or 0.
            elif campo == 5:
                frente = v or 0.
            elif campo == 6:
                lado = v or 0.
        while k + 1 < len(armas) and armas[k + 1][0] <= tick:
            k += 1
        maximo = VELOCIDADE.get(armas[k][1], 250) * (FRACAO_PRECISA if teclas & AGACHAR else .52 if teclas & ANDAR else 1)
        v = math.hypot(vx, vy)
        if v:  # atrito
            f = max(v - max(v, 80) * 5.2 / 64, 0) / v
            vx, vy = vx * f, vy * f
        a, quer = math.radians(giro), math.hypot(frente, lado)
        freio = "juntas" if any(teclas & o == o for o in OPOSTAS) else ""
        if quer:
            x = (frente * math.cos(a) - lado * math.sin(a)) / quer
            y = (frente * math.sin(a) + lado * math.cos(a)) / quer
            atual = vx * x + vy * y
            if atual < -1:
                freio = "contra"
            ganho = max(min(5.5 * maximo / 64, maximo - atual), 0)
            vx, vy = vx + ganho * x, vy + ganho * y
        saida[tick] = math.hypot(vx, vy), freio
    return saida


def movimento(tick, arma, vel):
    """(como o jogador se movia ao atirar, ticks entre ficar preciso e o tiro, se tentou parar com as duas teclas)"""
    antes = [vel[t] for t in range(tick - ANTES, tick + 1) if t in vel]
    if len(antes) <= ANTES:
        return None, None, False
    maximo = VELOCIDADE[arma]
    limite = maximo * FRACAO_PRECISA
    if antes[-1][0] > limite:
        return "Em movimento", None, antes[-1][1] == "juntas"
    correu = [i for i, (v, _) in enumerate(antes) if v > maximo * CORRENDO]
    if not correu:
        return "Parado", None, False
    lento = max(i for i, (v, _) in enumerate(antes) if v > limite) + 1
    freios = {f for _, f in antes[correu[-1]:lento + 1]}
    como = "Counter-strafe" if "contra" in freios else "Teclas opostas juntas" if "juntas" in freios else "Só soltou a tecla"
    return como, ANTES - lento, como == "Teclas opostas juntas"


# ---- passou ou faltou

GIRO_MINIMO = 3   # graus: menos que isso é ajuste, não um movimento até o bot
CHEGOU = .5       # graus de folga em volta do ponto do tiro certo
PARADA = .06      # graus por tick: pouco mais que um passo do mouse
GIROS = [("Curto, até 10°", 10), ("Médio, 10 a 30°", 30), ("Longo, mais de 30°", math.inf)]


def chegada(mira, inicio, fim):
    """(tamanho do giro, erro, ticks de correção) do movimento que terminou no headshot do tick `fim`, ou None.

    A posição do bot não vem na gravação: o ponto do headshot vale como a cabeça. O erro é onde o primeiro movimento
    parou, em graus: positivo passou, negativo faltou."""
    if any(t not in mira for t in range(inicio, fim + 1)):
        return None
    alvo = mira[fim]
    pontos = [(((mira[t][0] - alvo[0] + 180) % 360 - 180) * math.cos(math.radians(alvo[1])), mira[t][1] - alvo[1])
              for t in range(inicio, fim + 1)]
    longe = [math.hypot(*p) for p in pontos]
    comeco = max(range(len(longe)), key=longe.__getitem__)
    if longe[comeco] < GIRO_MINIMO:
        return None
    ux, uy = -pontos[comeco][0] / longe[comeco], -pontos[comeco][1] / longe[comeco]
    caminho = [x * ux + y * uy for x, y in pontos[comeco:]]  # graus ao longo do giro; 0 é o alvo
    passos = [b - a for a, b in zip(caminho, caminho[1:])]
    pico = max(range(len(passos)), key=passos.__getitem__)
    # o primeiro movimento acaba quando a mira para, volta ou, já lenta, acelera de novo para corrigir
    parou = next((i for i in range(pico, len(passos)) if passos[i] <= PARADA
                  or i > pico and passos[i - 1] < .3 * passos[pico] and passos[i] > 1.3 * passos[i - 1] + PARADA), len(passos))
    return longe[comeco], caminho[parou], len(passos) - parou


def passou_faltou(mira, tiros, certos, vel):
    """Resumo das chegadas nos headshots dados parado ou devagar: andando, a mira também gira para compensar o corpo."""
    todas = []
    for t in certos:
        anterior = max((u for u in tiros if u < t), default=0)
        if vel.get(t, (999, ""))[0] <= 250 * FRACAO_PRECISA:
            x = chegada(mira, max(anterior, t - 64), t)
            if x:
                todas.append(x)
    if not todas:
        return None

    def contar(l):
        return [len(l), sum(e > CHEGOU for _, e, _ in l), sum(e < -CHEGOU for _, e, _ in l),
                round(statistics.median(abs(e) for _, e, _ in l), 1)]
    q, passou, faltou, erro = contar(todas)
    faixas, de = [], 0
    for nome, ate in GIROS:
        l = [x for x in todas if de < x[0] <= ate]
        de = ate
        if l:
            faixas.append([nome, *contar(l)])
    return {"q": q, "passou": passou, "faltou": faltou, "erro": erro, "giros": faixas,
            "correcao_ms": round(statistics.median(c for *_, c in todas) * 1000 / 64)}


# ---- modos do 5e_aimhub

SEM_BOTS = ("Recoil", "Minigames")   # atira-se em alvos que não são bots: o acerto não é medido
BOT_ANDA = ("Peek", "Cravada")        # o bot se move: o ponto do headshot não serve para medir o giro da mira
JANELA, TROCA = 15, 20               # primeiros tiros olhados juntos; mínimo de tiros para valer como outro exercício


def sala(x, y, z):
    """Modo do 5e_aimhub, pela posição dos olhos: cada modo tem uma sala, numa altura diferente (medidas no script do mapa)."""
    if z > 230:
        return "Minigames"
    if z > -150:
        return "Aquecimento"
    if z > -450:
        return "Recoil"
    if z > -1000:
        return "Flick" if x > -90 else "Peek"  # quase na mesma altura, em lados opostos
    if z > -1900:
        return "Cravada"
    return "Áudio" if x > 0 and z > -2500 else "Prática"


def separar_aquecimento(tiros, andou):
    """{tick: "Parado" ou "Counter-strafe"}. A sala é a mesma para os dois: o que muda é o jogador correr entre os tiros.

    `andou`: {tick: se corria antes do tiro}, só do primeiro tiro de cada rajada."""
    medidos = [t for t in tiros if t in andou]
    if not medidos:
        return {t: "Parado" for t in tiros}
    trechos, k = [], 0  # [andando, tiros]
    for t in tiros:
        while k + 1 < len(medidos) and medidos[k + 1] <= t:
            k += 1
        perto = medidos[max(0, k - JANELA // 2):k + JANELA // 2 + 1]
        x = 2 * sum(andou[u] for u in perto) > len(perto)
        if not trechos or trechos[-1][0] != x:
            trechos.append([x, []])
        trechos[-1][1].append(t)
    # uma pausa no meio do exercício não é outro exercício
    while len(trechos) > 1 and min(len(l) for _, l in trechos) < TROCA:
        i = min(range(len(trechos)), key=lambda i: len(trechos[i][1]))
        j = i - 1 if i and (i + 1 == len(trechos) or len(trechos[i - 1][1]) >= len(trechos[i + 1][1])) else i + 1
        trechos[j][1] = sorted(trechos[j][1] + trechos[i][1])
        del trechos[i]
        juntos = []
        for x, l in trechos:
            if juntos and juntos[-1][0] == x:
                juntos[-1][1] += l
            else:
                juntos.append([x, l])
        trechos = juntos
    return {t: "Counter-strafe" if x else "Parado" for x, l in trechos for t in l}


def no_corpo(lado, sobe, metros):
    """Se a bala pega num adversário em pé, de frente, com a primeira bala no peito. Ângulos em graus; o boneco é o desenhado na tela."""
    x, y = (abs(math.tan(math.radians(lado))) * metros, math.tan(math.radians(sobe)) * metros)
    return math.hypot(x, y - .34) <= .12 or x <= .2 and -.4 <= y <= .24 or x <= .17 and -1.1 <= y < -.4


def recuo(tiros, apontou):
    """Quanto as balas de cada rajada se afastam da primeira, em graus: é o recuo que o mouse não compensou."""
    rajadas = []
    for t, arma in tiros:
        if t not in apontou:
            continue
        if rajadas and arma == rajadas[-1][1] and t - rajadas[-1][0][-1] <= PAUSA:
            rajadas[-1][0].append(t)
        else:
            rajadas.append([[t], arma])
    rajadas = [l for l, _ in rajadas if len(l) >= 5]
    faixas, todas, caminhos = {n: [] for n, _ in RECUO}, [], []
    for l in rajadas:
        altura, giro = apontou[l[0]]
        caminhos.append(caminho := [])
        for i, t in enumerate(l[1:], 2):
            sobe = altura - apontou[t][0]
            lado = ((apontou[t][1] - giro + 180) % 360 - 180) * math.cos(math.radians(altura))
            x = math.hypot(sobe, lado), sobe, no_corpo(lado, sobe, PERTO)
            caminho.append((lado, sobe))
            todas.append(x)
            faixas[next(n for n, ate in RECUO if i <= ate)].append(x)
    if not todas:
        return None
    meio = lambda l, i: round(statistics.median(x[i] for x in l), 1)
    return {"rajadas": len(rajadas), "desvio": meio(todas, 0), "balas": round(statistics.mean(map(len, rajadas))),
            "faixas": [[n, len(l), meio(l, 0), meio(l, 1), _pct(sum(x[2] for x in l), len(l))] for n, l in faixas.items() if l],
            "corpo": [[m, _pct(sum(no_corpo(*b, m) for c in caminhos for b in c), len(todas))] for m in (PERTO, 20, 30)],
            # contando a primeira, quantas pegam antes de uma escapar
            "seguidas": round(statistics.median(next((i for i, b in enumerate(c, 1) if not no_corpo(*b, PERTO)), len(c) + 1) for c in caminhos)),
            "melhor": max(([1 + sum(no_corpo(*b, PERTO) for b in c), len(c) + 1] for c in caminhos), key=lambda x: x[0] / x[1]),
            # onde cada bala costuma ir, da segunda em diante, enquanto metade das rajadas chega até ela
            "caminho": [[round(statistics.median(b[k] for b in balas), 1) for k in (0, 1)] for i in range(max(map(len, caminhos)))
                        if 2 * len(balas := [c[i] for c in caminhos if i < len(c)]) >= len(caminhos)]}


# ---- tempo de resposta e tiros de sobra

SINO = struct.pack("<BI", 2 << 3 | 5, 2108777557)  # campo 2 do som: "inferno.bell_c", que o mapa toca quando solta o bot do Flick
MOUSE_PARADO, MOUSE_ANDOU = .15, .3  # graus por tick
CEDO = 5  # ticks: ninguém reage em menos que isso; se o mouse já andava, não dá para saber quando a reação começou


def sem_bots(eventos, eu):
    """([(de, até)] sem nenhum bot vivo, [ticks em que um bot surgiu sozinho])."""
    vivos, trechos, surgiu, vazio = set(), [], [], None
    vistos = set()
    for _, n, d in eventos:  # quem morre sem ter nascido na gravação já estava vivo no começo
        if n in ("player_death", "player_spawn") and d["userid"] != eu and d["userid"] not in vistos:
            vistos.add(d["userid"])
            if n == "player_death":
                vivos.add(d["userid"])
    for t, n, d in eventos:
        if n == "player_death" and d["userid"] in vivos:
            vivos.remove(d["userid"])
            if not vivos:
                vazio = t
        elif n == "player_spawn" and d["userid"] != eu:
            if not vivos:
                surgiu.append(t)
                if vazio is not None:
                    trechos.append((vazio, t))
            vivos.add(d["userid"])
    if vazio is not None and not vivos:
        trechos.append((vazio, math.inf))
    return trechos, surgiu


def resposta(kills, tiros, mira):
    """Do bot aparecer até o mouse andar, o primeiro tiro e a kill. `kills`: [(tick em que o bot surgiu, tick da kill)]."""
    ms = lambda l: round(statistics.median(l) * 1000 / 64)
    mouse, primeiro, giros = [], [], {n: [] for n, _ in GIROS}
    for surgiu, fim in kills:
        i = bisect.bisect_left(tiros, surgiu)
        if i < len(tiros) and tiros[i] <= fim:
            primeiro.append(tiros[i] - surgiu)
        ticks = range(surgiu - 4, fim + 1)
        if any(t not in mira for t in ticks):
            continue
        passo = [giro(mira[a], mira[b]) for a, b in zip(ticks, ticks[1:])]  # o passo i termina no tick surgiu - 3 + i
        giros[next(n for n, ate in GIROS if giro(mira[surgiu], mira[fim]) <= ate)].append(fim - surgiu)
        if max(passo[:CEDO + 4]) < MOUSE_PARADO:
            andou = next((i - 3 for i in range(CEDO + 4, len(passo) - 1) if min(passo[i], passo[i + 1]) > MOUSE_ANDOU), None)
            if andou:
                mouse.append(andou)
    if len(kills) < MINIMO or not primeiro:
        return None
    todas = sorted(b - a for a, b in kills)
    return {"q": len(kills), "mouse": ms(mouse) if len(mouse) >= MINIMO else None, "tiro": ms(primeiro), "kill": ms(todas),
            "lento": round(todas[len(todas) * 3 // 4] * 1000 / 64), "giros": [[n, len(l), ms(l)] for n, l in giros.items() if l]}


def giro(a, b):
    """Graus entre duas miras (giro, altura)."""
    return math.hypot(((b[0] - a[0] + 180) % 360 - 180) * math.cos(math.radians(a[1])), b[1] - a[1])


MINIMO = 10  # tiros para um modo aparecer e kills para medir a resposta


# ---- medidas

def _pct(parte, todo):
    return round(100 * parte / todo, 1) if todo else None


def analisar(caminho):
    mapa, eventos, comandos, balas, sinos = ler(caminho)
    fogo = [(t, n, d) for t, n, d in eventos if n not in ("item_equip", "player_spawn") and not re.search(SEM_BALA, str(d.get("weapon")))]
    # os comandos são de quem joga; numa gravação sem eles, vale quem mais atirou
    quem = Counter(d["userid"] for _, n, d in fogo if n == "weapon_fire" and (not comandos or d["userid"] in comandos))
    if not quem:
        raise ValueError(VAZIA)
    eu = quem.most_common(1)[0][0]
    tiros = [(t, _nome(d["weapon"])) for t, n, d in fogo if n == "weapon_fire" and d["userid"] == eu]
    de_mim = [(t, n, d) for t, n, d in fogo if n != "weapon_fire" and d["attacker"] == eu and d["userid"] != eu]
    danos = {}  # um tiro pode ferir várias vezes no mesmo instante: vale a melhor parte do corpo
    for t, n, d in de_mim:
        if n == "player_hurt" and danos.get(t) != 1:
            danos[t] = d["hitgroup"]
    mortes = [(t, d) for t, n, d in de_mim if n == "player_death"]
    armas = sorted([(t, _nome(d["item"])) for t, n, d in eventos if n == "item_equip" and d["userid"] == eu] + tiros,
                   key=lambda x: x[0])
    vel, mira = velocidades(comandos.get(eu, []), armas), miras(comandos.get(eu, []))

    # `quem` da bala é outro número, que muda quando o jogador renasce: são meus os que quase só aparecem nos meus tiros
    meus = {t for t, _ in tiros}
    todas, nas_minhas = Counter(q for _, q, *_ in balas), Counter(q for t, q, *_ in balas if t in meus)
    minhas = {t: (olhos, arma) for t, q, olhos, arma in balas if t in meus and nas_minhas[q] > .9 * todas[q]}
    vazios, surgiu = sem_bots(eventos, eu)
    fim = max([t for t, *_ in eventos] + [c[-1][0] for c in comandos.values() if c])
    return {"mapa": re.sub(r".*/", "", mapa), "duracao": round(fim / 64), **separar(tiros, danos, mortes, minhas, vel, mira, *(modos(tiros, minhas, vel) if "aimhub" in mapa else ({}, {})),
                                                        sobra={t for t, _ in tiros if any(a < t < b for a, b in vazios)}, surgiu={"Aquecimento": surgiu, "Flick": sinos})}


def separar(tiros, danos, mortes, minhas, vel, mira, modo_de, exercicio_de, sobra=frozenset(), surgiu={}):
    """As medidas do treino inteiro, de cada modo, de cada exercício do aquecimento e, dentro deles, de cada arma.
    `sobra`: ticks dos tiros dados sem nenhum bot vivo; `surgiu`: {modo: [ticks em que o bot apareceu à vista]}."""
    ticks, arma_de = [t for t, _ in tiros], dict(tiros)
    # a kill é do último tiro antes dela
    do_tiro = lambda t: ticks[max(bisect.bisect_right(ticks, t) - 1, 0)]
    apareceu, antes = {}, -1  # {tick da kill: quando o bot dela surgiu}
    for t, _ in mortes:
        l = surgiu.get(modo_de.get(do_tiro(t)), ())
        i = bisect.bisect_left(l, t) - 1
        if i >= 0 and l[i] > antes:
            apareceu[t] = l[i]
        antes = t

    def parte(vale, recoil=False, modo=True):
        """As medidas só dos tiros em que vale(tick)."""
        meus = [x for x in tiros if vale(x[0])]
        x = medir(meus, {t: h for t, h in danos.items() if vale(do_tiro(t))}, [m for m in mortes if vale(do_tiro(m[0]))], vel, mira,
                  {t for t, _ in mortes if modo_de.get(do_tiro(t)) not in BOT_ANDA}, sobra)
        minutos = sum(b - a for a, b in zip(ticks, ticks[1:]) if vale(a) and vale(b) and modo_de.get(a) == modo_de.get(b)) / 64 / 60
        x |= {"minutos": round(minutos, 1), "ritmo": _ritmo(x["kills"], minutos), "recuo": None,
              "resposta": resposta([(a, t) for t, a in apareceu.items() if vale(do_tiro(t))], ticks, mira) if modo else None}
        if recoil:
            x["recuo"] = recuo(meus, {t: a for t, (_, a) in minhas.items()})
        return x

    def com_armas(vale, recoil=False, modo=True):
        """O mesmo, com uma parte por arma quando mais de uma foi usada de verdade."""
        x = parte(vale, recoil, modo)
        usadas = [a[0] for a in x["armas"] if a[1] >= MINIMO]
        x["por_arma"] = [parte(lambda t: arma_de[t] == a and vale(t), recoil, modo) for a in usadas] if len(usadas) > 1 else []
        return x

    nomes = list(dict.fromkeys(modo_de[t] for t in ticks if t in modo_de))
    por_modo = []
    for n in nomes:
        vale = lambda t: modo_de.get(t) == n
        if sum(map(vale, ticks)) < MINIMO:
            continue
        x = com_armas(vale, n == "Recoil")
        if n in SEM_BOTS:
            for y in (x, *x["por_arma"]):
                y["acerto"] = y["hs"] = y["por_kill"] = y["ritmo"] = None
        feitos = [e for e in ("Parado", "Counter-strafe") if sum(vale(t) and exercicio_de.get(t) == e for t in ticks) >= MINIMO]
        x["exercicios"] = [{"modo": e, **com_armas(lambda t: vale(t) and exercicio_de.get(t) == e)} for e in feitos] if n == "Aquecimento" else []
        por_modo.append({"modo": n, **x})
    # o acerto do treino inteiro só faz sentido onde há bots
    com_bots = any(n not in SEM_BOTS for n in nomes)
    geral = com_armas((lambda t: modo_de.get(t) not in SEM_BOTS) if com_bots else lambda t: True, modo=False)  # a resposta de um modo não se soma à de outro
    return {**geral, "minutos": round((ticks[-1] - ticks[0]) / 64 / 60, 1), "modos": por_modo,
            "mudanca": mudanca(tiros, danos, mortes, modo_de, exercicio_de, sobra)}


# ---- o jogador aqueceu? caiu no fim?

CERTEZA_COMECO, CERTEZA_FIM = 2.8, 3.2  # em desvios-padrão; embaralhando treinos reais, o acaso passa disso em menos de 1 a cada 20
MUDOU = (.05, .08)                      # e a menor diferença que vale contar: 5 pontos de acerto, 8% no tempo entre as kills
AMOSTRA = 25                            # tiros, ou kills, de cada lado da comparação


def comparar(medidas, corte):
    """(certeza, diferença, média antes, média depois) entre antes e depois do minuto `corte`, ou None com poucos dados.
    Cada valor só é comparado com os do mesmo grupo (modo, exercício e arma): trocar de modo não é aquecer. `medidas`: [(minuto, grupo, valor)]."""
    grupos = {}
    for minuto, grupo, v in medidas:
        grupos.setdefault(grupo, ([], []))[minuto >= corte].append(v)
    peso = soma_a = soma_b = variancia = 0
    quantos = [0, 0]
    for a, b in grupos.values():
        if min(len(a), len(b)) < 5:
            continue
        p = len(a) * len(b) / (len(a) + len(b))
        peso += p
        soma_a += p * statistics.fmean(a)
        soma_b += p * statistics.fmean(b)
        variancia += p * statistics.variance(a + b)
        quantos[0] += len(a)
        quantos[1] += len(b)
    if min(quantos) < AMOSTRA:
        return None
    return (soma_b - soma_a) / math.sqrt(variancia) if variancia else 0, (soma_b - soma_a) / peso, soma_a / peso, soma_b / peso


def virada(acertos, rapidez, cortes, sentido, certeza):
    """{"acerto" e/ou "tempo": {minuto, antes, depois}}: quando cada medida melhorou (`sentido` 1) ou piorou (-1), ou None.
    Atirar mais rápido errando mais não é melhorar, nem o contrário."""
    achados = {}
    for nome, medidas, outras, diferenca in (("acerto", acertos, rapidez, MUDOU[0]), ("tempo", rapidez, acertos, MUDOU[1])):
        testes = [(x[0] * sentido, c, x) for c in cortes if (x := comparar(medidas, c)) and x[1] * sentido >= diferenca]
        if not testes:
            continue
        quanta, minuto, (_, _, *lados) = max(testes)
        outra = comparar(outras, minuto)
        if quanta < certeza or outra and outra[0] * sentido <= -2:
            continue
        achados[nome] = dict(zip(("minuto", "antes", "depois"), (minuto, *([_pct(v, 1) for v in lados] if nome == "acerto" else [round(math.exp(-v), 2) for v in lados]))))
    return achados or None


def mudanca(tiros, danos, mortes, modo_de, exercicio_de, sobra=frozenset()):
    """{aqueceu, caiu, trechos: [[minuto, acerto]]}: como o jogador mudou dentro do treino. None se ele for curto ou variado demais para comparar."""
    comeco, ticks = tiros[0][0], [t for t, _ in tiros]
    minuto = lambda t: (t - comeco) / 64 / 60
    grupo = {t: (modo_de.get(t), exercicio_de.get(t), a) for t, a in tiros}
    acertos = [(minuto(t), grupo[t], float(t in danos)) for t in ticks if t not in sobra and grupo[t][0] not in SEM_BOTS]
    das_kills = [(t, grupo[ticks[max(bisect.bisect_right(ticks, t) - 1, 0)]]) for t, _ in mortes]
    # o intervalo entre kills seguidas; mais de 10 s é pausa, e no Flick quem dita o ritmo é o mapa
    rapidez = [(minuto(b), g, -math.log((b - a) / 64)) for (a, g), (b, h) in zip(das_kills, das_kills[1:])
               if g == h and 0 < b - a < 640 and g[0] not in (*SEM_BOTS, "Flick")]
    fim = minuto(ticks[-1])
    if fim < 5 or not any(comparar(acertos, c) for c in (2, 3)):
        return None
    caiu = virada(acertos, rapidez, [c for c in range(4, int(fim)) if c >= fim * .3], -1, CERTEZA_FIM)
    # quem cansou no fim ainda pode ter aquecido no começo
    ate = min(x["minuto"] for x in caiu.values()) if caiu else fim
    antes = [[x for x in l if x[0] < ate] for l in (acertos, rapidez)]
    aqueceu = virada(*antes, [c for c in (1, 1.5, 2, 3, 4, 5, 6, 8, 10) if c <= ate / 2], 1, CERTEZA_COMECO)
    passo = max(2, math.ceil(fim / 12))
    media = {g: statistics.fmean(v for _, h, v in acertos if h == g) for g in {g for _, g, _ in acertos}}
    geral, partes = statistics.fmean(v for *_, v in acertos), {}
    for m, g, v in acertos:
        partes.setdefault(int(m // passo), []).append(v - media[g])
    return {"aqueceu": aqueceu, "caiu": caiu,
            "trechos": [[i * passo, min(100, max(0, round(100 * (geral + statistics.fmean(l)))))] for i, l in sorted(partes.items()) if len(l) >= AMOSTRA]}


def _ritmo(kills, minutos):
    return round(kills / minutos, 1) if minutos >= 1 else None


def modos(tiros, minhas, vel):
    """({tick do tiro: modo do 5e_aimhub}, {tick: exercício do aquecimento}). Tiro sem posição fica com o modo do anterior."""
    saida, andou, ultimo, antes = {}, {}, None, (-999, "")
    for t, arma in tiros:
        ultimo = sala(*minhas[t][0]) if t in minhas else ultimo
        if ultimo:
            saida[t] = ultimo
        if arma in VELOCIDADE and (t - antes[0] > PAUSA or arma != antes[1]):
            como = movimento(t, arma, vel)[0]
            if como:
                andou[t] = como != "Parado"
        antes = t, arma
    return saida, separar_aquecimento([t for t, m in saida.items() if m == "Aquecimento"], andou)


def medir(tiros, danos, mortes, vel, mira, bot_parado, sobra=frozenset()):
    """As medidas de um conjunto de tiros: [(tick, arma)], {tick: parte do corpo} e [(tick, morte)].
    `bot_parado`: ticks das mortes em que o giro da mira pode ser medido.
    `sobra`: tiros dados com o bot já morto; não tinham em quem acertar, então ficam fora do acerto e dos tiros por kill."""
    toques = [0, 0, 0, 0]  # rajadas de 2 balas ou mais; 2ª bala com o bot vivo; dessas, as que acertaram; 2ª bala de sobra
    por_arma, por_bala, jeitos, esperas, juntas = {}, {n: [0, 0] for n, _ in BALAS}, {}, [], 0
    primeiros_rifle, ultimo, bala = [], (-999, ""), 0
    for t, arma in tiros:
        acertou = t in danos
        x = por_arma.setdefault(arma, [0, 0, 0])  # tiros, acertos e tiros que valem
        x[0] += 1
        x[1] += acertou
        x[2] += t not in sobra
        bala = bala + 1 if t - ultimo[0] <= PAUSA and arma == ultimo[1] else 1
        ultimo = t, arma
        y = por_bala[next(n for n, ate in BALAS if bala <= ate)]
        y[0] += t not in sobra
        y[1] += acertou
        if bala == 2:
            for i, v in enumerate((True, t not in sobra, acertou, t in sobra)):
                toques[i] += v
        if bala > 1 or arma not in VELOCIDADE:
            continue
        como, espera, duas = movimento(t, arma, vel)
        juntas += duas
        if como:
            z = jeitos.setdefault(como, [0, 0, 0])
            z[0] += 1
            z[1] += acertou
            z[2] += danos.get(t) == 1
            if como == "Counter-strafe":
                esperas.append(espera)
            if re.search(avancado.RIFLES, arma):
                primeiros_rifle.append(como != "Em movimento")

    # os tiros desde a kill anterior são o que cada kill custou
    por_faixa, kills_arma, antes = {}, {}, -1
    for t, d in mortes:
        custo = sum(antes < u <= t and u not in sobra for u, _ in tiros)
        antes = t
        hs = bool(d.get("headshot"))
        k = kills_arma.setdefault(_nome(d["weapon"]), [0, 0])
        k[0] += 1
        k[1] += hs
        f = por_faixa.setdefault(next(n for n, ate in FAIXAS if (d.get("distance") or 0) <= ate), [0, 0, 0])
        f[0] += 1
        f[1] += hs
        f[2] += custo

    kills, n_tiros, total = len(mortes), len(tiros), sum(j[0] for j in jeitos.values())
    valem = sum(t not in sobra for t, _ in tiros)
    acertos = sum(t in danos for t in {t for t, _ in tiros})
    esperas.sort()
    return {"tiros": n_tiros, "kills": kills,
            "acerto": _pct(acertos, valem), "hs": _pct(sum(k[1] for k in kills_arma.values()), kills),
            "por_kill": round(valem / kills, 1) if kills else None,
            "arma": max(por_arma, key=lambda a: por_arma[a][0]),
            "parado": _pct(sum(primeiros_rifle), len(primeiros_rifle)),
            "cabeca": _pct(sum(h == 1 for h in danos.values()), len(danos)),
            "strafe_ms": round(esperas[len(esperas) // 2] * 1000 / 64) if esperas else None,
            "juntas": juntas, "sobra": n_tiros - valem, "toques": toques,
            "chegada": passou_faltou(mira, [t for t, _ in tiros],
                                     [t for t, d in mortes if d.get("headshot") and t in bot_parado], vel),
            "movimentos": [[m, j[0], _pct(j[0], total), _pct(j[1], j[0]), _pct(j[2], j[0])] for m in MOVIMENTOS if (j := jeitos.get(m))],
            "armas": [[a, x[0], _pct(x[1], x[2]), *(k := kills_arma.get(a, [0, 0]))[:1], _pct(k[1], k[0]), round(x[2] / k[0], 1) if k[0] else None]
                      for a, x in sorted(por_arma.items(), key=lambda i: -i[1][0])],
            "distancias": [[n, f[0], _pct(f[1], f[0]), round(f[2] / f[0], 1)] for n, _ in FAIXAS if (f := por_faixa.get(n))],
            "balas": [[n, b[0], _pct(b[1], b[0])] for n, b in por_bala.items() if b[0]],
            "partes": [[p, q, _pct(q, len(danos))] for p, q in Counter(PARTES.get(h, "Outra") for h in danos.values()).most_common()]}


def main(caminho, destino, _jogador):
    dados = analisar(caminho)
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    gravar(destino / ARQUIVO, dados)
    sys.stdout.buffer.write(json.dumps(dados).encode("utf-8"))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:4])
    except Exception as erro:
        sys.stderr.buffer.write(f"{erro}".encode("utf-8"))
        sys.exit(1)
