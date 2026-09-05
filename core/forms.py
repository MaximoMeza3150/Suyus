from django import forms
from django.contrib.auth.models import User

from .models import Colegio, Perfil


class AlumnoForm(forms.Form):
    """Formulario para registrar un alumno. Quien lo registra puede ser su propio
    profesor (queda asignado automáticamente) o un director/administrador, que en
    ese caso debe elegir a qué profesor del colegio queda a cargo."""

    nombres = forms.CharField(label="Nombres y apellidos", max_length=80)
    usuario = forms.CharField(label="Usuario (para iniciar sesión)", max_length=40)
    clave = forms.CharField(label="Contraseña", min_length=4, widget=forms.PasswordInput)
    grado = forms.ChoiceField(label="Grado", choices=[(5, "5to grado"), (6, "6to grado")])
    seccion = forms.ChoiceField(label="Sección", choices=[("A", "A"), ("B", "B"), ("C", "C")])
    profesor = forms.ModelChoiceField(queryset=User.objects.none(), required=True,
                                      label="Profesor a cargo", empty_label="Selecciona un profesor")

    def __init__(self, *args, profesores_qs=None, **kwargs):
        super().__init__(*args, **kwargs)
        if profesores_qs is not None:
            self.fields["profesor"].queryset = profesores_qs
        else:
            del self.fields["profesor"]

    def clean_usuario(self):
        u = self.cleaned_data["usuario"].strip()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("Ese usuario ya existe, elige otro.")
        return u

    def save(self, profesor=None):
        d = self.cleaned_data
        partes = d["nombres"].split(" ", 1)
        user = User.objects.create_user(username=d["usuario"], password=d["clave"],
                                        first_name=partes[0],
                                        last_name=partes[1] if len(partes) > 1 else "")
        profesor_elegido = d.get("profesor") or profesor
        perfil_profesor = getattr(profesor_elegido, "perfil", None)
        colegio = perfil_profesor.colegio if perfil_profesor else None
        Perfil.objects.create(usuario=user, rol=Perfil.ALUMNO, grado=int(d["grado"]),
                              seccion=d["seccion"], colegio=colegio, profesor=profesor_elegido)
        return user


class EditarAlumnoForm(forms.Form):
    """Formulario para editar los datos de un alumno, incluida la reasignación de profesor."""

    nombres = forms.CharField(label="Nombres y apellidos", max_length=80)
    usuario = forms.CharField(label="Usuario (para iniciar sesión)", max_length=40)
    clave = forms.CharField(label="Nueva contraseña", min_length=4, required=False,
                            widget=forms.PasswordInput,
                            help_text="Déjala en blanco para no cambiarla.")
    grado = forms.ChoiceField(label="Grado", choices=[(5, "5to grado"), (6, "6to grado")])
    seccion = forms.ChoiceField(label="Sección", choices=[("A", "A"), ("B", "B"), ("C", "C")])
    profesor = forms.ModelChoiceField(queryset=User.objects.none(), required=True,
                                      label="Profesor a cargo")

    def __init__(self, *args, alumno=None, profesores_qs=None, **kwargs):
        self.alumno = alumno
        super().__init__(*args, **kwargs)
        if profesores_qs is not None:
            self.fields["profesor"].queryset = profesores_qs
        else:
            del self.fields["profesor"]

    def clean_usuario(self):
        u = self.cleaned_data["usuario"].strip()
        qs = User.objects.filter(username__iexact=u)
        if self.alumno:
            qs = qs.exclude(id=self.alumno.id)
        if qs.exists():
            raise forms.ValidationError("Ese usuario ya existe, elige otro.")
        return u

    def save(self):
        d = self.cleaned_data
        partes = d["nombres"].split(" ", 1)
        self.alumno.username = d["usuario"]
        self.alumno.first_name = partes[0]
        self.alumno.last_name = partes[1] if len(partes) > 1 else ""
        if d["clave"]:
            self.alumno.set_password(d["clave"])
        self.alumno.save()
        perfil = self.alumno.perfil
        perfil.grado = int(d["grado"])
        perfil.seccion = d["seccion"]
        if "profesor" in d:
            perfil.profesor = d["profesor"]
            perfil_profesor = getattr(d["profesor"], "perfil", None)
            perfil.colegio = perfil_profesor.colegio if perfil_profesor else None
        perfil.save()
        return self.alumno


class ProfesorForm(forms.Form):
    """Formulario para registrar un profesor o un director.

    Un director sólo puede crear profesores en su propio colegio (colegio_fijo).
    Un administrador puede crear profesores o directores en cualquier colegio.
    """

    nombres = forms.CharField(label="Nombres y apellidos", max_length=80)
    usuario = forms.CharField(label="Usuario (para iniciar sesión)", max_length=40)
    clave = forms.CharField(label="Contraseña", min_length=4, widget=forms.PasswordInput)
    rol = forms.ChoiceField(label="Rol", choices=[(Perfil.PROFESOR, "Profesor"), (Perfil.DIRECTOR, "Director")],
                            initial=Perfil.PROFESOR)
    colegio = forms.ModelChoiceField(queryset=Colegio.objects.none(), required=True, label="Colegio")

    def __init__(self, *args, colegio_fijo=None, colegios_qs=None, permitir_director=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not permitir_director:
            del self.fields["rol"]
        if colegio_fijo is not None:
            self.colegio_fijo = colegio_fijo
            del self.fields["colegio"]
        elif colegios_qs is not None:
            self.fields["colegio"].queryset = colegios_qs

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
        colegio = getattr(self, "colegio_fijo", None) or d.get("colegio")
        rol = d.get("rol", Perfil.PROFESOR)
        Perfil.objects.create(usuario=user, rol=rol, colegio=colegio)
        return user


class EditarProfesorForm(forms.Form):
    """Formulario para editar un profesor o director.

    Un director sólo puede cambiar nombre, usuario y contraseña de sus propios
    profesores. Un administrador puede además cambiarlos de rol y de colegio.
    """

    nombres = forms.CharField(label="Nombres y apellidos", max_length=80)
    usuario = forms.CharField(label="Usuario (para iniciar sesión)", max_length=40)
    clave = forms.CharField(label="Nueva contraseña", min_length=4, required=False,
                            widget=forms.PasswordInput,
                            help_text="Déjala en blanco para no cambiarla.")
    rol = forms.ChoiceField(label="Rol", choices=[(Perfil.PROFESOR, "Profesor"), (Perfil.DIRECTOR, "Director")])
    colegio = forms.ModelChoiceField(queryset=Colegio.objects.none(), required=True, label="Colegio")

    def __init__(self, *args, profesor=None, colegios_qs=None, permitir_avanzado=False, **kwargs):
        self.profesor = profesor
        super().__init__(*args, **kwargs)
        if not permitir_avanzado:
            del self.fields["rol"]
            del self.fields["colegio"]
        elif colegios_qs is not None:
            self.fields["colegio"].queryset = colegios_qs

    def clean_usuario(self):
        u = self.cleaned_data["usuario"].strip()
        qs = User.objects.filter(username__iexact=u)
        if self.profesor:
            qs = qs.exclude(id=self.profesor.id)
        if qs.exists():
            raise forms.ValidationError("Ese usuario ya existe, elige otro.")
        return u

    def save(self):
        d = self.cleaned_data
        partes = d["nombres"].split(" ", 1)
        self.profesor.username = d["usuario"]
        self.profesor.first_name = partes[0]
        self.profesor.last_name = partes[1] if len(partes) > 1 else ""
        if d["clave"]:
            self.profesor.set_password(d["clave"])
        self.profesor.save()
        perfil = self.profesor.perfil
        if "rol" in d:
            perfil.rol = d["rol"]
        if "colegio" in d:
            perfil.colegio = d["colegio"]
        perfil.save()
        return self.profesor


class ColegioForm(forms.ModelForm):
    """Formulario que usa el administrador para crear o editar un colegio."""

    class Meta:
        model = Colegio
        fields = ["nombre", "ugel", "activo"]
        labels = {"nombre": "Nombre del colegio", "ugel": "UGEL", "activo": "Activo"}
