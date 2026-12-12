"""Mapa de temas (gráfico de araña), avance del aula y reportes en línea y en PDF."""
from collections import defaultdict

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.text import slugify

from . import pdf
from .dominio import UMBRAL_DOMINA, dominio_aula, dominios, materias_con_dominio
from .models import COLORES, CURSOS, NIVELES, Intento, Perfil
from .temas import (COLOR_AULA, MIN_INTENTOS, UMBRAL_DEBIL, avance_por_tema, companeros_de,
                    mapa_de_temas, radar_svg, temas_de)
from .views import _alumnos_visibles, _alumno_visible_o_404, _gestiona_personas, _perfil

NOMBRE_NIVEL = dict(NIVELES)

# Un tema es prioritario para toda el aula si el aula está bajo el umbral o si al menos
# esta proporción de los alumnos (con datos en ese tema) está bajo el umbral.
PROPORCION_PRIORITARIA = 0.5
MAX_PRIORITARIOS = 5


# --------------------------------------------------------------------- utilidades
def nombre_aula(grado, seccion):
    return "%sto grado%s" % (grado, (" · sección %s" % seccion) if seccion else "")


def resumen_materias(alumno, companeros):
    """Nivel, resueltos y % de aciertos por materia, con el promedio del aula."""
    progresos = {p.curso: p for p in alumno.progresos.all()}
    aula = (Intento.objects.filter(alumno__in=companeros).values("curso")
            .annotate(total=Count("id"), ok=Count("id", filter=Q(correcto=True))))
    aula = {a["curso"]: round(100 * a["ok"] / a["total"]) if a["total"] else None for a in aula}
    filas = []
    for clave, nombre in CURSOS:
        p = progresos.get(clave)
        filas.append({
            "clave": clave, "nombre": nombre, "color": COLORES[clave],
            "nivel": p.dificultad if p else 1,
            "nombre_nivel": NOMBRE_NIVEL[p.dificultad if p else 1],
            "resueltos": p.resueltos if p else 0,
            "pct": p.porcentaje if p and p.resueltos else None,
            "aula": aula.get(clave),
        })
    return filas


def _datos_reporte_alumno(alumno):
    companeros = companeros_de(alumno)
    return {
        "alumno": alumno,
        "nombre": alumno.get_full_name() or alumno.username,
        "aula": nombre_aula(alumno.perfil.grado, alumno.perfil.seccion),
        "profesor": alumno.perfil.profesor,
        "materias": mapa_de_temas(alumno, alumno.perfil.grado, companeros),
        "resumen": resumen_materias(alumno, companeros),
        "fecha": timezone.localdate(),
        "umbral": UMBRAL_DEBIL,
        "min_intentos": MIN_INTENTOS,
    }


# --------------------------------------------------------------------- alumno
@login_required
def mis_temas(request):
    perfil = _perfil(request.user)
    if perfil.rol != Perfil.ALUMNO:
        return redirect("inicio")
    doms = dominios(request.user, perfil.grado)
    aula = dominio_aula(companeros_de(request.user), perfil.grado)
    return render(request, "core/mis_temas.html", {
        "materias": materias_con_dominio(doms, aula), "perfil": perfil, "umbral": UMBRAL_DEBIL,
        "min_intentos": MIN_INTENTOS, "umbral_domina": UMBRAL_DOMINA,
    })


# --------------------------------------------------------------------- reportes del alumno
@login_required
def reporte_alumno(request, alumno_id):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    alumno = _alumno_visible_o_404(request, alumno_id)
    return render(request, "core/reporte_alumno.html", _datos_reporte_alumno(alumno))


@login_required
def reporte_alumno_pdf(request, alumno_id):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    alumno = _alumno_visible_o_404(request, alumno_id)
    datos = _datos_reporte_alumno(alumno)
    contenido = pdf.reporte_alumno(datos, _encabezado(request))
    nombre = "reporte-%s-%s.pdf" % (slugify(datos["nombre"]) or alumno.username, datos["fecha"].isoformat())
    return _respuesta_pdf(contenido, nombre)


# --------------------------------------------------------------------- aula
def _aulas_visibles(user):
    """Aulas (colegio, grado, sección) de los alumnos que el usuario puede ver."""
    aulas = {}
    for a in _alumnos_visibles(user):
        p = a.perfil
        if not p.grado:
            continue
        clave = "%s-%s-%s" % (p.colegio_id or 0, p.grado, p.seccion or "_")
        aulas.setdefault(clave, {"clave": clave, "grado": p.grado, "seccion": p.seccion,
                                 "colegio": p.colegio, "alumnos": []})["alumnos"].append(a)
    return sorted(aulas.values(), key=lambda x: (str(x["colegio"] or ""), x["grado"], x["seccion"]))


def _avance_individual(alumnos, grado):
    """{alumno_id: {curso: {mes_num: (total, ok)}}} con una sola consulta."""
    datos = defaultdict(lambda: defaultdict(dict))
    filas = (Intento.objects.filter(alumno__in=alumnos, ejercicio__grado=grado)
             .values("alumno_id", "ejercicio__curso", "ejercicio__mes_num")
             .annotate(total=Count("id"), ok=Count("id", filter=Q(correcto=True))))
    for f in filas:
        datos[f["alumno_id"]][f["ejercicio__curso"]][f["ejercicio__mes_num"]] = (f["total"], f["ok"])
    return datos


def _datos_aula(aula):
    alumnos, grado = aula["alumnos"], aula["grado"]
    materias = []
    for clave, nombre in CURSOS:
        temas = avance_por_tema(alumnos, clave, grado)
        materias.append({
            "clave": clave, "nombre": nombre, "color": COLORES[clave], "temas": temas,
            "debiles": sorted((t for t in temas if t["estado"] == "debil"), key=lambda t: t["pct"]),
            "grafico": radar_svg([t["tema"] for t in temas],
                                 [{"valores": [t["pct"] for t in temas], "color": COLORES[clave],
                                   "principal": True}], meses=[t["mes"] for t in temas]),
            "etiquetas": [t["tema"] for t in temas],
            "series": [{"valores": [t["pct"] for t in temas], "color": COLORES[clave], "principal": True}],
        })
    todos = [dict(t, materia=m["nombre"], color=m["color"], curso=m["clave"]) for m in materias for t in m["temas"]
             if t["pct"] is not None]
    dificiles = sorted(todos, key=lambda t: t["pct"])[:6]

    # Temas débiles de cada alumno
    individual = _avance_individual(alumnos, grado)
    nombres_tema = {(clave, mes): unidad for clave, _ in CURSOS for mes, _m, unidad in temas_de(clave, grado)}
    filas_alumnos = []
    for a in alumnos:
        debiles, total, ok = [], 0, 0
        for clave, _ in CURSOS:
            for mes, (t, k) in sorted(individual[a.id][clave].items()):
                total, ok = total + t, ok + k
                if t >= MIN_INTENTOS and 100 * k / t < UMBRAL_DEBIL:
                    debiles.append(nombres_tema.get((clave, mes), "Mes %s" % mes))
        progresos = {p.curso: p for p in a.progresos.all()}
        filas_alumnos.append({
            "alumno": a, "debiles": debiles, "total": total,
            "pct": round(100 * ok / total) if total else None,
            "niveles": [progresos[c].dificultad if c in progresos else 1 for c, _ in CURSOS],
        })
    apoyo = sorted((f for f in filas_alumnos if len(f["debiles"]) >= 3), key=lambda f: -len(f["debiles"]))

    # Temas prioritarios para reforzar con toda el aula
    prioritarios = []
    for t in todos:
        con_datos = con_dificultad = 0
        for a in alumnos:
            tot, k = individual[a.id][t["curso"]].get(t["mes_num"], (0, 0))
            if tot >= MIN_INTENTOS:
                con_datos += 1
                con_dificultad += 100 * k / tot < UMBRAL_DEBIL
        proporcion = con_dificultad / con_datos if con_datos else 0
        if t["pct"] < UMBRAL_DEBIL or proporcion >= PROPORCION_PRIORITARIA:
            prioritarios.append(dict(t, con_datos=con_datos, con_dificultad=con_dificultad,
                                     proporcion=round(100 * proporcion)))
    prioritarios.sort(key=lambda t: (-t["proporcion"], t["pct"]))
    prioritarios = prioritarios[:MAX_PRIORITARIOS]
    for i, t in enumerate(prioritarios, start=1):
        t["orden"] = i

    intentos = Intento.objects.filter(alumno__in=alumnos, ejercicio__grado=grado)
    total = intentos.count()
    ok = intentos.filter(correcto=True).count()
    return {
        "aula": aula, "nombre_aula": nombre_aula(grado, aula["seccion"]),
        "materias": materias, "dificiles": dificiles, "apoyo": apoyo, "prioritarios": prioritarios,
        "proporcion_prioritaria": round(100 * PROPORCION_PRIORITARIA),
        "filas_alumnos": filas_alumnos,
        "resumen": {"alumnos": len(alumnos), "respuestas": total,
                    "pct": round(100 * ok / total) if total else None,
                    "debiles": sum(1 for t in todos if t["pct"] < UMBRAL_DEBIL)},
        "fecha": timezone.localdate(), "umbral": UMBRAL_DEBIL, "min_intentos": MIN_INTENTOS,
    }


def _aula_elegida(request):
    aulas = _aulas_visibles(request.user)
    clave = request.GET.get("aula")
    elegida = next((a for a in aulas if a["clave"] == clave), aulas[0] if aulas else None)
    return aulas, elegida


@login_required
def avance_aula(request):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    aulas, aula = _aula_elegida(request)
    contexto = {"aulas": aulas, "aula_sel": aula}
    if aula:
        contexto.update(_datos_aula(aula))
    return render(request, "core/avance_aula.html", contexto)


@login_required
def reporte_aula(request):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    aulas, aula = _aula_elegida(request)
    if not aula:
        return redirect("avance_aula")
    return render(request, "core/reporte_aula.html", _datos_aula(aula))


@login_required
def reporte_aula_pdf(request):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    aulas, aula = _aula_elegida(request)
    if not aula:
        return redirect("avance_aula")
    datos = _datos_aula(aula)
    contenido = pdf.reporte_aula(datos, _encabezado(request))
    nombre = "reporte-aula-%s-%s-%s.pdf" % (aula["grado"], aula["seccion"] or "sin-seccion",
                                           datos["fecha"].isoformat())
    return _respuesta_pdf(contenido, nombre)


# --------------------------------------------------------------------- PDF
def _encabezado(request):
    from .context_processors import datos_usuario
    d = datos_usuario(request)
    return "%s · %s" % (d["colegio"], d["ugel"])


def _respuesta_pdf(contenido, nombre):
    respuesta = HttpResponse(contenido, content_type="application/pdf")
    respuesta["Content-Disposition"] = 'attachment; filename="%s"' % nombre
    return respuesta


__all__ = ["mis_temas", "reporte_alumno", "reporte_alumno_pdf", "avance_aula", "reporte_aula",
           "reporte_aula_pdf", "companeros_de", "COLOR_AULA"]
