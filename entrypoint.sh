#!/bin/sh
set -e
python manage.py migrate --noinput
python manage.py show_setup_code
exec honcho start
