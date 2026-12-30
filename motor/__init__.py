"""Motor em Python: lê as demos, calcula os números e serve a interface (pasta web/)."""
import os, sys
from pathlib import Path

VERSAO_APP = "1.6.0"  # a do instalador e a da release (vX.Y.Z); aumentar antes de montar uma versão nova
INSTALADO = getattr(sys, "frozen", False)  # aberto pelo .exe do instalador, e não pelo código
RAIZ = Path(__file__).resolve().parent.parent
# o que o aplicativo grava. Instalado, fica fora da pasta do programa, para sobreviver a atualizações
DADOS = Path(os.environ["LOCALAPPDATA"]) / "AnalisadorCS2" if INSTALADO else RAIZ
DADOS.mkdir(parents=True, exist_ok=True)
