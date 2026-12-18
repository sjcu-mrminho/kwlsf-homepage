from django.conf import settings
from django.db import models


class Notice(models.Model):
    title = models.CharField("제목", max_length=150)
    body = models.TextField("내용", blank=True)
    attachment = models.FileField("첨부파일", upload_to="notices/%Y/%m/", blank=True)
    is_pinned = models.BooleanField("위에 고정", default=False)
    is_published = models.BooleanField("공개", default=True)
    views = models.PositiveIntegerField("조회수", default=0, editable=False)
    created_at = models.DateTimeField("작성일", auto_now_add=True)
    updated_at = models.DateTimeField("수정일", auto_now=True)

    class Meta:
        verbose_name = "공지사항"
        verbose_name_plural = "공지사항"
        ordering = ["-is_pinned", "-created_at"]

    def __str__(self):
        return self.title


class Post(models.Model):
    REVIEW, QNA, JOBS, FILES = "review", "qna", "jobs", "files"
    BOARD_CHOICES = [(REVIEW, "합격 후기"), (QNA, "질문 게시판"), (JOBS, "구인 소식"), (FILES, "자료실")]
    # 누가 글을 쓸 수 있나 (사용자가 아직 정하지 않아 기본값으로 둔 것)
    STAFF_ONLY_BOARDS = {FILES}

    board = models.CharField("게시판", max_length=10, choices=BOARD_CHOICES, db_index=True)
    title = models.CharField("제목", max_length=150)
    body = models.TextField("내용")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="posts", verbose_name="글쓴이")
    author_name = models.CharField("글쓴이 이름", max_length=40, help_text="화면에는 가운데 글자를 가려서 보여요")
    region = models.CharField("지역 (구인)", max_length=40, blank=True)
    deadline = models.DateField("마감일 (구인)", null=True, blank=True)
    kind = models.CharField("자료 종류 (자료실)", max_length=40, blank=True)
    attachment = models.FileField("첨부파일", upload_to="posts/%Y/%m/", blank=True)
    is_hidden = models.BooleanField("숨김", default=False, help_text="관리자가 숨기면 화면에 나오지 않아요")
    views = models.PositiveIntegerField("조회수", default=0, editable=False)
    created_at = models.DateTimeField("작성일", auto_now_add=True)

    class Meta:
        verbose_name = "게시글"
        verbose_name_plural = "게시글 (후기, 질문, 구인, 자료)"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.get_board_display()}] {self.title}"

    @property
    def masked_author(self):
        n = self.author_name or ""
        if len(n) <= 1:
            return n
        if len(n) == 2:
            return n[0] + "*"
        return n[0] + "*" * (len(n) - 2) + n[-1]


class Answer(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="answers", verbose_name="질문")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name="답변한 사람")
    body = models.TextField("답변")
    created_at = models.DateTimeField("작성일", auto_now_add=True)

    class Meta:
        verbose_name = "답변"
        verbose_name_plural = "답변"
        ordering = ["created_at"]
