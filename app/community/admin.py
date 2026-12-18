from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html

from .models import Answer, Notice, Post


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ("title", "pin", "is_published", "views", "written")
    list_display_links = ("title",)
    list_editable = ("is_published",)
    list_filter = ("is_pinned", "is_published")
    search_fields = ("title", "body")
    fields = ("title", "body", "attachment", "is_pinned", "is_published")

    @admin.display(description="고정", ordering="is_pinned")
    def pin(self, obj):
        return format_html('<span class="kw-tag">위에 고정</span>') if obj.is_pinned else ""

    @admin.display(description="작성일", ordering="created_at")
    def written(self, obj):
        return timezone.localtime(obj.created_at).strftime("%Y-%m-%d")


class AnswerInline(admin.StackedInline):
    model = Answer
    extra = 1
    fields = ("body", "author", "created_at")
    readonly_fields = ("author", "created_at")
    verbose_name = "답변·댓글"
    verbose_name_plural = "답변·댓글 (질문에는 답변, 후기와 구인에는 댓글로 홈페이지에 나와요)"


class AnsweredFilter(admin.SimpleListFilter):
    title = "답변 여부 (질문 게시판)"
    parameter_name = "answered"

    def lookups(self, request, model_admin):
        return [("no", "답변 기다림"), ("yes", "답변함")]

    def queryset(self, request, qs):
        if self.value() == "no":
            return qs.filter(board=Post.QNA, answers__isnull=True)
        if self.value() == "yes":
            return qs.filter(board=Post.QNA, answers__isnull=False).distinct()
        return qs


@admin.action(description="숨기기")
def hide(modeladmin, request, queryset):
    messages.success(request, f"{queryset.update(is_hidden=True)}개를 숨겼어요.")


@admin.action(description="다시 보이기")
def show(modeladmin, request, queryset):
    messages.success(request, f"{queryset.update(is_hidden=False)}개를 다시 보이게 했어요.")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "board_badge", "author_name", "answer_state", "hidden", "views", "written")
    list_display_links = ("title",)
    list_filter = ("board", AnsweredFilter, "is_hidden")
    search_fields = ("title", "body", "author_name")
    list_select_related = ("author",)
    readonly_fields = ("author", "views", "created_at")
    actions = [hide, show]
    inlines = [AnswerInline]
    fieldsets = (
        (None, {"fields": ("board", "title", "body", "attachment", "is_hidden")}),
        ("글쓴이", {"fields": ("author_name", "author", "created_at", "views")}),
        ("구인 소식·자료실만", {"fields": ("region", "deadline", "kind"), "classes": ("collapse",)}),
    )

    @admin.display(description="게시판", ordering="board")
    def board_badge(self, obj):
        return format_html('<span class="kw-tag">{}</span>', obj.get_board_display())

    @admin.display(description="답변")
    def answer_state(self, obj):
        if obj.board != Post.QNA:
            return ""
        if obj.answers.exists():
            return format_html('<span class="kw-badge st-completed">답변함</span>')
        return format_html('<span class="kw-badge st-applied">기다림</span>')

    @admin.display(description="숨김", ordering="is_hidden")
    def hidden(self, obj):
        return format_html('<span class="kw-badge st-cancelled">숨김</span>') if obj.is_hidden else ""

    @admin.display(description="작성일", ordering="created_at")
    def written(self, obj):
        return timezone.localtime(obj.created_at).strftime("%Y-%m-%d")

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if "author_name" in form.base_fields:
            form.base_fields["author_name"].required = False
            form.base_fields["author_name"].help_text = "비워 두면 '연합회'로 나와요. 회원 글은 가운데 글자를 가려서 보여요."
        return form

    def save_model(self, request, obj, form, change):
        if not obj.author_name:
            obj.author_name = "연합회"
        if not obj.author_id:
            obj.author = request.user
            obj.author_name = obj.author_name or "연합회"
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        for a in formset.save(commit=False):
            if not a.author_id:
                a.author = request.user
            a.save()
        formset.save_m2m()
        for obj in formset.deleted_objects:
            obj.delete()
