import re

from .api import ApiError


def phone(value, key="phone"):
    digits = re.sub(r"\D", "", str(value or ""))
    if not re.fullmatch(r"01\d{8,9}", digits):
        raise ApiError("휴대전화 번호를 확인해 주세요. (예: 010-1234-5678)", fields={key: "형식"})
    return f"{digits[:3]}-{digits[3:-4]}-{digits[-4:]}"


def email(value, key="email", required=True):
    value = str(value or "").strip()
    if not value and not required:
        return ""
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value) or len(value) > 254:
        raise ApiError("이메일 주소를 확인해 주세요.", fields={key: "형식"})
    return value


def yes(value):
    return value in (True, "true", "on", "1", 1, "yes")
