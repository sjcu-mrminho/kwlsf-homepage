from django.contrib import admin

from .models import Answer, Notice, Post


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ("title", "is_pinned", "is_published", "views", "created_at")
    list_filter = ("is_pinned", "is_published")
    search_fields = ("title", "body")


class AnswerInline(admin.StackedInline):
    model = Answer
    extra = 1
    fields = ("body", "author", "created_at")
    readonly_fields = ("author", "created_at")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "board", "author_name", "answered", "is_hidden", "views", "created_at")
    list_filter = ("board", "is_hidden")
    search_fields = ("title", "body", "author_name")
    list_editable = ("is_hidden",)
    readonly_fields = ("author", "views", "created_at")
    inlines = [AnswerInline]

    @admin.display(description="답변", boolean=True)
    def answered(self, obj):
        return obj.answers.exists() if obj.board == Post.QNA else None

    def save_model(self, request, obj, form, change):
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
