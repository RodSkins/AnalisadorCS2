"""Abre o analisador em uma janela própria, sem navegador.

Instalado, este é o único programa que existe, então ele também faz o que no código é `python -m motor.X`:
`--ler demo|treino ...` lê uma demo; `--servidor <porta>` abre só o servidor; `--conferir` testa se nada ficou de fora;
`--versao <arquivo>` escreve o número da versão, para o montar.bat.
"""
import logging
import runpy
import sys
import threading
from motor import DADOS, VERSAO_APP
from motor.servidor import Servidor


def main():
    import webview

    def procurar():
        escolha = janela.create_file_dialog(webview.FileDialog.OPEN, file_types=("Demo CS2 (*.dem)",))
        return escolha[0] if escolha else None

    servidor = Servidor(procurar=procurar, fechar_janela=lambda: janela.destroy())
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    janela = webview.create_window("Analisador CS2", f"http://127.0.0.1:{servidor.porta}/", width=1200, height=720,
                                   min_size=(800, 560), maximized=servidor.tarefas.preferencias()["maximizada"], background_color="#141318")
    try:
        webview.start()
    finally:
        servidor.tarefas.fechar()


def conferir():
    import webview.platforms.winforms  # carrega o .NET e o WebView2, sem abrir janela
    import polars, pyarrow  # usadas por dentro do demoparser2
    from motor import conta, demo, treino
    if conta.CHAVE and conta.chave_secreta(conta.CHAVE):
        raise SystemExit("motor/conta.py tem uma chave secreta do Supabase. Troque pela publishable antes de distribuir.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--ler"] and sys.argv[2:3] in (["demo"], ["treino"]):
        sys.argv = sys.argv[2:]
        runpy.run_module(f"motor.{sys.argv[0]}", run_name="__main__")
        sys.exit()
    if sys.argv[1:2] == ["--servidor"]:
        from motor import servidor
        servidor.main(*sys.argv[2:3])
        sys.exit()
    if sys.argv[1:2] == ["--versao"]:
        open(sys.argv[2], "w").write(VERSAO_APP)
        sys.exit()
    if sys.argv[1:] == ["--conferir"]:
        conferir()
        sys.exit()
    logging.basicConfig(filename=DADOS / "janela.log", filemode="w", encoding="utf-8", level=logging.WARNING)
    try:
        main()
    except Exception:
        logging.exception("O aplicativo não abriu")
        raise
