"""Lê uma gravação de treino (servidor local com bots) e mede os tiros do jogador.

O demoparser2 não abre as gravações do 5e_aimhub, então o arquivo é lido aqui mesmo: só os eventos do jogo e os comandos
do jogador (teclas e mira). Não há posição nem velocidade; a velocidade é calculada pelas teclas, com a física do CS2.
Roda em processo próprio: `python -m motor.treino <demo> <pasta de saída> <jogador>`.
"""
import json, math, re, statistics, struct, sys
from collections import Counter
from pathlib import Path
from motor import avancado
from motor.demo import gravar
from motor.mecanica import FRACAO_PRECISA, PAUSA, SEM_BALA, VELOCIDADE, _nome

ARQUIVO = "treino_2.json.gz"  # o número muda quando a leitura passa a medir algo novo, para reler as gravações
VAZIA = "A gravação está vazia: o CS2 criou o arquivo, mas não gravou o treino. Ela pode ser apagada em Configurações."
CABECALHO, PACOTE, INICIAL, COMPRIMIDO = 1, 7, 8, 64   # tipos de quadro do arquivo
COMANDOS, LISTA_EVENTOS, EVENTO = 76, 205, 207         # mensagens de rede que interessam
AGACHAR, ANDAR = 1 << 2, 1 << 16                       # bits das teclas
ANTES = 32                                             # ticks antes do tiro em que se procura a corrida
CORRENDO = .6                                          # fração da velocidade máxima que já conta como corrida
FAIXAS = [("Até 10 m", 10), ("10 a 20 m", 20), ("20 a 30 m", 30), ("Mais de 30 m", math.inf)]
BALAS = [("1ª bala", 1), ("2ª e 3ª", 3), ("4ª à 10ª", 10), ("11ª em diante", math.inf)]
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
        if tipo in (COMANDOS, LISTA_EVENTOS, EVENTO):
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
    """(mapa, [(tick, evento, dados)], {jogador: [(tick, comando)]})"""
    b = Path(caminho).read_bytes()
    if b[:8] != b"PBDEMS2\0":
        raise ValueError("O arquivo não é uma gravação do CS2.")
    mapa, nomes, eventos, comandos, i = "?", {}, [], {}, 16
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
                elif msg == LISTA_EVENTOS:
                    for _, d in _campos(corpo):
                        d = _campos(d)
                        chaves = [dict(_campos(v))[2].decode() for c, v in d if c == 3]
                        nomes[dict(d)[1]] = dict(d)[2].decode(), chaves
                else:
                    e = _campos(corpo)
                    nome, chaves = nomes.get(dict(e).get(2), ("", []))
                    if nome in ("weapon_fire", "player_hurt", "player_death", "item_equip"):
                        valores = [next((v for c, v in _campos(k) if c != 1), None) for c, k in e if c == 3]
                        eventos.append((tick, nome, {c: v.decode("utf-8", "replace") if isinstance(v, bytes) else v
                                                     for c, v in zip(chaves, valores)}))
    return mapa, eventos, comandos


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


# ---- medidas

def _pct(parte, todo):
    return round(100 * parte / todo, 1) if todo else None


def analisar(caminho):
    mapa, eventos, comandos = ler(caminho)
    fogo = [(t, n, d) for t, n, d in eventos if n != "item_equip" and not re.search(SEM_BALA, str(d.get("weapon")))]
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
    vel = velocidades(comandos.get(eu, []), armas)

    por_arma, por_bala, jeitos, esperas, juntas = {}, {n: [0, 0] for n, _ in BALAS}, {}, [], 0
    primeiros_rifle, ultimo, bala = [], (-999, ""), 0
    for t, arma in tiros:
        acertou = t in danos
        x = por_arma.setdefault(arma, [0, 0])
        x[0] += 1
        x[1] += acertou
        bala = bala + 1 if t - ultimo[0] <= PAUSA and arma == ultimo[1] else 1
        ultimo = t, arma
        y = por_bala[next(n for n, ate in BALAS if bala <= ate)]
        y[0] += 1
        y[1] += acertou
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
        custo = sum(antes < u <= t for u, _ in tiros)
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
    acertos = sum(t in danos for t in {t for t, _ in tiros})
    minutos = (tiros[-1][0] - tiros[0][0]) / 64 / 60
    esperas.sort()
    return {"mapa": re.sub(r".*/", "", mapa), "minutos": round(minutos, 1), "tiros": n_tiros, "kills": kills,
            "acerto": _pct(acertos, n_tiros), "hs": _pct(sum(k[1] for k in kills_arma.values()), kills),
            "por_kill": round(n_tiros / kills, 1) if kills else None,
            "ritmo": round(kills / minutos, 1) if minutos >= 1 else None,
            "arma": max(por_arma, key=lambda a: por_arma[a][0]),
            "parado": _pct(sum(primeiros_rifle), len(primeiros_rifle)),
            "cabeca": _pct(sum(h == 1 for h in danos.values()), len(danos)),
            "strafe_ms": round(esperas[len(esperas) // 2] * 1000 / 64) if esperas else None,
            "juntas": juntas,
            "chegada": passou_faltou(miras(comandos.get(eu, [])), [t for t, _ in tiros],
                                     [t for t, d in mortes if d.get("headshot")], vel),
            "movimentos": [[m, j[0], _pct(j[0], total), _pct(j[1], j[0]), _pct(j[2], j[0])] for m in MOVIMENTOS if (j := jeitos.get(m))],
            "armas": [[a, x[0], _pct(x[1], x[0]), *(k := kills_arma.get(a, [0, 0]))[:1], _pct(k[1], k[0]), round(x[0] / k[0], 1) if k[0] else None]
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
