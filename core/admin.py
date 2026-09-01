from django.contrib import admin

from .models import Ejercicio, Intento, Perfil, Progreso


@admin.register(Ejercicio)
class EjercicioAdmin(admin.ModelAdmin):
    list_display = ("codigo", "curso", "grado", "mes", "subtema", "dificultad")
    list_filter = ("curso", "grado", "dificultad", "mes")
    search_fields = ("codigo", "enunciado", "subtema")


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "rol", "grado", "seccion")
    list_filter = ("rol", "grado")


@admin.register(Progreso)
class ProgresoAdmin(admin.ModelAdmin):
    list_display = ("alumno", "curso", "dificultad", "racha", "resueltos", "aciertos")
    list_filter = ("curso", "dificultad")


@admin.register(Intento)
class IntentoAdmin(admin.ModelAdmin):
    list_display = ("alumno", "ejercicio", "correcto", "creado")
    list_filter = ("correcto", "curso", "dificultad")
