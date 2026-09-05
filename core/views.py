import random

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string

from .forms import AlumnoForm
from .models import CURSOS, COLORES, ICONOS, NIVELES, Ejercicio, Intento, Perfil, Progreso

NOMBRE_CURSO = dict(CURSOS)
NOMBRE_NIVEL = dict(NIVELES)


# --------------------------------------------------------------------- utilidades
def _perfil(user):
    try:
        return user.perfil
    except Perfil.DoesNotExist:
        return Perfil.objects.create(usuario=user, rol=Perfil.ALUMNO, grado=5)


def _es_profesor(user):
    return user.is_authenticated and (_perfil(user).es_profesor or user.is_superuser)


@login_required
def inicio(request):
    if _es_profesor(request.user):
        return redirect("panel_profesor")
    return redirect("panel_alumno")


# --------------------------------------------------------------------- PWA
def service_worker(request):
    contenido = render_to_string("core/sw.js", request=request)
    respuesta = HttpResponse(contenido, content_type="application/javascript; charset=utf-8")
    respuesta["Cache-Control"] = "no-cache"
    return respuesta


def offline(request):
    return render(request, "core/offline.html")


# --------------------------------------------------------------------- alumno
@login_required
def panel_alumno(request):
    perfil = _perfil(request.user)
    if perfil.es_profesor:
        return redirect("panel_profesor")
    tarjetas = []
    for clave, nombre in CURSOS:
        prog, _ = Progreso.objects.get_or_create(alumno=request.user, curso=clave)
        tarjetas.append({
            "clave": clave, "nombre": nombre, "color": COLORES[clave], "icono": ICONOS[clave],
            "progreso": prog,
            "disponibles": Ejercicio.objects.filter(curso=clave, grado=perfil.grado,
                                                    dificultad=prog.dificultad).count(),
        })
    total = Intento.objects.filter(alumno=request.user).count()
    aciertos = Intento.objects.filter(alumno=request.user, correcto=True).count()
    return render(request, "core/panel_alumno.html", {
        "tarjetas": tarjetas, "perfil": perfil, "total": total, "aciertos": aciertos,
        "porcentaje": round(100 * aciertos / total) if total else 0,
        "meta": settings.ACIERTOS_PARA_SUBIR,
    })


def _elegir_ejercicio(user, perfil, prog, mes=None):
    base = Ejercicio.objects.filter(curso=prog.curso, grado=perfil.grado,
                                    dificultad=prog.dificultad)
    if mes:
        base = base.filter(mes_num=mes)
    resueltos = Intento.objects.filter(alumno=user, correcto=True,
                                       ejercicio__curso=prog.curso,
                                       ejercicio__dificultad=prog.dificultad
                                       ).values_list("ejercicio_id", flat=True)
    pendientes = base.exclude(id__in=list(resueltos))
    consulta = pendientes if pendientes.exists() else base
    ids = list(consulta.values_list("id", flat=True))
    if not ids:
        return None
    return Ejercicio.objects.get(id=random.choice(ids))


@login_required
def practicar(request, curso):
    perfil = _perfil(request.user)
    if perfil.es_profesor:
        messages.info(request, "La práctica está disponible para las cuentas de alumno.")
        return redirect("panel_profesor")
    if curso not in NOMBRE_CURSO:
        raise Http404("Curso no encontrado")
    prog, _ = Progreso.objects.get_or_create(alumno=request.user, curso=curso)
    mes = request.GET.get("mes") or request.POST.get("mes") or ""
    mes_num = int(mes) if mes.isdigit() else None
    contexto = {
        "curso": curso, "nombre_curso": NOMBRE_CURSO[curso], "color": COLORES[curso],
        "icono": ICONOS[curso], "progreso": prog, "meta": settings.ACIERTOS_PARA_SUBIR,
        "meses": Ejercicio.objects.filter(curso=curso, grado=perfil.grado)
                 .values_list("mes_num", "mes").distinct().order_by("mes_num"),
        "mes_sel": mes_num or "",
    }

    if request.method == "POST":
        ejercicio = get_object_or_404(Ejercicio, id=request.POST.get("ejercicio_id"))
        elegida = int(request.POST.get("alternativa", -1))
        correcto = elegida == ejercicio.correcta
        Intento.objects.create(alumno=request.user, ejercicio=ejercicio, curso=curso,
                               dificultad=ejercicio.dificultad, elegida=elegida,
                               correcto=correcto)
        prog.resueltos += 1
        subio = False
        if correcto:
            prog.aciertos += 1
            prog.racha += 1
            prog.mejor_racha = max(prog.mejor_racha, prog.racha)
            if prog.racha >= settings.ACIERTOS_PARA_SUBIR and prog.dificultad < 5:
                prog.dificultad += 1
                prog.racha = 0
                subio = True
        else:
            prog.racha = 0
        prog.save()
        contexto.update({
            "ejercicio": ejercicio, "resultado": True, "correcto": correcto,
            "elegida": elegida, "subio": subio,
            "nivel_nuevo": NOMBRE_NIVEL[prog.dificultad],
        })
        return render(request, "core/practicar.html", contexto)

    ejercicio = _elegir_ejercicio(request.user, perfil, prog, mes_num)
    if ejercicio is None:
        messages.warning(request, "No hay ejercicios para ese filtro. Se muestran todos los meses.")
        ejercicio = _elegir_ejercicio(request.user, perfil, prog, None)
    contexto["ejercicio"] = ejercicio
    contexto["opciones"] = list(enumerate(ejercicio.alternativas)) if ejercicio else []
    return render(request, "core/practicar.html", contexto)


@login_required
def historial(request):
    intentos = Intento.objects.filter(alumno=request.user).select_related("ejercicio")
    pag = Paginator(intentos, 25).get_page(request.GET.get("pagina"))
    return render(request, "core/historial.html", {"pagina": pag})


# --------------------------------------------------------------------- profesor
@login_required
def panel_profesor(request):
    if not _es_profesor(request.user):
        return redirect("panel_alumno")
    alumnos = User.objects.filter(perfil__rol=Perfil.ALUMNO).select_related("perfil").order_by("first_name", "username")
    filas = []
    for a in alumnos:
        progresos = {p.curso: p for p in a.progresos.all()}
        total = sum(p.resueltos for p in progresos.values())
        aciertos = sum(p.aciertos for p in progresos.values())
        filas.append({
            "alumno": a, "grado": a.perfil.grado,
            "cursos": [(c, NOMBRE_CURSO[c], progresos.get(c)) for c, _ in CURSOS],
            "total": total, "aciertos": aciertos,
            "porcentaje": round(100 * aciertos / total) if total else 0,
        })
    resumen = {
        "alumnos": alumnos.count(),
        "ejercicios": Ejercicio.objects.count(),
        "intentos": Intento.objects.count(),
        "aciertos": Intento.objects.filter(correcto=True).count(),
    }
    resumen["porcentaje"] = round(100 * resumen["aciertos"] / resumen["intentos"]) if resumen["intentos"] else 0
    return render(request, "core/panel_profesor.html", {"filas": filas, "resumen": resumen})


@login_required
def detalle_alumno(request, alumno_id):
    if not _es_profesor(request.user):
        return redirect("panel_alumno")
    alumno = get_object_or_404(User, id=alumno_id)
    progresos = list(alumno.progresos.all())
    for p in progresos:
        p.nombre = NOMBRE_CURSO[p.curso]
        p.color = COLORES[p.curso]
    intentos = Intento.objects.filter(alumno=alumno).select_related("ejercicio")
    pag = Paginator(intentos, 25).get_page(request.GET.get("pagina"))
    por_subtema = (Intento.objects.filter(alumno=alumno)
                   .values("ejercicio__subtema")
                   .annotate(total=Count("id"), ok=Count("id", filter=Q(correcto=True)))
                   .order_by("-total")[:12])
    for s in por_subtema:
        s["pct"] = round(100 * s["ok"] / s["total"]) if s["total"] else 0
    return render(request, "core/detalle_alumno.html", {
        "alumno": alumno, "progresos": progresos, "pagina": pag, "por_subtema": por_subtema,
    })


@login_required
def crear_alumno(request):
    if not _es_profesor(request.user):
        return redirect("panel_alumno")
    if request.method == "POST":
        form = AlumnoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Alumno creado correctamente.")
            return redirect("panel_profesor")
    else:
        form = AlumnoForm()
    return render(request, "core/crear_alumno.html", {"form": form})


@login_required
def banco(request):
    if not _es_profesor(request.user):
        return redirect("panel_alumno")
    qs = Ejercicio.objects.all()
    f = {k: request.GET.get(k, "") for k in ("curso", "grado", "mes", "dificultad", "q")}
    if f["curso"]:
        qs = qs.filter(curso=f["curso"])
    if f["grado"]:
        qs = qs.filter(grado=f["grado"])
    if f["mes"]:
        qs = qs.filter(mes_num=f["mes"])
    if f["dificultad"]:
        qs = qs.filter(dificultad=f["dificultad"])
    if f["q"]:
        qs = qs.filter(Q(enunciado__icontains=f["q"]) | Q(codigo__icontains=f["q"]) |
                       Q(subtema__icontains=f["q"]))
    pag = Paginator(qs, 25).get_page(request.GET.get("pagina"))
    return render(request, "core/banco.html", {
        "pagina": pag, "f": f, "total": qs.count(),
        "cursos": CURSOS, "niveles": NIVELES,
        "meses": Ejercicio.objects.values_list("mes_num", "mes").distinct().order_by("mes_num"),
        "grados": Ejercicio.objects.values_list("grado", flat=True).distinct().order_by("grado"),
    })
