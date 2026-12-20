@echo off
rem BioSchool ID : construit le fichier .aab (Android) pour Google Play.
rem La premiere fois : 30 a 60 minutes et une bonne connexion Internet.
cd /d "%~dp0"
title BioSchool ID - construction Android (.aab)
if not exist venv\Scripts\activate.bat (
  echo [ERREUR] Dossier venv introuvable ici : %~dp0
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
python construire_aab.py
pause
