from django.conf import settings
from django.contrib.auth.models import User
from django.db import models

CURSOS = [("Aritmetica", "Aritmética"), ("Algebra", "Álgebra"), ("Geometria", "Geometría")]
NIVELES = [(1, "Muy fácil"), (2, "Fácil"), (3, "Intermedio"), (4, "Difícil"), (5, "Muy difícil")]
COLORES = {"Aritmetica": "#1f6feb", "Algebra": "#8250df", "Geometria": "#1a7f37"}
ICONOS = {"Aritmetica": "🔢", "Algebra": "🧮", "Geometria": "📐"}


class Ejercicio(models.Model):
    """Un ejercicio del banco, con su respuesta, solución y 5 alternativas."""

    codigo = models.CharField("código", max_length=20, unique=True)
    curso = models.CharField(max_length=20, choices=CURSOS)
    grado = models.PositiveSmallIntegerField()
    periodo = models.CharField(max_length=30)
    mes_num = models.PositiveSmallIntegerField()
    mes = models.CharField(max_length=20)
    unidad = models.CharField(max_length=120)
    subtema = models.CharField(max_length=120)
    dificultad = models.PositiveSmallIntegerField(choices=NIVELES)
    nivel = models.CharField(max_length=20)
    enunciado = models.TextField()
    respuesta = models.TextField()
    solucion = models.TextField()
    alternativas = models.JSONField(default=list)
    correcta = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["curso", "grado", "mes_num", "dificultad", "codigo"]
        indexes = [models.Index(fields=["curso", "grado", "dificultad"])]

    def __str__(self):
        return "%s · %s" % (self.codigo, self.enunciado[:60])


class Perfil(models.Model):
    """Extiende al usuario indicando si es alumno o profesor."""

    ALUMNO = "ALUMNO"
    PROFESOR = "PROFESOR"
    ROLES = [(ALUMNO, "Alumno"), (PROFESOR, "Profesor")]

    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name="perfil")
    rol = models.CharField(max_length=10, choices=ROLES, default=ALUMNO)
    grado = models.PositiveSmallIntegerField(null=True, blank=True,
                                             help_text="Grado del alumno (5 o 6)")
    seccion = models.CharField(max_length=2, blank=True)

    def __str__(self):
        return "%s (%s)" % (self.usuario.get_full_name() or self.usuario.username, self.get_rol_display())

    @property
    def es_profesor(self):
        return self.rol == self.PROFESOR


class Progreso(models.Model):
    """Nivel actual y racha de un alumno en un curso."""

    alumno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="progresos")
    curso = models.CharField(max_length=20, choices=CURSOS)
    dificultad = models.PositiveSmallIntegerField(default=1)
    racha = models.PositiveSmallIntegerField(default=0)
    mejor_racha = models.PositiveSmallIntegerField(default=0)
    resueltos = models.PositiveIntegerField(default=0)
    aciertos = models.PositiveIntegerField(default=0)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("alumno", "curso")]
        ordering = ["curso"]

    def __str__(self):
        return "%s · %s · nivel %d" % (self.alumno.username, self.curso, self.dificultad)

    @property
    def porcentaje(self):
        return round(100 * self.aciertos / self.resueltos) if self.resueltos else 0

    @property
    def nombre_nivel(self):
        return dict(NIVELES)[self.dificultad]

    @property
    def falta(self):
        return settings.ACIERTOS_PARA_SUBIR - self.racha

    @property
    def avance_racha(self):
        return round(100 * self.racha / settings.ACIERTOS_PARA_SUBIR)


class Intento(models.Model):
    """Registro de cada respuesta del alumno."""

    alumno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="intentos")
    ejercicio = models.ForeignKey(Ejercicio, on_delete=models.CASCADE)
    curso = models.CharField(max_length=20)
    dificultad = models.PositiveSmallIntegerField()
    elegida = models.PositiveSmallIntegerField()
    correcto = models.BooleanField()
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return "%s · %s · %s" % (self.alumno.username, self.ejercicio.codigo,
                                 "correcto" if self.correcto else "incorrecto")
