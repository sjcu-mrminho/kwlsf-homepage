import csv

from django.contrib import admin, messages
from django.http import HttpResponse
from django.utils import timezone

from .models import Application, Course, Session, Venue


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "summary", "hours", "fee_note", "order", "is_active")
    list_editable = ("order", "is_active")
    prepopulated_fields = {"code": ("name",)}


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "address", "is_active")
    search_fields = ("name", "address")


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("course", "title", "starts_on", "ends_on", "venue", "capacity", "applied", "state", "is_published")
    list_filter = ("course", "is_published", "venue")
    search_fields = ("title", "course__name")
    autocomplete_fields = ("venue",)
    fieldsets = (
        (None, {"fields": ("course", "title", "is_published")}),
        ("일정과 장소", {"fields": ("starts_on", "ends_on", "schedule_note", "venue")}),
        ("신청 받기", {"fields": ("apply_start", "apply_end", "capacity", "fee", "allow_national", "allow_general")}),
    )

    @admin.display(description="신청 인원")
    def applied(self, obj):
        return obj.active_count()

    @admin.display(description="상태")
    def state(self, obj):
        return obj.status()[1]


@admin.action(description="선택한 신청을 확정으로")
def mark_confirmed(modeladmin, request, queryset):
    n = queryset.filter(status=Application.APPLIED).update(status=Application.CONFIRMED)
    messages.success(request, f"{n}건을 확정했어요.")


@admin.action(description="선택한 신청을 수료로 (오늘 날짜)")
def mark_completed(modeladmin, request, queryset):
    n = queryset.exclude(status=Application.CANCELLED).update(status=Application.COMPLETED, completed_on=timezone.localdate())
    messages.success(request, f"{n}건을 수료로 바꿨어요.")


@admin.action(description="선택한 신청을 입금 확인으로")
def mark_paid(modeladmin, request, queryset):
    n = queryset.update(payment_status="paid")
    messages.success(request, f"{n}건을 입금 확인으로 바꿨어요.")


@admin.action(description="선택한 신청을 엑셀용 CSV로 내려받기")
def export_csv(modeladmin, request, queryset):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="applications.csv"'
    resp.write("\ufeff")  # 엑셀에서 한글이 깨지지 않게
    w = csv.writer(resp)
    w.writerow(["신청번호", "과정", "반", "이름", "생년월일", "휴대전화", "이메일", "지원 구분", "상태", "결제", "신청일"])
    for a in queryset.select_related("session__course"):
        w.writerow([a.number, a.session.course.name, a.session.title, a.name, a.birth, a.phone, a.email, a.funding,
                    a.get_status_display(), a.get_payment_status_display(), timezone.localtime(a.created_at).strftime("%Y-%m-%d %H:%M")])
    return resp


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("number", "name", "phone", "session", "funding", "status", "payment_status", "created_at")
    list_filter = ("status", "payment_status", "funding", "session__course", "session")
    search_fields = ("number", "name", "phone", "email")
    readonly_fields = ("number", "agreed_privacy_at", "created_at", "cancelled_at")
    autocomplete_fields = ("user",)
    actions = [mark_confirmed, mark_paid, mark_completed, export_csv]
    date_hierarchy = "created_at"
