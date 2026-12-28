from pathlib import Path
from urllib.request import urlopen
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

URL = "https://raw.githubusercontent.com/MurkyYT/cs2-map-icons/main/images/radars/{}_radar_psd.png"
PASTA = Path(__file__).with_name("mapas")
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


def imagem(nome):
    arq = PASTA / f"{nome}.png"
    if not arq.exists():
        PASTA.mkdir(exist_ok=True)
        with urlopen(URL.format(nome), timeout=20) as r:
            dados = r.read()
        arq.write_bytes(dados)
    return plt.imread(arq)


def desenhar(mapa, kills, deaths):
    px0, py0, escala = MAPAS[mapa]
    niveis = [(mapa, None)]
    corte = NIVEIS.get(mapa)
    if corte is not None:
        niveis = [(mapa, "alto"), (f"{mapa}_lower", "baixo")]
    fig, eixos = plt.subplots(1, len(niveis), figsize=(7 * len(niveis), 7), squeeze=False)
    for ax, (nome, nivel) in zip(eixos[0], niveis):
        ax.imshow(imagem(nome), extent=(0, 1024, 1024, 0))
        for df, lado, cor, marca, rotulo in ((kills, "attacker", "lime", "o", "Matou"),
                                             (deaths, "user", "red", "X", "Morreu")):
            if nivel:
                z = df[f"{lado}_Z"].astype(float)
                df = df[z >= corte] if nivel == "alto" else df[z < corte]
            x = (df[f"{lado}_X"].astype(float) - px0) / escala
            y = (py0 - df[f"{lado}_Y"].astype(float)) / escala
            ax.scatter(x, y, c=cor, marker=marca, s=70, edgecolors="black", label=rotulo)
        ax.set_title({"alto": "Andar de cima", "baixo": "Andar de baixo"}.get(nivel, mapa))
        ax.axis("off")
        ax.legend(loc="upper right")
    fig.patch.set_facecolor("#0f1117")
    for ax in eixos[0]:
        ax.title.set_color("white")
    fig.tight_layout()
    return fig
