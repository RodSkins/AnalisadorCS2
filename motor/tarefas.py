"""Estado do aplicativo: lista de partidas, fila de análise e busca na Steam."""
import gzip, json, os, re, shutil, sqlite3, subprocess, sys, threading, time, zlib
from pathlib import Path
from motor import DADOS, INSTALADO, RAIZ, gravador, historico, modos, perfil, steam

PASTA_PADRAO = r"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays"
ARQ_PASTA = DADOS / "pasta_demos.txt"
ARQ_JOGADOR = DADOS / "jogador_padrao.json"
ARQ_RESUMOS = DADOS / "resumos.json"
ARQ_OPCOES = DADOS / "opcoes.json"
CACHE = DADOS / "cache"
# escolhas da tela Configurações: (padrão, valores aceitos)
PREFERENCIAS = {"tela": ("inicio", ("inicio", "biblioteca", "raiox", "evolucao", "mapas", "armas", "treino", "skins")), "maximizada": (True, (True, False)),
                "destaque": ("laranja", ("laranja", "roxo", "rosa", "ciano")), "conjunto": (20, (10, 20, 30)), "velocidade": (1, (.5, 1, 2, 4)),
                "modo": ("todas", ("todas", "premier", "competitivo", "braco"))}
GUARDADAS = DADOS / "guardadas"  # análises de demos já apagadas; não podem ser refeitas, então nunca são limpas
PRAZOS = (0, -1, 7, 14, 30, 60, 90, 180)  # dias até apagar uma demo sozinho; 0 = nunca, -1 = assim que for analisada
AUTOMATICAS = 8  # quantas partidas recentes são lidas sem pedir
# gravações de treino: pelo nome dado na tela Treino ou pelo nome do mapa, que o tv_autorecord usa
TREINO = re.compile(r"treino|aimhub|aim_?botz", re.I)
TREINO_AUTO = "treino_auto.dem"  # o CS2 grava sempre com este nome, por cima do anterior
AUTOMATICO = re.compile(r"treino_\d{4}-\d\d-\d\d_\d\dh\d\d\.dem")  # o nome que ela ganha depois
# muda quando o código de análise muda, para não reaproveitar cálculo antigo
VERSAO = format(zlib.crc32(b"".join((RAIZ / "motor" / f"{n}.py").read_bytes() for n in
                                    ("analise", "avancado", "demo", "mapas", "mecanica", "placar", "replay"))), "08x")


def _ler_json(arq, padrao):
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def _gravar(arq, texto):
    parte = arq.with_name(arq.name + ".parte")
    parte.write_text(texto, encoding="utf-8")
    os.replace(parte, arq)


class Tarefas:
    def __init__(self):
        self.trava = threading.RLock()
        self.acordar = threading.Condition(self.trava)
        if not ARQ_JOGADOR.exists() and (conta := perfil.conta()):  # primeiro uso: o dono da Steam deste computador
            self.definir_jogador(conta)
        self.pasta = self._pasta_salva()
        self.avulsa = None  # demo escolhida fora da pasta
        self.resumos = _ler_json(ARQ_RESUMOS, {})
        self.opcoes = _ler_json(ARQ_OPCOES, {"buscar_ao_abrir": False})
        self.fila, self.lendo, self.erros = [], None, {}
        self.pedidas, self.esperando_jogo = set(), False
        self.processo, self.fechando = None, False
        self.treinos_lidos, self.descartados = 0, []
        try:
            if self.gravacao_automatica():
                self.gravar_sozinho(True)  # os arquivos podem ser de uma versão anterior do app
        except OSError:
            pass
        self.steam = {"ativa": False, "texto": "", "erro": False, "progresso": None}
        for velha in CACHE.glob("*"):  # análises feitas por versões anteriores do código
            if velha.name != VERSAO:
                shutil.rmtree(velha, ignore_errors=True)
        threading.Thread(target=self._trabalhar, daemon=True).start()
        threading.Thread(target=self._vigiar, daemon=True).start()
        self.apagar_antigas()
        self.enfileirar(self.demos()[:AUTOMATICAS])
        if self.opcoes.get("buscar_ao_abrir"):
            self.buscar_na_steam()

    # ---- partidas

    @staticmethod
    def _pasta_salva():
        try:
            salva = ARQ_PASTA.read_text(encoding="utf-8").strip()
        except OSError:
            salva = ""
        if salva:
            return salva
        achada = perfil.pasta_das_demos()
        if not achada:
            return PASTA_PADRAO
        try:
            achada.mkdir(exist_ok=True)  # o CS2 só cria a pasta quando a primeira demo é baixada
        except OSError:
            pass
        return str(achada)

    def demos(self):
        """[(caminho, stat)] da mais nova para a mais antiga; a escolhida à mão vem primeiro."""
        achadas = []
        for d in ([self.avulsa] if self.avulsa else []) + [d for d in Path(self.pasta).glob("*.dem") if not TREINO.search(d.name)]:
            try:
                achadas.append((d, d.stat()))
            except OSError:
                pass  # apagada entre a listagem e a consulta
        achadas = list(dict(achadas).items())
        return sorted(achadas, key=lambda x: (x[0] != self.avulsa, -historico.jogada_em(x[0].name, x[1].st_mtime)))

    def treinos(self):
        """Gravações de treino na pasta das demos e, como o tv_record grava em csgo/, também na de cima."""
        pasta = Path(self.pasta)
        achadas = []
        for onde in [pasta, *([pasta.parent] if pasta.name.lower() == "replays" else [])]:
            self._guardar_automatico(onde / TREINO_AUTO)
            for d in onde.glob("*.dem"):
                try:
                    # mexida há menos de 30 s: pode ainda estar gravando
                    if TREINO.search(d.name) and d.name != TREINO_AUTO and time.time() - d.stat().st_mtime > 30:
                        achadas.append((d, d.stat()))
                except OSError:
                    pass
        return achadas

    def gravacao_automatica(self):
        """None quando a pasta das demos não é a do CS2."""
        cfg = gravador.pasta_cfg(self.pasta)
        return cfg and gravador.ligado(cfg)

    def gravar_sozinho(self, valor):
        cfg = gravador.pasta_cfg(self.pasta)
        if not cfg:
            raise ValueError("Não achei a pasta do CS2. Escolha a pasta replays do jogo na tela Configurações.")
        (gravador.ligar if valor else gravador.desligar)(cfg)

    def _vigiar(self):
        """Avisa no chat do CS2 quando a gravação automática para no meio do treino."""
        vigia = gravador.Vigia()
        while True:
            time.sleep(4)
            try:
                if self.gravacao_automatica():
                    pasta = Path(self.pasta)
                    vigia.olhar(gravador.pasta_cfg(pasta), [pasta.parent / TREINO_AUTO, pasta / TREINO_AUTO], time.time())
            except OSError:
                pass  # o jogo ou o antivírus está com um dos arquivos: tenta de novo em 4 s

    @staticmethod
    def _guardar_automatico(arq):
        """Dá um nome com data à gravação automática que terminou, para a próxima não gravar por cima."""
        try:
            fim = arq.stat().st_mtime
            if time.time() - fim > 30:
                novo = arq.with_name(time.strftime("treino_%Y-%m-%d_%Hh%M.dem", time.localtime(fim)))
                if not novo.exists():
                    arq.rename(novo)
        except OSError:
            pass  # não há gravação automática, ou o jogo ainda está com ela aberta

    def achar(self, caminho):
        """Só abre o que está na lista: o pedido vem da página."""
        return next((x for x in self.demos() if str(x[0]) == caminho), None)

    @staticmethod
    def cache_de(demo, info):
        ident = zlib.crc32(f"{demo}|{info.st_mtime_ns}|{info.st_size}".encode())
        return CACHE / VERSAO / f"{demo.stem}-{ident:08x}"

    @staticmethod
    def _chave(demo, info):
        return f"{demo}|{info.st_mtime}|{info.st_size}|2"

    def situacao(self, demo, info):
        if any((self.cache_de(demo, info) / n).exists() for n in ("partida.json.gz", "treino_8.json.gz")):
            return "pronta"
        chave = self._chave(demo, info)
        return ("lendo" if self.lendo == chave else "fila" if any(self._chave(*x) == chave for x in self.fila)
                else "erro" if chave in self.erros else "nova")

    def estado(self):
        jogador = self.jogador()
        if jogador:
            perfil.anotar_treino(jogador)
            self.enfileirar(self.treinos())
        with self.trava:
            treinos = {self._chave(*x): x[0].name for x in self.treinos()}
            partidas = []
            for d, info in self.demos():
                chave = self._chave(d, info)
                partidas.append({"id": str(d), "nome": d.stem, "data": historico.jogada_em(d.name, info.st_mtime), "situacao": self.situacao(d, info),
                                 "resumo": self.resumos.get(chave), "erro": self.erros.get(chave), "tamanho": info.st_size, "guardada": False,
                                 "modo": modos.da_pasta(self.cache_de(d, info))})
            partidas += [{"id": g["id"], "nome": Path(g["nome"]).stem, "data": g["data"], "situacao": "pronta", "resumo": g["resumo"],
                          "erro": None, "tamanho": 0, "guardada": True, "modo": modos.da_pasta(g["pasta"])} for g in self.guardadas()]
            partidas.sort(key=lambda m: (m["id"] != str(self.avulsa), -m["data"]))
            return {"pasta": self.pasta, "pasta_ok": Path(self.pasta).is_dir(), "partidas": partidas,
                    "jogador_padrao": self.jogador(), "steam": dict(self.steam),
                    "treino": {"lendo": sum(self._chave(*x) in treinos for x in self.fila) + (self.lendo in treinos),
                               "feitos": self.treinos_lidos, "automatica": self.gravacao_automatica(), "descartados": self.descartados,
                               "erros": [[n, self.erros[k]] for k, n in treinos.items() if k in self.erros],
                               "arquivos": [{"id": str(d), "nome": d.stem, "data": i.st_mtime, "tamanho": i.st_size} for d, i in self.treinos()]},
                    "esperando_jogo": self.esperando_jogo, "apagar_dias": self.opcoes.get("apagar_dias", 0),
                    "buscar_ao_abrir": bool(self.opcoes.get("buscar_ao_abrir")), "preferencias": self.preferencias()}

    @staticmethod
    def jogador():
        return _ler_json(ARQ_JOGADOR, {}).get("id")

    def analises(self):
        """[(id da partida, data, pasta da análise)] das prontas, da mais nova para a mais antiga."""
        lista = [(str(d), historico.jogada_em(d.name, i.st_mtime), self.cache_de(d, i)) for d, i in self.demos()]
        lista += [(g["id"], g["data"], g["pasta"]) for g in self.guardadas()]
        return [x for x in sorted(lista, key=lambda x: -x[1]) if (x[2] / "partida.json.gz").exists()]

    def do_modo(self):
        """As análises que entram nas contas gerais, pelo modo que o jogador escolheu."""
        return modos.filtrar(self.analises(), self.preferencias()["modo"])

    # ---- espaço em disco: a demo pode ser apagada e a análise dela continua

    def guardadas(self):
        """Partidas cuja demo foi apagada. Se o arquivo voltar para a pasta, vale o arquivo."""
        na_pasta = {d.name for d, _ in self.demos()}
        lista = []
        for arq in GUARDADAS.glob("*/guardada.json"):
            g = _ler_json(arq, None)
            if g and g["nome"] not in na_pasta:
                lista.append({**g, "data": historico.jogada_em(g["nome"], g["data"]), "id": f"guardada/{g['nome']}", "pasta": arq.parent})
        return lista

    def partida(self, ident):
        """(nome do arquivo, data, pasta da análise) de uma partida da lista, ou None."""
        achada = self.achar(ident)
        if achada:
            return achada[0].name, historico.jogada_em(achada[0].name, achada[1].st_mtime), self.cache_de(*achada)
        return next(((g["nome"], g["data"], g["pasta"]) for g in self.guardadas() if ident in (g["id"], str(Path(self.pasta) / g["nome"]))), None)  # a demo pode ter sido apagada com a partida aberta

    def apagar(self, ident):
        """Apaga a demo e guarda a análise; de uma partida já guardada, apaga a análise."""
        with self.trava:
            guardada = next((g for g in self.guardadas() if g["id"] == ident), None)
            if guardada:
                shutil.rmtree(guardada["pasta"])
                return self._dispensar(guardada["nome"])
            treino = next((x for x in self.treinos() if str(x[0]) == ident), None)  # os números ficam no historico.db
            achada = treino or self.achar(ident)
            if not achada:
                raise OSError("Esta demo não está mais na pasta.")
            demo, info = achada
            chave, cache = self._chave(demo, info), self.cache_de(demo, info)
            if self.lendo == chave:
                raise OSError("Esta demo está sendo lida agora. Espere terminar.")
            if not treino and (cache / "partida.json.gz").exists():
                destino = GUARDADAS / demo.stem
                parte = GUARDADAS / f"{demo.stem}.parte"
                shutil.rmtree(parte, ignore_errors=True)
                shutil.copytree(cache, parte)
                resumo = self.resumos.get(chave) or historico.resumir(json.loads(gzip.decompress((cache / "partida.json.gz").read_bytes())))
                _gravar(parte / "guardada.json", json.dumps({"nome": demo.name, "data": info.st_mtime, "resumo": resumo}))
                shutil.rmtree(destino, ignore_errors=True)
                os.rename(parte, destino)
            demo.unlink()
            demo.with_name(demo.name + ".info").unlink(missing_ok=True)  # criado pelo CS2 junto com a demo
            shutil.rmtree(cache, ignore_errors=True)
            self.fila = [x for x in self.fila if x[0] != demo]
            if self.avulsa == demo:
                self.avulsa = None
            if not treino:
                self._dispensar(demo.name)

    def apagar_treino(self, arquivo=None, sessao=None):
        """Apaga os números de um treino e, se ele foi gravado, a gravação que ainda estiver no disco."""
        jogador = self.jogador()
        if not jogador:
            raise OSError("Defina o seu jogador como padrão primeiro.")
        with self.trava:
            for demo, info in [x for x in self.treinos() if x[0].name == arquivo]:
                if self.lendo == self._chave(demo, info):
                    raise OSError("Esta gravação está sendo lida agora. Espere terminar.")
                self.apagar(str(demo))
            historico.apagar_treino(jogador, [arquivo] if arquivo else [], sessao)

    def _descartar_curtos(self):
        """Apaga as gravações automáticas com menos de 3 minutos. As feitas à mão, com nome escolhido, ficam."""
        jogador = self.jogador()
        for arquivo, quando, d in historico.treinos("gravacoes", jogador) if jogador else ():
            if AUTOMATICO.fullmatch(arquivo) and d.get("duracao", float("inf")) < perfil.TREINO_CURTO * 60:
                try:
                    self.apagar_treino(arquivo)
                    self.descartados.append({"quando": quando, "minutos": d["duracao"] / 60})
                except OSError:
                    pass  # arquivo em uso: fica para a próxima

    def _dispensar(self, nome):
        """Lembra o que foi apagado, para a busca na Steam não baixar de novo."""
        self.opcoes["apagadas"] = sorted({*self.opcoes.get("apagadas", []), nome})
        _gravar(ARQ_OPCOES, json.dumps(self.opcoes))

    def mudar_prazo(self, dias):
        if dias not in PRAZOS:
            raise ValueError("prazo desconhecido")
        with self.trava:
            self.opcoes["apagar_dias"] = dias
            _gravar(ARQ_OPCOES, json.dumps(self.opcoes))
        self.apagar_antigas()

    def apagar_antigas(self):
        """Só partidas baixadas da Valve e já analisadas: nada que não dê para ver depois."""
        for demo, _ in self.vencidas(self.opcoes.get("apagar_dias", 0)):
            try:
                self.apagar(str(demo))
            except OSError:
                pass  # aberta no CS2: fica para a próxima vez

    def vencidas(self, dias):
        """[(caminho, stat)] das demos que este prazo apaga agora."""
        # pela data do arquivo: partida antiga baixada hoje não some hoje
        return [(demo, info) for demo, info in self.demos()
                if dias and (dias < 0 or time.time() - info.st_mtime > dias * 86400) and demo.name.startswith("match730_") and demo != self.avulsa
                and (self.cache_de(demo, info) / "partida.json.gz").exists()]

    def mudar_pasta(self, texto):
        texto = texto.strip().strip('"')
        if not texto or not Path(texto).is_dir():
            return False
        with self.trava:
            self.pasta = texto
            _gravar(ARQ_PASTA, texto)
            self.fila.clear()
        self.enfileirar(self.demos()[:AUTOMATICAS])
        return True

    def escolher(self, caminho):
        self.avulsa = Path(caminho)
        self.mudar_pasta(str(self.avulsa.parent))
        return str(self.avulsa)

    @staticmethod
    def definir_jogador(sid):
        _gravar(ARQ_JOGADOR, json.dumps({"id": sid}))

    # ---- fila de análise: uma demo por vez, em processo separado (a janela não trava e a memória é devolvida)

    def enfileirar(self, demos, na_frente=False):
        with self.trava:
            for x in demos:
                situacao = self.situacao(*x)
                if situacao in ("pronta", "lendo") or (situacao == "erro" and not na_frente):
                    continue
                self.fila = [y for y in self.fila if y[0] != x[0]]
                self.fila.insert(0 if na_frente else len(self.fila), x)
                self.erros.pop(self._chave(*x), None)
                if na_frente:
                    self.pedidas.add(self._chave(*x))
            self.acordar.notify()

    def _trabalhar(self):
        while True:
            with self.trava:
                self.lendo = None
                try:
                    self._descartar_curtos()
                except sqlite3.Error:
                    pass  # banco ocupado: tenta de novo na próxima volta
                while not self.fila or self._esperar_jogo():
                    self.acordar.wait(15 if self.fila else None)
                demo, info = self.fila.pop(0)
                chave = self.lendo = self._chave(demo, info)
            try:
                treino = TREINO.search(demo.name) and demo != self.avulsa
                jogador = self.jogador()
                resumo = self._analisar(demo, self.cache_de(demo, info), jogador if treino else None)
                if treino:
                    historico.guardar_treino("gravacoes", jogador, demo.name, info.st_mtime, {**resumo, "sens": perfil.sensibilidade(jogador),
                                                                                               "aberta": round(info.st_mtime - info.st_birthtime)})
                    self.treinos_lidos += 1
                    continue
                with self.trava:
                    self.resumos[chave] = resumo
                    _gravar(ARQ_RESUMOS, json.dumps(self.resumos))
                    self.lendo = None  # já terminou: pode ser apagada
                self.apagar_antigas()
            except Exception as erro:
                with self.trava:
                    self.erros[chave] = str(erro)

    def _esperar_jogo(self):
        """Ler uma demo usa até 1 GB: com o CS2 aberto, só a que o usuário mandou abrir."""
        self.esperando_jogo = self._chave(*self.fila[0]) not in self.pedidas and steam.cs2_aberto()
        return self.esperando_jogo

    def _analisar(self, demo, destino, treino_de=None):
        with self.trava:
            if self.fechando:
                raise RuntimeError("O aplicativo está fechando.")
            leitor = "treino" if treino_de else "demo"
            self.processo = subprocess.Popen(
                # instalado não há Python: o próprio .exe faz a leitura (ver janela.py)
                [sys.executable, *(["--ler", leitor] if INSTALADO else ["-m", f"motor.{leitor}"]), str(demo), str(destino),
                 *([treino_de] if treino_de else [])], cwd=RAIZ, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        saida, erro = self.processo.communicate()
        if self.processo.returncode:
            linhas = erro.decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(linhas[-1] if linhas else "a leitura foi interrompida")
        return json.loads(saida)

    def fechar(self):
        with self.trava:
            self.fechando = True
            if self.processo and self.processo.poll() is None:
                self.processo.terminate()

    # ---- Steam

    def preferencias(self):
        guardadas = self.opcoes.get("preferencias", {})
        return {k: guardadas[k] if guardadas.get(k) in aceitos else padrao for k, (padrao, aceitos) in PREFERENCIAS.items()}

    def preferir(self, chave, valor):
        padrao, aceitos = PREFERENCIAS.get(chave, (None, ()))
        if valor not in aceitos or isinstance(valor, bool) != isinstance(padrao, bool):  # para o Python, True é igual a 1
            raise ValueError("Opção desconhecida.")
        with self.trava:
            self.opcoes["preferencias"] = {**self.opcoes.get("preferencias", {}), chave: valor}
            _gravar(ARQ_OPCOES, json.dumps(self.opcoes))

    def mudar_busca_ao_abrir(self, valor):
        with self.trava:
            self.opcoes["buscar_ao_abrir"] = bool(valor)
            _gravar(ARQ_OPCOES, json.dumps(self.opcoes))

    def buscar_na_steam(self):
        with self.trava:
            if self.steam["ativa"]:
                return
            self.steam = {"ativa": True, "texto": "Perguntando à Steam...", "erro": False, "progresso": None}
        threading.Thread(target=self._buscar, daemon=True).start()

    def _buscar(self):
        def avisar(texto, **extra):
            self.steam = {"ativa": True, "texto": texto, "erro": False, "progresso": None, **extra}
        try:
            pasta = self.pasta
            if not Path(pasta).is_dir():
                raise steam.Falha("Escolha uma pasta de demos que exista.")
            novas = steam.faltando(steam.recentes(), pasta, self.opcoes.get("apagadas", ()))
            baixadas = expiradas = 0
            for i, partida in enumerate(novas, 1):
                texto = f"Baixando partida {i} de {len(novas)}"
                avisar(texto, progresso=0)
                demo = steam.baixar(partida, pasta, lambda f: avisar(texto, progresso=round(f, 3)))
                if demo:
                    baixadas += 1
                    self.enfileirar([(demo, demo.stat())])
                else:
                    expiradas += 1
            texto = (f"{baixadas} partida(s) nova(s) baixada(s)." if baixadas else
                     "Nenhuma partida nova para baixar." if expiradas else "Tudo em dia: nenhuma partida nova.")
            if expiradas:
                texto += f" {expiradas} já não estão mais nos servidores da Valve."
            avisar(texto, ativa=False)
        except steam.Falha as erro:
            avisar(str(erro), ativa=False, erro=True)
        except Exception as erro:
            avisar(f"A busca na Steam falhou: {erro}", ativa=False, erro=True)
