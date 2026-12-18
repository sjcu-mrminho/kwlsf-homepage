from datetime import timedelta

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone
from django.utils.html import format_html

from core.api import josa

from .models import Profile
from .roles import INSTRUCTOR, LABELS, MANAGER, STUDENT, role_of, set_role


def role_badge(role):
    return format_html('<span class="kw-badge role-{}">{}</span>', role, LABELS[role])


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 0
    verbose_name_plural = "회원 정보"
    fields = ("name", "phone", "role", "cert_acquired_on", "notify_by", "agreed_terms_at", "agreed_privacy_at")
    readonly_fields = ("agreed_terms_at", "agreed_privacy_at")

    def get_readonly_fields(self, request, obj=None):
        ro = list(super().get_readonly_fields(request, obj))
        # 역할은 목록의 '역할 바꾸기'로만 바꿔요 (관리자 권한과 함께 맞춰야 해서)
        return ro + ["role"]


class RoleFilter(admin.SimpleListFilter):
    title = "역할"
    parameter_name = "role"

    def lookups(self, request, model_admin):
        return [(MANAGER, "관리자"), (INSTRUCTOR, "강사"), (STUDENT, "강습생")]

    def queryset(self, request, qs):
        staff = Q(is_staff=True) | Q(is_superuser=True)
        if self.value() == MANAGER:
            return qs.filter(staff)
        if self.value() == INSTRUCTOR:
            return qs.exclude(staff).filter(profile__role=INSTRUCTOR)
        if self.value() == STUDENT:
            return qs.exclude(staff).exclude(profile__role=INSTRUCTOR)
        return qs


def _guarded(request, u):
    """일반 관리자는 최고 관리자와 다른 관리자의 계정을 바꾸거나 지울 수 없어요."""
    return not request.user.is_superuser and (u.is_superuser or (u.is_staff and u.pk != request.user.pk))


def _change_role(request, queryset, role):
    n = 0
    for u in queryset:
        if _guarded(request, u):
            messages.warning(request, f"{u.username}은(는) 관리자 계정이라 최고 관리자만 역할을 바꿀 수 있어요.")
            continue
        if u.is_superuser and role != MANAGER:
            messages.warning(request, f"{u.username}은(는) 최고 관리자라서 역할을 바꾸지 않았어요.")
            continue
        if u.pk == request.user.pk and role != MANAGER:
            messages.warning(request, "내 계정의 관리자 역할은 여기서 뺄 수 없어요.")
            continue
        set_role(u, role)
        n += 1
    if n:
        messages.success(request, f"{n}명을 {josa(LABELS[role], '으로')} 바꿨어요.")


@admin.action(description="강습생으로 바꾸기")
def to_student(modeladmin, request, queryset):
    _change_role(request, queryset, STUDENT)


@admin.action(description="강사로 바꾸기")
def to_instructor(modeladmin, request, queryset):
    _change_role(request, queryset, INSTRUCTOR)


@admin.action(description="관리자로 바꾸기 (최고 관리자만)")
def to_manager(modeladmin, request, queryset):
    if not request.user.is_superuser:
        messages.error(request, "관리자 지정은 최고 관리자만 할 수 있어요.")
        return
    _change_role(request, queryset, MANAGER)


admin.site.unregister(User)


@admin.register(User)
class MemberAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "real_name", "role", "phone", "email", "joined", "last")
    list_display_links = ("username", "real_name")
    list_filter = (RoleFilter, "is_active")
    search_fields = ("username", "email", "profile__name", "profile__phone")
    list_select_related = ("profile",)
    actions = [to_student, to_instructor, to_manager]
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("연락처", {"fields": ("email",)}),
        ("상태", {"fields": ("is_active", "last_login", "date_joined"),
                "description": "역할(강습생·강사·관리자)은 회원 목록에서 고른 뒤 '역할 바꾸기'로 바꿔요."}),
    )
    superuser_fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("연락처", {"fields": ("email",)}),
        ("상태", {"fields": ("is_active", "last_login", "date_joined")}),
        ("세부 권한 (최고 관리자만)", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions"), "classes": ("collapse",)}),
    )
    readonly_fields = ("last_login", "date_joined")

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            return self.add_fieldsets
        return self.superuser_fieldsets if request.user.is_superuser else self.fieldsets

    def has_change_permission(self, request, obj=None):
        if obj is not None and _guarded(request, obj):
            return False  # 비밀번호 바꾸기 화면도 이 확인을 거쳐요
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and _guarded(request, obj):
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not request.user.is_superuser:
            actions.pop("to_manager", None)
            actions.pop("delete_selected", None)
        return actions

    @admin.display(description="이름", ordering="profile__name")
    def real_name(self, obj):
        return getattr(getattr(obj, "profile", None), "name", "")

    @admin.display(description="역할")
    def role(self, obj):
        return role_badge(role_of(obj))

    @admin.display(description="휴대전화")
    def phone(self, obj):
        return getattr(getattr(obj, "profile", None), "phone", "")

    @admin.display(description="가입일", ordering="date_joined")
    def joined(self, obj):
        return timezone.localtime(obj.date_joined).strftime("%Y-%m-%d")

    @admin.display(description="마지막 로그인", ordering="last_login")
    def last(self, obj):
        return timezone.localtime(obj.last_login).strftime("%m-%d %H:%M") if obj.last_login else "-"


def _years_ago(d, n):
    try:
        return d.replace(year=d.year - n)
    except ValueError:  # 2월 29일
        return d.replace(year=d.year - n, day=28)


class ProfileRoleFilter(RoleFilter):
    def queryset(self, request, qs):
        staff = Q(user__is_staff=True) | Q(user__is_superuser=True)
        if self.value() == MANAGER:
            return qs.filter(staff)
        if self.value() == INSTRUCTOR:
            return qs.exclude(staff).filter(role=INSTRUCTOR)
        if self.value() == STUDENT:
            return qs.exclude(staff).exclude(role=INSTRUCTOR)
        return qs


class RenewalFilter(admin.SimpleListFilter):
    title = "보수교육 기한"
    parameter_name = "renewal"

    def lookups(self, request, model_admin):
        return [("soon", "3개월 안에 기한"), ("over", "기한 지남"), ("none", "취득일 없음")]

    def queryset(self, request, qs):
        today = timezone.localdate()
        # 기한 = 취득일 + 2년이라서, 취득일을 오늘과 90일 뒤에서 2년 뺀 날과 견줘요 (목록의 '남은 날'과 같은 기준)
        if self.value() == "soon":
            return qs.filter(cert_acquired_on__gte=_years_ago(today, 2), cert_acquired_on__lte=_years_ago(today + timedelta(days=90), 2))
        if self.value() == "over":
            return qs.filter(cert_acquired_on__lt=_years_ago(today, 2))
        if self.value() == "none":
            return qs.filter(cert_acquired_on__isnull=True)
        return qs


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "role_label", "phone", "cert_acquired_on", "renewal_due", "notify_by")
    search_fields = ("name", "phone", "user__username")
    list_filter = (RenewalFilter, ProfileRoleFilter, "notify_by")
    list_select_related = ("user",)
    readonly_fields = ("user", "role", "agreed_terms_at", "agreed_privacy_at", "created_at")

    def has_add_permission(self, request):
        return False  # 회원 정보는 가입할 때 만들어져요

    @admin.display(description="역할")
    def role_label(self, obj):
        return role_badge(role_of(obj.user))

    @admin.display(description="보수교육 기한")
    def renewal_due(self, obj):
        d = obj.renewal_due
        if not d:
            return "-"
        left = (d - timezone.localdate()).days
        if left < 0:
            return format_html('<span class="kw-badge st-cancelled">{} 지남</span>', d)
        if left <= 90:
            return format_html('<span class="kw-badge st-applied">{} ({}일 남음)</span>', d, left)
        return str(d)
