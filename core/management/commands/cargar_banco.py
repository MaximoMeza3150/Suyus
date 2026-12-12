import json
import random

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from core.alternativas import alternativas, construir_pool
from core.models import Ejercicio


class Command(BaseCommand):
    help = "Carga los ejercicios desde datos/banco.json y genera las 5 alternativas de cada uno."

    def add_arguments(self, parser):
        parser.add_argument("--archivo", default=str(settings.BASE_DIR / "datos" / "banco.json"))
        parser.add_argument("--semilla", type=int, default=2026)
        parser.add_argument("--solo-si-vacio", action="store_true",
                            help="No hace nada si el banco ya tiene ejercicios cargados.")

    @transaction.atomic
    def handle(self, *args, **op):
        if op["solo_si_vacio"] and Ejercicio.objects.exists():
            self.stdout.write("El banco ya tiene %d ejercicios, no se vuelve a cargar."
                              % Ejercicio.objects.count())
            return
        
        with open(op["archivo"], encoding="utf-8") as fh:
            datos = json.load(fh)["ejercicios"]
        self.stdout.write("Leídos %d ejercicios del archivo." % len(datos))

        rng = random.Random(op["semilla"])
        pool = construir_pool(datos)
        Ejercicio.objects.all().delete()

        objetos = []
        for e in datos:
            opciones, correcta = alternativas(e, pool, rng)
            objetos.append(Ejercicio(
                codigo=e["codigo"], curso=e["curso"], grado=e["grado"], periodo=e["periodo"],
                mes_num=e["mes_num"], mes=e["mes"], unidad=e["unidad"], subtema=e["subtema"],
                dificultad=e["dificultad"], nivel=e["nivel"], enunciado=e["enunciado"],
                respuesta=e["respuesta"], solucion=e["solucion"],
                alternativas=opciones, correcta=correcta))
        Ejercicio.objects.bulk_create(objetos, batch_size=500)
        self.stdout.write(self.style.SUCCESS(
            "Banco cargado: %d ejercicios con 5 alternativas cada uno." % Ejercicio.objects.count()))
