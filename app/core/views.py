from django.views.decorators.csrf import ensure_csrf_cookie

from .api import api, ok


@ensure_csrf_cookie
@api()
def csrf(request):
    """화면이 처음 열릴 때 부르면 csrftoken 쿠키를 받아요."""
    return ok()


def csrf_failure(request, reason=""):
    from django.http import JsonResponse

    return JsonResponse({"error": "화면을 새로고침한 뒤 다시 해 주세요. (보안 확인 실패)"}, status=403, json_dumps_params={"ensure_ascii": False})
