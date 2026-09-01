from django.conf import settings

from .models import Perfil


def datos_usuario(request):
    """Deja disponible el perfil y el rol en todas las plantillas."""
    perfil = None
    if request.user.is_authenticated:
        perfil = Perfil.objects.filter(usuario=request.user).first()
    return {
        "colegio": settings.COLEGIO,
        "ugel": settings.UGEL,
        "anio_lectivo": settings.ANIO_LECTIVO,
        "perfil": perfil,
        "es_profesor": bool(perfil and perfil.es_profesor) or getattr(request.user, "is_superuser", False),
    }
