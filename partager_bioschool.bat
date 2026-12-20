@echo off
rem BioSchool ID : partage le site et l application par Internet (liens temporaires).
rem Ne pas lancer en meme temps que lancer_bioschool.bat (memes ports 8000 et 8550).
cd /d "%~dp0"
title BioSchool ID - partage par Internet
call venv\Scripts\activate.bat
python partager_bioschool.py
pause
