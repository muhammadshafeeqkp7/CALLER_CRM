FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN DJANGO_SECRET_KEY=build API_KEY=build python manage.py collectstatic --noinput
CMD ["sh","-c","python manage.py migrate && gunicorn caller_crm.wsgi -b 0.0.0.0:${PORT:-8000}"]
