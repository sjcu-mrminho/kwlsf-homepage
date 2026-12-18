"""여러 작업이 동시에 떠도 DB 구조 변경이 한 번만 돌도록 PostgreSQL 잠금을 걸고 migrate 해요."""
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection

LOCK_ID = 727272  # 이 앱의 migrate 전용 잠금 번호


class Command(BaseCommand):
    help = "DB 잠금을 걸고 migrate 를 실행해요."

    def handle(self, *args, **options):
        with connection.cursor() as cur:
            self.stdout.write("migrate 잠금을 기다려요...")
            cur.execute("SELECT pg_advisory_lock(%s)", [LOCK_ID])
            try:
                call_command("migrate", interactive=False, verbosity=1)
            finally:
                cur.execute("SELECT pg_advisory_unlock(%s)", [LOCK_ID])
