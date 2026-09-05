from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect


class ColegioActivoMiddleware:
    """Cierra la sesión si el colegio del usuario fue deshabilitado por el administrador.

    Se ejecuta también sobre la propia vista de login: si no se excluyera esa ruta,
    un usuario con sesión activa y colegio ya deshabilitado sería redirigido de vuelta
    al panel por `redirect_authenticated_user` antes de que esta verificación actuara.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and not user.is_superuser:
            perfil = getattr(user, "perfil", None)
            colegio = getattr(perfil, "colegio", None)
            if colegio is not None and not colegio.activo:
                logout(request)
                messages.error(
                    request,
                    "Tu colegio se encuentra deshabilitado temporalmente por el administrador.",
                )
                return redirect("login")
        return self.get_response(request)
