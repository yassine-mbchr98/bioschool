@echo off
rem BioSchool ID : lance le site (8000) et l application du telephone (8550).
cd /d "%~dp0"
title BioSchool ID
start "BioSchool ID - site" cmd /k "call venv\Scripts\activate.bat && python manage.py runserver 0.0.0.0:8000"
set BIOSCHOOL_SERVEUR=http://127.0.0.1:8000
start "BioSchool ID - application" /d "%~dp0application" cmd /k "call ..\venv\Scripts\activate.bat && flet run --web --host * --port 8550 src\main.py"
echo.
echo  BioSchool ID demarre (2 fenetres). Ne les fermez pas.
echo.
echo  Sur le telephone (meme WiFi), ouvrez dans Safari ou Chrome :
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do for /f "tokens=* delims= " %%b in ("%%a") do echo      http://%%b:8550
echo.
echo  iPhone : bouton Partager, puis "Sur l'ecran d'accueil".
echo.
pause
