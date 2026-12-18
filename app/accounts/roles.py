"""회원 역할 세 가지와 역할마다 할 수 있는 일을 이 파일 한곳에 모아 둬요.

역할 이름이나 할 수 있는 일을 바꾸려면 이 파일만 고치고 앱을 다시 띄우면 돼요.
- 강습생: 가입하면 모두 강습생이에요. 신청, 내 수강 내역, 수료증, 보수교육 알림, 글쓰기, 댓글.
- 강사: 관리자가 회원 목록에서 강사로 지정해요. 맡은 반의 수강생 명단 보기, 수료 처리, 질문 답변.
- 관리자: 관리자 화면(/admin)을 쓰는 사람이에요. 모든 일을 할 수 있어요.
"""
STUDENT = "student"
INSTRUCTOR = "instructor"
MANAGER = "manager"

ROLE_CHOICES = [(STUDENT, "강습생"), (INSTRUCTOR, "강사"), (MANAGER, "관리자")]
LABELS = dict(ROLE_CHOICES)

# 할 수 있는 일 (화면과 API가 이 이름으로 확인해요)
_STUDENT = {
    "apply",            # 수강신청
    "my_courses",       # 내 수강 내역, 수료증, 보수교육 알림
    "write_review",     # 합격 후기 쓰기
    "write_qna",        # 질문 쓰기
    "write_job",        # 구인 소식 쓰기
    "comment",          # 합격 후기와 구인 소식에 댓글 달기
}
_INSTRUCTOR = _STUDENT | {
    "teach",            # 내 강의: 맡은 반과 수강생 명단 보기
    "complete_students",  # 맡은 반 수강생을 수료로 바꾸기
    "answer_qna",       # 질문 게시판에 답변 달기
}
_MANAGER = _INSTRUCTOR | {
    "post_files",       # 자료실에 글 올리기
    "moderate",         # 다른 사람 글 지우기
    "teach_all",        # 모든 반의 수강생 보기
    "admin",            # 관리자 화면 쓰기
}
CAN = {STUDENT: _STUDENT, INSTRUCTOR: _INSTRUCTOR, MANAGER: _MANAGER}

# 관리자 화면에서 관리자 역할이 받는 권한 (앱 단위). 앱을 띄울 때마다 '관리자' 그룹에 맞춰 넣어요.
MANAGER_GROUP = "관리자"
MANAGER_APPS = ("accounts", "edu", "community")
# 회원(auth.User)은 보고, 고치고, 추가만 할 수 있어요. 그룹과 세부 권한은 최고 관리자만 다뤄요.
MANAGER_AUTH_PERMS = ("view_user", "change_user", "add_user")


def role_of(user):
    """로그인한 사람의 역할. 로그인하지 않았으면 None."""
    if not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser or user.is_staff:
        return MANAGER
    profile = getattr(user, "profile", None)
    if profile is not None and profile.role == INSTRUCTOR:
        return INSTRUCTOR
    return STUDENT


def can(user, what):
    role = role_of(user)
    return bool(role) and what in CAN[role]


def set_role(user, role):
    """역할을 바꿔요. 관리자는 관리자 화면에 들어갈 수 있게 하고, 다른 역할은 막아요."""
    from django.contrib.auth.models import Group

    from .models import Profile

    profile, _ = Profile.objects.get_or_create(user=user, defaults={"name": user.get_full_name() or user.username, "phone": ""})
    profile.role = role
    profile.save(update_fields=["role"])
    group, _ = Group.objects.get_or_create(name=MANAGER_GROUP)
    if role == MANAGER:
        user.is_staff = True
        user.groups.add(group)
    else:
        if not user.is_superuser:
            user.is_staff = False
        user.groups.remove(group)
    user.save(update_fields=["is_staff"])


def sync_manager_group(using="default", **kwargs):
    """'관리자' 그룹이 우리 앱의 모든 권한을 갖게 맞춰요 (migrate 뒤에 자동 실행)."""
    from django.contrib.auth.models import Group, Permission

    group, _ = Group.objects.using(using).get_or_create(name=MANAGER_GROUP)
    perms = Permission.objects.using(using).filter(content_type__app_label__in=MANAGER_APPS)
    perms = perms | Permission.objects.using(using).filter(content_type__app_label="auth", codename__in=MANAGER_AUTH_PERMS)
    group.permissions.set(perms)
