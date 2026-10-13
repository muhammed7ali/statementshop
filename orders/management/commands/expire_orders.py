from django.core.management.base import BaseCommand

from orders.services import expire_stale_orders


class Command(BaseCommand):
    help = "Cancel unpaid orders past the expiry window and return their stock. Run hourly via cron."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"Expired {expire_stale_orders()} unpaid order(s)."))
