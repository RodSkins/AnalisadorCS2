"""Gravação automática do treino: arquivos de configuração que o CS2 executa no 5e_aimhub, e o aviso no chat se ela parar."""
import os
from pathlib import Path

MARCA = "// Analisador CS2:"  # primeira linha dos nossos; sem ela, o arquivo é do jogador e não se mexe
# O cfg com o nome do mapa roda durante o carregamento, cedo demais: quando o round começa, o mapa reinicia tudo e derruba
# a gravação. Ao entrar o jogador, o script do 5e_aimhub dispara "mp_weapons_allow_heavyassaultsuit", que não existe no CS2:
# com o alias, é esse disparo que começa a gravação.
# O app não consegue mandar comandos ao CS2. Por isso, enquanto grava, o próprio jogo relê AVISO a cada 10 s, e o app troca o que
# está escrito nele. Por padrão ele encerra essas releituras: sem o app aberto, elas param na primeira.
AVISO = "analisador_aviso.cfg"
PARAR = f'{MARCA} nada a avisar.\nalias analisador_segue "echo"\n'
SEGUIR = f"{MARCA} gravando, tudo certo.\n"
PAROU = f'{MARCA} a gravacao parou.\nsay "[Analisador] A gravacao PAROU. Saia do mapa e abra de novo."\nalias analisador_segue "echo"\n'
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
alias analisador_segue "exec_async analisador_vigia"
analisador_segue
""",
    "analisador_vigia.cfg": f"""{MARCA} de 10 em 10 segundos, ve se o aplicativo tem um aviso.
sleep 10000
exec analisador_aviso
analisador_segue
""",
    AVISO: PARAR,
}
SEM_CRESCER = 40  # segundos: o jogo grava aos blocos, e uma pausa curta é normal


def em_uso(arq):
    """O CS2 ainda está com o arquivo aberto? O Windows não deixa renomear um arquivo aberto, nem para o mesmo nome."""
    try:
        os.rename(arq, arq)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


class Vigia:
    """Acompanha o arquivo que está sendo gravado e escreve em AVISO o que o jogo deve fazer."""
    def __init__(self):
        self.tamanho, self.mudou, self.escrito = None, 0, None

    def olhar(self, cfg, gravando, agora):
        """`gravando`: arquivos em que a gravação pode estar. Devolve o texto que ficou em AVISO."""
        aberto = next((a for a in gravando if em_uso(a)), None)
        if not aberto:
            self.tamanho, texto = None, PARAR
        else:
            with open(aberto, "rb") as f:  # a pasta mostra o tamanho antigo de um arquivo ainda aberto
                tamanho = f.seek(0, os.SEEK_END)
            if tamanho != self.tamanho:
                self.tamanho, self.mudou = tamanho, agora
            texto = PAROU if agora - self.mudou >= SEM_CRESCER else SEGUIR
        if texto != self.escrito and _nosso(cfg / AVISO) is not False:
            (cfg / AVISO).write_text(texto, encoding="utf-8")
            self.escrito = texto
        return texto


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
    return bool(_nosso(cfg / next(iter(ARQUIVOS))))  # só o primeiro: uma versão antiga do app não criava todos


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
