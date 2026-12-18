from django.http import HttpResponse


class HealthCheckMiddleware:
    """GET /api/healthz 에 DB를 보지 않고 바로 200을 돌려줘요.

    로드밸런서는 작업의 IP 주소를 Host로 보내서 ALLOWED_HOSTS 검사에 걸리므로, 그보다 먼저 답해요.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/api/healthz":
            return HttpResponse("ok\n", content_type="text/plain")
        return self.get_response(request)
