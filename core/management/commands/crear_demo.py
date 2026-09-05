from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Colegio, Perfil

DEMO = [
    ("director", "Marco Delgado", "DIRECTOR", None, ""),
    ("profesora", "Rosa Huamán", "PROFESOR", None, ""),
    ("alumno5", "Lucía Ramos", "ALUMNO", 5, "A"),
    ("alumno6", "Diego Quispe", "ALUMNO", 6, "B"),
]
CLAVE = "chincheros2026"


class Command(BaseCommand):
    help = ("Crea un colegio de demostración con un director, una profesora, dos alumnos "
            "a su cargo y el superusuario admin.")

    def handle(self, *args, **op):
        colegio, _ = Colegio.objects.get_or_create(
            nombre=settings.COLEGIO, defaults={"ugel": settings.UGEL, "activo": True})

        profesora = None
        for usuario, nombre, rol, grado, seccion in DEMO:
            user, creado = User.objects.get_or_create(username=usuario)
            partes = nombre.split(" ", 1)
            user.first_name, user.last_name = partes[0], partes[1]
            user.set_password(CLAVE)
            user.save()
            defaults = {"rol": rol, "grado": grado, "seccion": seccion, "colegio": colegio}
            if rol == "ALUMNO":
                defaults["profesor"] = profesora
            elif rol == "PROFESOR":
                profesora = user
            Perfil.objects.update_or_create(usuario=user, defaults=defaults)
            self.stdout.write("%s  usuario: %s  clave: %s" % (
                "Creado " if creado else "Actualizado", usuario, CLAVE))

        if not User.objects.filter(username="admin").exists():
            admin = User.objects.create_superuser("admin", "", "admin2026")
            Perfil.objects.get_or_create(usuario=admin, defaults={"rol": Perfil.ADMIN})
            self.stdout.write(self.style.SUCCESS("Superusuario admin creado (clave: admin2026)."))
        self.stdout.write(self.style.SUCCESS("Usuarios de demostración listos."))
