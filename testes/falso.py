"""Supabase e GitHub de mentira, no próprio computador."""
import json, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit


class Pedido(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def responder(self, codigo, corpo=None, bruto=None):
        b = bruto if bruto is not None else b"" if corpo is None else json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def sessao(self, email):
        token, renovar = uuid.uuid4().hex, uuid.uuid4().hex
        self.server.tokens[token], self.server.renovar[renovar] = email, email
        return {"access_token": token, "refresh_token": renovar, "expires_in": 3600}

    def quem(self):
        return self.server.tokens.get(self.headers.get("Authorization", "")[7:])

    def do_GET(self):
        s, u = self.server, urlsplit(self.path)
        if u.path == "/latest":
            return self.responder(s.codigo, s.release)
        if u.path.startswith("/baixar/"):
            return self.responder(200, bruto=s.arquivo)
        s.pedidos += 1
        if not self.quem():
            return self.responder(401, {"code": "PGRST301", "message": "JWT expired"})
        q = dict(parse_qsl(u.query))
        linhas = sorted((k, v) for k, v in s.registros.items() if k[0] == self.quem() and q["jogador"] == "eq." + k[2])
        i = int(q["offset"])  # o servidor de verdade também corta a resposta
        self.responder(200, [{"tipo": k[1], "chave": k[3], "dados": v} for k, v in linhas[i:i + 3]])

    def do_POST(self):
        s, u = self.server, urlsplit(self.path)
        q, b = dict(parse_qsl(u.query)), json.loads(self.rfile.read(int(self.headers["Content-Length"] or 0)) or b"null")
        s.pedidos += 1
        if u.path == "/auth/v1/signup":
            if b["email"] in s.contas:
                return self.responder(422, {"error_code": "user_already_exists", "msg": "x"})
            s.contas[b["email"]] = b["password"]
            return self.responder(200, self.sessao(b["email"]))
        if u.path == "/auth/v1/token" and q["grant_type"] == "password":
            if s.contas.get(b["email"]) != b["password"]:
                return self.responder(400, {"error_code": "invalid_credentials", "msg": "x"})
            return self.responder(200, self.sessao(b["email"]))
        if u.path == "/auth/v1/token":
            email = s.renovar.pop(b["refresh_token"], None)
            return self.responder(200, self.sessao(email)) if email else self.responder(400, {"error_code": "refresh_token_not_found"})
        if u.path == "/auth/v1/logout":
            return self.responder(204)
        for x in b:
            s.registros[self.quem(), x["tipo"], x["jogador"], x["chave"]] = x["dados"]
        self.responder(201)


def subir():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Pedido)
    s.contas, s.tokens, s.renovar, s.registros, s.pedidos = {}, {}, {}, {}, 0
    s.release, s.arquivo, s.codigo = None, b"", 200
    s.url = f"http://127.0.0.1:{s.server_port}"
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def ate(condicao, segundos=8):
    fim = time.time() + segundos
    while not condicao():
        if time.time() > fim:
            raise AssertionError("demorou demais")
        time.sleep(.01)
