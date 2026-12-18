from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import Profile


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 0


admin.site.unregister(User)


@admin.register(User)
class MemberAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "real_name", "phone", "email", "is_staff", "date_joined")
    search_fields = ("username", "email", "profile__name", "profile__phone")

    @admin.display(description="이름")
    def real_name(self, obj):
        return getattr(getattr(obj, "profile", None), "name", "")

    @admin.display(description="휴대전화")
    def phone(self, obj):
        return getattr(getattr(obj, "profile", None), "phone", "")


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "phone", "cert_acquired_on", "renewal_due", "notify_by")
    search_fields = ("name", "phone", "user__username")
    list_filter = ("notify_by",)

    @admin.display(description="보수교육 기한")
    def renewal_due(self, obj):
        return obj.renewal_due
