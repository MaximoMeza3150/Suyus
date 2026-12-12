"""Cálculo del avance por tema y dibujo del gráfico de araña (radial).

Cada eje del gráfico es uno de los temas del año (la unidad de cada mes del
sílabus) y su valor es el porcentaje de aciertos en ese tema.
"""
import math
import textwrap
from html import escape

from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.utils.safestring import mark_safe

from .models import COLORES, CURSOS, Ejercicio, Intento, Perfil

NOMBRE_CURSO = dict(CURSOS)

# Por debajo de este porcentaje un tema se considera "para reforzar".
UMBRAL_DEBIL = 60
# Un tema con menos intentos que esto se muestra como "sin datos suficientes".
MIN_INTENTOS = 3
# Desde este porcentaje un tema se considera "fuerte".
UMBRAL_FUERTE = 80

COLOR_AULA = "#5a6b85"
COLOR_DEBIL = "#b3271e"


# --------------------------------------------------------------------- datos
def companeros_de(alumno):
    """Alumnos de la misma aula (colegio, grado y sección), incluido el propio alumno."""
    p = alumno.perfil
    return User.objects.filter(perfil__rol=Perfil.ALUMNO, perfil__grado=p.grado,
                               perfil__seccion=p.seccion, perfil__colegio_id=p.colegio_id)


def temas_de(curso, grado):
    """Lista ordenada de temas (mes_num, mes, unidad) de un curso y grado."""
    vistos = {}
    for mes_num, mes, unidad in (Ejercicio.objects.filter(curso=curso, grado=grado)
                                 .values_list("mes_num", "mes", "unidad")
                                 .order_by("mes_num")):
        vistos.setdefault(mes_num, (mes_num, mes, unidad))
    return list(vistos.values())


def _porcentajes(intentos, curso, grado):
    """{mes_num: (total, correctos)} de los intentos dados en un curso y grado."""
    filas = (intentos.filter(ejercicio__curso=curso, ejercicio__grado=grado)
             .values("ejercicio__mes_num")
             .annotate(total=Count("id"), ok=Count("id", filter=Q(correcto=True))))
    return {f["ejercicio__mes_num"]: (f["total"], f["ok"]) for f in filas}


def avance_por_tema(alumnos, curso, grado):
    """Avance de uno o varios alumnos (lista o queryset de User) por tema.

    Devuelve una lista de diccionarios, uno por tema, con: mes_num, mes, tema,
    total, ok, pct (None si hay menos de MIN_INTENTOS intentos) y estado
    ("debil", "fuerte", "normal" o "sin_datos").
    """
    if hasattr(alumnos, "pk"):
        alumnos = [alumnos]
    intentos = Intento.objects.filter(alumno__in=alumnos)
    datos = _porcentajes(intentos, curso, grado)
    resultado = []
    for mes_num, mes, unidad in temas_de(curso, grado):
        total, ok = datos.get(mes_num, (0, 0))
        pct = round(100 * ok / total) if total >= MIN_INTENTOS else None
        if pct is None:
            estado = "sin_datos"
        elif pct < UMBRAL_DEBIL:
            estado = "debil"
        elif pct >= UMBRAL_FUERTE:
            estado = "fuerte"
        else:
            estado = "normal"
        resultado.append({"mes_num": mes_num, "mes": mes, "tema": unidad, "total": total,
                          "ok": ok, "pct": pct, "estado": estado})
    return resultado


def combinar(alumno, aula):
    """Une el avance del alumno con el del aula, tema por tema."""
    filas = []
    for a, b in zip(alumno, aula):
        fila = dict(a)
        fila["aula"] = b["pct"]
        fila["diferencia"] = (a["pct"] - b["pct"]) if a["pct"] is not None and b["pct"] is not None else None
        filas.append(fila)
    return filas


def mapa_de_temas(alumno, grado, companeros=None):
    """Datos y gráficos de las tres materias para un alumno.

    Si se pasan los compañeros (su aula), se incluye el promedio del aula como
    segunda serie del gráfico.
    """
    materias = []
    for clave, nombre in CURSOS:
        propio = avance_por_tema(alumno, clave, grado)
        aula = avance_por_tema(companeros, clave, grado) if companeros is not None else None
        filas = combinar(propio, aula) if aula else propio
        series = []
        if aula:
            series.append({"valores": [t["pct"] for t in aula], "color": COLOR_AULA,
                           "punteada": True, "principal": False})
        series.append({"valores": [t["pct"] for t in propio], "color": COLORES[clave],
                       "principal": True})
        etiquetas = [t["tema"] for t in propio]
        materias.append({
            "clave": clave, "nombre": nombre, "color": COLORES[clave], "temas": filas,
            "debiles": sorted((t for t in filas if t["estado"] == "debil"), key=lambda t: t["pct"]),
            "fuertes": sorted((t for t in filas if t["estado"] == "fuerte"), key=lambda t: -t["pct"]),
            "sin_datos": [t for t in filas if t["estado"] == "sin_datos"],
            "series": series, "etiquetas": etiquetas,
            "grafico": radar_svg(etiquetas, series, meses=[t["mes"] for t in propio]),
        })
    return materias


# --------------------------------------------------------------------- gráfico SVG
def _envolver(texto, ancho=18):
    lineas = textwrap.wrap(texto, ancho) or [texto]
    if len(lineas) > 2:
        lineas = [lineas[0], textwrap.shorten(" ".join(lineas[1:]), ancho, placeholder="…")]
    return lineas


def radar_svg(etiquetas, series, tamano=420, fuente=12, ancho_etiqueta=18, meses=None):
    """Devuelve un <svg> con el gráfico de araña.

    series: lista de {"valores": [pct o None], "color": "#hex", "punteada": bool,
    "principal": bool}. La serie principal muestra puntos y el porcentaje junto a
    cada etiqueta; los valores None se dibujan como "sin datos".
    """
    n = len(etiquetas)
    if n < 3:
        return mark_safe('<p class="apunte">Todavía no hay temas suficientes para el gráfico.</p>')
    padx, pady = 150 * fuente / 12, 62 * fuente / 12
    r = tamano / 2 - 10
    cx, cy = tamano / 2 + padx, tamano / 2 + pady
    ancho, alto = tamano + 2 * padx, tamano + 2 * pady

    def punto(i, v):
        ang = 2 * math.pi * i / n
        return cx + r * v / 100 * math.sin(ang), cy - r * v / 100 * math.cos(ang)

    def poligono(v):
        return " ".join("%.1f,%.1f" % punto(i, v) for i in range(n))

    principal = next((s for s in series if s.get("principal")), None)
    s = ['<svg class="radar" viewBox="0 0 %d %d" role="img" aria-label="Gráfico de araña por tema" '
         'xmlns="http://www.w3.org/2000/svg" font-family="system-ui,Segoe UI,Arial,sans-serif">'
         % (ancho, alto)]
    s.append('<polygon points="%s" fill="#fdeceb"/>' % poligono(UMBRAL_DEBIL))
    for k in (20, 40, 60, 80, 100):
        if k == UMBRAL_DEBIL:
            s.append('<polygon points="%s" fill="none" stroke="#e7a29c" stroke-width="1.6" '
                     'stroke-dasharray="5 4"/>' % poligono(k))
        else:
            s.append('<polygon points="%s" fill="none" stroke="#c9d5e8"/>' % poligono(k))
        s.append('<text x="%.1f" y="%.1f" font-size="%d" fill="#8a9ab3">%d%%</text>'
                 % (cx + 4, cy - r * k / 100 + 12, fuente - 2, k))
    for i, etiqueta in enumerate(etiquetas):
        x, y = punto(i, 100)
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#dde5f3"/>' % (cx, cy, x, y))
        lx, ly = punto(i, 116)
        anc = "middle" if abs(lx - cx) < 20 else ("start" if lx > cx else "end")
        valor = principal["valores"][i] if principal else None
        lineas = _envolver(etiqueta, ancho_etiqueta)
        y0 = ly + 4 - (len(lineas) - 1) * (fuente + 1) / 2
        if abs(lx - cx) < 20 and ly < cy:
            y0 = ly + 4 - (len(lineas)) * (fuente + 1)
        color = "#16233a" if valor is not None else "#9aa8bd"
        s.append('<text x="%.1f" y="%.1f" font-size="%d" text-anchor="%s" fill="%s" font-weight="600">'
                 '<title>%s</title>' % (lx, y0, fuente, anc, color, escape(etiqueta)))
        for j, linea in enumerate(lineas):
            s.append('<tspan x="%.1f" dy="%d">%s</tspan>' % (lx, 0 if j == 0 else fuente + 1, escape(linea)))
        s.append("</text>")
        yv = y0 + len(lineas) * (fuente + 1)
        if principal:
            mes = ("%s · " % meses[i].lower()) if meses else ""
            if valor is None:
                s.append('<text x="%.1f" y="%.1f" font-size="%d" text-anchor="%s" fill="#9aa8bd" '
                         'font-style="italic">%ssin datos</text>' % (lx, yv, fuente - 1, anc, escape(mes)))
            else:
                s.append('<text x="%.1f" y="%.1f" font-size="%d" text-anchor="%s">'
                         '<tspan fill="#8a9ab3" font-style="italic">%s</tspan>'
                         '<tspan fill="%s" font-family="Consolas,DejaVu Sans Mono,monospace">%d%%</tspan></text>'
                         % (lx, yv, fuente - 1, anc, escape(mes),
                            COLOR_DEBIL if valor < UMBRAL_DEBIL else "#5a6b85", valor))
    for serie in series:
        pts = [punto(i, v) for i, v in enumerate(serie["valores"]) if v is not None]
        if len(pts) >= 2:
            relleno = serie["color"] if serie.get("principal") else "none"
            s.append('<polygon points="%s" fill="%s" fill-opacity="0.18" stroke="%s" stroke-width="2.5"%s/>'
                     % (" ".join("%.1f,%.1f" % p for p in pts), relleno, serie["color"],
                        ' stroke-dasharray="6 4"' if serie.get("punteada") else ""))
        if serie.get("principal"):
            for (x, y), v in zip(pts, [v for v in serie["valores"] if v is not None]):
                s.append('<circle cx="%.1f" cy="%.1f" r="4.5" fill="%s" stroke="#fff" stroke-width="1.5"/>'
                         % (x, y, COLOR_DEBIL if v < UMBRAL_DEBIL else serie["color"]))
    s.append("</svg>")
    return mark_safe("".join(s))
