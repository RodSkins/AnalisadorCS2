# Receita do PyInstaller: junta o aplicativo e o Python em uma pasta. Quem chama é montar.bat.
from pathlib import Path

raiz = Path(SPECPATH).parent
# os .py do cálculo vão também soltos: a VERSAO das análises (motor/tarefas.py) sai do conteúdo deles
calculo = [(str(raiz / "motor" / f"{n}.py"), "motor") for n in ("analise", "avancado", "demo", "mapas", "mecanica", "placar", "replay", "raiox")]

a = Analysis(
    [str(raiz / "janela.py")],
    pathex=[str(raiz)],
    # só estas pastas: nada de historico.db, guardadas/ ou outro dado de quem monta
    datas=[(str(raiz / p), p) for p in ("web", "mapas", "icones")] + calculo,
    hiddenimports=["motor.demo", "motor.treino", "polars", "pyarrow", "_polars_runtime_compat"],
    # fica só a versão do polars que roda em qualquer processador; a comum exige AVX2 e fecha o programa sem ele
    excludes=["_polars_runtime_32", "PIL", "tkinter", "setuptools", "matplotlib", "IPython", "pytest"],
)
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Analisador CS2", console=False, upx=False,
          icon=str(raiz / "instalador" / "icone.ico"))
COLLECT(exe, a.binaries, a.datas, name="Analisador CS2", upx=False)
