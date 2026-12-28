@echo off
rem Gera "Instalar-Analisador-CS2-X.Y.Z.exe" nesta pasta. A versao fica em motor\__init__.py (VERSAO_APP).
rem Precisa do Python 3.13 e do Inno Setup 6 (winget install JRSoftware.InnoSetup).
setlocal
cd /d "%~dp0"
set "PY=trabalho\venv\Scripts\python.exe"
set "INNO=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%INNO%" set "INNO=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%INNO%" echo Falta o Inno Setup 6. & goto erro
if not exist "%PY%" py -3.13 -m venv trabalho\venv || goto erro
"%PY%" -m pip install -q --disable-pip-version-check -r ..\requirements.txt pyinstaller || goto erro
rem versao com teste falhando nao vira instalador
pushd .. & "instalador\%PY%" -m unittest & popd
if errorlevel 1 goto erro
if not exist trabalho\MicrosoftEdgeWebview2Setup.exe curl -fsSL -o trabalho\MicrosoftEdgeWebview2Setup.exe "https://go.microsoft.com/fwlink/p/?LinkId=2124703" || goto erro
powershell -NoProfile -Command "$a = Get-AuthenticodeSignature 'trabalho\MicrosoftEdgeWebview2Setup.exe'; if ($a.Status -ne 'Valid' -or $a.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { exit 1 }" || (echo O instalador do WebView2 nao tem a assinatura da Microsoft. & goto erro)
"%PY%" -m PyInstaller --noconfirm --log-level WARN --distpath trabalho\pronto --workpath trabalho\temp analisador.spec || goto erro
rem abre o programa montado so para conferir se nenhuma biblioteca ficou de fora
start "" /wait "trabalho\pronto\Analisador CS2\Analisador CS2.exe" --conferir || goto erro
"%PY%" ..\janela.py --versao trabalho\versao.txt || goto erro
set /p VERSAO=<trabalho\versao.txt
"%INNO%" /Q "/DVersao=%VERSAO%" analisador.iss || goto erro
echo Pronto. O instalador esta nesta pasta.
exit /b 0
:erro
echo A montagem falhou.
exit /b 1
