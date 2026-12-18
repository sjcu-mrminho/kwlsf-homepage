"""내 컴퓨터에서 화면을 시험해 보려고 [예시] 데이터를 넣어요. 운영 DB에서는 쓰지 마세요."""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from community.models import Notice
from edu.models import Course, Session, Venue


class Command(BaseCommand):
    help = "[예시] 교육장, 교육일정, 공지를 넣어요 (내 컴퓨터 전용)."

    def handle(self, *args, **options):
        if settings.APP_ENV == "production":
            raise CommandError("운영 환경에서는 예시 데이터를 넣지 않아요.")
        today = timezone.localdate()
        venue, _ = Venue.objects.get_or_create(name="[예시] 교육장", defaults={"address": "주소는 관리자 화면에서 바꿔 주세요"})
        course = Course.objects.get(code="lifeguard2")
        for i, title in enumerate(["[예시] 다음 달 주말반", "[예시] 다다음 달 주말반"], start=1):
            start = today + timedelta(days=30 * i)
            Session.objects.get_or_create(
                course=course, title=title,
                defaults={"starts_on": start, "ends_on": start + timedelta(days=14), "schedule_note": "토, 일 09:00 ~ 18:00",
                          "venue": venue, "capacity": 20, "allow_national": True, "allow_general": True,
                          "apply_end": timezone.now() + timedelta(days=20 * i)},
            )
        Notice.objects.get_or_create(title="[예시] 공지 글이에요", defaults={"body": "관리자 화면의 공지사항에서 쓰고 고칠 수 있어요.", "is_pinned": True})
        self.stdout.write(self.style.SUCCESS("예시 데이터를 넣었어요. 관리자 화면에서 지울 수 있어요."))
