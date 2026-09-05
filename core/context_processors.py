from django.conf import settings

from .models import Perfil


def datos_usuario(request):
    """Deja disponible el perfil, el rol y el colegio en todas las plantillas."""
    perfil = None
    colegio = None
    if request.user.is_authenticated:
        perfil = Perfil.objects.filter(usuario=request.user).select_related("colegio").first()
        colegio = perfil.colegio if perfil else None
    es_admin = getattr(request.user, "is_superuser", False) or bool(perfil and perfil.rol == Perfil.ADMIN)
    es_director = bool(perfil and perfil.rol == Perfil.DIRECTOR)
    es_profesor = bool(perfil and perfil.rol == Perfil.PROFESOR)
    return {
        "colegio": colegio.nombre if colegio else settings.COLEGIO,
        "ugel": colegio.ugel if colegio else settings.UGEL,
        "anio_lectivo": settings.ANIO_LECTIVO,
        "perfil": perfil,
        "es_profesor": es_profesor,
        "es_director": es_director,
        "es_admin": es_admin,
        "gestiona_personas": es_profesor or es_director or es_admin,
    }
