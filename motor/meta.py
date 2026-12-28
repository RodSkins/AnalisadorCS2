"""Meta da semana do Início: acompanha uma única medida, com o "antes" fixo e o "agora" só das partidas novas.

Começa sozinha com a sugestão mais urgente que dê para medir (motor/sugestoes.py) e fica guardada em metas.json.
"""
import json, threading, time
from motor import DADOS, dicas, raiox, sugestoes
from motor.tarefas import _gravar, _ler_json

ARQUIVO = DADOS / "metas.json"  # {jogador: {"atual", "anterior"}}
DIAS = 7
PARTIDAS = 3     # a semana só fecha com pelo menos estas partidas novas...
DESISTIR = 21    # ...ou depois destes dias, mesmo sem elas
# fora do Raio-X: (nome, unidade, casas, menor é melhor, amostras para valer)
OUTRAS = {
    "lado:2": ("Rating de TR", "", 2, False, 24), "lado:3": ("Rating de CT", "", 2, False, 24),
    "abertura": ("Duelos de abertura vencidos", "%", 0, False, 10), "compras": ("Compras para rever", "%", 0, True, 40),
}
_trava = threading.Lock()


def _ficha(chave):
    if chave in OUTRAS:
        return OUTRAS[chave]
    nome, unidade, menor, _, minimo = raiox.MEDIDAS[chave]
    return nome, unidade, {"%": 0, "°": 1}.get(unidade, 2), menor, minimo


def _medir(chave, analises, sid):
    """(valor, amostras, partidas do jogador) nestas análises."""
    if chave.startswith("lado:") or chave == "abertura":
        partidas = dicas._partidas([a[2] for a in analises], sid)
        if chave == "abertura":
            duelos = [d["matou"] for x in partidas for d in x["duelos"] if d["abertura"]]
            return (100 * sum(duelos) / len(duelos) if duelos else None), len(duelos), len(partidas)
        return *sugestoes.nota_do_lado(partidas, int(chave[5:])), len(partidas)
    minhas = raiox._minhas(analises, sid)
    if chave == "compras":
        compras = [c["erro"] for m in minhas for c in m["eu"]["compras"]]
        return (100 * sum(map(bool, compras)) / len(compras) if compras else None), len(compras), len(minhas)
    amostras = raiox._somar(minhas, chave)
    return (raiox._valor(chave, amostras) if amostras else None), len(amostras), len(minhas)


def _situacao(m, analises, sid):
    """Mede as partidas depois do começo da meta e diz como ela vai."""
    valor, amostras, partidas = _medir(m["chave"], [a for a in analises if a[1] > m["inicio"]], sid)
    menor, minimo = _ficha(m["chave"])[3:]
    if valor is None:
        estado = "cedo" if partidas else "espera"
    elif amostras < minimo:
        estado = "cedo"
    else:
        ganho = (m["antes"] - valor) if menor else (valor - m["antes"])
        falta = (valor - m["alvo"]) if menor else (m["alvo"] - valor)
        estado = "cumprida" if falta <= 0 else "melhor" if ganho >= m["folga"] else "pior" if ganho <= -m["folga"] else "igual"
    return {**m, "agora": valor, "partidas": partidas, "estado": estado}


def _escrita(m):
    """Como a página mostra."""
    nome, unidade, casas = _ficha(m["chave"])[:3]
    texto = lambda v: None if v is None else sugestoes._n(v, casas) + unidade
    return {"nome": nome, "antes": texto(m["antes"]), "alvo": texto(m["alvo"]), "agora": texto(m["agora"]),
            "partidas": m["partidas"], "estado": m["estado"]}


def acompanhar(analises, sid, proxima):
    """{atual, anterior} do jogador; fecha a meta vencida e começa outra com `proxima` (o `medivel` das sugestões)."""
    with _trava:  # o Início e a Evolução podem pedir ao mesmo tempo
        todas = _ler_json(ARQUIVO, {})
        guardada = todas.get(sid) or {"atual": None, "anterior": None}
        atual, anterior = guardada["atual"], guardada["anterior"]
        agora = time.time()
        if atual:
            atual = _situacao(atual, analises, sid)
            dias = (agora - atual["inicio"]) / 86400
            if dias >= DESISTIR or (dias >= DIAS and atual["partidas"] >= PARTIDAS and atual["estado"] != "cedo"):
                atual, anterior = None, atual
        if not atual and proxima:
            nova = {k: proxima[k] for k in ("chave", "antes", "alvo", "folga")}
            atual = {**nova, "inicio": agora, "agora": None, "partidas": 0, "estado": "espera"}
        nova = {"atual": atual, "anterior": anterior}
        if nova != guardada:
            _gravar(ARQUIVO, json.dumps({**todas, sid: nova}))
    return {k: v and _escrita(v) for k, v in nova.items()}
