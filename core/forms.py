from django import forms
from django.contrib.auth.models import User

from .models import Perfil


class AlumnoForm(forms.Form):
    """Formulario que usa el profesor para registrar un alumno."""

    nombres = forms.CharField(label="Nombres y apellidos", max_length=80)
    usuario = forms.CharField(label="Usuario (para iniciar sesión)", max_length=40)
    clave = forms.CharField(label="Contraseña", min_length=4, widget=forms.PasswordInput)
    grado = forms.ChoiceField(label="Grado", choices=[(5, "5to grado"), (6, "6to grado")])
    seccion = forms.ChoiceField(label="Sección", choices=[("A", "A"), ("B", "B"), ("C", "C")])

    def clean_usuario(self):
        u = self.cleaned_data["usuario"].strip()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("Ese usuario ya existe, elige otro.")
        return u

    def save(self):
        d = self.cleaned_data
        partes = d["nombres"].split(" ", 1)
        user = User.objects.create_user(username=d["usuario"], password=d["clave"],
                                        first_name=partes[0],
                                        last_name=partes[1] if len(partes) > 1 else "")
        Perfil.objects.create(usuario=user, rol=Perfil.ALUMNO,
                              grado=int(d["grado"]), seccion=d["seccion"])
        return user
