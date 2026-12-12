"""Elimina las cuentas de demostración que creaba el antiguo comando crear_demo.

Solo borra una cuenta si todavía tiene la contraseña de demostración, así que
si alguna se reutilizó con una clave propia, se conserva.
El superusuario "admin" no se borra (sería el único acceso a /admin/): solo se
avisa en el log si sigue con la clave de demostración.
"""
from django.contrib.auth.hashers import check_password
from django.db import migrations

CUENTAS_DEMO = ["director", "profesora", "alumno5", "alumno6"]
CLAVE_DEMO = "chincheros2026"


def eliminar_demo(apps, schema_editor):
    User = apps.get_model("auth", "User")
    for usuario in User.objects.filter(username__in=CUENTAS_DEMO):
        if check_password(CLAVE_DEMO, usuario.password):
            usuario.delete()
            print("  Cuenta de demostración eliminada: %s" % usuario.username)
    admin = User.objects.filter(username="admin").first()
    if admin and check_password("admin2026", admin.password):
        print("  AVISO: el usuario admin sigue con la clave de demostración. Cámbiala en /admin/.")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_alter_perfil_colegio_alter_perfil_rol"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(eliminar_demo, migrations.RunPython.noop),
    ]
