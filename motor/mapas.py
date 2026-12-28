"""Posição e escala dos radares, e imagens baixadas na primeira vez que são usadas."""
import os
from urllib.request import urlopen
from motor import DADOS, RAIZ

FONTE_MAPAS = "https://raw.githubusercontent.com/MurkyYT/cs2-map-icons/main/images/"
FONTE_ICONES = "https://raw.githubusercontent.com/zenojunior/cs2d/main/apps/app/public/weapons/"
# mapa: (pos_x, pos_y, escala)
MAPAS = {
    "de_ancient": (-2953, 2164, 5.0), "de_anubis": (-2796, 3328, 5.22),
    "de_cache": (-2000, 3250, 5.5), "de_dust2": (-2476, 3239, 4.4),
    "de_inferno": (-2087, 3870, 4.9), "de_mirage": (-3230, 1713, 5.0),
    "de_nuke": (-3453, 2887, 7.0),
    "de_overpass": (-4831, 1781, 5.2), "de_train": (-2308, 2078, 4.082077),
    "de_vertigo": (-3168, 1762, 4.0),
}
# mapas com dois andares: altura que separa o de baixo
NIVEIS = {"de_nuke": -495, "de_train": -50, "de_vertigo": 11700}


def radar(mapa):
    if mapa not in MAPAS:
        return None
    x, y, escala = MAPAS[mapa]
    return {"x": x, "y": y, "escala": escala, "corte": NIVEIS.get(mapa)}


def imagem(pasta, nome):
    """Caminho local de `mapas/nome` ou `icones/nome`; baixa se faltar. OSError se não conseguir."""
    for arq in (RAIZ / pasta / nome, DADOS / pasta / nome):  # as que vêm com o programa e as já baixadas
        if arq.exists():
            return arq
    base = nome.rsplit(".", 1)[0]
    if pasta == "icones":
        url = FONTE_ICONES + nome
    elif nome.startswith("thumb_"):
        url = f"{FONTE_MAPAS}thumbs/{base[6:]}_png.png"
    else:
        url = f"{FONTE_MAPAS}radars/{base}_radar_psd.png"
    with urlopen(url, timeout=20) as r:
        dados = r.read()
    arq.parent.mkdir(exist_ok=True)
    # grava à parte e renomeia: uma queda no meio não deixa imagem quebrada
    parte = arq.with_name(f"{nome}.{os.urandom(4).hex()}.parte")
    parte.write_bytes(dados)
    os.replace(parte, arq)
    return arq
