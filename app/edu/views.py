from datetime import date

from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from core import validators as v
from core.api import ApiError, api, body, ok, text

from .models import Application, Course, Session, Venue


def session_json(s):
    code, label = s.status()
    return {
        "id": s.id,
        "course": s.course.code,
        "course_name": s.course.name,
        "title": s.title,
        "fundings": s.fundings(),
        "starts_on": s.starts_on.isoformat() if s.starts_on else None,
        "ends_on": s.ends_on.isoformat() if s.ends_on else None,
        "schedule_note": s.schedule_note,
        "days": [d.to_json() for d in s.days.all()],
        "venue": s.venue.name if s.venue else "",
        "capacity": s.capacity,
        "seats_left": s.seats_left(),
        "fee": s.fee,
        "apply_start": s.apply_start.isoformat() if s.apply_start else None,
        "apply_end": s.apply_end.isoformat() if s.apply_end else None,
        "status": code,
        "status_label": label,
    }


def app_json(a):
    return {
        "number": a.number,
        "course_name": a.session.course.name,
        "session_title": a.session.title,
        "starts_on": a.session.starts_on.isoformat() if a.session.starts_on else None,
        "ends_on": a.session.ends_on.isoformat() if a.session.ends_on else None,
        "venue": a.session.venue.name if a.session.venue else "",
        "funding": a.funding,
        "status": a.status,
        "status_label": a.get_status_display(),
        "payment_status": a.payment_status,
        "payment_label": a.get_payment_status_display(),
        "fee": a.fee,
        "completed_on": a.completed_on.isoformat() if a.completed_on else None,
        "created_at": timezone.localtime(a.created_at).strftime("%Y-%m-%d %H:%M"),
        "can_cancel": a.can_cancel(),
        "next_step": a.next_step(),
    }


@api()
def courses(request):
    out = []
    visible = list(Session.objects.visible().select_related("course", "venue"))
    for c in Course.objects.filter(is_active=True):
        mine = [s for s in visible if s.course_id == c.id]
        states = [s.status()[0] for s in mine]
        open_count = states.count("open")
        if open_count:
            label = "모집 중"
        elif "upcoming" in states:
            label = "모집 예정"
        elif mine:
            label = "신청 마감"  # 열린 반이 없고 앞으로 열 반도 없어요
        else:
            label = "일정 준비 중"
        out.append({
            "code": c.code, "page": c.page, "name": c.name, "summary": c.summary, "hours": c.hours,
            "fee_note": c.fee_note, "sessions": len(mine), "open_sessions": open_count,
            "status_label": label,
        })
    return ok({"courses": out})


@api()
def sessions(request):
    qs = Session.objects.visible().select_related("course", "venue").prefetch_related("days__venue")
    if request.GET.get("course"):
        qs = qs.filter(course__code=request.GET["course"])
    return ok({"sessions": [session_json(s) for s in qs]})


@api()
def venues(request):
    return ok({"venues": [
        {"name": x.name, "address": x.address, "pool_info": x.pool_info, "map_url": x.map_url, "note": x.note}
        for x in Venue.objects.filter(is_active=True)
    ]})


@api(methods=("POST",))
def apply(request):
    data = body(request)
    try:
        session = Session.objects.visible().select_related("course").get(pk=int(data.get("session") or 0))
    except (Session.DoesNotExist, ValueError):
        raise ApiError("교육일정을 골라 주세요.", fields={"session": "필수"})
    if session.status()[0] != "open":
        raise ApiError(f"이 반은 지금 신청을 받지 않아요. ({session.status()[1]})")
    name = text(data, "name", "이름", max_len=40)
    try:
        birth = date.fromisoformat(str(data.get("birth") or ""))
    except ValueError:
        raise ApiError("생년월일을 입력해 주세요.", fields={"birth": "필수"})
    if birth >= timezone.localdate() or birth.year < 1900:
        raise ApiError("생년월일을 확인해 주세요.", fields={"birth": "형식"})
    phone = v.phone(data.get("phone"))
    email = v.email(data.get("email"), required=False)
    funding = data.get("funding")
    if funding not in session.fundings():
        raise ApiError("지원 구분을 골라 주세요.", fields={"funding": "필수"})
    if not v.yes(data.get("agree_privacy")):
        raise ApiError("개인정보 수집과 이용에 동의해야 신청할 수 있어요.", fields={"agree_privacy": "필수"})
    user = request.user if request.user.is_authenticated else None
    if user and Application.objects.filter(session=session, user=user).exclude(status=Application.CANCELLED).exists():
        raise ApiError("이미 신청한 반이에요. 마이페이지의 내 수강 내역에서 볼 수 있어요.")
    try:
        with transaction.atomic():
            locked = Session.objects.select_for_update().get(pk=session.pk)  # 정원 계산이 겹치지 않게
            if locked.capacity is not None and locked.seats_left() <= 0:
                raise ApiError("정원이 다 찼어요.")
            a = Application.objects.create(
                session=locked, user=user, name=name, birth=birth, phone=phone, email=email,
                funding=funding, fee=locked.fee, agreed_privacy_at=timezone.now(),
                payment_status="waived" if locked.fee == 0 else "unpaid",
            )
    except IntegrityError:
        raise ApiError("이 휴대전화 번호로 이미 신청한 반이에요. 신청 확인 화면에서 볼 수 있어요.")
    return ok({"application": app_json(a)}, status=201)


@api(login=True)
def my_applications(request):
    qs = Application.objects.filter(user=request.user).select_related("session__course", "session__venue")
    return ok({"applications": [app_json(a) for a in qs]})


def _find_guest(data):
    number = text(data, "number", "신청번호", max_len=12).upper()
    name = text(data, "name", "이름", max_len=40)
    phone = v.phone(data.get("phone"))
    a = Application.objects.select_related("session__course", "session__venue").filter(number=number, name=name, phone=phone).first()
    if not a:
        raise ApiError("맞는 신청을 찾지 못했어요. 신청번호, 이름, 휴대전화를 확인해 주세요.", status=404)
    return a


@api(methods=("POST",))
def lookup(request):
    return ok({"application": app_json(_find_guest(body(request)))})


@api(methods=("POST",))
def cancel(request):
    data = body(request)
    if request.user.is_authenticated and not data.get("name"):
        a = Application.objects.filter(user=request.user, number=str(data.get("number") or "").upper()).first()
        if not a:
            raise ApiError("신청을 찾지 못했어요.", status=404)
    else:
        a = _find_guest(data)
    if not a.can_cancel():
        raise ApiError("이 신청은 여기서 취소할 수 없어요. 연합회(032-466-6115)로 문의해 주세요.")
    a.status = Application.CANCELLED
    a.cancelled_at = timezone.now()
    a.save(update_fields=["status", "cancelled_at"])
    return ok({"application": app_json(a)})


@api(login=True)
def certificates(request):
    qs = Application.objects.filter(user=request.user, status=Application.COMPLETED).select_related("session__course", "session__venue")
    return ok({"certificates": [app_json(a) for a in qs]})


@api(login=True)
def certificate(request, number):
    a = get_object_or_404(Application.objects.select_related("session__course"), number=number.upper(), status=Application.COMPLETED)
    if a.user_id != request.user.id and not request.user.is_staff and not a.session.instructors.filter(pk=request.user.pk).exists():
        raise Http404
    return render(request, "edu/certificate.html", {"a": a})
