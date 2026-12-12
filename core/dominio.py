"""Dominio por tema (red bayesiana), causa raíz y tema sugerido.

Dominio
    Para cada alumno y tema se estima la probabilidad de que ya domine el tema con
    el modelo bayesiano de "Knowledge Tracing" (BKT). Con cada respuesta la
    probabilidad se actualiza con la regla de Bayes, teniendo en cuenta que se
    puede acertar adivinando (P_ADIVINAR) o fallar por descuido (P_DESCUIDO), y
    luego se suma la probabilidad de haber aprendido en ese intento (P_APRENDER).
    Las respuestas recientes pesan más que las antiguas.

Causa raíz
    Si un tema está débil, se recorre el mapa de prerrequisitos hacia atrás hasta
    encontrar el primer tema que tampoco está dominado.

Tema sugerido
    Para cada materia se sugiere, en este orden: la causa raíz de un tema débil,
    un tema "en camino" cercano a dominarse, o el primer tema aún no practicado.
"""
from datetime import timedelta

from django.utils import timezone

from .models import COLORES, CURSOS, Intento
from .prerrequisitos import CODIGO, MATERIA, PRERREQUISITOS
from .temas import COLOR_AULA, MIN_INTENTOS, UMBRAL_DEBIL, radar_svg, temas_de

NOMBRE_CURSO = dict(CURSOS)

# Parámetros del modelo bayesiano (valores estándar de la literatura de BKT;
# con 5 alternativas, la probabilidad de acertar al azar es 1/5).
P_INICIAL = 0.30
P_APRENDER = 0.10
P_ADIVINAR = 0.20
P_DESCUIDO = 0.10

# Cadenas de causa raíz que se muestran como máximo por materia.
MAX_CADENAS = 3

# Estados del dominio.
UMBRAL_DOMINA = 85          # desde aquí: "Lo dominas"
UMBRAL_CAMINO = UMBRAL_DEBIL  # desde aquí: "En camino"; por debajo: "Aún no"
DIAS_CAMBIO = 7             # el cambio se mide contra hace una semana

ESTADOS = {
    "domina": "Lo dominas",
    "camino": "En camino",
    "no": "Aún no",
    "sin_datos": "Sin datos",
}


def codigo_tema(curso, mes_num):
    return "%s-%02d" % (CODIGO[curso], mes_num)


def actualizar(p, correcto):
    """Probabilidad de dominio después de una respuesta (regla de Bayes + aprendizaje)."""
    if correcto:
        posterior = p * (1 - P_DESCUIDO) / (p * (1 - P_DESCUIDO) + (1 - p) * P_ADIVINAR)
    else:
        posterior = p * P_DESCUIDO / (p * P_DESCUIDO + (1 - p) * (1 - P_ADIVINAR))
    return posterior + (1 - posterior) * P_APRENDER


def estado_de(dominio):
    if dominio is None:
        return "sin_datos"
    if dominio >= UMBRAL_DOMINA:
        return "domina"
    if dominio >= UMBRAL_CAMINO:
        return "camino"
    return "no"


def dominios(alumno, grado):
    """Dominio de un alumno en cada tema de su grado.

    Devuelve {codigo: fila}; cada fila tiene codigo, curso, materia, color,
    mes_num, mes, tema, total, ok, aciertos (%), dominio (% o None si hay menos de
    MIN_INTENTOS respuestas), antes (dominio hace una semana), cambio y estado.
    """
    filas = {}
    for curso, nombre in CURSOS:
        for mes_num, mes, unidad in temas_de(curso, grado):
            cod = codigo_tema(curso, mes_num)
            filas[cod] = {"codigo": cod, "curso": curso, "materia": nombre, "color": COLORES[curso],
                          "mes_num": mes_num, "mes": mes, "tema": unidad, "total": 0, "ok": 0,
                          "p": P_INICIAL, "p_antes": P_INICIAL, "total_antes": 0}
    corte = timezone.now() - timedelta(days=DIAS_CAMBIO)
    intentos = (Intento.objects.filter(alumno=alumno, ejercicio__grado=grado)
                .order_by("creado", "id")
                .values_list("ejercicio__curso", "ejercicio__mes_num", "correcto", "creado"))
    for curso, mes_num, correcto, creado in intentos:
        f = filas.get(codigo_tema(curso, mes_num)) if curso in CODIGO else None
        if f is None:
            continue
        f["total"] += 1
        f["ok"] += int(correcto)
        f["p"] = actualizar(f["p"], correcto)
        if creado < corte:
            f["p_antes"] = f["p"]
            f["total_antes"] = f["total"]
    for f in filas.values():
        f["dominio"] = round(100 * f["p"]) if f["total"] >= MIN_INTENTOS else None
        f["antes"] = round(100 * f["p_antes"]) if f["total_antes"] >= MIN_INTENTOS else None
        f["cambio"] = (f["dominio"] - f["antes"]) if f["dominio"] is not None and f["antes"] is not None else 0
        f["aciertos"] = round(100 * f["ok"] / f["total"]) if f["total"] >= MIN_INTENTOS else None
        f["estado"] = estado_de(f["dominio"])
        f["nombre_estado"] = ESTADOS[f["estado"]]
        for k in ("p", "p_antes", "total_antes"):
            del f[k]
    return filas


def dominio_aula(companeros, grado):
    """Promedio del dominio de los alumnos del aula que tienen datos, por tema."""
    sumas, cuentas = {}, {}
    for alumno in companeros:
        for cod, f in dominios(alumno, grado).items():
            if f["dominio"] is not None:
                sumas[cod] = sumas.get(cod, 0) + f["dominio"]
                cuentas[cod] = cuentas.get(cod, 0) + 1
    return {cod: round(sumas[cod] / cuentas[cod]) for cod in sumas}


# --------------------------------------------------------------------- causa raíz
def _debil(fila):
    return fila is not None and fila["dominio"] is not None and fila["dominio"] < UMBRAL_CAMINO


def _cadena(cod, doms, mapa, visitados=()):
    """Cadena de temas débiles desde la causa raíz hasta `cod` (inclusive)."""
    previos = [p for p in mapa.get(cod, []) if p not in visitados and _debil(doms.get(p))]
    if not previos:
        return [cod]
    peor = min(previos, key=lambda p: doms[p]["dominio"])
    return _cadena(peor, doms, mapa, visitados + (cod,)) + [cod]


def _lista(nombres):
    if len(nombres) <= 1:
        return "".join(nombres)
    return ", ".join(nombres[:-1]) + " y " + nombres[-1]


def causas_raiz(doms, grado):
    """Cadenas de diagnóstico para los temas débiles, agrupadas por materia.

    Devuelve una lista de {"clave", "nombre", "color", "cadenas"}; cada cadena tiene
    pasos (filas desde la raíz hasta el tema débil), raiz, base_ok (prerrequisitos
    de la raíz que sí están bien) y sugerencia (texto para el profesor).
    """
    mapa = PRERREQUISITOS.get(grado, {})
    cadenas = [_cadena(cod, doms, mapa) for cod, f in doms.items() if _debil(f)]
    # Una cadena que es el comienzo de otra más larga no aporta nada nuevo.
    cadenas = [c for c in cadenas
               if not any(len(o) > len(c) and o[:len(c)] == c for o in cadenas)]
    grupos = {clave: [] for clave, _ in CURSOS}
    for c in cadenas:
        pasos = [doms[x] for x in c]
        raiz, final = pasos[0], pasos[-1]
        base_ok = [doms[p] for p in mapa.get(raiz["codigo"], [])
                   if p in doms and doms[p]["dominio"] is not None and not _debil(doms[p])]
        if len(pasos) > 1:
            sugerencia = "Antes de reforzar %s, repasar %s." % (final["tema"], raiz["tema"])
        elif base_ok:
            sugerencia = "Reforzar %s directamente: sus temas previos (%s) están bien." % (
                raiz["tema"], _lista([b["tema"] for b in base_ok]))
        else:
            sugerencia = "Reforzar %s directamente." % raiz["tema"]
        grupos[final["curso"]].append({"pasos": pasos, "raiz": raiz, "base_ok": base_ok,
                                       "sugerencia": sugerencia})
    resultado = []
    for clave, nombre in CURSOS:
        lista = sorted(grupos[clave], key=lambda c: (-len(c["pasos"]), c["raiz"]["dominio"]))
        resultado.append({"clave": clave, "nombre": nombre, "color": COLORES[clave],
                          "cadenas": lista[:MAX_CADENAS], "ocultas": max(0, len(lista) - MAX_CADENAS)})
    return resultado


# --------------------------------------------------------------------- tema sugerido
def sugerencias(doms, grado):
    """Tema sugerido para practicar en cada materia: {curso: sugerencia o None}.

    Cada sugerencia es la fila del tema más "tipo" (refuerzo, camino o nuevo) y
    "razon" (texto para el alumno).
    """
    mapa = PRERREQUISITOS.get(grado, {})
    cadenas = [_cadena(cod, doms, mapa) for cod, f in doms.items() if _debil(f)]
    resultado = {}
    for curso, _ in CURSOS:
        candidatos = []
        for c in cadenas:
            for i, cod in enumerate(c):
                if doms[cod]["curso"] == curso:
                    candidatos.append((cod, c[i + 1:]))
                    break
        if candidatos:
            # El que desbloquea más temas; a igualdad, el de menor dominio.
            cod, despues = min(candidatos, key=lambda x: (-len(x[1]), doms[x[0]]["dominio"]))
            fila = dict(doms[cod], tipo="refuerzo")
            if despues:
                nombres = []
                for d in despues:
                    if doms[d]["tema"] not in nombres:
                        nombres.append(doms[d]["tema"])
                fila["razon"] = "Es la base de %s." % _lista(nombres[:2])
            else:
                fila["razon"] = "Todavía está por debajo de %d%%." % UMBRAL_CAMINO
            resultado[curso] = fila
            continue
        propios = sorted((f for f in doms.values() if f["curso"] == curso), key=lambda f: f["mes_num"])
        camino = [f for f in propios if f["estado"] == "camino"]
        if camino:
            fila = dict(max(camino, key=lambda f: f["dominio"]), tipo="camino")
            fila["razon"] = "Estás cerca de dominarlo (meta: %d%%)." % UMBRAL_DOMINA
            resultado[curso] = fila
            continue
        nuevos = [f for f in propios if f["estado"] == "sin_datos"]
        if nuevos:
            fila = dict(nuevos[0], tipo="nuevo")
            fila["razon"] = "Es un tema que todavía no practicas."
            resultado[curso] = fila
            continue
        resultado[curso] = None
    return resultado


def sugerencia_principal(sugs):
    """La sugerencia más urgente entre las de todas las materias."""
    orden = {"refuerzo": 0, "camino": 1, "nuevo": 2}
    validas = [s for s in sugs.values() if s]
    if not validas:
        return None
    return min(validas, key=lambda s: (orden[s["tipo"]],
                                       s["dominio"] if s["dominio"] is not None else 101,
                                       s["mes_num"]))


# --------------------------------------------------------------------- vista "Mis temas"
def materias_con_dominio(doms, aula=None):
    """Datos por materia para la vista de dominio: filas y gráfico de araña."""
    materias = []
    for clave, nombre in CURSOS:
        filas = sorted((f for f in doms.values() if f["curso"] == clave), key=lambda f: f["mes_num"])
        for f in filas:
            f["aula"] = aula.get(f["codigo"]) if aula else None
        series = []
        if aula:
            series.append({"valores": [f["aula"] for f in filas], "color": COLOR_AULA,
                           "punteada": True, "principal": False})
        series.append({"valores": [f["dominio"] for f in filas], "color": COLORES[clave],
                       "principal": True})
        etiquetas = [f["tema"] for f in filas]
        materias.append({
            "clave": clave, "nombre": nombre, "color": COLORES[clave], "temas": filas,
            "grafico": radar_svg(etiquetas, series, meses=[f["mes"] for f in filas]),
        })
    return materias
