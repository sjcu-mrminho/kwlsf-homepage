from django.urls import path

from . import views

urlpatterns = [
    path("home", views.home),
    path("notices", views.notices),
    path("notices/<int:pk>", views.notice),
    path("posts", views.posts),
    path("posts/<int:pk>", views.post),
    path("posts/<int:pk>/delete", views.delete_post),
    path("posts/<int:pk>/answers", views.answer),
    path("posts/<int:pk>/comments", views.comment),
    path("answers/<int:pk>/delete", views.delete_answer),
]
