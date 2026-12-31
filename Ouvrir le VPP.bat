@echo off
rem Ouvre le VPP de cours dans le navigateur. Au premier lancement, uv telecharge Python et les bibliotheques ; ensuite, tout est sur l ordinateur.
cd /d "%~dp0"
where uvx >nul 2>nul || (echo Il faut d abord installer uv : https://docs.astral.sh/uv/ & pause & exit /b 1)
echo Le VPP s ouvre dans ton navigateur. Garde cette fenetre ouverte ; ferme-la pour l arreter.
uvx marimo@0.26.1 run --sandbox %* app.py
pause
