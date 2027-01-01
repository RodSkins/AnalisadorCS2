"""Smokes que o CS2Util (cs2util.com) publica: de onde sai cada uma e onde ela abre, só para conferir as do jogador.

Nada disso vai no instalador: o próprio app consulta a página pública do mapa quando precisa e guarda os números neste computador.
Vai para o site só o nome do mapa. O robots.txt deles permite e pede 5 s entre páginas.
"""
import json, re, threading, time
from urllib.request import Request, urlopen
from motor import DADOS

SITE = "https://www.cs2util.com/pt/"
PASTA = DADOS / "csutil"
VALE = 7 * 86400    # segundos até consultar de novo
DE_NOVO = 3600      # espera depois de uma consulta que falhou
INTERVALO = 5       # segundos entre páginas
MINIMO = 5          # com menos smokes que isso, a página mudou de formato: fica o que já se tinha
LADOS = {"t": 2, "ct": 3, "any": 0}
_trava, _rede = threading.Lock(), threading.Lock()
_guardadas, _pedidos, _falhas = {}, set(), {}


def _ponto(texto, campo):
    achado = re.search(rf'"{campo}":(\{{[^{{}}]*\}})', texto)
    p = json.loads(achado[1]) if achado else {}
    return [round(float(p[c]), 1) for c in "xyz"] if all(isinstance(p.get(c), (int, float)) for c in "xyz") else None


def ler(pagina):
    """[{url, lado, de, para}] das smokes de uma página de mapa. `lado`: 2 = TR, 3 = CT, 0 = os dois."""
    saida = []
    for parte in re.split(r'(?=\{"id":"[0-9a-f-]{36}","positionId")', pagina.replace('\\"', '"'))[1:]:
        nome, tipo, time_ = (re.search(rf'"{c}":"([\w-]+)"', parte) for c in ("positionId", "type", "team"))
        de, para = _ponto(parte, "releasePosition"), _ponto(parte, "effectPosition")
        if nome and tipo and tipo[1] == "smoke" and time_ and time_[1] in LADOS and de and para:
            saida.append({"url": nome[1], "tipo": "smoke", "lado": LADOS[time_[1]], "de": de, "para": para})
    return saida


def _guardada(mapa):
    if mapa not in _guardadas:
        try:
            _guardadas[mapa] = json.loads((PASTA / f"{mapa}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _guardadas[mapa] = {"quando": 0, "lista": []}
    return _guardadas[mapa]


def lista(mapa):
    """O que já se sabe do mapa, sem ir à internet."""
    return _guardada(mapa)["lista"]


def situacao(mapa):
    """{quando: da última consulta, 0 se nenhuma; buscando; falhou}"""
    return {"quando": _guardada(mapa)["quando"], "buscando": mapa in _pedidos, "falhou": mapa in _falhas}


def pagina(mapa):
    return SITE + mapa.removeprefix("de_")


def _buscar(mapa, ao_mudar):
    with _rede:
        try:
            with urlopen(Request(pagina(mapa), headers={"User-Agent": "grenade-check/1.0"}), timeout=20) as r:
                achadas = ler(r.read(5_000_000).decode("utf-8", "replace"))
            if len(achadas) < MINIMO:
                raise ValueError("A página do CS2Util mudou de formato.")
            nova = {"quando": int(time.time()), "lista": achadas}
            PASTA.mkdir(exist_ok=True)
            (PASTA / f"{mapa}.json").write_text(json.dumps(nova), encoding="utf-8")
            _guardadas[mapa] = nova
            _falhas.pop(mapa, None)
            ao_mudar()
        except (OSError, ValueError) as erro:  # sem internet, site fora do ar ou recusando: vale o que já se tinha
            print("CS2Util:", mapa, erro)
            _falhas[mapa] = time.time()
        finally:
            _pedidos.discard(mapa)
        time.sleep(INTERVALO)


def pedir(mapa, ao_mudar=lambda: None):
    """Consulta o mapa em segundo plano, se o que se tem faltar ou for antigo. `ao_mudar` é chamado quando chegar novidade."""
    with _trava:
        agora = time.time()
        if mapa in _pedidos or agora - _guardada(mapa)["quando"] < VALE or agora - _falhas.get(mapa, 0) < DE_NOVO:
            return
        _pedidos.add(mapa)
    threading.Thread(target=_buscar, args=(mapa, ao_mudar), daemon=True).start()
