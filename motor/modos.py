"""Modo de jogo de cada partida: Premier, Competitivo ou Braço Direito. A demo traz o tipo do ranque de cada jogador."""
import gzip, json
from collections import Counter
from functools import lru_cache

TIPOS = {11: "premier", 12: "competitivo", 6: "competitivo", 7: "braco"}  # o 6 é o competitivo de antes das patentes por mapa


def de(partida):
    """None nas análises de antes de o aplicativo ler o ranque e nas partidas de fora do CS2."""
    tipos = Counter(x["tipo"] for j in partida["jogadores"] if (x := j.get("pontuacao")) and x["tipo"] in TIPOS)
    return TIPOS[tipos.most_common(1)[0][0]] if tipos else None


@lru_cache(maxsize=None)  # a análise pronta não muda
def _lido(pasta):
    return de(json.loads(gzip.decompress((pasta / "partida.json.gz").read_bytes())))


def da_pasta(pasta):
    try:
        return _lido(pasta)
    except (OSError, ValueError, KeyError, EOFError):
        return None  # ainda não foi lida, ou apagada agora mesmo


def filtrar(analises, modo):
    """`analises`: [(identificador, data, pasta)]; "todas" não tira nenhuma."""
    return analises if modo == "todas" else [a for a in analises if da_pasta(a[2]) == modo]
