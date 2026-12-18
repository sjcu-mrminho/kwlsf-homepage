from datetime import date

from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.roles import can
from core.api import ApiError, api, body, ok, paginate, text

from .models import Answer, Notice, Post


def _day(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%d")


def _file(f):
    if not f:
        return None
    return {"url": f.url, "name": f.name.rsplit("/", 1)[-1]}


def notice_row(n):
    return {"id": n.id, "title": n.title, "date": _day(n.created_at), "pinned": n.is_pinned}


def post_row(p):
    row = {"id": p.id, "board": p.board, "title": p.title, "author": p.masked_author, "date": _day(p.created_at), "views": p.views}
    if p.board == Post.QNA:
        row["answered"] = bool(p.n_answers) if hasattr(p, "n_answers") else p.answers.exists()
    if p.board in (Post.REVIEW, Post.JOBS) and hasattr(p, "n_answers"):
        row["comments"] = p.n_answers
    if p.board == Post.JOBS:
        row["region"] = p.region
        row["deadline"] = p.deadline.isoformat() if p.deadline else None
    if p.board == Post.FILES:
        row["kind"] = p.kind
    return row


COMMENT_BOARDS = (Post.REVIEW, Post.JOBS)


def answer_row(a, me=None):
    mine = bool(me and me.is_authenticated and a.author_id == me.id)
    return {"id": a.id, "body": a.body, "date": _day(a.created_at), "who": a.who(),
            "can_delete": mine or bool(me and can(me, "moderate"))}


@api()
def home(request):
    notices = Notice.objects.filter(is_published=True)[:4]
    boards = {}
    for key, _ in Post.BOARD_CHOICES:
        qs = Post.objects.filter(board=key, is_hidden=False).select_related("author").annotate(n_answers=Count("answers"))[:5]
        boards[key] = [post_row(p) for p in qs]
    return ok({"notices": [notice_row(n) for n in notices], "boards": boards})


@api()
def notices(request):
    qs = Notice.objects.filter(is_published=True)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q) | Q(region__icontains=q) | Q(kind__icontains=q))
    items, meta = paginate(qs, request)
    return ok({"notices": [notice_row(n) for n in items], **meta})


@api()
def notice(request, pk):
    n = get_object_or_404(Notice, pk=pk, is_published=True)
    Notice.objects.filter(pk=pk).update(views=F("views") + 1)
    return ok({"notice": {**notice_row(n), "body": n.body, "views": n.views + 1, "attachment": _file(n.attachment)}})


@api(methods=("GET", "POST"))
def posts(request):
    if request.method == "POST":
        return create_post(request)
    board = request.GET.get("board")
    if board not in dict(Post.BOARD_CHOICES):
        raise ApiError("게시판을 찾지 못했어요.", status=404)
    qs = Post.objects.filter(board=board, is_hidden=False).select_related("author").annotate(n_answers=Count("answers"))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q) | Q(region__icontains=q) | Q(kind__icontains=q))
    items, meta = paginate(qs, request)
    me = request.user
    return ok({
        "posts": [post_row(p) for p in items], **meta,
        "can_write": me.is_authenticated and (board not in Post.STAFF_ONLY_BOARDS or can(me, "post_files")),
    })


def create_post(request):
    if not request.user.is_authenticated:
        raise ApiError("로그인한 회원만 글을 쓸 수 있어요.", status=401)
    data = body(request)
    board = data.get("board")
    if board not in dict(Post.BOARD_CHOICES):
        raise ApiError("게시판을 골라 주세요.")
    if board in Post.STAFF_ONLY_BOARDS and not can(request.user, "post_files"):
        raise ApiError("자료실은 관리자만 올릴 수 있어요.", status=403)
    p = Post(
        board=board, author=request.user,
        title=text(data, "title", "제목", max_len=150),
        body=text(data, "body", "내용", max_len=10000),
        author_name=getattr(getattr(request.user, "profile", None), "name", "") or request.user.username,
    )
    if board == Post.JOBS:
        p.region = text(data, "region", "지역", required=False, max_len=40)
        dl = str(data.get("deadline") or "").strip()
        if dl:
            try:
                p.deadline = date.fromisoformat(dl)
            except ValueError:
                raise ApiError("마감일을 확인해 주세요.")
    p.save()
    return ok({"post": post_row(p)}, status=201)


@api()
def post(request, pk):
    p = get_object_or_404(Post, pk=pk, is_hidden=False)
    Post.objects.filter(pk=pk).update(views=F("views") + 1)
    p.views += 1
    me = request.user
    return ok({"post": {
        **post_row(p), "body": p.body, "attachment": _file(p.attachment),
        "answers": [answer_row(a, me) for a in p.answers.select_related("author__profile")],
        "can_delete": me.is_authenticated and (p.author_id == me.id or can(me, "moderate")),
        "can_answer": can(me, "answer_qna") and p.board == Post.QNA,
        "can_comment": can(me, "comment") and p.board in COMMENT_BOARDS,
        "comments_open": p.board in COMMENT_BOARDS,
    }})


@api(methods=("POST",), login=True)
def delete_post(request, pk):
    p = get_object_or_404(Post, pk=pk)
    if p.author_id != request.user.id and not can(request.user, "moderate"):
        raise ApiError("내가 쓴 글만 지울 수 있어요.", status=403)
    p.delete()
    return ok()


@api(methods=("POST",), login=True)
def answer(request, pk):
    if not can(request.user, "answer_qna"):
        raise ApiError("답변은 강사와 관리자만 쓸 수 있어요.", status=403)
    p = get_object_or_404(Post, pk=pk, board=Post.QNA)
    a = Answer.objects.create(post=p, author=request.user, body=text(body(request), "body", "답변", max_len=10000))
    return ok({"answer": answer_row(a, request.user)}, status=201)


@api(methods=("POST",), login=True)
def comment(request, pk):
    p = get_object_or_404(Post, pk=pk, is_hidden=False)
    if p.board not in COMMENT_BOARDS:
        raise ApiError("이 게시판에는 댓글을 달 수 없어요.", status=400)
    if not can(request.user, "comment"):
        raise ApiError("댓글은 회원만 달 수 있어요.", status=403)
    a = Answer.objects.create(post=p, author=request.user, body=text(body(request), "body", "댓글", max_len=2000))
    return ok({"comment": answer_row(a, request.user)}, status=201)


@api(methods=("POST",), login=True)
def delete_answer(request, pk):
    a = get_object_or_404(Answer, pk=pk)
    if a.author_id != request.user.id and not can(request.user, "moderate"):
        raise ApiError("내가 쓴 댓글만 지울 수 있어요.", status=403)
    a.delete()
    return ok()
