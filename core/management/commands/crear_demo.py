from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Perfil

DEMO = [
    ("profesora", "Rosa Huamán", "PROFESOR", None, ""),
    ("alumno5", "Lucía Ramos", "ALUMNO", 5, "A"),
    ("alumno6", "Diego Quispe", "ALUMNO", 6, "B"),
]
CLAVE = "chincheros2026"


class Command(BaseCommand):
    help = "Crea los usuarios de demostración (profesora y dos alumnos) y el superusuario admin."

    def handle(self, *args, **op):
        for usuario, nombre, rol, grado, seccion in DEMO:
            user, creado = User.objects.get_or_create(username=usuario)
            partes = nombre.split(" ", 1)
            user.first_name, user.last_name = partes[0], partes[1]
            user.set_password(CLAVE)
            user.is_staff = rol == "PROFESOR"
            user.save()
            Perfil.objects.update_or_create(
                usuario=user, defaults={"rol": rol, "grado": grado, "seccion": seccion})
            self.stdout.write("%s  usuario: %s  clave: %s" % (
                "Creado " if creado else "Actualizado", usuario, CLAVE))

        if not User.objects.filter(username="admin").exists():
            admin = User.objects.create_superuser("admin", "", "admin2026")
            Perfil.objects.get_or_create(usuario=admin, defaults={"rol": "PROFESOR"})
            self.stdout.write(self.style.SUCCESS("Superusuario admin creado (clave: admin2026)."))
        self.stdout.write(self.style.SUCCESS("Usuarios de demostración listos."))
