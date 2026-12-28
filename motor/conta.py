"""Conta opcional no Supabase: login por e-mail e senha e cópia do histórico na nuvem.

Vão para a nuvem só os números do jogador padrão guardados em historico.db (Evolução e Treino); demos, análises e
opções ficam no computador. Quem impede uma conta de ver a outra são as regras do banco (nuvem/supabase.sql).
"""
import base64, ctypes, json, re, threading, time
from ctypes import wintypes
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen
from motor import DADOS, historico

# do projeto no Supabase (Settings > API Keys). A chave "publishable" é feita para ir no programa e pode ser pública.
# NUNCA colocar aqui a chave secreta (sb_secret_... ou service_role) nem a senha do banco: o repositório é público.
URL = ""    # https://xxxxxxxx.supabase.co
CHAVE = ""  # sb_publishable_...

ARQUIVO = DADOS / "conta.bin"
CONFERIR_A_CADA = 120  # segundos entre as buscas por novidade no histórico
LOTE = 200
RECUSAS = {
    "invalid_credentials": "E-mail ou senha incorretos.",
    "email_not_confirmed": "Falta confirmar o e-mail: abra o link que você recebeu.",
    "user_already_exists": "Já existe uma conta com este e-mail. Use Entrar.",
    "email_exists": "Já existe uma conta com este e-mail. Use Entrar.",
    "weak_password": "Senha fraca. Use uma mais longa, com letras e números.",
    "email_address_invalid": "Este e-mail não foi aceito.",
    "email_address_not_authorized": "O Supabase não envia confirmação para este e-mail. Desligue \"Confirm email\" no projeto.",
    "signup_disabled": "A criação de contas está desligada.",
    "over_request_rate_limit": "Muitas tentativas. Espere alguns minutos.",
    "over_email_send_rate_limit": "Muitos cadastros em pouco tempo. Tente de novo mais tarde.",
}


class Falha(Exception):
    """Problema já explicado em português. `codigo` é o da resposta; 0 quando não houve resposta."""
    def __init__(self, texto, codigo=0):
        super().__init__(texto)
        self.codigo = codigo


class Trocou(Falha):
    """O usuário saiu ou entrou com outra conta no meio da cópia."""


def chave_secreta(chave):
    """A chave dá acesso total ao banco? Uma dessas nunca pode ir no programa."""
    if chave.startswith("sb_secret_"):
        return True
    try:  # as antigas são JWT e dizem o papel no meio
        meio = chave.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(meio + "=" * (-len(meio) % 4))).get("role") != "anon"
    except (IndexError, ValueError):
        return False


def configurada():
    return bool(re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", URL) and CHAVE and not chave_secreta(CHAVE))


# ---- a sessão fica cifrada pelo Windows: só este usuário, neste computador, consegue abrir

class _Bloco(ctypes.Structure):
    _fields_ = [("tamanho", wintypes.DWORD), ("dados", ctypes.POINTER(ctypes.c_char))]


def _windows(funcao, dados):
    entrada, saida = _Bloco(len(dados), ctypes.create_string_buffer(dados, len(dados))), _Bloco()
    if not getattr(ctypes.windll.crypt32, funcao)(ctypes.byref(entrada), None, None, None, None, 1, ctypes.byref(saida)):
        raise OSError("o Windows não abriu a sessão guardada")
    try:
        return ctypes.string_at(saida.dados, saida.tamanho)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(saida.dados, ctypes.c_void_p))


def _pedir(metodo, caminho, corpo=None, token=None, **cabecalhos):
    pedido = Request(URL + caminho, method=metodo, data=None if corpo is None else json.dumps(corpo).encode(),
                     headers={"apikey": CHAVE, "Content-Type": "application/json", **cabecalhos,
                              **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urlopen(pedido, timeout=20) as r:
            return json.loads(r.read() or b"null")
    except HTTPError as erro:
        try:
            dito = json.loads(erro.read())
        except ValueError:
            dito = {}
        codigo = dito.get("error_code") or dito.get("error") or dito.get("code")
        texto = dito.get("msg") or dito.get("error_description") or dito.get("message") or "sem explicação"
        if codigo in ("PGRST205", "42P01"):
            raise Falha("Falta criar a tabela no Supabase: rode o arquivo nuvem/supabase.sql.", erro.code)
        raise Falha(RECUSAS.get(codigo) or ("Muitas tentativas. Espere alguns minutos." if erro.code == 429 else
                                            f"O Supabase recusou o pedido ({erro.code}): {texto}"), erro.code)
    except (OSError, ValueError):
        raise Falha("Não consegui falar com o Supabase. Confira a internet.")


class Conta:
    def __init__(self, tarefas):
        self.tarefas = tarefas
        self.trava = threading.RLock()    # a sessão
        self.copiando = threading.Lock()  # uma cópia por vez
        self.sessao = None  # {"email", "renovar", "token", "expira"}
        self.texto, self.erro, self.ocupada, self.quando = "", False, False, None
        self.copiado = None  # o que já está igual na nuvem
        if configurada():
            try:
                self.sessao = {**json.loads(_windows("CryptUnprotectData", ARQUIVO.read_bytes())), "token": None, "expira": 0}
            except (OSError, ValueError):
                pass
            threading.Thread(target=self._acompanhar, daemon=True).start()

    def estado(self):
        s = self.sessao
        return {"configurada": configurada(), "email": s and s["email"], "ocupada": self.ocupada, "texto": self.texto,
                "erro": self.erro, "quando": self.quando}

    # ---- sessão

    def _guardar(self, email, r):
        sessao = {"email": email, "renovar": r["refresh_token"]}
        parte = ARQUIVO.with_name(ARQUIVO.name + ".parte")
        parte.write_bytes(_windows("CryptProtectData", json.dumps(sessao).encode()))
        parte.replace(ARQUIVO)
        return {**sessao, "token": r["access_token"], "expira": time.time() + r.get("expires_in", 3600) - 60}

    def entrar(self, email, senha, criar=False):
        """Devolve um aviso quando a conta foi criada mas ainda não dá para entrar."""
        if not configurada():
            raise Falha("O login ainda não foi configurado nesta versão do aplicativo.")
        email = email.strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise Falha("Escreva um e-mail válido.")
        if len(senha) < 8 and criar:
            raise Falha("A senha precisa de pelo menos 8 caracteres.")
        r = _pedir("POST", "/auth/v1/signup" if criar else "/auth/v1/token?grant_type=password", {"email": email, "password": senha})
        if criar and r.get("identities") == []:  # com confirmação por e-mail, é assim que ele diz que a conta já existe
            raise Falha(RECUSAS["user_already_exists"])
        if not r.get("access_token"):
            return "Conta criada. Abra o link enviado para o seu e-mail e depois clique em Entrar."
        with self.trava:
            self.sessao = self._guardar(email, r)
            self.copiado = self.quando = None
        self.sincronizar()

    def sair(self):
        with self.trava:
            s, self.sessao = self.sessao, None
            self.texto, self.erro, self.quando, self.copiado = "", False, None, None
            ARQUIVO.unlink(missing_ok=True)
        if s and s["token"]:
            try:
                _pedir("POST", "/auth/v1/logout?scope=local", token=s["token"])
            except Falha:
                pass  # sem internet, basta esquecer a sessão aqui

    def _token(self, email):
        with self.trava:
            s = self.sessao
            if not s or s["email"] != email:
                raise Trocou("A conta mudou durante a cópia.")
            if time.time() >= s["expira"]:
                try:
                    r = _pedir("POST", "/auth/v1/token?grant_type=refresh_token", {"refresh_token": s["renovar"]})
                except Falha as erro:
                    if erro.codigo in (400, 401, 403):
                        self.sair()
                        raise Falha("Sua sessão expirou. Entre de novo.", 401)
                    raise
                self.sessao = s = self._guardar(email, r)
            return s["token"]

    # ---- cópia do histórico

    def _acompanhar(self):
        while True:
            self._copiar(so_novidade=True)
            time.sleep(CONFERIR_A_CADA)

    def sincronizar(self):
        threading.Thread(target=self._copiar, daemon=True).start()

    def _copiar(self, so_novidade=False):
        jogador, s = self.tarefas.jogador(), self.sessao
        if not s or not self.copiando.acquire(blocking=False):
            return
        try:
            if not jogador:
                raise Falha("Defina o seu jogador como padrão para guardar os números dele.")
            historico.completar(self.tarefas.analises(), jogador)
            aqui = historico.exportar(jogador)
            if so_novidade and not self.erro and (jogador, aqui) == self.copiado:
                return
            with self.trava:
                if self.sessao:
                    self.ocupada, self.texto, self.erro = True, "Sincronizando...", False
            la = self._baixar(s["email"], jogador)
            chegam = {k: d for k, d in la.items() if k not in aqui or d.get("quando", 0) > aqui[k].get("quando", 0)}
            if chegam:
                historico.importar(jogador, chegam)
                aqui = historico.exportar(jogador)
            vao = [{"tipo": t, "jogador": jogador, "chave": c, "dados": d} for (t, c), d in aqui.items() if la.get((t, c)) != d]
            for i in range(0, len(vao), LOTE):
                _pedir("POST", "/rest/v1/registros?on_conflict=usuario,tipo,jogador,chave", vao[i:i + LOTE], self._token(s["email"]),
                       Prefer="resolution=merge-duplicates,return=minimal")
            with self.trava:
                if self.sessao and self.sessao["email"] == s["email"]:
                    self.copiado, self.quando, self.texto = (jogador, aqui), time.time(), ""
        except Exception as erro:
            with self.trava:
                mesma = self.sessao and self.sessao["email"] == s["email"]
                if mesma or getattr(erro, "codigo", 0) == 401:
                    self.texto, self.erro = str(erro) if isinstance(erro, Falha) else f"A cópia falhou: {erro}", True
        finally:
            self.ocupada = False
            self.copiando.release()
        if self.sessao and self.sessao["email"] != s["email"]:  # entrou outra conta enquanto esta copiava
            self._copiar()

    def _baixar(self, email, jogador):
        """{(tipo, chave): dados} de tudo o que a conta tem deste jogador."""
        achados, pulo = {}, 0
        while True:
            linhas = _pedir("GET", f"/rest/v1/registros?select=tipo,chave,dados&jogador=eq.{quote(jogador)}&order=tipo,chave&limit=1000&offset={pulo}",
                            token=self._token(email))
            if not linhas:
                return achados
            achados.update({(x["tipo"], x["chave"]): x["dados"] for x in linhas})
            pulo += len(linhas)
