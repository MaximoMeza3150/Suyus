"""Mapa de prerrequisitos entre temas (borrador aprobado el 2026-12-12).

Cada tema se identifica por "MAT-MM": materia (ARI, ALG, GEO) y número de mes
del sílabus. Para cada grado, PRERREQUISITOS[grado][tema] es la lista de temas
(máximo 2, siempre de meses anteriores) que el alumno debería dominar antes.
La versión editable para docentes está en el Excel "mapa-prerrequisitos".
"""

MATERIA = {"ARI": "Aritmetica", "ALG": "Algebra", "GEO": "Geometria"}
CODIGO = {v: k for k, v in MATERIA.items()}

PRERREQUISITOS = {
    5: {
        "ARI-03": [],
        "ARI-04": ["ARI-03"],
        "ARI-05": ["ARI-04"],
        "ARI-06": ["ARI-05"],
        "ARI-07": ["ARI-05"],
        "ARI-08": ["ARI-07", "ARI-06"],
        "ARI-09": ["ARI-08"],
        "ARI-10": ["ARI-09", "ARI-04"],
        "ARI-11": ["ARI-10", "ARI-05"],
        "ARI-12": ["ARI-11"],
        "ALG-03": ["ARI-04"],
        "ALG-04": ["ALG-03"],
        "ALG-05": ["ARI-04"],
        "ALG-06": ["ALG-04"],
        "ALG-07": ["ARI-04"],
        "ALG-08": ["ALG-07"],
        "ALG-09": ["ALG-05", "ALG-08"],
        "ALG-10": ["ALG-09"],
        "ALG-11": ["ALG-10"],
        "ALG-12": ["ALG-11", "ALG-05"],
        "GEO-03": [],
        "GEO-04": ["GEO-03"],
        "GEO-05": ["GEO-04"],
        "GEO-06": ["GEO-04"],
        "GEO-07": ["GEO-06", "GEO-05"],
        "GEO-08": ["GEO-06", "GEO-05"],
        "GEO-09": ["GEO-06"],
        "GEO-10": ["GEO-04"],
        "GEO-11": ["GEO-07", "GEO-08"],
        "GEO-12": ["ARI-10"],
    },
    6: {
        "ARI-03": [],
        "ARI-04": ["ARI-03"],
        "ARI-05": ["ARI-04"],
        "ARI-06": ["ARI-05"],
        "ARI-07": ["ARI-06"],
        "ARI-08": ["ARI-07"],
        "ARI-09": ["ARI-08"],
        "ARI-10": ["ARI-09"],
        "ARI-11": ["ARI-10", "ARI-05"],
        "ARI-12": ["ARI-06"],
        "ALG-03": ["ARI-05"],
        "ALG-04": ["ALG-03"],
        "ALG-05": ["ARI-05"],
        "ALG-06": ["ALG-04"],
        "ALG-07": ["ARI-05"],
        "ALG-08": ["ALG-07"],
        "ALG-09": ["ALG-05", "ALG-08"],
        "ALG-10": ["ALG-09"],
        "ALG-11": ["ALG-10"],
        "ALG-12": ["ALG-11", "ALG-05"],
        "GEO-03": [],
        "GEO-04": ["GEO-03"],
        "GEO-05": ["GEO-04"],
        "GEO-06": ["GEO-04"],
        "GEO-07": ["GEO-06", "GEO-05"],
        "GEO-08": ["GEO-06", "GEO-05"],
        "GEO-09": ["GEO-06"],
        "GEO-10": ["GEO-04"],
        "GEO-11": ["GEO-07", "GEO-08"],
        "GEO-12": ["ARI-10"],
    },
}
