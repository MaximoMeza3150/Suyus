from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Ejercicio, Perfil, Progreso


class PruebasDeNivel(TestCase):
    """Comprueba que el alumno empieza en 'muy fácil' y sube tras 10 aciertos seguidos."""

    def setUp(self):
        self.alumno = User.objects.create_user("prueba", password="clave1234")
        Perfil.objects.create(usuario=self.alumno, rol=Perfil.ALUMNO, grado=5)
        for i in range(30):
            Ejercicio.objects.create(
                codigo="TST-5-03-%03d" % i, curso="Aritmetica", grado=5, periodo="I Trimestre",
                mes_num=3, mes="Marzo", unidad="Prueba", subtema="Prueba",
                dificultad=1 if i < 15 else 2, nivel="Muy fácil",
                enunciado="¿Cuánto es 2 + %d?" % i, respuesta=str(2 + i), solucion="Sumar.",
                alternativas=[str(2 + i), "a", "b", "c", "d"], correcta=0)
        self.client.login(username="prueba", password="clave1234")

    def _responder(self, correcto=True):
        r = self.client.get(reverse("practicar", args=["Aritmetica"]))
        ej = r.context["ejercicio"]
        self.client.post(reverse("practicar", args=["Aritmetica"]),
                         {"ejercicio_id": ej.id, "alternativa": ej.correcta if correcto else 1})
        return ej

    def test_empieza_en_muy_facil(self):
        self.client.get(reverse("panel_alumno"))
        prog = Progreso.objects.get(alumno=self.alumno, curso="Aritmetica")
        self.assertEqual(prog.dificultad, 1)

    def test_sube_de_nivel_con_diez_seguidos(self):
        for _ in range(10):
            self._responder(True)
        prog = Progreso.objects.get(alumno=self.alumno, curso="Aritmetica")
        self.assertEqual(prog.dificultad, 2)
        self.assertEqual(prog.racha, 0)

    def test_un_error_reinicia_la_racha(self):
        for _ in range(4):
            self._responder(True)
        self._responder(False)
        prog = Progreso.objects.get(alumno=self.alumno, curso="Aritmetica")
        self.assertEqual(prog.racha, 0)
        self.assertEqual(prog.dificultad, 1)

    def test_solo_ejercicios_del_nivel_y_grado(self):
        ej = self._responder(True)
        self.assertEqual(ej.dificultad, 1)
        self.assertEqual(ej.grado, 5)
