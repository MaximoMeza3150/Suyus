from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("acceder/", views.LoginColegioView.as_view(), name="login"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),

    path("", views.inicio, name="inicio"),
    path("sw.js", views.service_worker, name="service_worker"),
    path("sin-conexion/", views.offline, name="offline"),
    path("panel/", views.panel_alumno, name="panel_alumno"),
    path("practicar/<str:curso>/", views.practicar, name="practicar"),
    path("historial/", views.historial, name="historial"),

    path("profesor/", views.panel_profesor, name="panel_profesor"),
    path("profesor/alumno/<int:alumno_id>/", views.detalle_alumno, name="detalle_alumno"),
    path("profesor/alumno/<int:alumno_id>/editar/", views.editar_alumno, name="editar_alumno"),
    path("profesor/alumno/<int:alumno_id>/eliminar/", views.eliminar_alumno, name="eliminar_alumno"),
    path("profesor/nuevo-alumno/", views.crear_alumno, name="crear_alumno"),
    path("profesor/banco/", views.banco, name="banco"),

    path("profesores/", views.panel_profesores, name="panel_profesores"),
    path("profesores/nuevo/", views.crear_profesor, name="crear_profesor"),
    path("profesores/<int:profesor_id>/editar/", views.editar_profesor, name="editar_profesor"),
    path("profesores/<int:profesor_id>/eliminar/", views.eliminar_profesor, name="eliminar_profesor"),

    path("colegios/", views.panel_colegios, name="panel_colegios"),
    path("colegios/nuevo/", views.crear_colegio, name="crear_colegio"),
    path("colegios/<int:colegio_id>/editar/", views.editar_colegio, name="editar_colegio"),
    path("colegios/<int:colegio_id>/eliminar/", views.eliminar_colegio, name="eliminar_colegio"),
    path("colegios/<int:colegio_id>/alternar/", views.alternar_colegio, name="alternar_colegio"),
]
