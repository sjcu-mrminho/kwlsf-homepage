import re
from datetime import date

from django.contrib.auth import authenticate, login, logout, password_validation
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters

from core import validators as v
from core.api import ApiError, api, body, ok, text

from .models import Profile
from .roles import CAN, LABELS, role_of


def me_json(user):
    if not user.is_authenticated:
        return None
    p = Profile.objects.filter(user=user).first()
    due = p.renewal_due if p else None
    return {
        "username": user.username,
        "name": p.name if p else (user.get_full_name() or user.username),
        "phone": p.phone if p else "",
        "email": user.email,
        "cert_acquired_on": p.cert_acquired_on.isoformat() if p and p.cert_acquired_on else None,
        "renewal_due": due.isoformat() if due else None,
        "renewal_days_left": (due - timezone.localdate()).days if due else None,
        "notify_by": p.notify_by if p else "email",
        "is_staff": user.is_staff,
        "role": role_of(user),
        "role_label": LABELS[role_of(user)],
        "can": sorted(CAN[role_of(user)]),
    }


@api()
def me(request):
    return ok({"user": me_json(request.user)})


@sensitive_post_parameters("password")
@api(methods=("POST",))
def signup(request):
    data = body(request)
    username = text(data, "username", "아이디", max_len=30).lower()
    if not re.fullmatch(r"[a-z0-9_]{4,30}", username):
        raise ApiError("아이디는 영문 소문자, 숫자, 밑줄로 4~30자로 써 주세요.", fields={"username": "형식"})
    password = str(data.get("password") or "")
    name = text(data, "name", "이름", max_len=40)
    phone = v.phone(data.get("phone"))
    email = v.email(data.get("email"))
    if not v.yes(data.get("over14")):
        raise ApiError("만 14세 이상만 가입할 수 있어요.", fields={"over14": "필수"})
    if not (v.yes(data.get("agree_terms")) and v.yes(data.get("agree_privacy"))):
        raise ApiError("이용약관과 개인정보 수집에 동의해야 가입할 수 있어요.", fields={"agree": "필수"})
    if User.objects.filter(username=username).exists():
        raise ApiError("이미 쓰이는 아이디예요.", fields={"username": "중복"})
    user = User(username=username, email=email, first_name=name)
    password_validation.validate_password(password, user)
    with transaction.atomic():
        user.set_password(password)
        user.save()
        now = timezone.now()
        Profile.objects.create(user=user, name=name, phone=phone, agreed_terms_at=now, agreed_privacy_at=now)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return ok({"user": me_json(user)}, status=201)


@sensitive_post_parameters("password")
@api(methods=("POST",))
def login_view(request):
    data = body(request)
    user = authenticate(request, username=str(data.get("username") or "").strip().lower(), password=str(data.get("password") or ""))
    if not user:
        raise ApiError("아이디나 비밀번호가 맞지 않아요.", status=400)
    login(request, user)
    return ok({"user": me_json(user)})


@api(methods=("POST",))
def logout_view(request):
    logout(request)
    return ok({"user": None})


@api(methods=("POST",), login=True)
def update_me(request):
    data = body(request)
    user = request.user
    p, _ = Profile.objects.get_or_create(user=user, defaults={"name": user.first_name or user.username, "phone": ""})
    if "phone" in data:
        p.phone = v.phone(data.get("phone"))
    if "email" in data:
        user.email = v.email(data.get("email"))
    if "cert_acquired_on" in data:
        raw = str(data.get("cert_acquired_on") or "").strip()
        if raw:
            try:
                d = date.fromisoformat(raw)
            except ValueError:
                raise ApiError("자격 취득일을 확인해 주세요.")
            if d > timezone.localdate():
                raise ApiError("자격 취득일이 오늘보다 뒤예요.")
            p.cert_acquired_on = d
        else:
            p.cert_acquired_on = None
    if data.get("notify_by") in dict(Profile.NOTIFY_CHOICES):
        p.notify_by = data["notify_by"]
    user.save(update_fields=["email"])
    p.save()
    return ok({"user": me_json(user)})
