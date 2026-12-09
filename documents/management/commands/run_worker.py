"""Fon worker'i. Hozircha faqat sikl; indekslash keyingi bosqichda qo'shiladi."""
import time

from django.core.management.base import BaseCommand

POLL_SECONDS = 2


class Command(BaseCommand):
    help = "Yuklangan hujjatlarni indekslaydigan fon worker'ini ishga tushiradi."

    def handle(self, *args, **options):
        self.stdout.write("Worker started")
        while True:
            time.sleep(POLL_SECONDS)
