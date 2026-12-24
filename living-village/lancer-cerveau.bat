@echo off
rem Lance le cerveau IA de Living Village. Laisse cette fenetre ouverte pendant que tu joues.
cd /d "%~dp0"
where python >nul 2>nul && (python cerveau.py) || ("%LOCALAPPDATA%\Programs\Python\Python312\python.exe" cerveau.py)
pause
