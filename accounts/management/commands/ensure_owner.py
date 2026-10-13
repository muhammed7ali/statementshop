"""
Create the shop owner's login from environment variables, only if it doesn't exist yet.

Free hosts give no shell, so this runs during deploy:
    OWNER_EMAIL=owner@shop.com OWNER_PASSWORD=...  python manage.py ensure_owner
It never changes an existing account's password. Remove OWNER_PASSWORD from the
environment after the first deploy and change the password inside the site.
"""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the owner (superuser) account from OWNER_EMAIL / OWNER_PASSWORD if it doesn't exist."

    def handle(self, *args, **options):
        email = os.environ.get("OWNER_EMAIL", "").strip().lower()
        password = os.environ.get("OWNER_PASSWORD", "")
        if not email or not password:
            self.stdout.write("OWNER_EMAIL / OWNER_PASSWORD not set — skipping.")
            return
        User = get_user_model()
        if User.objects.filter(email__iexact=email).exists():
            self.stdout.write(f"Owner {email} already exists — leaving it unchanged.")
            return
        User.objects.create_superuser(email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f"Created owner account {email}. Remove OWNER_PASSWORD from the environment now."))
