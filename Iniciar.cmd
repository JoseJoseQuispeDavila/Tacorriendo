@echo off
setlocal
cd /d "%~dp0"
set "TACO_ENV=demo"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto :error
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :error
)
".venv\Scripts\python.exe" -X utf8 manage.py migrate
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -X utf8 manage.py datos_demo
if errorlevel 1 goto :error
echo Carta: http://127.0.0.1:8016/
echo Personal: http://127.0.0.1:8016/ingreso/
echo Pulsa Ctrl+C para detener el servidor.
".venv\Scripts\python.exe" -X utf8 manage.py runserver --insecure --noreload 127.0.0.1:8016
if errorlevel 1 goto :error
exit /b 0

:error
echo Si ya abriste Tacorriendo, revisa http://127.0.0.1:8016/
pause
exit /b 1
