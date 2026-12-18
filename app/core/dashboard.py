"""관리자 첫 화면 '오늘 챙길 일'에 보여 줄 숫자와 목록."""
from datetime import timedelta

from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from community.models import Post
from edu.models import Application, Session

CL_APP = "admin:edu_application_changelist"


def _url(name, query=""):
    return reverse(name) + (f"?{query}" if query else "")


def dashboard(request):
    today = timezone.localdate()
    active = Application.objects.exclude(status=Application.CANCELLED)

    new_apps = Application.objects.filter(status=Application.APPLIED)
    unpaid = active.filter(payment_status="unpaid").exclude(status=Application.COMPLETED)
    to_complete = active.filter(status=Application.CONFIRMED, session__ends_on__lt=today)
    qna = Post.objects.filter(board=Post.QNA, answers__isnull=True)
    renew = Profile.objects.filter(cert_acquired_on__isnull=False,
                                   cert_acquired_on__lte=today - timedelta(days=365 * 2 - 90),
                                   cert_acquired_on__gt=today - timedelta(days=365 * 2))

    cards = [
        {"label": "새 신청", "n": new_apps.count(), "hint": "접수 상태, 확정 전", "url": _url(CL_APP, "todo=new"), "tone": "red"},
        {"label": "입금 확인 대기", "n": unpaid.count(), "hint": "입금 전인 신청", "url": _url(CL_APP, "todo=unpaid"), "tone": "amber"},
        {"label": "수료 처리 대기", "n": to_complete.count(), "hint": "교육이 끝난 확정 신청", "url": _url(CL_APP, "todo=complete"), "tone": "blue"},
        {"label": "답변 기다리는 질문", "n": qna.count(), "hint": "질문 게시판", "url": _url("admin:community_post_changelist", "board__exact=qna&answered=no"), "tone": "blue"},
        {"label": "보수교육 3개월 안", "n": renew.count(), "hint": "자격 2년이 다가오는 회원", "url": _url("admin:accounts_profile_changelist", "renewal=soon"), "tone": "gray"},
    ]

    upcoming = (Session.objects.select_related("course", "venue").prefetch_related("instructors__profile")
                .filter(Q(ends_on__gte=today) | Q(ends_on__isnull=True, starts_on__gte=today))
                .filter(starts_on__lte=today + timedelta(days=60))
                .annotate(n=Count("applications", filter=~Q(applications__status=Application.CANCELLED)))
                .order_by("starts_on")[:8])
    sessions = []
    for s in upcoming:
        started = s.starts_on and s.starts_on <= today
        sessions.append({
            "obj": s,
            "url": reverse("admin:edu_session_change", args=[s.pk]),
            "apps_url": _url(CL_APP, f"session__id__exact={s.pk}"),
            "when": "진행 중" if started else (f"{(s.starts_on - today).days}일 뒤" if s.starts_on else "날짜 미정"),
            "fill": f"{s.n} / {s.capacity}" if s.capacity else f"{s.n}명",
            "teachers": ", ".join(getattr(getattr(u, "profile", None), "name", "") or u.username for u in s.instructors.all()) or "미정",
        })

    recent = Application.objects.select_related("session__course").order_by("-created_at")[:8]
    posts = Post.objects.filter(is_hidden=False).exclude(board=Post.FILES).order_by("-created_at")[:6]
    return {
        "today": today,
        "cards": cards,
        "sessions": sessions,
        "recent_apps": recent,
        "recent_posts": posts,
        "qna_waiting": qna.order_by("created_at")[:5],
    }
