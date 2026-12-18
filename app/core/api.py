"""JSON API에서 같이 쓰는 도구."""
import json
from functools import wraps

from django.core.exceptions import ValidationError
from django.http import Http404, JsonResponse


class ApiError(Exception):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.fields = fields or {}


KO = {"ensure_ascii": False}


def ok(data=None, status=200):
    return JsonResponse(data if data is not None else {"ok": True}, status=status, json_dumps_params={"ensure_ascii": False})


def body(request):
    """JSON 본문이나 폼 본문을 dict로 읽어요."""
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body or b"{}")
        except ValueError:
            raise ApiError("보낸 내용을 읽지 못했어요.")
        if not isinstance(data, dict):
            raise ApiError("보낸 내용을 읽지 못했어요.")
        return data
    return request.POST.dict()


def josa(word, pair):
    """받침에 맞춰 조사를 붙여요. pair는 "을를", "은는", "이가", "으로"처럼 써요."""
    last = word[-1:] if word else ""
    code = ord(last) - 0xAC00 if last else -1
    if not 0 <= code <= 11171:
        return word + pair[0] + "(" + pair[1] + ")" if len(pair) == 2 else word + pair
    jong = code % 28
    if pair == "으로":
        return word + ("로" if jong in (0, 8) else "으로")
    return word + (pair[0] if jong else pair[1])


def text(data, key, label, required=True, max_len=200):
    value = str(data.get(key) or "").strip()
    if required and not value:
        raise ApiError(f"{josa(label, '을를')} 입력해 주세요.", fields={key: "필수"})
    if len(value) > max_len:
        raise ApiError(f"{josa(label, '은는')} {max_len}자까지 쓸 수 있어요.", fields={key: "너무 김"})
    return value


def api(methods=("GET",), login=False, staff=False):
    """뷰를 JSON API로 감싸요. 오류는 {"error": "..."} 로 돌려줘요."""

    def deco(fn):
        @wraps(fn)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                return JsonResponse({"error": "허용되지 않은 요청이에요."}, status=405, json_dumps_params=KO)
            if (login or staff) and not request.user.is_authenticated:
                return JsonResponse({"error": "로그인이 필요해요.", "login": True}, status=401, json_dumps_params=KO)
            if staff and not request.user.is_staff:
                return JsonResponse({"error": "관리자만 할 수 있어요."}, status=403, json_dumps_params=KO)
            try:
                return fn(request, *args, **kwargs)
            except ApiError as e:
                return JsonResponse({"error": e.message, "fields": e.fields}, status=e.status, json_dumps_params={"ensure_ascii": False})
            except Http404:
                return JsonResponse({"error": "찾는 내용이 없어요. 지워졌거나 볼 수 없는 내용이에요."}, status=404, json_dumps_params=KO)
            except ValidationError as e:
                return JsonResponse({"error": " ".join(e.messages)}, status=400, json_dumps_params={"ensure_ascii": False})

        return wrapper

    return deco


def page_args(request, default_size=15, max_size=50):
    try:
        page = max(1, int(request.GET.get("page", 1)))
        size = min(max_size, max(1, int(request.GET.get("size", default_size))))
    except ValueError:
        page, size = 1, default_size
    return page, size


def paginate(qs, request, default_size=15):
    page, size = page_args(request, default_size)
    total = qs.count()
    items = list(qs[(page - 1) * size : page * size])
    return items, {"page": page, "size": size, "total": total, "pages": max(1, -(-total // size))}
