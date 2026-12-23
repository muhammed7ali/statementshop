#!/usr/bin/env bash
# Build step for Render / Railway / any PaaS. Exit on first error.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py ensure_owner      # creates the owner login on first deploy (needs OWNER_EMAIL / OWNER_PASSWORD)
