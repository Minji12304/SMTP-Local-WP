@echo off
title Arreglar correos ex31.net
where py >nul 2>nul
if %errorlevel%==0 goto correr_py
where python >nul 2>nul
if %errorlevel%==0 goto correr_python
echo.
echo   No se encontro Python en este PC.
echo   1) Entra a https://www.python.org/downloads/
echo   2) Instala y marca la casilla "Add Python to PATH"
echo   3) Vuelve a hacer doble clic en este archivo.
goto fin
:correr_py
py "%~dp0arreglar_correos.py"
goto fin
:correr_python
python "%~dp0arreglar_correos.py"
:fin
echo.
pause
