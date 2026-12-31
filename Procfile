web: gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 4 --access-logfile /dev/null
bot: python manage.py runbot
