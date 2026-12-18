from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = "한국수상레저안전연합회 관리자"
admin.site.site_title = "연합회 관리자"
admin.site.index_title = "관리 메뉴"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("core.urls")),
    path("api/", include("accounts.urls")),
    path("api/", include("edu.urls")),
    path("api/", include("community.urls")),
]

if not settings.UPLOAD_BUCKET:
    # 내 컴퓨터에서는 첨부파일을 앱이 직접 보내요. 운영에서는 S3가 보내요.
    urlpatterns += [re_path(r"^api/media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]
