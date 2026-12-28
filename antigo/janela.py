"""Abre o analisador em uma janela própria, sem navegador."""
import socket, subprocess, sys, time
from pathlib import Path
from urllib.request import urlopen
import webview

PASTA = Path(__file__).resolve().parent


AVISO = ('<body style="background:#141318;color:#e5e7eb;font:20px sans-serif;display:flex;'
         'align-items:center;justify-content:center;height:90vh">{}</body>')


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    porta = porta_livre()
    url = f"http://127.0.0.1:{porta}"
    with open(PASTA / "janela.log", "w", encoding="utf-8") as log:
        servidor = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless=true", "--server.fileWatcherType=none",
             "--server.address=127.0.0.1", f"--server.port={porta}"],
            cwd=PASTA, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        def esperar(janela):
            for _ in range(240):
                if servidor.poll() is not None:
                    break
                try:
                    urlopen(url + "/_stcore/health", timeout=1).close()
                    janela.load_url(url)
                    return
                except OSError:
                    time.sleep(0.25)
            janela.load_html(AVISO.format("O app não iniciou. Veja o arquivo janela.log."))

        try:
            janela = webview.create_window("Analisador CS2", html=AVISO.format("Carregando o Analisador CS2..."),
                                           width=1200, height=720, min_size=(800, 560), maximized=True,
                                           background_color="#141318")
            webview.start(esperar, janela)
        finally:
            servidor.terminate()


if __name__ == "__main__":
    main()
