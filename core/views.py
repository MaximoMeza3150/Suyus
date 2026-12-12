import random

from django import forms as django_forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.core.exceptions import NON_FIELD_ERRORS
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string

from .forms import AlumnoForm, ColegioForm, EditarAlumnoForm, EditarProfesorForm, ProfesorForm
from .dominio import (UMBRAL_CAMINO, UMBRAL_DOMINA, causas_raiz, dominios, sugerencia_principal,
                      sugerencias)
from .temas import MIN_INTENTOS, UMBRAL_DEBIL, companeros_de, mapa_de_temas
from .models import (CURSOS, COLORES, ICONOS, MENSAJES_APOYO, NIVELES,
                     RACHA_MINIMA_PARA_ANIMO, Colegio, Ejercicio, Intento, Perfil, Progreso)

NOMBRE_CURSO = dict(CURSOS)
NOMBRE_NIVEL = dict(NIVELES)

# Al practicar sin elegir mes, proporción de ejercicios que salen del tema sugerido
# (el resto sale de cualquier tema, para repasar lo que ya se domina).
PROPORCION_SUGERIDO = 0.7


# --------------------------------------------------------------------- utilidades
def _perfil(user):
    try:
        return user.perfil
    except Perfil.DoesNotExist:
        return Perfil.objects.create(usuario=user, rol=Perfil.ALUMNO, grado=5)


def _rol(user):
    if not user.is_authenticated:
        return None
    return _perfil(user).rol


def _es_profesor(user):
    return _rol(user) == Perfil.PROFESOR


def _es_director(user):
    return _rol(user) == Perfil.DIRECTOR


def _es_admin(user):
    return bool(getattr(user, "is_superuser", False)) or _rol(user) == Perfil.ADMIN


def _gestiona_personas(user):
    """Profesor, director o administrador: puede entrar al panel de gestión de alumnos."""
    return _es_profesor(user) or _es_director(user) or _es_admin(user)


# --------------------------------------------------------------------- acceso
class LoginColegioForm(AuthenticationForm):
    """Impide el ingreso si el colegio del usuario está deshabilitado."""

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        perfil = getattr(user, "perfil", None)
        colegio = perfil.colegio if perfil else None
        if colegio and not colegio.activo:
            raise django_forms.ValidationError(
                "Tu colegio se encuentra deshabilitado temporalmente por el administrador.",
                code="colegio_inactivo",
            )


class LoginColegioView(auth_views.LoginView):
    template_name = "core/login.html"
    redirect_authenticated_user = True
    authentication_form = LoginColegioForm

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        form = kwargs.get("form") or contexto.get("form")
        contexto["colegio_inactivo"] = bool(
            form and form.has_error(NON_FIELD_ERRORS, code="colegio_inactivo"))
        return contexto


@login_required
def inicio(request):
    if _es_admin(request.user):
        return redirect("panel_colegios")
    if _gestiona_personas(request.user):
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
    if perfil.rol != Perfil.ALUMNO:
        return redirect("inicio")
    tarjetas = []
    sugs = sugerencias(dominios(request.user, perfil.grado), perfil.grado)
    for clave, nombre in CURSOS:
        prog, _ = Progreso.objects.get_or_create(alumno=request.user, curso=clave)
        tarjetas.append({
            "clave": clave, "nombre": nombre, "color": COLORES[clave], "icono": ICONOS[clave],
            "progreso": prog, "sugerido": sugs.get(clave),
            "disponibles": Ejercicio.objects.filter(curso=clave, grado=perfil.grado,
                                                    dificultad=prog.dificultad).count(),
        })
    total = Intento.objects.filter(alumno=request.user).count()
    aciertos = Intento.objects.filter(alumno=request.user, correcto=True).count()
    return render(request, "core/panel_alumno.html", {
        "tarjetas": tarjetas, "perfil": perfil, "total": total, "aciertos": aciertos,
        "porcentaje": round(100 * aciertos / total) if total else 0,
        "meta": settings.ACIERTOS_PARA_SUBIR, "principal": sugerencia_principal(sugs),
        "umbral_camino": UMBRAL_CAMINO, "umbral_domina": UMBRAL_DOMINA,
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
    if perfil.rol != Perfil.ALUMNO:
        messages.info(request, "La práctica está disponible para las cuentas de alumno.")
        return redirect("inicio")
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
        mensaje_apoyo = None
        if correcto:
            prog.aciertos += 1
            prog.racha += 1
            prog.mejor_racha = max(prog.mejor_racha, prog.racha)
            if prog.racha >= settings.ACIERTOS_PARA_SUBIR and prog.dificultad < 5:
                prog.dificultad += 1
                prog.racha = 0
                subio = True
        else:
            if prog.racha >= RACHA_MINIMA_PARA_ANIMO:
                mensaje_apoyo = random.choice(MENSAJES_APOYO)
            prog.racha = 0
        prog.save()
        contexto.update({
            "ejercicio": ejercicio, "resultado": True, "correcto": correcto,
            "elegida": elegida, "subio": subio, "mensaje_apoyo": mensaje_apoyo,
            "nivel_nuevo": NOMBRE_NIVEL[prog.dificultad],
        })
        return render(request, "core/practicar.html", contexto)

    ejercicio = None
    if mes_num is None and random.random() < PROPORCION_SUGERIDO:
        sugerido = sugerencias(dominios(request.user, perfil.grado), perfil.grado).get(curso)
        if sugerido:
            ejercicio = _elegir_ejercicio(request.user, perfil, prog, sugerido["mes_num"])
            if ejercicio is not None:
                contexto["sugerido"] = sugerido
    if ejercicio is None:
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


# --------------------------------------------------------------------- profesor / director / admin
TITULO_PANEL = {
    Perfil.PROFESOR: "Panel del profesor",
    Perfil.DIRECTOR: "Panel de dirección",
    Perfil.ADMIN: "Panel de administración",
}


def _alumnos_visibles(user):
    """Alumnos que el usuario puede ver: el profesor, los suyos; el director, los de su
    colegio; el administrador, todos."""
    alumnos = User.objects.filter(perfil__rol=Perfil.ALUMNO).select_related("perfil", "perfil__colegio")
    if _es_profesor(user):
        alumnos = alumnos.filter(perfil__profesor=user)
    elif _es_director(user):
        alumnos = alumnos.filter(perfil__colegio=user.perfil.colegio)
    return alumnos.order_by("first_name", "username")


@login_required
def panel_profesor(request):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    rol = _rol(request.user)
    alumnos = _alumnos_visibles(request.user)
    filas = []
    for a in alumnos:
        progresos = {p.curso: p for p in a.progresos.all()}
        total = sum(p.resueltos for p in progresos.values())
        aciertos = sum(p.aciertos for p in progresos.values())
        filas.append({
            "alumno": a, "grado": a.perfil.grado, "colegio": a.perfil.colegio,
            "cursos": [(c, NOMBRE_CURSO[c], progresos.get(c)) for c, _ in CURSOS],
            "total": total, "aciertos": aciertos,
            "porcentaje": round(100 * aciertos / total) if total else 0,
        })
    intentos_salon = Intento.objects.filter(alumno__in=alumnos)
    resumen = {
        "alumnos": alumnos.count(),
        "ejercicios": Ejercicio.objects.count(),
        "intentos": intentos_salon.count(),
        "aciertos": intentos_salon.filter(correcto=True).count(),
    }
    resumen["porcentaje"] = round(100 * resumen["aciertos"] / resumen["intentos"]) if resumen["intentos"] else 0
    return render(request, "core/panel_profesor.html", {
        "filas": filas, "resumen": resumen, "titulo_panel": TITULO_PANEL.get(rol, "Panel"),
        "mostrar_colegio": _es_admin(request.user),
    })


def _alumno_visible_o_404(request, alumno_id):
    """Obtiene un alumno verificando que el usuario tenga permiso para gestionarlo:
    el administrador ve a cualquiera, el director a los de su colegio y el
    profesor sólo a los que tiene a su cargo."""
    alumno = get_object_or_404(User, id=alumno_id, perfil__rol=Perfil.ALUMNO)
    if _es_admin(request.user):
        return alumno
    if _es_director(request.user):
        if alumno.perfil.colegio_id != request.user.perfil.colegio_id:
            raise Http404("Alumno no encontrado")
        return alumno
    if alumno.perfil.profesor_id != request.user.id:
        raise Http404("Alumno no encontrado")
    return alumno


def _profesores_para(request):
    """Devuelve el queryset de profesores entre los que se puede elegir al registrar
    o reasignar un alumno, según el rol de quien gestiona (None si es un profesor,
    que siempre se asigna a sí mismo)."""
    if _es_director(request.user):
        return User.objects.filter(perfil__rol=Perfil.PROFESOR,
                                   perfil__colegio=request.user.perfil.colegio).order_by("first_name")
    if _es_admin(request.user):
        return User.objects.filter(perfil__rol=Perfil.PROFESOR).select_related(
            "perfil__colegio").order_by("perfil__colegio__nombre", "first_name")
    return None


@login_required
def detalle_alumno(request, alumno_id):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    alumno = _alumno_visible_o_404(request, alumno_id)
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
    materias = mapa_de_temas(alumno, alumno.perfil.grado, companeros_de(alumno))
    doms = dominios(alumno, alumno.perfil.grado)
    return render(request, "core/detalle_alumno.html", {
        "alumno": alumno, "progresos": progresos, "pagina": pag, "por_subtema": por_subtema,
        "materias": materias, "umbral": UMBRAL_DEBIL, "min_intentos": MIN_INTENTOS,
        "causas": causas_raiz(doms, alumno.perfil.grado),
        "dominio_por_materia": [(nombre, sorted((f for f in doms.values() if f["curso"] == clave),
                                                key=lambda f: f["mes_num"]))
                                for clave, nombre in CURSOS],
        "umbral_domina": UMBRAL_DOMINA,
    })


@login_required
def crear_alumno(request):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    profesores_qs = _profesores_para(request)
    if profesores_qs is not None and not profesores_qs.exists():
        messages.warning(request, "Todavía no hay profesores registrados. Registra uno primero.")
        return redirect("crear_profesor")
    if request.method == "POST":
        form = AlumnoForm(request.POST, profesores_qs=profesores_qs)
        if form.is_valid():
            form.save(profesor=request.user)
            messages.success(request, "Alumno creado correctamente.")
            return redirect("panel_profesor")
    else:
        form = AlumnoForm(profesores_qs=profesores_qs)
    return render(request, "core/crear_alumno.html", {"form": form})


@login_required
def editar_alumno(request, alumno_id):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    alumno = _alumno_visible_o_404(request, alumno_id)
    profesores_qs = _profesores_para(request)
    if request.method == "POST":
        form = EditarAlumnoForm(request.POST, alumno=alumno, profesores_qs=profesores_qs)
        if form.is_valid():
            form.save()
            messages.success(request, "Datos del alumno actualizados.")
            return redirect("detalle_alumno", alumno_id=alumno.id)
    else:
        perfil = alumno.perfil
        form = EditarAlumnoForm(alumno=alumno, profesores_qs=profesores_qs, initial={
            "nombres": alumno.get_full_name() or alumno.username,
            "usuario": alumno.username,
            "grado": perfil.grado,
            "seccion": perfil.seccion,
            "profesor": perfil.profesor_id,
        })
    return render(request, "core/editar_alumno.html", {"form": form, "alumno": alumno})


@login_required
def eliminar_alumno(request, alumno_id):
    if not _gestiona_personas(request.user):
        return redirect("panel_alumno")
    alumno = _alumno_visible_o_404(request, alumno_id)
    if request.method == "POST":
        nombre = alumno.get_full_name() or alumno.username
        alumno.delete()
        messages.success(request, "Se eliminó a %s." % nombre)
        return redirect("panel_profesor")
    return render(request, "core/eliminar_alumno.html", {"alumno": alumno})


@login_required
def banco(request):
    if not _gestiona_personas(request.user):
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


# --------------------------------------------------------------------- profesores (director / admin)
def _profesor_visible_o_404(request, profesor_id):
    """El administrador ve a cualquier profesor o director; el director sólo a los
    profesores de su propio colegio (nunca a otros directores)."""
    profesor = get_object_or_404(User, id=profesor_id, perfil__rol__in=[Perfil.PROFESOR, Perfil.DIRECTOR])
    if _es_admin(request.user):
        return profesor
    if _es_director(request.user) and profesor.perfil.rol == Perfil.PROFESOR \
            and profesor.perfil.colegio_id == request.user.perfil.colegio_id:
        return profesor
    raise Http404("Profesor no encontrado")


@login_required
def panel_profesores(request):
    if not (_es_director(request.user) or _es_admin(request.user)):
        return redirect("panel_alumno")
    profesores = (User.objects.filter(perfil__rol__in=[Perfil.PROFESOR, Perfil.DIRECTOR])
                  .select_related("perfil", "perfil__colegio")
                  .annotate(num_alumnos=Count("alumnos")))
    if _es_director(request.user):
        profesores = profesores.filter(perfil__colegio=request.user.perfil.colegio, perfil__rol=Perfil.PROFESOR)
    profesores = profesores.order_by("perfil__colegio__nombre", "first_name", "username")
    return render(request, "core/panel_profesores.html", {
        "profesores": profesores, "mostrar_colegio": _es_admin(request.user),
    })


@login_required
def crear_profesor(request):
    if not (_es_director(request.user) or _es_admin(request.user)):
        return redirect("panel_alumno")
    colegio_fijo = request.user.perfil.colegio if _es_director(request.user) else None
    colegios_qs = Colegio.objects.all() if colegio_fijo is None else None
    permitir_director = _es_admin(request.user)
    if request.method == "POST":
        form = ProfesorForm(request.POST, colegio_fijo=colegio_fijo, colegios_qs=colegios_qs,
                            permitir_director=permitir_director)
        if form.is_valid():
            form.save()
            messages.success(request, "Cuenta creada correctamente.")
            return redirect("panel_profesores")
    else:
        form = ProfesorForm(colegio_fijo=colegio_fijo, colegios_qs=colegios_qs,
                            permitir_director=permitir_director)
    return render(request, "core/crear_profesor.html", {"form": form})


@login_required
def editar_profesor(request, profesor_id):
    if not (_es_director(request.user) or _es_admin(request.user)):
        return redirect("panel_alumno")
    profesor = _profesor_visible_o_404(request, profesor_id)
    permitir_avanzado = _es_admin(request.user)
    colegios_qs = Colegio.objects.all() if permitir_avanzado else None
    if request.method == "POST":
        form = EditarProfesorForm(request.POST, profesor=profesor, colegios_qs=colegios_qs,
                                  permitir_avanzado=permitir_avanzado)
        if form.is_valid():
            form.save()
            messages.success(request, "Datos actualizados.")
            return redirect("panel_profesores")
    else:
        perfil = profesor.perfil
        form = EditarProfesorForm(profesor=profesor, colegios_qs=colegios_qs,
                                  permitir_avanzado=permitir_avanzado, initial={
                                      "nombres": profesor.get_full_name() or profesor.username,
                                      "usuario": profesor.username,
                                      "rol": perfil.rol,
                                      "colegio": perfil.colegio_id,
                                  })
    return render(request, "core/editar_profesor.html", {"form": form, "profesor": profesor})


@login_required
def eliminar_profesor(request, profesor_id):
    if not (_es_director(request.user) or _es_admin(request.user)):
        return redirect("panel_alumno")
    profesor = _profesor_visible_o_404(request, profesor_id)
    if request.method == "POST":
        nombre = profesor.get_full_name() or profesor.username
        profesor.delete()
        messages.success(request, "Se eliminó a %s." % nombre)
        return redirect("panel_profesores")
    return render(request, "core/eliminar_profesor.html", {"profesor": profesor})


# --------------------------------------------------------------------- colegios (sólo admin)
@login_required
def panel_colegios(request):
    if not _es_admin(request.user):
        return redirect("panel_alumno")
    colegios = Colegio.objects.annotate(
        num_profesores=Count("perfiles", filter=Q(perfiles__rol=Perfil.PROFESOR), distinct=True),
        num_directores=Count("perfiles", filter=Q(perfiles__rol=Perfil.DIRECTOR), distinct=True),
        num_alumnos=Count("perfiles", filter=Q(perfiles__rol=Perfil.ALUMNO), distinct=True),
    )
    return render(request, "core/panel_colegios.html", {"colegios": colegios})


@login_required
def crear_colegio(request):
    if not _es_admin(request.user):
        return redirect("panel_alumno")
    if request.method == "POST":
        form = ColegioForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Colegio creado correctamente.")
            return redirect("panel_colegios")
    else:
        form = ColegioForm()
    return render(request, "core/crear_colegio.html", {"form": form})


@login_required
def editar_colegio(request, colegio_id):
    if not _es_admin(request.user):
        return redirect("panel_alumno")
    colegio = get_object_or_404(Colegio, id=colegio_id)
    if request.method == "POST":
        form = ColegioForm(request.POST, instance=colegio)
        if form.is_valid():
            form.save()
            messages.success(request, "Colegio actualizado.")
            return redirect("panel_colegios")
    else:
        form = ColegioForm(instance=colegio)
    return render(request, "core/editar_colegio.html", {"form": form, "colegio": colegio})


@login_required
def eliminar_colegio(request, colegio_id):
    if not _es_admin(request.user):
        return redirect("panel_alumno")
    colegio = get_object_or_404(Colegio, id=colegio_id)
    if request.method == "POST":
        nombre = colegio.nombre
        User.objects.filter(perfil__colegio=colegio).delete()
        colegio.delete()
        messages.success(request, "Se eliminó %s junto con su personal y alumnos." % nombre)
        return redirect("panel_colegios")
    return render(request, "core/eliminar_colegio.html", {"colegio": colegio})


@login_required
def alternar_colegio(request, colegio_id):
    """Habilita o deshabilita un colegio con un botón rápido desde el panel."""
    if not _es_admin(request.user):
        return redirect("panel_alumno")
    colegio = get_object_or_404(Colegio, id=colegio_id)
    if request.method == "POST":
        colegio.activo = not colegio.activo
        colegio.save()
        messages.success(request, "%s %s." % (colegio.nombre, "habilitado" if colegio.activo else "deshabilitado"))
    return redirect("panel_colegios")
