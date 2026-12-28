import io, json, os, sqlite3, subprocess, sys, time
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
import streamlit.components.v1 as components
import analise
import placar
import avancado
import replay
import ui
import partidas
import radar

# muda quando o código de análise muda, para não reaproveitar cálculo antigo
VERSAO = max(Path(__file__).with_name(n).stat().st_mtime for n in ("analise.py", "placar.py", "avancado.py"))
PASTA = r"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays"
BANCO = Path(__file__).with_name("historico.db")

st.set_page_config(page_title="Analisador CS2", layout="wide", initial_sidebar_state=220)
st.html(ui.ESTILO)


@st.cache_data(show_spinner="Lendo a demo...", persist="disk")
def ler(caminho, mtime, versao):
    return analise.carregar(caminho)


@st.cache_data(show_spinner=False, persist="disk")
def c_escalar(chave, _inicios):
    return placar.escalar(chave[0], _inicios)


@st.cache_data(show_spinner=False)
def c_stats(chave, eu, _dados, _jogou):
    return analise.estatisticas(eu, *_dados, jogou=_jogou)


@st.cache_data(show_spinner="Montando o placar...", persist="disk")
def c_linhas(chave, _nomes, _times, _dados, _presentes):
    detalhes = analise.detalhar(_dados[0], _dados[1], _dados[2])
    linhas = []
    for sid, nome in _nomes.items():
        x = analise.estatisticas(sid, *_dados, jogou=_presentes[sid])[0]
        kills = [detalhes[(sid, n)]["k"] for n in _presentes[sid] if (sid, n) in detalhes]
        x.update(sid=sid, nome=nome, time=_times[sid], rating=placar.rating2(x),
                 saldo=x["kills"] - x["mortes"], **{f"m{i}": sum(k == i for k in kills) for i in (2, 3, 4, 5)})
        linhas.append(x)
    return linhas, detalhes


@st.cache_data(show_spinner="Calculando métricas...", persist="disk")
def c_avancado(chave, eu, _args):
    return avancado.analisar(chave[0], eu, *_args)


@st.cache_data(show_spinner="Carregando o round...")
def c_replay(chave, inicio, proximo):
    return replay.dados(chave[0], inicio, proximo)


@st.cache_data(show_spinner="Lendo as granadas...", persist="disk")
def c_granadas(chave):
    return replay.granadas(chave[0])


@st.cache_data(show_spinner="Analisando utilitárias...", persist="disk")
def c_util(chave, _nomes, _dados):
    inicios, mortes, dano, cegos, tiros = _dados
    perdidas = analise.granadas_na_morte(chave[0], mortes)
    return analise.utilitarias(list(_nomes), inicios, mortes, dano, cegos, tiros, perdidas), perdidas


@st.cache_data(show_spinner=False)
def c_radar(chave, eu, modo, mapa, _kills, _deaths):
    k = _kills if modo != "Onde morri" else _kills.iloc[0:0]
    d = _deaths if modo != "Onde matei" else _deaths.iloc[0:0]
    fig = radar.desenhar(mapa, k, d)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), dpi=110)
    plt.close(fig)
    return buf.getvalue()


JANELA = ("import sys,tkinter as tk\nfrom tkinter import filedialog as f\n"
          "r=tk.Tk();r.withdraw();r.attributes('-topmost',True)\n"
          "sys.stdout.buffer.write(f.askopenfilename(filetypes=[('Demo CS2','*.dem')]).encode('utf-8'))")

CONFIG = Path(__file__).with_name("pasta_demos.txt")


def pasta_salva():
    try:
        return CONFIG.read_text(encoding="utf-8").strip() or PASTA
    except OSError:
        return PASTA


if "pasta" not in st.session_state:
    st.session_state["pasta"] = pasta_salva()

with st.sidebar:
    st.markdown("## 🎯 Analisador CS2")
    if st.button("📂 Procurar demo...", use_container_width=True):
        saida = subprocess.run([sys.executable, "-c", JANELA], capture_output=True).stdout.decode("utf-8")
        if saida:
            st.session_state["arquivo"] = saida
            st.session_state["pasta"] = str(Path(saida).parent)
    texto = st.text_input("Pasta das demos", key="pasta").strip().strip('"')
    pasta = Path(texto)
    if texto and pasta.is_dir():
        if texto != pasta_salva():
            CONFIG.write_text(texto, encoding="utf-8")
    else:
        st.warning("Pasta não encontrada.")
    demos = sorted(pasta.glob("*.dem"), key=os.path.getmtime, reverse=True) if pasta.is_dir() else []
    escolhido = st.session_state.get("arquivo")
    if escolhido and Path(escolhido).is_file():
        demos = [Path(escolhido)] + [x for x in demos if x != Path(escolhido)]
    if not demos:
        st.info("Clique em Procurar demo para começar.")
        st.stop()
    # lista de partidas com mapa, placar e K/A/D
    try:
        eu_lista = json.loads(Path(__file__).with_name("jogador_padrao.json").read_text())["id"]
    except Exception:
        eu_lista = None
    resumos = partidas.carregar()
    faltam = [d for d in demos if partidas.chave(d) not in resumos]
    ler_agora = [d for d in demos[:8] if d in faltam]
    if len(faltam) > len(ler_agora) and st.button(f"Ler dados das {len(faltam)} partidas sem resumo",
                                                  use_container_width=True):
        ler_agora = faltam
    if ler_agora:
        barra = st.progress(0.0, "Lendo partidas (só na primeira vez)...")
        for i, d in enumerate(ler_agora, 1):
            resumos[partidas.chave(d)] = partidas.resumir(d)
            partidas.salvar(resumos)
            barra.progress(i / len(ler_agora), f"Lendo partidas {i}/{len(ler_agora)}...")
        barra.empty()
    rotulos = {d: partidas.rotulo(d, resumos.get(partidas.chave(d)), eu_lista) for d in demos}
    with st.container(height=330, border=False):
        demo = st.radio("Partida", demos, format_func=lambda d: rotulos[d][0],
                        captions=[rotulos[d][1] for d in demos], key=f"partida-{escolhido}")
    if eu_lista is None:
        st.caption("Defina seu jogador padrão para ver vitória ou derrota na lista.")

try:
    mapa, inicios, mortes, dano, cegos, tiros = ler(str(demo), demo.stat().st_mtime, VERSAO)
    chave = (str(demo), demo.stat().st_mtime, VERSAO)
    nomes, times, pontos, lados, vencedores, presentes = c_escalar(chave, inicios)
    ordem = sorted(nomes, key=lambda i: nomes[i].lower())
    dados = (inicios, mortes, dano, cegos, tiros)
    linhas, detalhes = c_linhas(chave, nomes, times, dados, presentes)
    util, perdidas = c_util(chave, nomes, dados)
except Exception as erro:
    st.error(f"Não consegui analisar a demo: {erro}")
    st.stop()

PREF = Path(__file__).with_name("jogador_padrao.json")
try:
    padrao = json.loads(PREF.read_text())["id"]
except Exception:
    padrao = None
base = padrao if padrao in nomes else ordem[0]

with st.sidebar:
    eu = st.selectbox("Jogador", ordem, index=ordem.index(base), format_func=nomes.get, key=f"jog-{demo.name}")
    if eu == padrao:
        st.caption("⭐ Este é o seu jogador padrão.")
    elif st.button("⭐ Definir como padrão", use_container_width=True):
        PREF.write_text(json.dumps({"id": eu}))
        st.rerun()

meu = times[eu]
m = analise.por_round(mortes, inicios).sort_values("tick")
r, kills, deaths = c_stats(chave, eu, dados, presentes[eu])
eu_linha = next(x for x in linhas if x["sid"] == eu)
rating = eu_linha["rating"]
try:
    x_av = c_avancado(chave, eu, (inicios, mortes, dano, tiros))
except Exception as erro:
    x_av = None
    st.warning(f"Não consegui calcular as métricas avançadas: {erro}")


def lado_de(n):
    """Lado (3 = CT, 2 = TR) do jogador escolhido no round n."""
    return lados[n] if meu == 0 else 5 - lados[n]


VAZIO = {"k": 0, "a": 0, "d": 0, "hs": 0, "dano": 0.0, "abriu": 0, "caiu_primeiro": 0, "trocado": 0}
meus = [detalhes.get((eu, n), VAZIO) for n in range(len(inicios))]
por_lado = {}
for num in (2, 3):
    sel = [x for n, x in enumerate(meus) if n in presentes[eu] and lado_de(n) == num]
    if sel:
        soma = {k: sum(x[k] for x in sel) for k in VAZIO}
        por_lado[num] = placar.rating2({
            "rounds": len(sel), "kills": soma["k"], "mortes": soma["d"], "assist": soma["a"],
            "adr": soma["dano"] / len(sel),
            "kast": 100 * sum(bool(x["k"] or x["a"] or not x["d"] or x["trocado"]) for x in sel) / len(sel)})
resultado = 1 if pontos[meu] > pontos[1 - meu] else 0 if pontos[meu] < pontos[1 - meu] else 0.5

# histórico: guarda esta partida e calcula a média das anteriores
data = time.strftime("%Y-%m-%d %H:%M", time.localtime(demo.stat().st_mtime))
db = sqlite3.connect(BANCO)
with db:
    db.execute("create table if not exists partidas (demo text, jogador text, data text, mapa text,"
               " kd real, adr real, hs real, kast real, primary key (demo, jogador))")
    existentes = {c[1] for c in db.execute("pragma table_info(partidas)")}
    for coluna in ("kills", "rating", "dano_util", "venceu", "rating_tr", "rating_ct"):
        if coluna not in existentes:
            db.execute(f"alter table partidas add column {coluna} real")
    db.execute("insert or replace into partidas (demo,jogador,data,mapa,kd,adr,hs,kast,kills,rating,dano_util,"
               "venceu,rating_tr,rating_ct) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (demo.name, str(eu), data, mapa, r["kd"], r["adr"], r["hs"], r["kast"],
                r["kills"], rating, r["dano_util"], resultado, por_lado.get(2), por_lado.get(3)))
h = pd.read_sql("select demo, data, mapa, rating, kills, kd, adr, hs, kast, dano_util, venceu, rating_tr, rating_ct from partidas"
                " where jogador=? order by data", db, params=(str(eu),))
db.close()
anteriores = h[h["demo"] != demo.name].tail(30)

ui.topo(mapa, pontos, meu, len(inicios), data)
(aba_voce, aba_geral, aba_det, aba_util, aba_duelo, aba_rounds, aba_mapa, aba_replay, aba_evol) = st.tabs(
    ["Sua partida", "Visão geral", "Detalhes", "Utilitárias", "Duelos", "Round a round", "Mapa", "Replay 2D", "Evolução"],
    key="aba", on_change="rerun")

def comandos_jogo(tick):
    """Comandos de console para abrir a demo no CS2 a partir de um tick."""
    partes = demo.resolve().parts
    baixo = [p.lower() for p in partes]
    # o playdemo procura a partir da pasta game/csgo
    posicao = max((i for i, p in enumerate(baixo) if p == "csgo" and i and baixo[i - 1] == "game"), default=None)
    if posicao is None:
        st.warning("Para abrir no jogo, copie esta demo para a pasta csgo\\replays do CS2.")
        caminho = f"replays/{demo.stem}"
    else:
        caminho = "/".join(partes[posicao + 1:])[:-len(demo.suffix)]
    st.caption("1. No console do CS2, cole e aguarde a demo carregar:")
    st.code(f'playdemo "{caminho}"', language=None)
    st.caption("2. Depois, cole para pular até o lance:")
    st.code(f"demo_gototick {max(0, int(tick))}; demoui", language=None)


def lance(chave_botao, n, seg, texto):
    col_texto, col_2d, col_jogo = st.columns([4, 1, 1], vertical_alignment="center")
    col_texto.markdown(f"**Round {n + 1}** · {int(seg // 60)}:{int(seg % 60):02d} — {texto}")
    col_2d.button("▶ Replay 2D", key=chave_botao, on_click=ir_para, args=(n, seg),
                  use_container_width=True, disabled=mapa not in radar.MAPAS)
    with col_jogo.popover("🎮 No jogo", use_container_width=True):
        comandos_jogo(inicios[n] + (seg - 5) * 64)


def ir_para(n, segundo):
    st.session_state["aba"] = "Replay 2D"
    st.session_state[f"round-{demo.name}"] = n
    st.session_state["pular"] = (demo.name, n, segundo)


with aba_voce:
    esquerda, direita = st.columns(2)
    with esquerda:
        candidatos = []
        for rotulo, k, fmt in (("Rating (aprox.)", "rating", "{:.2f}"), ("ADR", "adr", "{}"), ("KAST", "kast", "{}%"),
                               ("Headshot", "hs", "{}%"), ("K/D", "kd", "{}"), ("Kills", "kills", "{}"),
                               ("Assistências", "assist", "{}"), ("Trocas feitas", "trocas_feitas", "{}"),
                               ("Aberturas ganhas", "abertura_ganha", "{}"), ("Dano de utilitária", "dano_util", "{}"),
                               ("Inimigos cegados", "inimigos_cegados", "{}")):
            valores = [x[k] for x in linhas]
            v, maior = eu_linha[k], max(valores)
            if v <= 0 or maior <= 0:
                continue
            posicao = sum(o <= v for o in valores) / len(valores)
            do_time = max(x[k] for x in linhas if x["time"] == meu)
            selo = "MELHOR DA PARTIDA" if v == maior else "MELHOR DO TIME" if v == do_time else ""
            candidatos.append((posicao, v / maior, (rotulo, fmt.format(v), v / maior,
                                                    sum(valores) / len(valores) / maior, selo)))
        candidatos.sort(key=lambda c: c[:2], reverse=True)
        ui.destaques(nomes[eu], [c[2] for c in candidatos[:5]])
    with direita:
        def media(col):
            v = anteriores[col].mean()
            return None if pd.isna(v) else float(v)
        ui.comparativo([("Rating (aprox.)", rating, media("rating"), 2, ""), ("Kills", r["kills"], media("kills"), 0, ""),
                        ("K/D", r["kd"], media("kd"), 2, ""), ("ADR", r["adr"], media("adr"), 0, ""),
                        ("KAST", r["kast"], media("kast"), 0, "%"), ("Headshot", r["hs"], media("hs"), 0, "%"),
                        ("Dano de utilitária", r["dano_util"], media("dano_util"), 0, "")], len(anteriores))
    st.markdown("#### O que melhorar")
    for dica in analise.dicas(r):
        st.info(dica)
    multi = sorted((n for n in range(len(inicios)) if meus[n]["k"] >= 2), key=lambda n: -meus[n]["k"])
    if multi:
        st.markdown("#### Seus highlights")
        for n in multi:
            primeira = m[(m["round"] == n) & (m["attacker_steamid"] == eu)
                         & (m["attacker_team_num"] != m["user_team_num"])]["tick"].min()
            titulo = "ACE (5 kills)" if meus[n]["k"] >= 5 else f"{meus[n]['k']} kills no round"
            lance(f"hl-{demo.name}-{eu}-{n}", n, (primeira - inicios[n]) / 64, titulo)
    lances = analise.momentos(eu, inicios, mortes, cegos, detalhes, perdidas)
    if lances:
        st.markdown("#### Lances para rever")
        for i, (n, seg, texto) in enumerate(lances):
            lance(f"lance-{demo.name}-{eu}-{i}", n, seg, texto)

maximos = {k: max(x[k] for x in linhas) for k in ("rating", "kd", "adr", "kast", "dano_util")}


def placar_times(colunas, ordenar):
    for t, destaque in ((meu, ui.LARANJA), (1 - meu, ui.AZUL)):
        titulo = ("Seu time" if t == meu else "Adversários") + f" · {pontos[t]}"
        do_time = sorted((dict(x, eu=x["sid"] == eu) for x in linhas if x["time"] == t), key=lambda x: -x[ordenar])
        with st.container(border=True):
            ui.tabela_times(titulo, destaque, colunas, do_time, maximos)


with aba_geral:
    ui.podio([(x["nome"], x["rating"]) for x in sorted(linhas, key=lambda x: -x["rating"])[:3]])
    placar_times([("Rating", "rating", "{:.2f}", (1.1, .9), True), ("K/D", "kd", "{:.2f}", (1.1, .9), True),
                  ("ADR", "adr", "{:.0f}", (80, 65), True), ("KAST", "kast", "{:.0f}%", (72, 65), True),
                  ("Dano util.", "dano_util", "{}", None, True)], "rating")
    st.caption("Rating: aproximação do HLTV 2.0 feita pela comunidade, não é o número oficial.")

with aba_det:
    placar_times([("Kills", "kills", "{}", None, False), ("Assist.", "assist", "{}", None, False),
                  ("Mortes", "mortes", "{}", None, False), ("+/-", "saldo", "{:+d}", (1, 0), False),
                  ("HS", "hs", "{:.0f}%", None, False), ("2K", "m2", "{}", None, False), ("3K", "m3", "{}", None, False),
                  ("4K", "m4", "{}", None, False), ("5K", "m5", "{}", None, False),
                  ("1ª kill", "abertura_ganha", "{}", None, False),
                  ("1ª morte", "abertura_perdida", "{}", None, False),
                  ("Trocas", "trocas_feitas", "{}", None, False), ("Cegados", "inimigos_cegados", "{}", None, False),
                  ("Gran.", "granadas", "{}", None, False)], "kills")
    if x_av:
        st.markdown(f"#### Mira de {nomes[eu]}")
        ui.cartoes([("1º tiro de rifle parado", "–" if x_av["parado"] is None else f"{x_av['parado']}%",
                     ui.cor(x_av["parado"] or 0, 75, 55)),
                    ("Ajuste de mira (aprox.)", "–" if x_av["angulo"] is None else f"{x_av['angulo']}°", "#fff"),
                    ("Rajadas medidas", x_av["tiros"], "#fff")])
        st.caption("Ajuste de mira: ângulo até o inimigo 0,5 s antes do seu primeiro dano nele; quanto menor, melhor.")
    if len(kills):
        ui.barras(kills["weapon"].value_counts())

with aba_util:
    for tm, destaque in ((meu, ui.LARANJA), (1 - meu, ui.AZUL)):
        do_time = [dict(util[s], nome=nomes[s], eu=s == eu) for s in nomes if times[s] == tm]
        do_time.sort(key=lambda x: -(x["dano_he"] + x["dano_fogo"] + 10 * x["cegados"]))
        with st.container(border=True):
            ui.tabela_util("Seu time" if tm == meu else "Adversários", destaque, do_time)
    st.caption("Cegou: inimigos cegos por mais de 1 s. Seg. cego: tempo somado em inimigos. "
               "Sobraram: granadas no inventário na hora da morte.")

with aba_duelo:
    rivais = [s for s in ordem if times[s] != meu]
    if rivais:
        rival = st.selectbox("Adversário", rivais, format_func=nomes.get, key=f"rival-{demo.name}-{eu}")
        da, db_ = analise.duelo(eu, rival, inicios, mortes, dano)
        ui.confronto(nomes[eu], nomes[rival], da, db_)
        for col, quem, d in zip(st.columns(2), (nomes[eu], nomes[rival]), (da, db_)):
            col.markdown(f"**Armas de {quem} neste duelo**")
            with col:
                if d["armas"]:
                    ui.barras(pd.Series(d["armas"]))
                else:
                    st.caption("Nenhuma kill.")

with aba_rounds:
    cartoes_lado = [("Rating (aprox.)", rating, ui.cor(rating, 1.1, .9))]
    for num, nome_lado in ((2, "TR"), (3, "CT")):
        if num in por_lado:
            cartoes_lado.append((f"Rating {nome_lado}", por_lado[num], ui.cor(por_lado[num], 1.1, .9)))
    ui.cartoes(cartoes_lado)
    ui.grafico_rounds([analise.impacto(x) for x in meus],
                      [vencedores.get(n) == lado_de(n) for n in range(len(inicios))])
    st.caption("Impacto é uma conta própria deste app: kills, assistências, dano e abertura somam; morrer desconta, "
               "e menos se a morte for trocada.")
    if x_av:
        if not x_av["rounds"].empty:
            st.markdown("#### Economia")
            resumo_compra = x_av["rounds"].groupby("Compra").agg(
                Rounds=("Round", "count"), Vitórias=("Venceu", lambda v: int((v == "✅").sum())),
                Kills=("Kills", "sum"))
            ui.tabela(resumo_compra.reset_index())
            ui.tabela(x_av["rounds"])
        if not x_av["clutches"].empty:
            st.markdown("#### Clutches")
            ui.tabela(x_av["clutches"])

with aba_mapa:
    if not aba_mapa.open:
        pass
    elif mapa in radar.MAPAS:
        st.info("Onde o jogador estava quando matou (bolinha verde) e quando morreu (X vermelho). "
                "Muitos X no mesmo lugar indicam uma posição ou um peek para rever.")
        modo = st.radio("Mostrar", ["Tudo", "Onde matei", "Onde morri"], horizontal=True)
        st.columns([1, 3, 1])[1].image(c_radar(chave, eu, modo, mapa, kills, deaths))
    else:
        st.info("Sem radar para este mapa.")

with aba_replay:
    if not aba_replay.open:
        pass
    elif mapa not in radar.MAPAS:
        st.info("Sem radar para este mapa.")
    else:
        if st.session_state.get(f"round-{demo.name}") is None:
            st.session_state[f"round-{demo.name}"] = 0
        with st.container(key="rounds"):
            n = st.segmented_control(
                "Round (laranja: TR venceu · azul: CT venceu)", range(len(inicios)),
                key=f"round-{demo.name}", width="stretch",
                format_func=lambda i: {3: ":blue", 2: ":orange"}.get(vencedores.get(i), ":gray") + f"[{i + 1}]") or 0
        quadros, efeitos, fim, disparos = c_replay(chave, inicios[n], inicios[n + 1] if n + 1 < len(inicios) else None)
        feed = [[(l["tick"] - inicios[n]) / 64, nomes.get(str(l["attacker_steamid"]), "Mundo"), ui.chave_arma(l["weapon"]),
                 nomes.get(str(l["user_steamid"]), "?"), bool(l["headshot"]), str(l["attacker_steamid"]),
                 str(l["user_steamid"]), str(l["assister_steamid"])]
                for l in m[(m["round"] == n) & (m["tick"] <= fim)].to_dict("records")]
        antes = {s: [sum(detalhes.get((s, i), {}).get(k, 0) for i in range(n)) for k in ("k", "a", "d")]
                 for s in nomes}
        voos = replay.trajetos(c_granadas(chave), inicios[n], fim)
        pular = st.session_state.get("pular")
        comecar = max(0, pular[2] - 4) if pular and pular[:2] == (demo.name, n) else 0
        pagina = replay.html(mapa, eu, quadros, efeitos, feed, disparos, antes, voos, comecar)
        if hasattr(st, "iframe"):
            st.iframe(pagina, height=1000)
        else:
            components.html(pagina, height=1000, scrolling=True)

with aba_evol:
    st.markdown(f"#### Evolução de {nomes[eu]}")
    if len(h) < 2:
        st.info("A evolução aparece depois de analisar pelo menos 2 partidas com o mesmo jogador. "
                "Abra outra demo na barra lateral.")
    else:
        h["partida"] = [f"{i + 1}. {nome.replace('de_', '')}" for i, nome in enumerate(h["mapa"])]
        for col, (campo, titulo) in zip(st.columns(2) + st.columns(2),
                                        (("adr", "ADR"), ("kd", "K/D"), ("kast", "KAST %"), ("hs", "HS %"))):
            col.markdown(f"**{titulo}**")
            col.line_chart(h, x="partida", y=campo, height=220, color="#ff7a45")
    if len(h):
        def media(serie, casas=2):
            v = pd.to_numeric(serie, errors="coerce").mean()
            return "–" if pd.isna(v) else f"{v:.{casas}f}"
        por_mapa = []
        for nome_mapa, g in h.groupby("mapa"):
            vitorias = pd.to_numeric(g["venceu"], errors="coerce")
            por_mapa.append({"Mapa": nome_mapa.replace("de_", "").title(), "Partidas": len(g),
                             "Vitórias": "–" if vitorias.isna().all() else f"{100 * (vitorias == 1).sum() / vitorias.count():.0f}%",
                             "Rating": media(g["rating"]), "Rating TR": media(g["rating_tr"]),
                             "Rating CT": media(g["rating_ct"]), "ADR": media(g["adr"], 0), "KAST": media(g["kast"], 0)})
        st.markdown("#### Por mapa e lado")
        ui.tabela(pd.DataFrame(por_mapa))
        st.caption("Vitórias e rating por lado só aparecem para partidas abertas a partir desta versão.")
        st.markdown("#### Partidas")
        ui.tabela(h[["data", "mapa", "kd", "adr", "hs", "kast"]])
