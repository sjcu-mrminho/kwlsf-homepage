from django.contrib.admin.apps import AdminConfig


class KwlsfAdminConfig(AdminConfig):
    default_site = "core.admin_site.KwlsfAdminSite"
