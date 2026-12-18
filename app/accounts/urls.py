from django.urls import path

from . import views

urlpatterns = [
    path("me", views.me),
    path("me/update", views.update_me),
    path("auth/signup", views.signup),
    path("auth/login", views.login_view),
    path("auth/logout", views.logout_view),
]
