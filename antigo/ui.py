import base64
from html import escape
from urllib.request import urlopen
import streamlit as st
import radar
import replay

THUMB = "https://raw.githubusercontent.com/MurkyYT/cs2-map-icons/main/images/thumbs/{}_png.png"
VERDE, VERMELHO, AMARELO, LARANJA, AZUL = "#4ade80", "#f87171", "#facc15", "#ff7a45", "#6f8fd0"

ESTILO = """<style>
[data-testid="stHeader"]{background:transparent}
.block-container{max-width:1400px;padding:2rem clamp(.8rem,2.5vw,3rem) 2rem}
[data-testid="stSidebar"]{border-right:1px solid #2e2b37}
html{font-size:clamp(12px,.45vw + 8px,16px)}
[role="tablist"]{overflow-x:auto}
.st-key-rounds [data-testid="stButtonGroup"]>div{flex-wrap:nowrap!important;width:100%}
.st-key-rounds button{flex:1 1 0;min-width:0!important;padding:2px 0!important}
.st-key-rounds button p{font-weight:800;font-size:clamp(10px,.9vw,14px)}
[role="tablist"]{gap:4px;border-bottom:1px solid #2e2b37}
[role="tab"]{padding:6px clamp(6px,.9vw,16px)}
[role="tab"][aria-selected="true"] p{color:#ff7a45;font-weight:700}
iframe{height:calc(100vh - 40px)!important;min-height:420px}
[data-testid="stImage"] img{max-height:78vh;width:auto!important;margin:auto}
.cx{background:#1e1c24;border:1px solid #2e2b37;border-radius:12px;padding:14px 16px;margin-bottom:14px;color:#e5e7eb;font-family:sans-serif}
.cx h4{margin:0 0 10px;padding:0;font-size:14px;color:#e5e7eb}
.rot{color:#8b8797;font-size:11px;text-transform:uppercase;letter-spacing:.5px}
.lin{display:flex;align-items:center;gap:12px;background:#25222d;border-radius:8px;padding:10px 12px;margin-bottom:6px}
.tag{font-size:10px;font-weight:700;border-radius:4px;padding:2px 6px;background:#ffffff14;margin-left:8px}
.trilho{position:relative;height:5px;background:#ffffff14;border-radius:3px;margin-top:8px}
.trilho i{display:block;height:5px;border-radius:3px}.trilho u{position:absolute;top:-3px;width:2px;height:11px;background:#fff}
.tb{width:100%;border-collapse:separate;border-spacing:0 3px;font:14px sans-serif;color:#e5e7eb;margin-bottom:16px}
.times{table-layout:fixed;min-width:700px}
.tb th{color:#8b8797;font-size:11px;text-transform:uppercase;padding:8px;text-align:center}
.tb td{padding:9px 10px;text-align:center;background:#1e1c24;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tb th:first-child,.tb td:first-child{text-align:left}
.tb tr.eu td{background-color:#38261f}
@media (max-width:1500px),(max-height:850px){.cx,.tb,.partida{zoom:.88}}
@media (max-width:1150px),(max-height:680px){.cx,.tb,.partida{zoom:.76}}
.times{min-width:640px;margin-bottom:0}
.times td+td,.times th+th{border-left:1px solid #ffffff12}
.times tr:nth-child(odd) td{background-color:#26232e}
.times tr.eu td{background-color:#46301f}
.times th{padding:6px 2px;font-size:10px}.times td{padding:8px 6px}
.times th:first-child{width:17%;padding-left:8px}
</style>"""


def html(conteudo):
    st.html(conteudo)


def cor(v, bom, ruim):
    return VERDE if v >= bom else VERMELHO if v < ruim else "#e5e7eb"


def _imagem_b64(mapa):
    arq = radar.PASTA / f"thumb_{mapa}.png"
    try:
        if not arq.exists():
            radar.PASTA.mkdir(exist_ok=True)
            with urlopen(THUMB.format(mapa), timeout=10) as r:
                arq.write_bytes(r.read())
        return base64.b64encode(arq.read_bytes()).decode()
    except Exception:
        return None


def topo(mapa, pontos, meu, rounds, data):
    nome = mapa.replace("de_", "").title()
    img = _imagem_b64(mapa)
    fundo = f",url(data:image/png;base64,{img})" if img else ",linear-gradient(#1e1c24,#1e1c24)"
    a, b = pontos[meu], pontos[1 - meu]
    texto, c = ("VITÓRIA", VERDE) if a > b else ("DERROTA", VERMELHO) if a < b else ("EMPATE", AMARELO)
    bloco = "background:#1e1c24ee;border:1px solid #2e2b37;border-radius:10px"
    html(f'<div class="partida" style="border-radius:14px;padding:12px 16px;background:linear-gradient(90deg,#141318dd,#14131877){fundo};'
         f'background-size:cover;background-position:center;font-family:sans-serif;color:#fff">'
         f'<div style="float:right;color:#cbd5e1;font-size:12px">{data} &nbsp;|&nbsp; {rounds} rounds</div>'
         f'<div style="{bloco};display:inline-block;padding:6px 16px;font-size:clamp(20px,2.2vw,28px);font-weight:800">{texto}'
         f' <span style="color:{c};margin-left:12px">{a}:{b}</span></div>'
         f'<div style="{bloco};display:inline-block;padding:9px 14px;margin-left:10px;font-weight:700;vertical-align:top">{escape(nome)}</div></div>')


def destaques(nome, itens):
    """itens: (rótulo, texto, fração 0-1, fração da média, selo)."""
    corpo = ""
    for i, (rotulo, texto, frac, media, selo) in enumerate(itens, 1):
        marca = f'<span class="tag" style="color:{VERDE}">{selo}</span>' if selo else ""
        corpo += (f'<div class="lin"><span class="rot">#{i}</span><div style="flex:1">'
                  f'<div style="display:flex;justify-content:space-between"><b>{rotulo}{marca}</b><b>{texto}</b></div>'
                  f'<div class="trilho"><i style="width:{100 * frac:.0f}%;background:{LARANJA}"></i>'
                  f'<u style="left:{100 * media:.0f}%"></u></div></div></div>')
    html(f'<div class="cx" style="background:linear-gradient(180deg,#4a2a1c,#1e1c24 90px)">'
         f'<span class="tag" style="background:{LARANJA};color:#111;margin:0">SEUS 5 DESTAQUES</span>'
         f'<div style="font-size:22px;font-weight:800;margin:6px 0 14px">{escape(nome)}</div>{corpo}'
         f'<div class="rot">Barra: comparação com o melhor da partida · traço branco: média dos jogadores</div></div>')


def comparativo(itens, partidas):
    """itens: (rótulo, valor, média das anteriores ou None, casas, sufixo)."""
    corpo = ""
    for rotulo, v, media, casas, suf in itens:
        antes, c = "–", "#e5e7eb"
        if media is not None:
            antes = f"{media:.{casas}f}{suf}"
            c = VERDE if round(v, casas) > round(media, casas) else VERMELHO if round(v, casas) < round(media, casas) else c
        corpo += (f'<div class="lin"><span style="flex:1">{rotulo}</span>'
                  f'<b style="color:{c};width:70px;text-align:right">{v:.{casas}f}{suf}</b>'
                  f'<span style="color:#8b8797;width:70px;text-align:right">{antes}</span></div>')
    titulo = f"MÉDIA DAS ANTERIORES ({partidas})" if partidas else "SEM PARTIDAS ANTERIORES"
    html(f'<div class="cx"><div style="display:flex;justify-content:space-between"><h4>Esta partida</h4>'
         f'<span class="rot">{titulo}</span></div>{corpo}</div>')


def podio(tres):
    cartoes = "".join(
        f'<div class="cx" style="flex:1;min-width:200px;display:flex;justify-content:space-between;align-items:center">'
        f'<div><div class="rot">{p}º lugar</div><b style="font-size:18px">{escape(nome)}</b></div>'
        f'<div style="border:3px solid {VERDE};border-radius:50%;width:56px;height:56px;display:flex;'
        f'align-items:center;justify-content:center;font-weight:800">{nota:.2f}</div></div>'
        for p, (nome, nota) in enumerate(tres, 1))
    html(f'<div style="display:flex;gap:14px;flex-wrap:wrap">{cartoes}</div>')


def tabela_times(titulo, destaque, colunas, linhas, maximos):
    """colunas: (cabeçalho, chave, formato, (bom, ruim) ou None, com_barra)."""
    cab = f'<th style="color:{destaque};font-size:14px">{titulo}</th>' + "".join(f"<th>{c[0]}</th>" for c in colunas)
    corpo = ""
    for x in linhas:
        eu = x["eu"]
        corpo += f'<tr class="{"eu" if eu else ""}"><td style="border-left:4px solid {destaque}">{escape(x["nome"])}</td>'
        for _, k, fmt, faixa, barra in colunas:
            estilo = f"color:{cor(x[k], *faixa)};" if faixa else ""
            if barra:
                pct = 100 * max(x[k], 0) / (maximos.get(k) or 1)
                estilo += (f"background-image:linear-gradient({destaque},{destaque});background-repeat:no-repeat;"
                           f"background-position:8px 100%;background-size:calc((100% - 16px) * {pct / 100:.2f}) 3px")
            corpo += f'<td style="{estilo}">{fmt.format(x[k])}</td>'
        corpo += "</tr>"
    html(f'<div style="overflow-x:auto"><table class="tb times"><tr>{cab}</tr>{corpo}</table></div>')


def tabela(df):
    cab = "".join(f"<th>{escape(str(c))}</th>" for c in df.columns)
    corpo = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in l) + "</tr>"
                    for l in df.itertuples(index=False))
    html(f'<div style="overflow-x:auto"><table class="tb"><tr>{cab}</tr>{corpo}</table></div>')


def cartoes(itens):
    corpo = "".join(f'<div class="cx" style="flex:1;min-width:150px;margin:0;text-align:center">'
                    f'<div class="rot">{r}</div><div style="font-size:28px;font-weight:800;color:{c}">{v}</div></div>'
                    for r, v, c in itens)
    html(f'<div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:14px">{corpo}</div>')


def grafico_rounds(valores, venceu):
    teto = max([abs(v) for v in valores] + [1])
    colunas = ""
    for n, (v, w) in enumerate(zip(valores, venceu), 1):
        h = 110 * abs(v) / teto
        c = VERDE if v > 0 else VERMELHO
        cima = f'<div style="height:{h:.0f}px;width:100%;background:{c}55;border-top:2px solid {c}"></div>' if v > 0 else ""
        baixo = f'<div style="height:{h:.0f}px;width:100%;background:{c}55;border-bottom:2px solid {c}"></div>' if v < 0 else ""
        colunas += (f'<div style="flex:1;min-width:18px;text-align:center" title="Round {n}: {v:+.2f}">'
                    f'<div style="height:115px;display:flex;align-items:flex-end;border-bottom:1px solid #8b8797">{cima}</div>'
                    f'<div style="height:115px">{baixo}</div>'
                    f'<b style="color:{VERDE if w else VERMELHO}">{n}</b></div>')
    html(f'<div class="cx"><h4>Impacto por round</h4><div style="display:flex;gap:6px;overflow-x:auto">{colunas}</div>'
         f'<div class="rot" style="margin-top:10px">Número verde: round vencido · vermelho: perdido</div></div>')


def tabela_util(titulo, destaque, linhas):
    colunas = (("Flashes", "flashes"), ("Cegou", "cegados"), ("Seg. cego", "tempo_cego"),
               ("Cegou aliado", "aliados_cegados"), ("Assist. flash", "assist_flash"), ("Smokes", "smokes"),
               ("HEs", "hes"), ("Dano HE", "dano_he"), ("Molotovs", "molotovs"), ("Dano fogo", "dano_fogo"),
               ("Sobraram", "perdidas"))
    tabela_times(titulo, destaque, [(c, k, "{}", None, False) for c, k in colunas], linhas, {})


def barras(serie):
    maior = max(serie.max(), 1)
    ic = replay.icones()

    def rotulo(n):
        k = chave_arma(n)
        if k not in ic:
            return escape(str(n))
        return f'<img src="{ic[k]}" title="{escape(str(n))}" style="height:24px;max-width:110px;filter:brightness(0) invert(1)">'
    html('<div class="cx"><h4>Kills por arma</h4>' + "".join(
        f'<div style="display:flex;gap:10px;align-items:center;margin:8px 0"><span style="width:130px">{rotulo(n)}</span>'
        f'<div style="flex:1;background:#25222d;border-radius:6px"><div style="width:{100 * v / maior}%;height:14px;'
        f'background:{LARANJA};border-radius:6px"></div></div><b style="width:30px">{v}</b></div>'
        for n, v in serie.items()) + "</div>")


def confronto(a, b, da, db):
    def barra(rotulo, x, y):
        total = (x + y) or 1
        return (f'<div style="display:flex;align-items:center;gap:12px;margin:10px 0">'
                f'<b style="width:60px;text-align:right;color:{LARANJA};font-size:22px">{x}</b><div style="flex:1">'
                f'<div class="rot" style="text-align:center">{rotulo}</div>'
                f'<div style="display:flex;height:8px;border-radius:4px;overflow:hidden;background:#25222d">'
                f'<div style="width:{100 * x / total}%;background:{LARANJA}"></div>'
                f'<div style="width:{100 * y / total}%;background:{AZUL}"></div></div></div>'
                f'<b style="width:60px;color:{AZUL};font-size:22px">{y}</b></div>')
    html(f'<div class="cx"><div style="display:flex;justify-content:space-between;font-size:18px;font-weight:800">'
         f'<span style="color:{LARANJA}">{escape(a)}</span><span style="color:{AZUL}">{escape(b)}</span></div>'
         f'{barra("Kills", da["kills"], db["kills"])}{barra("Dano", da["dano"], db["dano"])}'
         f'{barra("Headshots", da["hs"], db["hs"])}</div>')


# nomes usados na demo -> arquivo da silhueta
DEMO = {"m4a1": "m4a4", "m4a1_silencer": "m4a1s", "usp_silencer": "usp-s", "galilar": "galil", "ssg08": "scout",
        "scar20": "scar", "mp5sd": "mp5", "elite": "duals", "cz75a": "cz75", "m249": "para", "hegrenade": "he",
        "flashbang": "flash", "smokegrenade": "smoke", "inferno": "molotov", "incgrenade": "incendiary"}


def chave_arma(nome):
    n = str(nome).replace("weapon_", "")
    return "knife" if "knife" in n or "bayonet" in n else DEMO.get(n, n)
