"""Servidor local da interface. Só atende este computador.

Para mexer no design pelo navegador: `py -3.13 -m motor.servidor` e abra http://127.0.0.1:8730
"""
import gzip, json, re, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from motor import RAIZ, armas, atualizacao, balanco, clutches, conta, csutil, detalhes, dicas, granadas, historico, lugares, mapas, meta, perfil, pontos, raiox, skins, sugestoes
from motor.tarefas import PRAZOS, Tarefas

WEB = RAIZ / "web"
# tipos fixos: o registro do Windows às vezes diz que .js é texto e o navegador recusa
TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml",
         ".js": "text/javascript; charset=utf-8", ".png": "image/png", ".woff2": "font/woff2", ".jpg": "image/jpeg",
         ".webp": "image/webp"}
IMAGEM = re.compile(r"/(mapas|icones)/([a-z0-9_-]+\.(?:png|svg))")


class Recusado(Exception):
    def __init__(self, codigo, texto):
        super().__init__(texto)
        self.codigo = codigo


class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    @property
    def tarefas(self):
        return self.server.tarefas

    def responder(self, corpo, tipo="application/json; charset=utf-8", codigo=200, guardar="no-store", gz=False):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", guardar)
        self.send_header("X-Content-Type-Options", "nosniff")
        if gz:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        self.wfile.write(corpo)

    def atender(self, metodo):
        try:
            # outro site aberto no navegador não pode falar com o aplicativo
            if self.headers.get("Host") not in self.server.enderecos:
                raise Recusado(403, "Endereço recusado.")
            url = urlsplit(self.path)
            if url.path.startswith("/api/"):
                if self.headers.get("X-Analisador") != "1":
                    raise Recusado(403, "Pedido recusado.")
                metodo(url.path[5:], {k: v[0] for k, v in parse_qs(url.query).items()})
            elif self.command == "GET":
                self.arquivo(url.path)
            else:
                raise Recusado(404, "Não encontrado.")
        except Recusado as erro:
            self.close_connection = True
            self.responder({"erro": str(erro)}, codigo=erro.codigo)
        except ConnectionError:
            self.close_connection = True
        except Exception as erro:
            self.close_connection = True
            self.responder({"erro": f"{type(erro).__name__}: {erro}"}, codigo=500)

    def do_GET(self):
        self.atender(self.ler)

    def do_POST(self):
        self.atender(self.mudar)

    def arquivo(self, caminho):
        achado = IMAGEM.fullmatch(caminho)
        if achado:
            try:
                arq = mapas.imagem(*achado.groups())
            except OSError:
                raise Recusado(404, "Imagem indisponível.")
            return self.responder(arq.read_bytes(), TIPOS[arq.suffix], guardar="max-age=604800")
        if caminho == "/foto.png":  # só a do jogador padrão
            foto = perfil.foto(self.tarefas.jogador())
            if not foto:
                raise Recusado(404, "Sem foto.")
            return self.responder(foto.read_bytes(), "image/png", guardar="no-cache")
        arq = (WEB / (caminho.lstrip("/") or "index.html")).resolve()
        if not arq.is_relative_to(WEB) or arq.suffix not in TIPOS or not arq.is_file():
            raise Recusado(404, "Não encontrado.")
        self.responder(arq.read_bytes(), TIPOS[arq.suffix], guardar="no-cache")

    def demo(self, args):
        achada = self.tarefas.achar(args.get("id", ""))
        if not achada:
            raise Recusado(404, "Esta demo não está mais na pasta.")
        return achada

    def partida(self, args):
        achada = self.tarefas.partida(str(args.get("id", "")))
        if not achada:
            raise Recusado(404, "Esta partida não está mais na lista.")
        return achada

    def demos_do_modo(self):
        """Nomes das demos do modo escolhido, para filtrar o histórico; None quando valem todas."""
        if self.tarefas.preferencias()["modo"] == "todas":
            return None
        return {re.split(r"[\\/]", a[0])[-1] for a in self.tarefas.do_modo()}

    def analise(self, args, nome):
        """Bytes já compactados de um arquivo da análise, ou None se ela ainda não está pronta."""
        try:
            return (self.partida(args)[2] / nome).read_bytes()
        except FileNotFoundError:
            return None

    def ler(self, rota, args):
        if rota == "estado":
            return self.responder({**self.tarefas.estado(), "conta": self.server.conta.estado(), "atualizacao": self.server.atualizacao.estado()})
        if rota == "mapas":
            return self.responder(dicas.mapas_e_colegas([a[2] for a in self.tarefas.do_modo()], self.tarefas.jogador(), perfil.amigos(self.tarefas.jogador())))
        if rota == "preparo":
            sids = [s for s in (self.tarefas.jogador(), *args.get("colegas", "").split(",")[:4]) if s]
            return self.responder(dicas.preparo(self.tarefas.do_modo(), args.get("mapa", ""), list(dict.fromkeys(sids))))
        if rota == "duelos":
            return self.responder(dicas.duelos_no_mapa(self.tarefas.analises(), args.get("jogador"), args.get("mapa")))
        if rota in ("skins", "skin"):
            jogador = self.tarefas.jogador()
            if not jogador:
                raise Recusado(400, "Primeiro defina seu jogador padrão: abra uma partida, escolha seu nome na barra lateral e clique em \"Definir como padrão\".")
            if rota == "skins":
                return self.responder(skins.carregar(jogador, agora=args.get("agora") == "1"))
            try:
                return self.responder(skins.historico(jogador, args.get("item"), args.get("mercado")))
            except skins.Falha as erro:
                raise Recusado(400, str(erro))
        if rota == "lugares":
            return self.responder(lugares.todos())
        if rota == "granadas":
            mapa = args.get("mapa", "")
            if mapa not in granadas.guia():
                raise Recusado(404, "Ainda não há smokes conhecidas deste mapa.")
            csutil.pedir(mapa, pontos._da_partida.cache_clear)
            return self.responder(granadas.no_mapa(self.tarefas.do_modo(), self.tarefas.jogador(), mapa))
        if rota in ("posicoes", "chao"):
            mapa = args.get("mapa", "")
            if mapa not in lugares.POSICOES:
                raise Recusado(404, "Mapa desconhecido.")
            if rota == "chao":
                return self.responder(lugares.chao(mapa))
            return self.responder({"mapas": [*lugares.POR_MAPA, *(m for m in lugares.POSICOES if m not in lugares.POR_MAPA)],
                                   "radar": mapas.radar(mapa), "lugares": lugares.no_mapa(mapa), "apagados": lugares.apagados(mapa)})
        if rota == "perfil":
            analises, jogador = self.tarefas.analises(), self.tarefas.jogador()
            return self.responder({**perfil.resumo([a[2] for a in self.tarefas.do_modo()], jogador), "premier": raiox.atual(analises, jogador),
                                   "pausa": raiox.pausa(analises, jogador)})
        if rota == "raiox":
            return self.responder(raiox.resumo(self.tarefas.do_modo(), self.tarefas.jogador(), args.get("escopo", "")))
        if rota == "balanco":
            sel = set(args.get("ids", "").split("|"))
            return self.responder(balanco.do_conjunto([a for a in self.tarefas.analises() if a[0] in sel], self.tarefas.jogador()))
        if rota == "clutches":
            if "id" in args:
                return self.responder(clutches.de_todos(self.partida(args)[2]))
            return self.responder(clutches.montar(self.tarefas.do_modo(), args.get("jogador")))
        if rota == "armas":
            if "id" in args:
                return self.responder(armas.de_todos(self.partida(args)[2]))
            jogador = args.get("jogador") or self.tarefas.jogador()
            if not jogador or not jogador.isdecimal():
                return self.responder({"jogador": None})
            return self.responder({"jogador": jogador, **armas.montar(self.tarefas.do_modo(), jogador),
                                   "carreira": (perfil.carreira(jogador) or {}).get("armas", {}), "treino": perfil.tiros_treinados(jogador)})
        if rota == "detalhes":
            pasta = self.partida(args)[2]
            if (mapa := granadas.mapa_de(pasta)) in granadas.guia():
                csutil.pedir(mapa, pontos._da_partida.cache_clear)
            return self.responder({**detalhes.montar(pasta), "granadas": granadas.de_todos(pasta),
                                   "balanco": balanco.da_partida(pasta, self.tarefas.analises(), self.tarefas.jogador())})
        if rota == "treino":
            jogador = self.tarefas.jogador()
            return self.responder({**perfil.treino(jogador), "csgo": str(self.tarefas.pasta)} if jogador else {})
        if rota == "partida":
            dados = self.analise(args, "partida.json.gz")
            if dados is None:
                self.tarefas.enfileirar([self.demo(args)], na_frente=True)
                return self.responder({"aguarde": True}, codigo=202)
            certa = lugares.corrigir(json.loads(gzip.decompress(dados)))
            return self.responder(gzip.compress(json.dumps(certa, ensure_ascii=False).encode("utf-8"), 1), gz=True)
        if rota == "historico" and re.fullmatch(r"\d{1,20}", args.get("jogador", "")):
            historico.completar(self.tarefas.analises(), args["jogador"])
            return self.responder(historico.listar(args["jogador"], self.demos_do_modo()))
        if rota == "sugestoes" and re.fullmatch(r"\d{1,20}", args.get("jogador", "")):
            historico.completar(self.tarefas.analises(), args["jogador"])  # a tendência usa o histórico, e o Início não passa pela Evolução
            analises = self.tarefas.do_modo()
            s = sugestoes.montar(analises, args["jogador"], self.tarefas.preferencias()["conjunto"], self.demos_do_modo())
            if args["jogador"] == self.tarefas.jogador():
                s["meta"] = meta.acompanhar(analises, args["jogador"], s["medivel"])
            return self.responder(s)
        if rota == "round" and args.get("n", "").isdecimal():
            dados = self.analise(args, f"round_{int(args['n'])}.json.gz")
            if dados is not None:
                return self.responder(dados, gz=True)
        raise Recusado(404, "Não encontrado.")

    def mudar(self, rota, args):
        tamanho = int(self.headers.get("Content-Length") or 0)
        if tamanho > (20_000_000 if rota == "skins_colar" else 262144):  # cabe uma região do tamanho do mapa
            raise Recusado(413, "Pedido grande demais.")
        corpo = json.loads(self.rfile.read(tamanho) or b"{}")
        t = self.tarefas
        if rota == "historico":
            nome, quando, _ = self.partida(corpo)
            dados = self.analise(corpo, "partida.json.gz")
            partida = json.loads(gzip.decompress(dados)) if dados else {"jogadores": []}
            if not any(j["sid"] == corpo.get("jogador") for j in partida["jogadores"]):
                raise Recusado(404, "Jogador não encontrado nesta partida.")
            data = time.strftime(historico.DATA, time.localtime(quando))
            historico.completar(t.analises(), corpo["jogador"])
            return self.responder(historico.registrar(nome, data, partida, corpo["jogador"]))
        if rota == "pasta":
            if not t.mudar_pasta(str(corpo.get("pasta", ""))):
                raise Recusado(400, "Pasta não encontrada.")
        elif rota == "procurar":
            if not self.server.procurar:
                raise Recusado(400, "Só funciona na janela do aplicativo. Aqui, use o campo da pasta.")
            escolhida = self.server.procurar()
            return self.responder({"id": t.escolher(escolhida) if escolhida else None})
        elif rota == "jogador" and re.fullmatch(r"\d{1,20}", str(corpo.get("id"))):
            t.definir_jogador(corpo["id"])
        elif rota == "treino_modo" and t.jogador() and type(corpo.get("sessao")) is int and corpo.get("modo") in ("", *perfil.MODOS):
            historico.marcar_modo(t.jogador(), corpo["sessao"], corpo["modo"])
        elif rota in ("apagar", "apagar_treino"):
            try:
                if rota == "apagar":
                    t.apagar(str(corpo.get("id", "")))
                else:
                    arquivo, sessao = corpo.get("arquivo"), corpo.get("sessao")
                    dados = perfil.treino(t.jogador()) if t.jogador() else {"gravacoes": [], "sessoes": []}
                    # só o que está na tela pode ser apagado
                    if (arquivo is None and sessao is None or arquivo is not None and arquivo not in [g["arquivo"] for g in dados["gravacoes"]]
                            or sessao is not None and sessao not in [s["sessao"] for s in dados["sessoes"]]):
                        raise Recusado(404, "Este treino não está mais na lista.")
                    t.apagar_treino(arquivo, sessao)
            except PermissionError:
                raise Recusado(409, "O arquivo está em uso. Feche a demo no CS2 e tente de novo.")
            except OSError as erro:
                raise Recusado(400, str(erro))
        elif rota == "apagar_dias":
            try:
                dias = corpo.get("dias")
                # apagar não tem volta: a tela confirma antes, sabendo quantas saem na hora
                if dias in PRAZOS and not corpo.get("certeza") and (agora := t.vencidas(dias)):
                    return self.responder({"confirmar": len(agora), "tamanho": sum(i.st_size for _, i in agora)})
                t.mudar_prazo(dias)
            except ValueError as erro:
                raise Recusado(400, str(erro))
        elif rota in ("preferencia", "nome_lugar", "regiao", "regiao_apagar", "regiao_voltar"):
            try:
                if rota == "preferencia":
                    t.preferir(str(corpo.get("chave")), corpo.get("valor"))
                elif rota == "regiao":
                    lugares.desenhar(str(corpo.get("mapa")), corpo.get("lugar"), str(corpo.get("nome", "")), corpo.get("celulas") or [])
                elif rota == "regiao_apagar":
                    lugares.apagar(str(corpo.get("mapa")), str(corpo.get("lugar")))
                elif rota == "regiao_voltar":
                    lugares.voltar_area(str(corpo.get("mapa")), str(corpo.get("lugar")))
                else:
                    lugares.renomear(str(corpo.get("mapa")), str(corpo.get("lugar")), str(corpo.get("nome", "")))
            except (TypeError, ValueError) as erro:
                raise Recusado(400, str(erro))
            if rota.startswith("regiao"):
                dicas.esquecer()
                raiox._partida.cache_clear()
        elif rota == "nomes_padrao":
            lugares.restaurar(str(corpo.get("mapa")))
        elif rota == "skins_colar" and t.jogador():
            try:
                return self.responder(skins.colar(t.jogador(), str(corpo.get("texto", "")).strip()))
            except skins.Falha as erro:
                raise Recusado(400, str(erro))
        elif rota == "ler_todas":
            t.enfileirar(t.demos())
        elif rota == "gravacao_automatica" and isinstance(corpo.get("valor"), bool):
            try:
                t.gravar_sozinho(corpo["valor"])
            except (OSError, ValueError) as erro:
                raise Recusado(400, str(erro))
        elif rota == "steam":
            t.buscar_na_steam()
        elif rota == "steam_ao_abrir":
            t.mudar_busca_ao_abrir(corpo.get("valor"))
        elif rota in ("conta_entrar", "conta_criar"):
            try:
                aviso = self.server.conta.entrar(str(corpo.get("email", "")), str(corpo.get("senha", "")), criar=rota == "conta_criar")
            except conta.Falha as erro:
                raise Recusado(400, str(erro))
            return self.responder({"aviso": aviso})
        elif rota == "conta_sair":
            self.server.conta.sair()
        elif rota == "conta_sincronizar":
            self.server.conta.sincronizar()
        elif rota == "atualizacao_procurar":
            self.server.atualizacao.procurar()
        elif rota == "atualizar":
            try:
                self.server.atualizacao.atualizar()
            except atualizacao.Falha as erro:
                raise Recusado(400, str(erro))
        else:
            raise Recusado(404, "Não encontrado.")
        self.responder({})


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, porta=0, procurar=None, fechar_janela=None):
        super().__init__(("127.0.0.1", porta), Pedido)
        self.porta = self.server_address[1]
        self.enderecos = {f"127.0.0.1:{self.porta}", f"localhost:{self.porta}"}
        self.procurar = procurar  # função que abre a janela de escolher arquivo
        self.tarefas = Tarefas()
        self.conta = conta.Conta(self.tarefas)
        self.atualizacao = atualizacao.Atualizacao(self.tarefas, fechar_janela)


def main(porta=8730):
    servidor = Servidor(int(porta))
    print(f"Analisador CS2 em http://127.0.0.1:{servidor.porta} (Ctrl+C para sair)", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.tarefas.fechar()


if __name__ == "__main__":
    main(*sys.argv[1:2])
