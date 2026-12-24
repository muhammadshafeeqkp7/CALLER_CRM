@echo off
cd /d %~dp0
if not exist myvenv python -m venv myvenv
call myvenv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py runserver 0.0.0.0:8000
