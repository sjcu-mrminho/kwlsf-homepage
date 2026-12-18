import secrets

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Course(models.Model):
    code = models.SlugField("코드", unique=True, help_text="주소와 화면 연결에 쓰는 영문 이름")
    page = models.CharField("화면 주소", max_length=10, blank=True, help_text="과정 설명 화면 (예: m1-1)")
    name = models.CharField("과정 이름", max_length=80)
    summary = models.CharField("한 줄 설명", max_length=120, blank=True)
    hours = models.PositiveSmallIntegerField("교육시간", null=True, blank=True)
    fee_note = models.CharField("교육비 안내", max_length=200, blank=True, help_text="비워 두면 화면에 '확인 필요'로 나와요")
    order = models.PositiveSmallIntegerField("순서", default=0)
    is_active = models.BooleanField("보이기", default=True)

    class Meta:
        verbose_name = "교육과정"
        verbose_name_plural = "교육과정"
        ordering = ["order", "id"]

    def __str__(self):
        return self.name


class Venue(models.Model):
    name = models.CharField("교육장 이름", max_length=80)
    address = models.CharField("주소", max_length=200, blank=True)
    pool_info = models.CharField("수영장 정보", max_length=200, blank=True)
    map_url = models.URLField("지도 주소", blank=True)
    note = models.TextField("안내", blank=True)
    is_active = models.BooleanField("보이기", default=True)

    class Meta:
        verbose_name = "교육장"
        verbose_name_plural = "교육장"
        ordering = ["name"]

    def __str__(self):
        return self.name


class SessionQuerySet(models.QuerySet):
    def visible(self):
        today = timezone.localdate()
        return self.filter(is_published=True, course__is_active=True).filter(Q(ends_on__isnull=True) | Q(ends_on__gte=today))


class Session(models.Model):
    """교육 회차(반). 예: 수상구조사 2급 사전교육 10월 주말반."""

    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="sessions", verbose_name="과정")
    title = models.CharField("반 이름", max_length=80, help_text="예: 10월 주말반")
    allow_national = models.BooleanField("국비 신청 받기", default=False)
    allow_general = models.BooleanField("일반 신청 받기", default=True)
    starts_on = models.DateField("교육 시작일", null=True, blank=True)
    ends_on = models.DateField("교육 종료일", null=True, blank=True)
    schedule_note = models.CharField("요일과 시간", max_length=120, blank=True)
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True, related_name="sessions", verbose_name="교육장")
    # 예전에 비워 둔 반이 있을 수 있어 DB는 빈 값을 허용하지만, 관리자 화면에서는 꼭 넣어야 해요
    capacity = models.PositiveIntegerField("정원", null=True, blank=False, validators=[MinValueValidator(1)],
                                           help_text="꼭 넣어 주세요. 1명 이상이에요.")
    fee = models.PositiveIntegerField("교육비(원)", null=True, blank=True, help_text="비우면 '확인 필요'로 나와요")
    apply_start = models.DateTimeField("신청 시작", null=True, blank=True)
    apply_end = models.DateTimeField("신청 마감", null=True, blank=True)
    instructors = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="teaching_sessions", verbose_name="강사",
                                         help_text="이 반을 맡은 강사예요. 강사는 홈페이지 마이페이지의 '내 강의'에서 이 반 수강생을 봐요.")
    is_published = models.BooleanField("공개", default=True)
    created_at = models.DateTimeField("만든 날", auto_now_add=True)

    objects = SessionQuerySet.as_manager()

    class Meta:
        verbose_name = "교육일정(반)"
        verbose_name_plural = "교육일정(반)"
        ordering = ["starts_on", "id"]

    def __str__(self):
        return f"{self.course.name} {self.title}"

    def active_count(self):
        return self.applications.exclude(status=Application.CANCELLED).count()

    def seats_left(self):
        if self.capacity is None:
            return None
        return max(0, self.capacity - self.active_count())

    def hidden_reasons(self):
        """홈페이지 교육일정에 안 보이는 이유 목록. 비어 있으면 보여요."""
        out = []
        if not self.is_published:
            out.append("공개가 꺼져 있어요")
        if self.course_id and not self.course.is_active:
            out.append("과정의 '보이기'가 꺼져 있어요")
        if self.ends_on and self.ends_on < timezone.localdate():
            out.append("교육 종료일이 지났어요")
        return out

    def status(self):
        """(코드, 화면 글자)"""
        now = timezone.now()
        if self.apply_start and now < self.apply_start:
            return "upcoming", "모집 예정"
        if self.apply_end and now > self.apply_end:
            return "closed", "마감"
        if self.starts_on and timezone.localdate() >= self.starts_on and not self.apply_end:
            return "closed", "마감"
        if self.capacity is not None and self.seats_left() == 0:
            return "full", "정원 마감"
        return "open", "모집 중"

    def fundings(self):
        out = []
        if self.allow_national:
            out.append("국비")
        if self.allow_general:
            out.append("일반")
        return out


def completion_date(session):
    """수료일: 교육이 끝났으면 종료일, 아직 진행 중이면 오늘."""
    today = timezone.localdate()
    end = session.ends_on
    return end if end and end < today else today


def new_number():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 헷갈리는 글자(0, O, 1, I) 뺌
    return "K" + "".join(secrets.choice(alphabet) for _ in range(7))


WEEKDAYS = "월화수목금토일"


class SessionDay(models.Model):
    """반의 하루 일정. 이론 날과 수영장 실습 날을 나눠 적어요."""

    THEORY, PRACTICE = "theory", "practice"
    KINDS = [(THEORY, "이론"), (PRACTICE, "수영장 실습")]

    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="days", verbose_name="반")
    date = models.DateField("날짜")
    kind = models.CharField("구분", max_length=10, choices=KINDS, default=PRACTICE)
    topic = models.CharField("내용", max_length=80, blank=True, help_text="예: 심폐소생술")
    start_time = models.TimeField("시작 시각", null=True, blank=True)
    end_time = models.TimeField("끝 시각", null=True, blank=True)
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True, related_name="days",
                              verbose_name="장소", help_text="비우면 반의 교육장")

    class Meta:
        verbose_name = "날짜별 일정"
        verbose_name_plural = "날짜별 일정 (이론, 수영장 실습)"
        ordering = ["date", "start_time", "id"]

    def __str__(self):
        return f"{self.date} {self.get_kind_display()}"

    def to_json(self):
        place = self.venue or self.session.venue
        t = ""
        if self.start_time:
            t = self.start_time.strftime("%H:%M") + (" ~ " + self.end_time.strftime("%H:%M") if self.end_time else "")
        return {"date": self.date.isoformat(), "weekday": WEEKDAYS[self.date.weekday()], "kind": self.kind,
                "kind_label": self.get_kind_display(), "topic": self.topic, "time": t,
                "venue": place.name if place else ""}


class Application(models.Model):
    APPLIED, CONFIRMED, COMPLETED, CANCELLED = "applied", "confirmed", "completed", "cancelled"
    STATUS_CHOICES = [(APPLIED, "접수"), (CONFIRMED, "확정"), (COMPLETED, "수료"), (CANCELLED, "취소")]
    PAY_CHOICES = [("unpaid", "입금 전"), ("paid", "입금 확인"), ("waived", "해당 없음")]
    FUNDING_CHOICES = [("국비", "국비"), ("일반", "일반")]

    number = models.CharField("신청번호", max_length=12, unique=True, default=new_number, editable=False)
    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name="applications", verbose_name="교육일정")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="applications", verbose_name="회원")
    name = models.CharField("이름", max_length=40)
    birth = models.DateField("생년월일")
    phone = models.CharField("휴대전화", max_length=20)
    email = models.EmailField("이메일", blank=True)
    funding = models.CharField("지원 구분", max_length=4, choices=FUNDING_CHOICES)
    status = models.CharField("상태", max_length=12, choices=STATUS_CHOICES, default=APPLIED)
    payment_status = models.CharField("결제", max_length=10, choices=PAY_CHOICES, default="unpaid", help_text="실제 결제 연동은 아직 없어요. 입금을 확인하면 관리자가 바꿔요.")
    fee = models.PositiveIntegerField("교육비(신청 당시)", null=True, blank=True)
    completed_on = models.DateField("수료일", null=True, blank=True)
    admin_note = models.TextField("관리자 메모", blank=True)
    agreed_privacy_at = models.DateTimeField("개인정보 동의 시각")
    created_at = models.DateTimeField("신청일", auto_now_add=True)
    cancelled_at = models.DateTimeField("취소일", null=True, blank=True)

    class Meta:
        verbose_name = "수강신청"
        verbose_name_plural = "수강신청"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["session", "phone"], condition=~Q(status="cancelled"), name="one_active_application_per_phone",
                                    violation_error_message="이 반에 같은 휴대전화 번호로 받은 신청이 이미 있어요."),
        ]

    def __str__(self):
        return f"{self.number} {self.name}"

    def can_cancel(self):
        if self.status not in (self.APPLIED, self.CONFIRMED):
            return False
        start = self.session.starts_on
        return not (start and timezone.localdate() >= start)

    def next_step(self):
        if self.status == self.CANCELLED:
            return ""
        if self.status == self.COMPLETED:
            return "수료증 내려받기"
        if self.payment_status == "unpaid":
            return "입금 안내를 기다려 주세요"
        if self.status == self.APPLIED:
            return "연합회 확인을 기다려 주세요"
        return "교육 첫날 참석"
