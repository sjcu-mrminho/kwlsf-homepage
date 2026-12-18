"""역할에 따라 홈페이지에서 보여 주는 것: 강사의 '내 강의', 로그인한 사람의 요약."""
from django.db.models import Count, Q
from django.utils import timezone

from accounts.roles import INSTRUCTOR, LABELS, MANAGER, can, role_of
from community.models import Post
from core.api import ApiError, api, ok

from .models import Application, Session, completion_date


def _my_sessions(user):
    qs = Session.objects.select_related("course", "venue").prefetch_related("days__venue")
    if not can(user, "teach_all"):
        qs = qs.filter(instructors=user)
    return qs


def _active(qs):
    return qs.exclude(status=Application.CANCELLED)


def _period(s):
    a = s.starts_on.isoformat() if s.starts_on else ""
    b = s.ends_on.isoformat() if s.ends_on else ""
    return f"{a} ~ {b}" if a and b and a != b else a or "날짜 확인 필요"


def teaching_row(s):
    today = timezone.localdate()
    if s.ends_on and s.ends_on < today:
        phase = "끝남"
    elif s.starts_on and s.starts_on <= today:
        phase = "진행 중"
    else:
        phase = "시작 전"
    return {
        "id": s.id,
        "course_name": s.course.name,
        "title": s.title,
        "period": _period(s),
        "schedule_note": s.schedule_note,
        "days": [d.to_json() for d in s.days.all()],
        "venue": s.venue.name if s.venue else "",
        "capacity": s.capacity,
        "students": getattr(s, "n_students", None),
        "completed": getattr(s, "n_completed", None),
        "phase": phase,
    }


def _need_teach(request):
    if not can(request.user, "teach"):
        raise ApiError("강사와 관리자만 볼 수 있어요.", status=403)


@api(login=True)
def teaching(request):
    _need_teach(request)
    today = timezone.localdate()
    qs = _my_sessions(request.user).annotate(
        n_students=Count("applications", filter=~Q(applications__status=Application.CANCELLED)),
        n_completed=Count("applications", filter=Q(applications__status=Application.COMPLETED)),
    )
    if can(request.user, "teach_all"):
        # 관리자는 반이 많으니 끝난 지 30일이 넘은 반은 빼요
        qs = qs.filter(Q(ends_on__isnull=True) | Q(ends_on__gte=today - timezone.timedelta(days=30)))
    rows = sorted((teaching_row(s) for s in qs), key=lambda r: ({"진행 중": 0, "시작 전": 1, "끝남": 2}[r["phase"]], r["period"]))
    return ok({"sessions": rows})


def _completable(a):
    """수료로 바꿀 수 있나: 관리자가 확정한 수강생이고, 교육이 시작한 뒤예요."""
    started = not a.session.starts_on or a.session.starts_on <= timezone.localdate()
    return a.status == Application.CONFIRMED and started


def student_row(a, show_contact):
    return {
        "number": a.number,
        "name": a.name,
        "phone": a.phone if show_contact else "",
        "email": a.email if show_contact else "",
        "funding": a.funding,
        "status": a.status,
        "status_label": a.get_status_display(),
        "payment_label": a.get_payment_status_display(),
        "completed_on": a.completed_on.isoformat() if a.completed_on else None,
        "can_complete": _completable(a),
    }


@api(login=True)
def teaching_session(request, pk):
    _need_teach(request)
    s = _my_sessions(request.user).filter(pk=pk).first()
    if not s:
        raise ApiError("맡은 반이 아니거나 없는 반이에요.", status=404)
    apps = list(_active(s.applications.all()).order_by("name"))
    s.n_students = len(apps)
    s.n_completed = sum(a.status == Application.COMPLETED for a in apps)
    return ok({
        "session": teaching_row(s),
        "students": [student_row(a, True) for a in apps],
        "can_complete": can(request.user, "complete_students"),
    })


@api(methods=("POST",), login=True)
def complete_student(request, number):
    if not can(request.user, "complete_students"):
        raise ApiError("수료 처리는 강사와 관리자만 할 수 있어요.", status=403)
    a = Application.objects.select_related("session").filter(
        number=number.strip().upper(), session__in=_my_sessions(request.user)).first()
    if not a:
        raise ApiError("맡은 반의 수강생이 아니에요.", status=404)
    if a.status == Application.COMPLETED:
        raise ApiError("이미 수료한 수강생이에요.")
    if a.status != Application.CONFIRMED:
        raise ApiError("관리자가 확정한 수강생만 수료로 바꿀 수 있어요.")
    if not _completable(a):
        raise ApiError("교육이 시작한 뒤에 수료로 바꿀 수 있어요.")
    a.status = Application.COMPLETED
    a.completed_on = completion_date(a.session)
    note = f"{timezone.localtime().strftime('%Y-%m-%d %H:%M')} {request.user.username} 강사가 홈페이지에서 수료 처리"
    a.admin_note = (a.admin_note + "\n" + note).strip()
    a.save(update_fields=["status", "completed_on", "admin_note"])
    return ok({"student": student_row(a, True)})


@api(login=True)
def summary(request):
    """첫 화면 '내 바로가기'에 쓰는 역할별 숫자."""
    user, role = request.user, role_of(request.user)
    today = timezone.localdate()
    mine = Application.objects.filter(user=user)
    nxt = _active(mine).filter(status__in=(Application.APPLIED, Application.CONFIRMED), session__starts_on__gte=today) \
        .select_related("session__course").order_by("session__starts_on").first()
    profile = getattr(user, "profile", None)
    due = profile.renewal_due if profile else None
    out = {
        "role": role,
        "role_label": LABELS[role],
        "applications": _active(mine).count(),
        "completed": mine.filter(status=Application.COMPLETED).count(),
        "next_class": {"course_name": nxt.session.course.name, "title": nxt.session.title,
                       "starts_on": nxt.session.starts_on.isoformat()} if nxt else None,
        "renewal_days_left": (due - today).days if due else None,
    }
    if role in (INSTRUCTOR, MANAGER):
        # 강사는 맡은 반, 관리자는 모든 반 중 아직 끝나지 않은 반
        out["teaching"] = _my_sessions(user).filter(Q(ends_on__isnull=True) | Q(ends_on__gte=today)).count()
        out["qna_waiting"] = Post.objects.filter(board=Post.QNA, is_hidden=False, answers__isnull=True).count()
    if role == MANAGER:
        out["new_applications"] = Application.objects.filter(status=Application.APPLIED).count()
        out["unpaid"] = _active(Application.objects.filter(payment_status="unpaid")).exclude(status=Application.COMPLETED).count()
    return ok({"summary": out})
