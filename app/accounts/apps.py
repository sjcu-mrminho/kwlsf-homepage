from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "회원"

    def ready(self):
        from .roles import sync_manager_group

        # 앱마다 권한이 만들어진 뒤에 맞추도록 모든 migrate 뒤에 실행해요 (여러 번 해도 같아요)
        post_migrate.connect(sync_manager_group, dispatch_uid="kwlsf_sync_manager_group")
