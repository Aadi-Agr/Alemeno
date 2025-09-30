# Credit Approval System (Django + DRF + Celery)
Starter implementation of the credit approval system assignment.

Contents:
- Django 4+ with Django REST Framework
- PostgreSQL configuration via env vars
- Celery + Redis for background ingestion of provided Excel files
- Docker & docker-compose to run the system

Important:
- Place the provided `customer_data.xlsx` and `loan_data.xlsx` in `/mnt/data/` when running with Docker (the compose mounts /mnt/data into the container).
- Update `.env` values (or set environment variables) as needed.

Quick start (local, without Docker):
1. Create a venv, install requirements from requirements.txt
2. Set env vars (DJANGO_SECRET_KEY, POSTGRES_*, REDIS_URL)
3. Run migrations: `python manage.py migrate`
4. Start server: `python manage.py runserver`

With Docker (recommended):
`docker compose up --build`

# Alemeno
