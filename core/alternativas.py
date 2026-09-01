# -*- coding: utf-8 -*-
"""Genera 5 alternativas por ejercicio: la correcta, 3 distractores plausibles
y 1 alternativa evidentemente falsa."""
import random
import re
from collections import defaultdict

NUM = re.compile(r"\d+(?:\.\d+)?")

ABSURDOS = [
    "Ninguna, porque el ejercicio no se puede resolver",
    "El resultado es el color azul",
    "La respuesta es el día miércoles",
    "El resultado se mide en litros de música",
    "La respuesta es una canción de cumpleaños",
    "El resultado es un dinosaurio de juguete",
    "La respuesta está escrita en otro idioma",
    "El resultado es una nube con forma de conejo",
]

SIMBOLOS = [">", "<", "=", "≠", "±"]


def _perturbar(txt, rng, cantidad=3):
    """Crea variantes cambiando los numeros del texto."""
    # no se alteran los numeros que forman parte de una unidad (cm2, m3, etc.)
    pos = [m for m in NUM.finditer(txt) if m.start() == 0 or not txt[m.start() - 1].isalpha()]
    if not pos:
        return []
    salida = []
    deltas = [1, -1, 2, -2, 3, -3, 5, -5, 10, -10, 4, -4, 6, 7, -7, 9, 20, -20, 100]
    intentos = 0
    while len(salida) < cantidad and intentos < 400:
        intentos += 1
        # se altera uno o todos los numeros
        objetivo = [rng.randrange(len(pos))] if (len(pos) == 1 or rng.random() < 0.6) else list(range(len(pos)))
        nuevo = txt
        despl = 0
        cambio = False
        for i, m in enumerate(pos):
            if i not in objetivo:
                continue
            orig = m.group(0)
            if "." in orig:
                val = float(orig)
                d = rng.choice([0.1, -0.1, 1, -1, 0.5, -0.5, 10, -10])
                v = round(val + d, 4)
                if v <= 0:
                    v = round(val + abs(d) + 1, 4)
                rep = ("%.4f" % v).rstrip("0").rstrip(".")
            else:
                val = int(orig)
                d = rng.choice(deltas)
                v = val + d
                if v < 0:
                    v = val + abs(d)
                if v == val:
                    v = val + 1
                rep = str(v)
            if rep != orig:
                cambio = True
            ini, fin = m.start() + despl, m.end() + despl
            nuevo = nuevo[:ini] + rep + nuevo[fin:]
            despl += len(rep) - len(orig)
        if cambio and nuevo != txt and nuevo not in salida:
            salida.append(nuevo)
    return salida


def construir_pool(ejercicios):
    """Respuestas agrupadas por subtema para usarlas como distractores."""
    pool = defaultdict(list)
    for e in ejercicios:
        pool[(e["curso"], e["grado"], e["subtema"])].append(e["respuesta"])
    return {k: sorted(set(v)) for k, v in pool.items()}


def alternativas(ejercicio, pool, rng):
    correcta = ejercicio["respuesta"].strip()
    opciones = []

    # 1) simbolos de comparacion
    if correcta in (">", "<", "="):
        opciones = [s for s in SIMBOLOS if s != correcta][:3]
    # 2) verdadero / falso y respuestas de una palabra
    if not opciones:
        opciones = _perturbar(correcta, rng, 3)

    if len(opciones) < 3:
        clave = (ejercicio["curso"], ejercicio["grado"], ejercicio["subtema"])
        candidatos = [x for x in pool.get(clave, []) if x.strip() != correcta]
        rng.shuffle(candidatos)
        for c in candidatos:
            if c not in opciones:
                opciones.append(c)
            if len(opciones) == 3:
                break

    genericos = ["No se puede determinar con los datos dados",
                 "Ninguna de las anteriores",
                 "Faltan datos en el enunciado",
                 "Todas las anteriores son correctas"]
    i = 0
    while len(opciones) < 3 and i < len(genericos):
        if genericos[i] != correcta:
            opciones.append(genericos[i])
        i += 1

    absurda = ABSURDOS[rng.randrange(len(ABSURDOS))]
    while absurda == correcta or absurda in opciones:
        absurda = ABSURDOS[rng.randrange(len(ABSURDOS))]

    todas = [correcta] + opciones[:3] + [absurda]
    # unicidad final
    vistas, limpias = set(), []
    for t in todas:
        if t not in vistas:
            vistas.add(t)
            limpias.append(t)
    j = 0
    while len(limpias) < 5:
        cand = ABSURDOS[j % len(ABSURDOS)]
        if cand not in vistas:
            limpias.append(cand)
            vistas.add(cand)
        j += 1
    rng.shuffle(limpias)
    return limpias, limpias.index(correcta)
