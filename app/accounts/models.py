from datetime import date

from django.conf import settings
from django.db import models

from .roles import ROLE_CHOICES, STUDENT


class Profile(models.Model):
    NOTIFY_CHOICES = [("email", "이메일"), ("sms", "문자")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile", verbose_name="계정")
    name = models.CharField("이름", max_length=40)
    role = models.CharField("역할", max_length=12, choices=ROLE_CHOICES, default=STUDENT,
                            help_text="회원 목록의 '역할 바꾸기'로 바꾸면 관리자 화면 접근도 같이 맞춰져요.")
    phone = models.CharField("휴대전화", max_length=20)
    cert_acquired_on = models.DateField("수상구조사 자격 취득일", null=True, blank=True, help_text="회원이 직접 넣어요. 연합회 확인 여부는 아직 정하지 않았어요.")
    notify_by = models.CharField("보수교육 알림 방법", max_length=10, choices=NOTIFY_CHOICES, default="email")
    agreed_terms_at = models.DateTimeField("이용약관 동의 시각", null=True, blank=True)
    agreed_privacy_at = models.DateTimeField("개인정보 동의 시각", null=True, blank=True)
    created_at = models.DateTimeField("가입일", auto_now_add=True)

    class Meta:
        verbose_name = "회원 정보"
        verbose_name_plural = "회원 정보"

    def __str__(self):
        return f"{self.name} ({self.user.username})"

    @property
    def renewal_due(self):
        """보수교육 기한: 자격 취득일에서 2년."""
        d = self.cert_acquired_on
        if not d:
            return None
        try:
            return d.replace(year=d.year + 2)
        except ValueError:  # 2월 29일
            return date(d.year + 2, 2, 28)
