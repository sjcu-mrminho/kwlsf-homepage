"""관리자 화면(/admin) 설정: 이름, 첫 화면(오늘 챙길 일), 메뉴 순서."""
from django.contrib import admin

APP_ORDER = ["edu", "community", "accounts", "auth"]
MODEL_ORDER = {
    "edu": ["Application", "Session", "Course", "Venue"],
    "community": ["Notice", "Post"],
    "accounts": ["User", "Profile"],
}


class KwlsfAdminSite(admin.AdminSite):
    site_header = "한국수상레저안전연합회 관리자"
    site_title = "연합회 관리자"
    index_title = "오늘 챙길 일"
    site_url = "/"
    enable_nav_sidebar = True

    def index(self, request, extra_context=None):
        from .dashboard import dashboard

        return super().index(request, {**dashboard(request), **(extra_context or {})})

    def get_app_list(self, request, app_label=None):
        apps = super().get_app_list(request, app_label)
        # 회원 목록(역할 바꾸기)은 '인증 및 권한'이 아니라 '회원' 묶음에 같이 보여요
        auth = next((a for a in apps if a["app_label"] == "auth"), None)
        accounts = next((a for a in apps if a["app_label"] == "accounts"), None)
        if auth and accounts:
            for m in [m for m in auth["models"] if m["object_name"] == "User"]:
                m["name"] = "회원 목록 (역할 바꾸기)"
                auth["models"].remove(m)
                accounts["models"].append(m)
            if not auth["models"]:
                apps.remove(auth)
        apps.sort(key=lambda a: APP_ORDER.index(a["app_label"]) if a["app_label"] in APP_ORDER else 99)
        for a in apps:
            order = MODEL_ORDER.get(a["app_label"], [])
            a["models"].sort(key=lambda m: order.index(m["object_name"]) if m["object_name"] in order else 99)
        return apps
