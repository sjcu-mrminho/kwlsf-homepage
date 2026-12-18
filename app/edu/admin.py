import csv

from django import forms
from django.contrib import admin, messages
from django.db.models import Count, Q
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from accounts.roles import INSTRUCTOR

from datetime import timedelta

from .models import Application, Course, Session, SessionDay, Venue, completion_date


def badge(cls, text):
    return format_html('<span class="kw-badge {}">{}</span>', cls, text)


# ---------- 교육과정 ----------
@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "summary", "hours_text", "fee_text", "n_sessions", "order", "is_active")
    list_display_links = ("name",)
    list_editable = ("order", "is_active")
    search_fields = ("name", "summary")
    fieldsets = (
        (None, {"fields": ("name", "summary", "hours", "fee_note", "is_active", "order")}),
        ("홈페이지 연결", {"fields": ("code", "page"), "classes": ("collapse",),
                     "description": "주소와 화면을 잇는 값이에요. 보통은 바꾸지 않아요."}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_n=Count("sessions"))

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not obj.is_active and obj.sessions.exists():
            messages.warning(request, f"'{obj}' 과정을 숨겨서 이 과정의 일정이 홈페이지 교육일정과 수강신청에서 빠져요. "
                                      "과정 안내 화면에는 '지금 운영하지 않아요'로 나와요.")

    @admin.display(description="교육시간", ordering="hours")
    def hours_text(self, obj):
        return f"{obj.hours}시간" if obj.hours else "-"

    @admin.display(description="교육비 안내")
    def fee_text(self, obj):
        return obj.fee_note or format_html('<span class="quiet">확인 필요</span>')

    @admin.display(description="일정 수", ordering="_n")
    def n_sessions(self, obj):
        url = reverse("admin:edu_session_changelist") + f"?course__id__exact={obj.pk}"
        return format_html('<a href="{}">{}개</a>', url, obj._n)


# ---------- 교육장 ----------
@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "address", "pool_info", "is_active")
    list_editable = ("is_active",)
    search_fields = ("name", "address")


# ---------- 교육일정(반) ----------
class PhaseFilter(admin.SimpleListFilter):
    title = "진행 단계"
    parameter_name = "phase"

    def lookups(self, request, model_admin):
        return [("before", "시작 전"), ("now", "진행 중"), ("done", "끝남")]

    def queryset(self, request, qs):
        today = timezone.localdate()
        if self.value() == "before":
            return qs.filter(Q(starts_on__gt=today) | Q(starts_on__isnull=True))
        if self.value() == "now":
            return qs.filter(starts_on__lte=today).filter(Q(ends_on__gte=today) | Q(ends_on__isnull=True))
        if self.value() == "done":
            return qs.filter(ends_on__lt=today)
        return qs


def teacher_users():
    from django.contrib.auth.models import User
    return User.objects.filter(Q(profile__role=INSTRUCTOR) | Q(is_staff=True)).select_related("profile").order_by("profile__name", "username")


def person_label(u):
    name = getattr(getattr(u, "profile", None), "name", "")
    return f"{name} ({u.username})" if name else u.username


class TeacherFilter(admin.SimpleListFilter):
    title = "강사"
    parameter_name = "teacher"

    def lookups(self, request, model_admin):
        return [(str(u.pk), person_label(u)) for u in teacher_users()]

    def queryset(self, request, qs):
        return qs.filter(instructors__pk=self.value()) if self.value() else qs


class DayFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        s = self.instance
        for f in self.forms:
            d = getattr(f, "cleaned_data", None) or {}
            if not d or d.get("DELETE") or not d.get("date"):
                continue
            if (s.starts_on and d["date"] < s.starts_on) or (s.ends_on and d["date"] > s.ends_on):
                f.add_error("date", "교육 시작일과 종료일 사이 날짜가 아니에요.")
            a, b = d.get("start_time"), d.get("end_time")
            if a and b and b <= a:
                f.add_error("end_time", "끝 시각이 시작 시각보다 빨라요.")


class SessionDayInline(admin.TabularInline):
    model = SessionDay
    formset = DayFormSet
    fields = ("date", "kind", "topic", "start_time", "end_time", "venue")
    autocomplete_fields = ("venue",)
    extra = 0
    classes = ("kw-days",)


class ApplicationInline(admin.TabularInline):
    model = Application
    fields = ("number", "name", "phone", "funding", "status", "payment_status")
    readonly_fields = fields
    extra = 0
    max_num = 0
    can_delete = False
    show_change_link = True
    verbose_name_plural = "이 반 신청자 (취소 포함)"


class SessionForm(forms.ModelForm):
    """저장하기 전에 홈페이지에 안 보이거나 신청을 못 받는 일정인지 한 번 더 확인받아요."""
    confirm_save = forms.BooleanField(
        label="위 내용을 확인했어요. 이대로 저장할게요", required=False, widget=forms.HiddenInput)
    fill_days = forms.BooleanField(
        label="토·일·금·토·일 다섯 날 채우기", required=False,
        help_text="2급처럼 토, 일, 금, 토, 일로 하는 반에 써요. 교육 시작일(토요일)부터 다섯 날을 날짜별 일정에 넣고, "
                  "첫 토요일과 마지막 일요일(심폐소생술)은 이론, 나머지 세 날은 수영장 실습으로 넣어요. "
                  "반마다 다르면 아래 표에서 구분만 바꿔 주세요. 교육 종료일도 마지막 날로 맞춰요. "
                  "날짜별 일정이 이미 있으면 넣지 않아요. 1급은 정해진 틀이 없어서 쓸 수 없어요.")
    copy_from = forms.ModelChoiceField(
        label="이전 반 일정 복사", required=False, queryset=Session.objects.none(),
        help_text="고른 반의 날짜별 일정(구분, 내용, 시각, 장소)을 이 반 교육 시작일에 맞춰 옮겨 넣어요. "
                  "날짜는 요일 간격 그대로 밀려요. 날짜별 일정이 이미 있으면 넣지 않아요.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Session.objects.filter(days__isnull=False).distinct().select_related("course").order_by("-starts_on")
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        self.fields["copy_from"].queryset = qs
        self.fields["copy_from"].label_from_instance = (
            lambda o: f"{o.course.name} {o.title} ({o.starts_on or '날짜 미정'})")

    class Meta:
        model = Session
        fields = "__all__"

    def clean(self):
        data = super().clean()
        s, e = data.get("starts_on"), data.get("ends_on")
        a0, a1 = data.get("apply_start"), data.get("apply_end")
        if s and e and e < s:
            self.add_error("ends_on", "교육 종료일이 시작일보다 빨라요.")
        if a0 and a1 and a1 <= a0:
            self.add_error("apply_end", "신청 마감이 신청 시작보다 빨라요.")
        has_days = bool(self.instance.pk and self.instance.days.exists())
        if (data.get("fill_days") or data.get("copy_from")) and has_days:
            self.add_error("fill_days" if data.get("fill_days") else "copy_from",
                           "날짜별 일정이 이미 있어서 넣지 않아요. 아래 표에서 직접 고치거나, 날짜를 모두 지운 뒤 다시 해 주세요.")
        if data.get("fill_days") and data.get("copy_from"):
            self.add_error("copy_from", "다섯 날 채우기와 이전 반 복사 중 하나만 골라 주세요.")
        elif data.get("copy_from"):
            src = data["copy_from"]
            first = src.days.order_by("date").first()
            if not s:
                self.add_error("copy_from", "교육 시작일을 먼저 넣어 주세요.")
            elif first and not has_days:
                last = src.days.order_by("-date").first()
                data["ends_on"] = e = s + (last.date - first.date)
        if data.get("fill_days") and data.get("course") and data["course"].code == "lifeguard1":
            self.add_error("fill_days", "1급은 정해진 틀이 없어요. 아래 표에 날짜를 하나씩 넣거나 '이전 반 일정 복사'를 써 주세요.")
        elif data.get("fill_days") and not data.get("copy_from"):
            if not s:
                self.add_error("fill_days", "교육 시작일(토요일)을 먼저 넣어 주세요.")
            elif s.weekday() != 5:
                self.add_error("fill_days", "교육 시작일이 토요일일 때만 채울 수 있어요.")
            elif not has_days:
                data["ends_on"] = e = s + timedelta(days=8)
        if self.errors or data.get("confirm_save"):
            return data
        warns = self.save_warnings(data)
        if warns:
            self.fields["confirm_save"].widget = forms.CheckboxInput()
            raise forms.ValidationError(
                ["저장하기 전에 확인해 주세요."] + warns +
                ["이대로 괜찮으면 바로 아래 '이대로 저장할게요'에 체크하고 다시 저장해 주세요."])
        return data

    WATCHED = ("course", "is_published", "starts_on", "ends_on", "apply_start", "apply_end", "capacity")

    def save_warnings(self, data):
        if self.instance.pk and not set(self.changed_data) & set(self.WATCHED):
            return []  # 메모나 강사만 고칠 때는 다시 묻지 않아요 (진행 중인 반이 '마감'인 건 당연해서)
        today, now = timezone.localdate(), timezone.now()
        fmt = lambda d: timezone.localtime(d).strftime("%Y-%m-%d %H:%M") if hasattr(d, "hour") else d.isoformat()
        hidden = []
        course = data.get("course")
        if not data.get("is_published"):
            hidden.append("'공개'가 꺼져 있어요.")
        if course and not course.is_active:
            hidden.append(f"'{course}' 과정의 '보이기'가 꺼져 있어요.")
        e = data.get("ends_on")
        if e and e < today:
            hidden.append(f"교육 종료일({fmt(e)})이 오늘보다 앞이에요.")
        if hidden:
            return ["이 일정은 홈페이지 교육일정에 보이지 않아요. " + " ".join(hidden)]
        s, a0, a1 = data.get("starts_on"), data.get("apply_start"), data.get("apply_end")
        if a0 and now < a0:
            return []  # 신청 시작을 일부러 뒤로 잡은 경우라 묻지 않아요
        if a1 and now > a1:
            return [f"신청 마감({fmt(a1)})이 지나서 '마감'으로 보이고 신청을 받을 수 없어요. "
                    "신청을 받으려면 신청 마감을 오늘 이후로 바꿔 주세요."]
        if s and today >= s and not a1:
            return [f"교육 시작일({fmt(s)})이 오늘이거나 지나서 '마감'으로 보이고 신청을 받을 수 없어요. "
                    "신청을 받으려면 시작일을 오늘 이후로 바꾸거나, 신청 마감을 따로 넣어 주세요."]
        cap = data.get("capacity")
        if cap is not None and self.instance.pk and self.instance.active_count() >= cap:
            return [f"정원({cap}명)이 이미 찼어요. '정원 마감'으로 보이고 신청을 받을 수 없어요."]
        return []


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    form = SessionForm
    list_display = ("course", "title", "period", "venue", "teachers", "fill", "state", "on_site")
    list_display_links = ("course", "title")
    list_filter = (PhaseFilter, "course", "is_published", "venue", TeacherFilter)
    search_fields = ("title", "course__name", "instructors__profile__name")
    list_select_related = ("course", "venue")
    autocomplete_fields = ("venue",)
    filter_horizontal = ("instructors",)
    ordering = ("-starts_on",)
    inlines = [SessionDayInline, ApplicationInline]
    fieldsets = (
        (None, {"fields": ("course", "title", "is_published", "confirm_save")}),
        ("일정과 장소", {"fields": ("starts_on", "ends_on", "fill_days", "copy_from", "schedule_note", "venue"),
                    "description": "이론 날과 수영장 실습 날은 아래 '날짜별 일정' 표에 적어요."}),
        ("강사", {"fields": ("instructors",),
                "description": "목록에는 역할이 강사나 관리자인 회원만 나와요. 회원 목록에서 역할을 바꿀 수 있어요."}),
        ("신청 받기", {"fields": ("apply_start", "apply_end", "capacity", "fee", "allow_national", "allow_general")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("instructors__profile", "days").annotate(
            _n=Count("applications", filter=~Q(applications__status=Application.CANCELLED)))

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "instructors":
            kwargs["queryset"] = teacher_users()
            field = super().formfield_for_manytomany(db_field, request, **kwargs)
            field.label_from_instance = person_label
            return field
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    @admin.display(description="기간", ordering="starts_on")
    def period(self, obj):
        if not obj.starts_on:
            return "미정"
        a = obj.starts_on.strftime("%Y-%m-%d")
        text = a if not obj.ends_on or obj.ends_on == obj.starts_on else f"{a} ~ {obj.ends_on:%m-%d}"
        days = list(obj.days.all())
        if not days:
            return text
        th = sum(d.kind == SessionDay.THEORY for d in days)
        return format_html('{}<br><small class="quiet">이론 {}일, 실습 {}일</small>', text, th, len(days) - th)

    @admin.display(description="강사")
    def teachers(self, obj):
        names = [getattr(getattr(u, "profile", None), "name", "") or u.username for u in obj.instructors.all()]
        return ", ".join(names) or format_html('<span class="quiet">미정</span>')

    @admin.display(description="신청", ordering="_n")
    def fill(self, obj):
        url = reverse("admin:edu_application_changelist") + f"?session__id__exact={obj.pk}"
        if obj.capacity:
            pct = min(100, round(obj._n * 100 / obj.capacity))
            return format_html('<a href="{}"><span class="kw-bar"><i style="width:{}%"></i></span>{} / {}</a>', url, pct, obj._n, obj.capacity)
        return format_html('<a href="{}">{}명</a>', url, obj._n)

    @admin.display(description="모집")
    def state(self, obj):
        code, label = obj.status()
        return badge(code, label)

    @admin.display(description="홈페이지", ordering="is_published")
    def on_site(self, obj):
        why = obj.hidden_reasons()
        if not why:
            return badge("open", "보여요")
        return format_html('{}<br><small class="quiet">{}</small>', badge("closed", "안 보여요"), ", ".join(why))

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "course":
            # 숨긴 과정은 새로 고르지 않게 (이미 그 과정에 걸린 일정은 그대로 열려요)
            oid = request.resolver_match.kwargs.get("object_id") if request.resolver_match else None
            q = Q(is_active=True) | (Q(sessions__pk=oid) if oid else Q(pk__in=[]))
            kwargs["queryset"] = Course.objects.filter(q).distinct()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        s = form.instance
        if form.cleaned_data.get("fill_days") and not s.days.exists():
            gaps = [0, 1, 6, 7, 8]
            theory = {0: "", 4: "심폐소생술"}
            SessionDay.objects.bulk_create([
                SessionDay(session=s, date=s.starts_on + timedelta(days=g),
                           kind=SessionDay.THEORY if i in theory else SessionDay.PRACTICE,
                           topic=theory.get(i, ""))
                for i, g in enumerate(gaps)])
            messages.info(request, "날짜별 일정 다섯 날을 채웠어요. 첫 토요일과 마지막 일요일(심폐소생술)은 이론, "
                                   "나머지는 수영장 실습이에요. 이번 반이 다르면 이 반을 다시 열어 '날짜별 일정' 표에서 구분을 바꿔 주세요.")
        src = form.cleaned_data.get("copy_from")
        if src and not s.days.exists() and s.starts_on:
            src_days = list(src.days.order_by("date", "start_time"))
            if src_days:
                base = src_days[0].date
                SessionDay.objects.bulk_create([
                    SessionDay(session=s, date=s.starts_on + (d.date - base), kind=d.kind, topic=d.topic,
                               start_time=d.start_time, end_time=d.end_time, venue=d.venue)
                    for d in src_days])
                messages.info(request, f"'{src}' 반의 날짜별 일정 {len(src_days)}일을 옮겨 넣었어요. 날짜와 구분을 한 번 확인해 주세요.")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        why = obj.hidden_reasons()
        if why:
            messages.warning(request, f"'{obj}' 일정은 홈페이지에 보이지 않아요: {', '.join(why)}.")
        elif obj.status()[0] != "open":
            messages.info(request, f"'{obj}' 일정은 교육일정에 보이지만, 지금은 '{obj.status()[1]}'이라 수강신청에서는 고를 수 없어요.")


# ---------- 수강신청 ----------
class TodoFilter(admin.SimpleListFilter):
    title = "처리할 일"
    parameter_name = "todo"

    def lookups(self, request, model_admin):
        return [("new", "새 신청 (확정 전)"), ("unpaid", "입금 확인 대기"), ("complete", "수료 처리 대기")]

    def queryset(self, request, qs):
        today = timezone.localdate()
        if self.value() == "new":
            return qs.filter(status=Application.APPLIED)
        if self.value() == "unpaid":
            return qs.filter(payment_status="unpaid").exclude(status__in=(Application.CANCELLED, Application.COMPLETED))
        if self.value() == "complete":
            return qs.filter(status=Application.CONFIRMED, session__ends_on__lt=today)
        return qs


class MemberFilter(admin.SimpleListFilter):
    title = "회원 여부"
    parameter_name = "member"

    def lookups(self, request, model_admin):
        return [("yes", "회원"), ("no", "비회원")]

    def queryset(self, request, qs):
        if self.value() == "yes":
            return qs.filter(user__isnull=False)
        if self.value() == "no":
            return qs.filter(user__isnull=True)
        return qs


@admin.action(description="확정으로 바꾸기")
def mark_confirmed(modeladmin, request, queryset):
    n = queryset.filter(status=Application.APPLIED).update(status=Application.CONFIRMED)
    messages.success(request, f"{n}건을 확정했어요.")


@admin.action(description="입금 확인으로 바꾸기")
def mark_paid(modeladmin, request, queryset):
    n = queryset.exclude(status=Application.CANCELLED).update(payment_status="paid")
    messages.success(request, f"{n}건을 입금 확인으로 바꿨어요.")


@admin.action(description="수료로 바꾸기 (확정된 신청, 교육 시작 뒤)")
def mark_completed(modeladmin, request, queryset):
    today = timezone.localdate()
    n = skipped = 0
    for a in queryset.select_related("session"):
        if a.status == Application.COMPLETED:
            continue
        if a.status != Application.CONFIRMED or not a.session.starts_on or a.session.starts_on > today:
            skipped += 1
            continue
        a.status, a.completed_on = Application.COMPLETED, completion_date(a.session)
        a.save(update_fields=["status", "completed_on"])
        n += 1
    if n:
        messages.success(request, f"{n}건을 수료로 바꿨어요. 수료일은 교육 종료일(아직 안 끝났으면 오늘)로 넣었어요.")
    if skipped:
        messages.warning(request, f"{skipped}건은 바꾸지 않았어요. 확정된 신청이면서 교육이 시작된 반만 수료로 바꿀 수 있어요.")


@admin.action(description="취소로 바꾸기")
def mark_cancelled(modeladmin, request, queryset):
    n = queryset.exclude(status__in=(Application.CANCELLED, Application.COMPLETED)).update(
        status=Application.CANCELLED, cancelled_at=timezone.now())
    messages.success(request, f"{n}건을 취소했어요.")


@admin.action(description="엑셀용 CSV로 내려받기")
def export_csv(modeladmin, request, queryset):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="applications-{timezone.localdate():%Y%m%d}.csv"'
    resp.write("\ufeff")  # 엑셀에서 한글이 깨지지 않게
    w = csv.writer(resp)
    w.writerow(["신청번호", "과정", "반", "이름", "생년월일", "휴대전화", "이메일", "지원 구분", "상태", "결제", "교육비", "수료일", "신청일", "회원 아이디"])
    for a in queryset.select_related("session__course", "user"):
        w.writerow([a.number, a.session.course.name, a.session.title, a.name, a.birth, a.phone, a.email, a.funding,
                    a.get_status_display(), a.get_payment_status_display(), a.fee or "", a.completed_on or "",
                    timezone.localtime(a.created_at).strftime("%Y-%m-%d %H:%M"), a.user.username if a.user else ""])
    return resp


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("number", "name", "phone", "course_name", "session_title", "funding", "status_badge", "pay_badge", "created")
    list_display_links = ("number", "name")
    list_filter = (TodoFilter, "status", "payment_status", "funding", MemberFilter, "session__course", "session")
    search_fields = ("number", "name", "phone", "email", "session__title")
    list_select_related = ("session__course", "user")
    list_per_page = 50
    readonly_fields = ("number", "user", "agreed_privacy_at", "created_at", "cancelled_at")
    autocomplete_fields = ()
    actions = [mark_confirmed, mark_paid, mark_completed, mark_cancelled, export_csv]
    date_hierarchy = "created_at"
    fieldsets = (
        ("처리 상태", {"fields": ("status", "payment_status", "fee", "completed_on", "admin_note")}),
        ("신청한 반", {"fields": ("number", "session", "funding")}),
        ("신청자", {"fields": ("name", "birth", "phone", "email", "user")}),
        ("기록", {"fields": ("agreed_privacy_at", "created_at", "cancelled_at"), "classes": ("collapse",)}),
    )

    @admin.display(description="과정", ordering="session__course__order")
    def course_name(self, obj):
        return obj.session.course.name

    def get_fieldsets(self, request, obj=None):
        if obj is None:  # 새로 넣을 때는 신청번호와 기록이 저장할 때 정해져요
            return (
                ("처리 상태", {"fields": ("status", "payment_status", "fee", "admin_note")}),
                ("신청한 반", {"fields": ("session", "funding")}),
                ("신청자", {"fields": ("name", "birth", "phone", "email"),
                         "description": "전화나 서류로 받은 신청을 넣을 때 써요. 개인정보 동의는 저장하는 때로 기록돼요."}),
            )
        return super().get_fieldsets(request, obj)

    def save_model(self, request, obj, form, change):
        now = timezone.now()
        if not obj.agreed_privacy_at:
            obj.agreed_privacy_at = now
        if "status" in form.changed_data:
            if obj.status == Application.CANCELLED and not obj.cancelled_at:
                obj.cancelled_at = now
            if obj.status == Application.COMPLETED and not obj.completed_on:
                obj.completed_on = completion_date(obj.session)
        super().save_model(request, obj, form, change)

    @admin.display(description="반", ordering="session__title")
    def session_title(self, obj):
        return obj.session.title

    @admin.display(description="상태", ordering="status")
    def status_badge(self, obj):
        return badge(f"st-{obj.status}", obj.get_status_display())

    @admin.display(description="결제", ordering="payment_status")
    def pay_badge(self, obj):
        return badge(f"pay-{obj.payment_status}", obj.get_payment_status_display())

    @admin.display(description="신청일", ordering="created_at")
    def created(self, obj):
        return timezone.localtime(obj.created_at).strftime("%m-%d %H:%M")
