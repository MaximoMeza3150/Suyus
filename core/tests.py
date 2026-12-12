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


class PruebasDeReportes(TestCase):
    """Mapa de temas (gráfico de araña), avance del aula y reportes en PDF."""

    def setUp(self):
        from .models import Colegio, Intento
        self.colegio = Colegio.objects.create(nombre="I.E. Prueba", ugel="UGEL", activo=True)
        self.profe = User.objects.create_user("profe", password="clave1234", first_name="Rosa")
        Perfil.objects.create(usuario=self.profe, rol=Perfil.PROFESOR, colegio=self.colegio)
        self.otro_profe = User.objects.create_user("otro", password="clave1234")
        Perfil.objects.create(usuario=self.otro_profe, rol=Perfil.PROFESOR, colegio=self.colegio)
        ejercicios = {}
        for mes in (3, 4, 5):
            for i in range(5):
                ejercicios[(mes, i)] = Ejercicio.objects.create(
                    codigo="ARI-5-%02d-%03d" % (mes, i), curso="Aritmetica", grado=5,
                    periodo="I", mes_num=mes, mes="Mes %d" % mes, unidad="Tema %d" % mes,
                    subtema="S", dificultad=1, nivel="Muy fácil", enunciado="e", respuesta="r",
                    solucion="s", alternativas=["a", "b", "c", "d", "e"], correcta=0)
        self.ana = User.objects.create_user("ana", password="clave1234", first_name="Ana")
        self.beto = User.objects.create_user("beto", password="clave1234", first_name="Beto")
        for u in (self.ana, self.beto):
            Perfil.objects.create(usuario=u, rol=Perfil.ALUMNO, grado=5, seccion="A",
                                  colegio=self.colegio, profesor=self.profe)
        # Ana: tema 3 -> 4 de 5 (80%), tema 4 -> 1 de 5 (20%), tema 5 -> 2 intentos (sin datos)
        for i in range(5):
            Intento.objects.create(alumno=self.ana, ejercicio=ejercicios[(3, i)], curso="Aritmetica",
                                   dificultad=1, elegida=0, correcto=i < 4)
            Intento.objects.create(alumno=self.ana, ejercicio=ejercicios[(4, i)], curso="Aritmetica",
                                   dificultad=1, elegida=0, correcto=i < 1)
            Intento.objects.create(alumno=self.beto, ejercicio=ejercicios[(4, i)], curso="Aritmetica",
                                   dificultad=1, elegida=0, correcto=True)
        for i in range(2):
            Intento.objects.create(alumno=self.ana, ejercicio=ejercicios[(5, i)], curso="Aritmetica",
                                   dificultad=1, elegida=0, correcto=True)

    def test_calculo_por_tema(self):
        from .temas import avance_por_tema
        temas = {t["mes_num"]: t for t in avance_por_tema(self.ana, "Aritmetica", 5)}
        self.assertEqual(temas[3]["pct"], 80)
        self.assertEqual(temas[3]["estado"], "fuerte")
        self.assertEqual(temas[4]["pct"], 20)
        self.assertEqual(temas[4]["estado"], "debil")
        self.assertIsNone(temas[5]["pct"])
        self.assertEqual(temas[5]["estado"], "sin_datos")
        aula = {t["mes_num"]: t for t in avance_por_tema([self.ana, self.beto], "Aritmetica", 5)}
        self.assertEqual(aula[4]["pct"], 60)  # 6 de 10

    def test_alumno_ve_sus_temas(self):
        self.client.login(username="ana", password="clave1234")
        r = self.client.get(reverse("mis_temas"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "<svg")
        self.assertContains(r, "Practicar este tema")

    def test_profesor_ve_ficha_aula_y_reportes(self):
        self.client.login(username="profe", password="clave1234")
        self.assertContains(self.client.get(reverse("detalle_alumno", args=[self.ana.id])), "Mapa de temas")
        self.assertContains(self.client.get(reverse("avance_aula")), "Mapa de temas del aula")
        self.assertContains(self.client.get(reverse("reporte_alumno", args=[self.ana.id])), "Reporte de avance")
        self.assertContains(self.client.get(reverse("reporte_aula")), "Reporte de avance del aula")
        for url in (reverse("reporte_alumno_pdf", args=[self.ana.id]), reverse("reporte_aula_pdf")):
            r = self.client.get(url)
            self.assertEqual(r["Content-Type"], "application/pdf")
            self.assertTrue(r.content.startswith(b"%PDF"))

    def test_otro_profesor_no_ve_el_reporte(self):
        self.client.login(username="otro", password="clave1234")
        self.assertEqual(self.client.get(reverse("reporte_alumno", args=[self.ana.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("reporte_alumno_pdf", args=[self.ana.id])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("avance_aula")), "Ana")

    def test_alumno_no_entra_a_reportes(self):
        self.client.login(username="ana", password="clave1234")
        self.assertEqual(self.client.get(reverse("avance_aula")).status_code, 302)
        self.assertEqual(self.client.get(reverse("reporte_alumno_pdf", args=[self.ana.id])).status_code, 302)

    def test_temas_prioritarios_del_aula(self):
        self.client.login(username="profe", password="clave1234")
        r = self.client.get(reverse("reporte_aula"))
        prioritarios = r.context["prioritarios"]
        # Tema 4: Ana 20% y Beto 100% -> aula 60%, 1 de 2 alumnos con dificultad (50%) -> prioritario
        self.assertEqual([t["mes_num"] for t in prioritarios], [4])
        self.assertEqual((prioritarios[0]["con_dificultad"], prioritarios[0]["con_datos"]), (1, 2))
        self.assertContains(r, "Temas prioritarios para reforzar con toda el aula")


class PruebasDeDominio(TestCase):
    """Dominio bayesiano por tema, causa raíz y tema sugerido."""

    def setUp(self):
        PruebasDeReportes.setUp(self)

    def test_regla_de_bayes(self):
        from .dominio import actualizar
        self.assertAlmostEqual(actualizar(0.3, True), 0.693, places=3)
        self.assertAlmostEqual(actualizar(0.3, False), 0.146, places=3)

    def test_dominio_del_alumno(self):
        from .dominio import dominios
        d = dominios(self.ana, 5)
        self.assertEqual(d["ARI-03"]["estado"], "domina")   # 4 aciertos y 1 descuido
        self.assertEqual(d["ARI-04"]["estado"], "no")       # 1 de 5
        self.assertEqual(d["ARI-04"]["aciertos"], 20)
        self.assertIsNone(d["ARI-05"]["dominio"])           # solo 2 intentos

    def _fila(self, cod, dominio):
        return {"codigo": cod, "curso": "Aritmetica", "materia": "Aritmética", "color": "#000",
                "mes_num": int(cod[-2:]), "mes": "m", "tema": "Tema %s" % cod, "total": 5, "ok": 1,
                "aciertos": 20, "dominio": dominio, "estado": "no" if dominio < 60 else "domina"}

    def test_causa_raiz_y_sugerencia(self):
        from .dominio import causas_raiz, sugerencias
        doms = {c: self._fila(c, v) for c, v in
                [("ARI-06", 90), ("ARI-07", 20), ("ARI-08", 30), ("ARI-09", 25)]}
        aritmetica = causas_raiz(doms, 5)[0]
        self.assertEqual(len(aritmetica["cadenas"]), 1)
        cadena = aritmetica["cadenas"][0]
        self.assertEqual([p["codigo"] for p in cadena["pasos"]], ["ARI-07", "ARI-08", "ARI-09"])
        self.assertIn("repasar Tema ARI-07", cadena["sugerencia"])
        sug = sugerencias(doms, 5)["Aritmetica"]
        self.assertEqual(sug["codigo"], "ARI-07")
        self.assertEqual(sug["tipo"], "refuerzo")

    def test_pantallas(self):
        self.client.login(username="ana", password="clave1234")
        self.assertContains(self.client.get(reverse("panel_alumno")), "Tu siguiente paso")
        self.assertContains(self.client.get(reverse("mis_temas")), "Lo dominas")
        self.assertEqual(self.client.get(reverse("practicar", args=["Aritmetica"])).status_code, 200)
        self.client.login(username="profe", password="clave1234")
        r = self.client.get(reverse("detalle_alumno", args=[self.ana.id]))
        self.assertContains(r, "Causa raíz")
        self.assertContains(r, "Aciertos y dominio por tema")
