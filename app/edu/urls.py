from django.urls import path

from . import teaching, views

urlpatterns = [
    path("courses", views.courses),
    path("sessions", views.sessions),
    path("venues", views.venues),
    path("applications", views.apply),
    path("applications/mine", views.my_applications),
    path("applications/lookup", views.lookup),
    path("applications/cancel", views.cancel),
    path("certificates", views.certificates),
    path("certificates/<str:number>", views.certificate),
    path("me/summary", teaching.summary),
    path("teaching", teaching.teaching),
    path("teaching/<int:pk>", teaching.teaching_session),
    path("teaching/students/<str:number>/complete", teaching.complete_student),
]
