@echo off
cd /d "%~dp0"
fc /b requirements.txt instalado.txt >nul 2>&1 && goto abrir
py -3.13 --version >nul 2>&1 || py install 3.13
py -3.13 -m pip install -r requirements.txt || goto erro
copy /y requirements.txt instalado.txt >nul
:abrir
start "" pyw -3.13 janela.py
exit /b
:erro
pause
