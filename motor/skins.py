"""Inventário de CS2 do jogador e quanto ele vale.

O inventário vem da página pública da Steam; preços e histórico da Steam e do Buff, do OpenSkin (openskin.dev), que é gratuito e
sem cadastro; o dólar, do Banco Central. Para a Steam vai o número da conta; para o OpenSkin, só o nome dos itens.
Tudo fica guardado neste computador, para não repetir a consulta e para a tela abrir sem internet.
"""
import json, os, threading, time
from datetime import date, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from motor import DADOS

INVENTARIO = "https://steamcommunity.com/inventory/{}/730/2?l=brazilian&count=1000"
PRECOS = "https://api-v2.openskin.dev/v1/"
DOLAR = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.1/dados/ultimos/1?formato=json"
PASTA = DADOS / "skins"
VALE = 3600          # segundos até consultar os preços de novo sozinho
INVENTARIO_VALE = 86400  # e o inventário: a Steam recusa quem pergunta muito
PELO_BOTAO = 60      # e pelo botão Atualizar
CHEIO = 6 * 3600     # a Steam recusou por excesso de pedidos: dura horas, e insistir prolonga
PAGINAS = 10
LOTE = 500           # limite do OpenSkin por pedido
MERCADOS = ("steam", "buff")
ARMAS = {"CSGO_Type_Pistol", "CSGO_Type_SMG", "CSGO_Type_Rifle", "CSGO_Type_SniperRifle", "CSGO_Type_Shotgun", "CSGO_Type_Machinegun",
         "CSGO_Type_Knife", "Type_Hands"}
_trava = threading.Lock()
_historicos = {}     # {(item, mercado): (quando, pontos)}
EXCESSO = "A Steam está recusando consultas de inventário vindas da sua internet."


class Falha(Exception):
    """Problema já explicado em português."""


class Excesso(Falha):
    pass


def _pedir(url, corpo=None):
    dados = None if corpo is None else json.dumps(corpo).encode()
    with urlopen(Request(url, dados, {"User-Agent": "skins-value/1.0", "Content-Type": "application/json"}), timeout=20) as r:
        return json.loads(r.read(30_000_000))


def resumir(descricoes, quantos):
    """Junta os itens iguais. `quantos`: {(classid, instanceid): quantidade}."""
    itens = {}
    for d in descricoes:
        q = quantos.get((d["classid"], d.get("instanceid", "0")), 0)
        if not q:
            continue
        marcas = {t.get("category"): t for t in d.get("tags", ())}
        item = itens.setdefault(d["market_hash_name"], {
            "id": d["market_hash_name"], "nome": d.get("market_name") or d["market_hash_name"], "quantos": 0, "imagem": d.get("icon_url", ""),
            "cor": marcas.get("Rarity", {}).get("color", ""), "skin": marcas.get("Type", {}).get("internal_name") in ARMAS})
        item["quantos"] += q
    return list(itens.values())


def _inventario(sid):
    descricoes, quantos, pagina = {}, {}, ""
    try:
        for _ in range(PAGINAS):
            d = _pedir(INVENTARIO.format(sid) + pagina)
            if not d:
                raise Falha("A Steam não devolveu o inventário agora. Tente de novo mais tarde.")
            for a in d.get("assets", ()):
                chave = a["classid"], a.get("instanceid", "0")
                quantos[chave] = quantos.get(chave, 0) + int(a.get("amount", 1))
            descricoes.update({(x["classid"], x.get("instanceid", "0")): x for x in d.get("descriptions", ())})
            if not d.get("more_items"):
                break
            pagina = f"&start_assetid={d['last_assetid']}"
            time.sleep(3)
    except HTTPError as erro:
        if erro.code == 429:
            raise Excesso(EXCESSO)
        if erro.code in (401, 403):
            raise Falha("Seu inventário está privado. Na Steam, abra Perfil > Editar perfil > Privacidade e deixe o inventário público.")
        raise
    return resumir(descricoes.values(), quantos)


def _precos(nomes):
    """{item: {mercado: dólares}}. Na Steam, o anúncio mais barato; sem nenhum, a mediana das vendas do dia."""
    saida = {}
    for i in range(0, len(nomes), LOTE):
        for nome, p in _pedir(PRECOS + "prices/batch", {"items": nomes[i:i + LOTE]}).get("data", {}).items():
            steam, buff = p.get("steam") or {}, p.get("buff") or {}
            saida[nome] = {"steam": steam.get("ask") or steam.get("median"), "buff": buff.get("ask")}
    return saida


def _ler(sid):
    try:
        return json.loads((PASTA / f"{sid}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"quando": 0, "inventario": 0, "itens": [], "dolar": None}


def _guardar(sid, dados):
    PASTA.mkdir(exist_ok=True)
    parte = PASTA / f"{sid}.parte"
    parte.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    os.replace(parte, PASTA / f"{sid}.json")


def carregar(sid, agora=False):
    """{quando, inventario, dolar, itens: [{id, nome, quantos, imagem, cor, skin, steam, buff}], erro, recusou}. `quando` é dos preços e
    `inventario`, da lista de itens. Com falha na internet, vale o que já se tinha."""
    with _trava:
        dados, erro, recusou = _ler(sid), "", False
        itens, quando = dados["itens"], dados.get("inventario", 0)
        try:
            if time.time() - quando > (PELO_BOTAO if agora else INVENTARIO_VALE):
                try:
                    if time.time() - dados.get("recusada", 0) < CHEIO:
                        raise Falha(EXCESSO)
                    itens, quando = _inventario(sid), int(time.time())
                except (Falha, OSError, ValueError, LookupError, TypeError) as falha:  # os preços do inventário antigo ainda servem
                    print("Skins:", repr(falha))
                    recusou = True
                    if isinstance(falha, Excesso):
                        dados["recusada"] = int(time.time())
                        _guardar(sid, dados)
                    erro = str(falha) if isinstance(falha, Falha) else "Não consegui falar com a Steam agora."
            if quando and (quando != dados.get("inventario") or time.time() - dados["quando"] > (PELO_BOTAO if agora else VALE)):
                precos = _precos([x["id"] for x in itens])
                try:
                    dolar = float(_pedir(DOLAR)[0]["valor"])
                except (OSError, ValueError, LookupError):
                    dolar = dados["dolar"]  # o de ontem serve
                dados = {"quando": int(time.time()), "inventario": quando, "dolar": dolar, "recusada": dados.get("recusada", 0),
                         "itens": [{**x, **precos.get(x["id"], dict.fromkeys(MERCADOS))} for x in itens]}
                _guardar(sid, dados)
        except (OSError, ValueError, LookupError, TypeError) as falha:
            print("Skins:", repr(falha))
            erro = "Não consegui consultar os preços agora. Confira a internet e tente de novo."
        return {**dados, "erro": erro, "recusou": recusou, "link": INVENTARIO.format(sid)}


def colar(sid, texto):
    """Inventário que o próprio jogador copiou do navegador, onde está com a conta dele aberta na Steam."""
    try:
        d = json.loads(texto)
    except ValueError:
        raise Falha("O texto não é a página inteira do inventário. Clique na página, use Ctrl+A e Ctrl+C e cole de novo.")
    if d is None:
        raise Falha("A Steam também recusou no navegador: a página só diz null. Confira se você entrou na Steam nele ou tente mais tarde.")
    try:
        quantos = {}
        for a in d["assets"]:
            chave = a["classid"], a.get("instanceid", "0")
            quantos[chave] = quantos.get(chave, 0) + int(a.get("amount", 1))
        itens = resumir(d["descriptions"], quantos)
    except (LookupError, TypeError, ValueError, AttributeError):
        itens = []
    if not itens:
        raise Falha("Esta página não traz nenhum item de CS2. Use o link desta tela.")
    with _trava:
        # os preços entram na próxima leitura; até lá, os itens já aparecem guardados
        _guardar(sid, {"quando": 0, "inventario": int(time.time()), "dolar": _ler(sid)["dolar"], "itens": [{**x, **dict.fromkeys(MERCADOS)} for x in itens]})
    return {"itens": sum(x["quantos"] for x in itens), "faltou": bool(d.get("more_items"))}


def historico(sid, item, mercado):
    """[[dia, dólares]] do último ano. Só de item que está no inventário guardado."""
    if mercado not in MERCADOS or item not in {x["id"] for x in _ler(sid)["itens"]}:
        raise Falha("Este item não está no seu inventário.")
    quando, pontos = _historicos.get((item, mercado), (0, None))
    if time.time() - quando > VALE:
        try:
            d = _pedir(PRECOS + "history", {"item": item, "marketplace": mercado, "interval": "daily",
                                            "from": str(date.today() - timedelta(365)), "to": str(date.today())})
            pontos = sorted([p["timestamp"][:10], round(p["price"], 4)] for p in d.get("data") or () if p.get("price"))
        except (OSError, ValueError, LookupError, TypeError) as falha:
            print("Skins:", repr(falha))
            raise Falha("Não consegui buscar o histórico agora. Tente de novo em alguns minutos.")
        _historicos[item, mercado] = time.time(), pontos
    return pontos
