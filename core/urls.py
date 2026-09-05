from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("acceder/", auth_views.LoginView.as_view(template_name="core/login.html",
                                                  redirect_authenticated_user=True), name="login"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),

    path("", views.inicio, name="inicio"),
    path("sw.js", views.service_worker, name="service_worker"),
    path("sin-conexion/", views.offline, name="offline"),
    path("panel/", views.panel_alumno, name="panel_alumno"),
    path("practicar/<str:curso>/", views.practicar, name="practicar"),
    path("historial/", views.historial, name="historial"),

    path("profesor/", views.panel_profesor, name="panel_profesor"),
    path("profesor/alumno/<int:alumno_id>/", views.detalle_alumno, name="detalle_alumno"),
    path("profesor/nuevo-alumno/", views.crear_alumno, name="crear_alumno"),
    path("profesor/banco/", views.banco, name="banco"),
]
