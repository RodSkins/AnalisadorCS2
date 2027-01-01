"""Gravação automática do treino: dois arquivos de configuração que o CS2 executa ao abrir o 5e_aimhub."""
from pathlib import Path

MARCA = "// Analisador CS2:"  # primeira linha dos nossos; sem ela, o arquivo é do jogador e não se mexe
# O cfg com o nome do mapa roda durante o carregamento, cedo demais: quando o round começa, o mapa reinicia tudo e derruba
# a gravação. Ao entrar o jogador, o script do 5e_aimhub dispara "mp_weapons_allow_heavyassaultsuit", que não existe no CS2:
# com o alias, é esse disparo que começa a gravação.
ARQUIVOS = {
    "maps/5e_aimhub.cfg": f"""{MARCA} prepara a gravacao automatica do treino. Para desligar, use a tela Treino do aplicativo.
tv_autorecord 0
tv_enable_dynamic 1
tv_enable 0
alias mp_weapons_allow_heavyassaultsuit "exec_async analisador_treino; echo"
""",
    "analisador_treino.cfg": f"""{MARCA} grava o treino. As esperas sao em milissegundos.
sleep 5000
tv_delay 0
tv_enable_dynamic 1
tv_enable 1
sleep 2000
tv_record treino_auto
say "[Analisador] Gravando o treino"
""",
}


def pasta_cfg(demos):
    """Pasta de configurações do CS2 dono da pasta das demos. None se ela não for a `replays` de um CS2: a gravação não seria achada."""
    cfg = Path(demos).parent / "cfg"
    return cfg if Path(demos).name.lower() == "replays" and cfg.is_dir() else None


def _nosso(arq):
    """None se o arquivo não existe."""
    try:
        return arq.read_text(encoding="utf-8", errors="replace").startswith(MARCA)
    except FileNotFoundError:
        return None


def ligado(cfg):
    return all(_nosso(cfg / nome) for nome in ARQUIVOS)


def ligar(cfg):
    for nome in ARQUIVOS:
        if _nosso(cfg / nome) is False:
            raise ValueError(f"Você já tem um arquivo cfg/{nome} no CS2, e o app não mexe nele. Renomeie esse arquivo e tente de novo.")
    for nome, texto in ARQUIVOS.items():
        (cfg / nome).parent.mkdir(exist_ok=True)
        (cfg / nome).write_text(texto, encoding="utf-8")


def desligar(cfg):
    for nome in ARQUIVOS:
        if _nosso(cfg / nome):
            (cfg / nome).unlink()
