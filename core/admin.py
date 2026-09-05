from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import Colegio, Ejercicio, Intento, Perfil, Progreso


@admin.register(Colegio)
class ColegioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "ugel", "activo", "creado")
    list_filter = ("activo",)
    list_editable = ("activo",)
    search_fields = ("nombre", "ugel")


class PerfilInline(admin.StackedInline):
    model = Perfil
    fk_name = "usuario"
    can_delete = False
    extra = 0
    fields = ("rol", "colegio", "profesor", "grado", "seccion")


class UsuarioAdmin(UserAdmin):
    """Admin de usuarios con el perfil (rol, colegio, profesor a cargo) editable en la misma página."""

    inlines = (PerfilInline,)
    list_display = UserAdmin.list_display + ("rol_actual", "colegio_actual")
    list_select_related = ("perfil", "perfil__colegio")

    def rol_actual(self, obj):
        return obj.perfil.get_rol_display() if hasattr(obj, "perfil") else "—"
    rol_actual.short_description = "Rol"

    def colegio_actual(self, obj):
        return obj.perfil.colegio if hasattr(obj, "perfil") and obj.perfil.colegio else "—"
    colegio_actual.short_description = "Colegio"


admin.site.unregister(User)
admin.site.register(User, UsuarioAdmin)


@admin.register(Ejercicio)
class EjercicioAdmin(admin.ModelAdmin):
    list_display = ("codigo", "curso", "grado", "mes", "subtema", "dificultad")
    list_filter = ("curso", "grado", "dificultad", "mes")
    search_fields = ("codigo", "enunciado", "subtema")


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "rol", "colegio", "profesor", "grado", "seccion")
    list_filter = ("rol", "colegio", "grado")
    search_fields = ("usuario__username", "usuario__first_name", "usuario__last_name")


@admin.register(Progreso)
class ProgresoAdmin(admin.ModelAdmin):
    list_display = ("alumno", "curso", "dificultad", "racha", "resueltos", "aciertos")
    list_filter = ("curso", "dificultad")


@admin.register(Intento)
class IntentoAdmin(admin.ModelAdmin):
    list_display = ("alumno", "ejercicio", "correcto", "creado")
    list_filter = ("correcto", "curso", "dificultad")
