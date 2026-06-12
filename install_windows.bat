@echo off
cd /d %~dp0
py -3.11 -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo Installation terminee.
echo Lancez: python main.py
echo Ou avec commandes vocales: python main.py --voice
pause
