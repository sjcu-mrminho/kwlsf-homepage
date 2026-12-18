from django.urls import path

from . import views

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
]
