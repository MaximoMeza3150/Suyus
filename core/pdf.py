"""Reportes en PDF (alumno y aula) generados con ReportLab, sin dependencias del sistema."""
import io
import math
import textwrap

from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from .temas import COLOR_DEBIL, UMBRAL_DEBIL

TINTA = colors.HexColor("#16233a")
SUAVE = colors.HexColor("#5a6b85")
LINEA = colors.HexColor("#c9d5e8")
FONDO_TABLA = colors.HexColor("#eef2f9")
ROJO = colors.HexColor(COLOR_DEBIL)

_base = getSampleStyleSheet()
E = {
    "eyebrow": ParagraphStyle("eyebrow", parent=_base["Normal"], fontName="Helvetica", fontSize=8,
                              textColor=SUAVE, leading=10),
    "titulo": ParagraphStyle("titulo", parent=_base["Title"], fontName="Helvetica-Bold", fontSize=17,
                             textColor=TINTA, alignment=0, spaceAfter=2, leading=21),
    "sub": ParagraphStyle("sub", parent=_base["Normal"], fontName="Helvetica", fontSize=10,
                          textColor=SUAVE, leading=13),
    "h2": ParagraphStyle("h2", parent=_base["Heading2"], fontName="Helvetica-Bold", fontSize=12,
                         textColor=TINTA, spaceBefore=10, spaceAfter=5),
    "h3": ParagraphStyle("h3", parent=_base["Heading3"], fontName="Helvetica-Bold", fontSize=11,
                         spaceBefore=2, spaceAfter=3),
    "normal": ParagraphStyle("n", parent=_base["Normal"], fontName="Helvetica", fontSize=9,
                             textColor=TINTA, leading=12),
    "chico": ParagraphStyle("c", parent=_base["Normal"], fontName="Helvetica", fontSize=8,
                            textColor=SUAVE, leading=10),
    "derecha": ParagraphStyle("d", parent=_base["Normal"], fontName="Helvetica", fontSize=9,
                              textColor=SUAVE, alignment=TA_RIGHT, leading=12),
}


def _pct(v):
    return "—" if v is None else "%d%%" % v


def _estilo_tabla(extra=()):
    return TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), TINTA),
        ("BACKGROUND", (0, 0), (-1, 0), FONDO_TABLA),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINEA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        *extra,
    ])


# --------------------------------------------------------------------- gráfico de araña
def radar(etiquetas, series, ancho=100 * mm, meses=None):
    """Dibuja el gráfico de araña como un Drawing de ReportLab."""
    n = len(etiquetas)
    alto = ancho * 0.95
    d = Drawing(ancho, alto)
    if n < 3:
        d.add(String(10, alto / 2, "Sin temas suficientes para el gráfico.", fontSize=8, fillColor=SUAVE))
        return d
    cx, cy = ancho / 2, alto / 2
    r = min(alto / 2 - 26, ancho / 2 - 58)

    def punto(i, v):
        ang = 2 * math.pi * i / n
        return cx + r * v / 100 * math.sin(ang), cy + r * v / 100 * math.cos(ang)

    def anillo(v):
        pts = []
        for i in range(n):
            pts.extend(punto(i, v))
        return pts

    d.add(Polygon(anillo(UMBRAL_DEBIL), fillColor=colors.HexColor("#fdeceb"), strokeColor=None))
    for k in (20, 40, 60, 80, 100):
        if k == UMBRAL_DEBIL:
            d.add(Polygon(anillo(k), fillColor=None, strokeColor=colors.HexColor("#e7a29c"),
                          strokeWidth=0.9, strokeDashArray=[3, 2]))
        else:
            d.add(Polygon(anillo(k), fillColor=None, strokeColor=LINEA, strokeWidth=0.5))
    principal = next((s for s in series if s.get("principal")), None)
    for i, etiqueta in enumerate(etiquetas):
        x, y = punto(i, 100)
        d.add(Line(cx, cy, x, y, strokeColor=colors.HexColor("#dde5f3"), strokeWidth=0.5))
        lx, ly = punto(i, 112)
        anc = "middle" if abs(lx - cx) < 6 else ("start" if lx > cx else "end")
        valor = principal["valores"][i] if principal else None
        lineas = textwrap.wrap(etiqueta, 17) or [etiqueta]
        if len(lineas) > 2:
            lineas = [lineas[0], textwrap.shorten(" ".join(lineas[1:]), 17, placeholder="…")]
        if ly > cy + r * 0.9:
            ly += 6.5 * len(lineas)
        for j, linea in enumerate(lineas):
            d.add(String(lx, ly - j * 6.5, linea, fontName="Helvetica-Bold", fontSize=5.6,
                         fillColor=TINTA if valor is not None else colors.HexColor("#9aa8bd"),
                         textAnchor=anc))
        mes = ("%s · " % meses[i].lower()) if meses else ""
        texto = mes + ("sin datos" if valor is None else "%d%%" % valor)
        color = colors.HexColor("#9aa8bd") if valor is None else (ROJO if valor < UMBRAL_DEBIL else SUAVE)
        d.add(String(lx, ly - len(lineas) * 6.5, texto, fontName="Helvetica", fontSize=5.4,
                     fillColor=color, textAnchor=anc))
    for serie in series:
        pts = [punto(i, v) for i, v in enumerate(serie["valores"]) if v is not None]
        color = colors.HexColor(serie["color"])
        if len(pts) >= 2:
            plano = [c for p in pts for c in p]
            relleno = colors.Color(color.red, color.green, color.blue, alpha=0.18) if serie.get("principal") else None
            d.add(Polygon(plano, fillColor=relleno, strokeColor=color, strokeWidth=1.3,
                          strokeDashArray=[3, 2] if serie.get("punteada") else None))
        if serie.get("principal"):
            for (x, y), v in zip(pts, [v for v in serie["valores"] if v is not None]):
                d.add(Circle(x, y, 1.9, fillColor=ROJO if v < UMBRAL_DEBIL else color,
                             strokeColor=colors.white, strokeWidth=0.5))
    return d


# --------------------------------------------------------------------- piezas comunes
def _documento(titulo):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=14 * mm, bottomMargin=16 * mm, title=titulo)
    return buf, doc


def _pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(SUAVE)
    canvas.drawRightString(A4[0] - 16 * mm, 9 * mm, "Página %d" % doc.page)
    canvas.drawString(16 * mm, 9 * mm, "Banco de ejercicios de matemática")
    canvas.restoreState()


def _cabecera(encabezado, titulo, subtitulo, fecha):
    izq = [Paragraph(encabezado.upper(), E["eyebrow"]), Paragraph(titulo, E["titulo"]),
           Paragraph(subtitulo, E["sub"])]
    der = [Paragraph("Generado el<br/><b>%s</b>" % fecha.strftime("%d/%m/%Y"), E["derecha"])]
    t = Table([[izq, der]], colWidths=[130 * mm, 48 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 1.5, TINTA),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return t


def _leyenda(texto):
    return Paragraph(texto, E["chico"])


# --------------------------------------------------------------------- reporte del alumno
def reporte_alumno(datos, encabezado):
    buf, doc = _documento("Reporte de %s" % datos["nombre"])
    profesor = datos["profesor"]
    sub = "%s · %s" % (datos["nombre"], datos["aula"])
    if profesor:
        sub += " · Prof. %s" % (profesor.get_full_name() or profesor.username)
    h = [_cabecera(encabezado, "Reporte de avance en matemática", sub, datos["fecha"])]

    h.append(Paragraph("Resumen por materia", E["h2"]))
    filas = [["Materia", "Nivel actual", "Resueltos", "Aciertos", "Promedio del aula"]]
    extra = []
    for i, m in enumerate(datos["resumen"], start=1):
        filas.append([m["nombre"], "%d · %s" % (m["nivel"], m["nombre_nivel"]), m["resueltos"],
                      _pct(m["pct"]), _pct(m["aula"])])
        extra.append(("TEXTCOLOR", (0, i), (0, i), colors.HexColor(m["color"])))
        extra.append(("FONTNAME", (0, i), (0, i), "Helvetica-Bold"))
    t = Table(filas, colWidths=[36 * mm, 40 * mm, 28 * mm, 30 * mm, 44 * mm])
    t.setStyle(_estilo_tabla(extra))
    h.append(t)

    h.append(Paragraph("Mapa de temas por materia", E["h2"]))
    h.append(_leyenda("Color: %s · línea gris punteada: promedio del aula · zona rosada: menos de %d%% de "
                      "aciertos · bajo cada tema va el mes del sílabus al que pertenece · «sin datos»: menos de %d ejercicios resueltos en ese tema."
                      % (datos["nombre"], datos["umbral"], datos["min_intentos"])))
    h.append(Spacer(1, 4))
    for m in datos["materias"]:
        h.append(KeepTogether(_bloque_materia(m, mostrar_aula=True)))

    h.append(Paragraph("Observaciones de la profesora", E["h2"]))
    caja = Table([[""]], colWidths=[178 * mm], rowHeights=[28 * mm])
    caja.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINEA)]))
    h.append(caja)
    h.append(Spacer(1, 22 * mm))
    nombre_prof = ("Prof. %s" % (profesor.get_full_name() or profesor.username)) if profesor else "Profesor(a)"
    firmas = Table([[nombre_prof, "", "Padre, madre o apoderado"]], colWidths=[70 * mm, 38 * mm, 70 * mm])
    firmas.setStyle(TableStyle([("LINEABOVE", (0, 0), (0, 0), 0.7, TINTA), ("LINEABOVE", (2, 0), (2, 0), 0.7, TINTA),
                                ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTSIZE", (0, 0), (-1, -1), 8.5)]))
    h.append(firmas)
    doc.build(h, onFirstPage=_pie, onLaterPages=_pie)
    return buf.getvalue()


def _bloque_materia(m, mostrar_aula):
    titulo = Paragraph('<font color="%s"><b>%s</b></font>' % (m["color"], m["nombre"]), E["h3"])
    debiles = m.get("debiles")
    if debiles is None:
        debiles = sorted((t for t in m["temas"] if t["estado"] == "debil"), key=lambda t: t["pct"])
    if debiles:
        cab = ["Tema para reforzar", "Aciertos"] + (["Aula"] if mostrar_aula else [])
        filas = [cab] + [[Paragraph('%s <font size="7" color="#8a9ab3">(%s)</font>' % (t["tema"], t["mes"].lower()),
                                    E["normal"]), _pct(t["pct"])] +
                         ([_pct(t.get("aula"))] if mostrar_aula else []) for t in debiles]
        anchos = [45 * mm, 17 * mm] + ([15 * mm] if mostrar_aula else [])
        tabla = Table(filas, colWidths=anchos)
        tabla.setStyle(_estilo_tabla([("TEXTCOLOR", (1, 1), (1, -1), ROJO),
                                      ("FONTNAME", (1, 1), (1, -1), "Helvetica-Bold")]))
        derecha = [titulo, tabla]
    else:
        derecha = [titulo, Paragraph("Ningún tema por debajo de %d%%." % UMBRAL_DEBIL, E["normal"])]
    sin = [t["tema"] for t in m["temas"] if t["estado"] == "sin_datos"]
    if sin:
        derecha.append(Spacer(1, 3))
        derecha.append(Paragraph("Sin datos suficientes: %s." % ", ".join(sin), E["chico"]))
    t = Table([[radar(m["etiquetas"], m["series"], meses=[x["mes"] for x in m["temas"]]), derecha]], colWidths=[101 * mm, 77 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEABOVE", (0, 0), (-1, 0), 0.5, LINEA),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return [t]


# --------------------------------------------------------------------- reporte del aula
def reporte_aula(datos, encabezado):
    buf, doc = _documento("Reporte del aula %s" % datos["nombre_aula"])
    aula = datos["aula"]
    sub = datos["nombre_aula"] + (" · %s" % aula["colegio"] if aula.get("colegio") else "")
    h = [_cabecera(encabezado, "Reporte de avance del aula", sub, datos["fecha"])]
    r = datos["resumen"]
    cifras = Table([[str(r["alumnos"]), str(r["respuestas"]), _pct(r["pct"]), str(r["debiles"])],
                    ["Alumnos", "Respuestas", "Aciertos del aula", "Temas bajo %d%%" % datos["umbral"]]],
                   colWidths=[44.5 * mm] * 4)
    cifras.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, 0), 16),
                                ("FONTSIZE", (0, 1), (-1, 1), 7.5), ("TEXTCOLOR", (0, 1), (-1, 1), SUAVE),
                                ("TEXTCOLOR", (3, 0), (3, 0), ROJO), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("TOPPADDING", (0, 0), (-1, -1), 6)]))
    h.append(cifras)

    h.append(Paragraph("Temas prioritarios para reforzar con toda el aula", E["h2"]))
    h.append(_leyenda("Temas donde el aula está por debajo de %d%% de aciertos o donde al menos la mitad de los "
                      "alumnos tiene dificultad. Ordenados de mayor a menor prioridad." % datos["umbral"]))
    h.append(Spacer(1, 4))
    if datos["prioritarios"]:
        filas = [["#", "Tema", "Materia", "Aciertos del aula", "Alumnos con dificultad"]]
        extra = []
        for i, t in enumerate(datos["prioritarios"], start=1):
            filas.append([str(t["orden"]),
                          Paragraph('%s <font size="7" color="#8a9ab3">(%s)</font>' % (t["tema"], t["mes"].lower()),
                                    E["normal"]),
                          t["materia"], _pct(t["pct"]),
                          "%d de %d (%d%%)" % (t["con_dificultad"], t["con_datos"], t["proporcion"])])
            extra.append(("TEXTCOLOR", (2, i), (2, i), colors.HexColor(t["color"])))
            if t["pct"] < UMBRAL_DEBIL:
                extra.append(("TEXTCOLOR", (3, i), (3, i), ROJO))
        extra += [("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"), ("FONTNAME", (2, 1), (3, -1), "Helvetica-Bold")]
        t = Table(filas, colWidths=[8 * mm, 72 * mm, 26 * mm, 30 * mm, 42 * mm])
        t.setStyle(_estilo_tabla(extra))
        h.append(t)
    else:
        h.append(Paragraph("No hay temas que deban reforzarse con toda el aula.", E["normal"]))

    h.append(Paragraph("Mapa de temas del aula", E["h2"]))
    h.append(_leyenda("Porcentaje de aciertos de toda el aula en cada tema · zona rosada: menos de %d%%."
                      % datos["umbral"]))
    for m in datos["materias"]:
        h.append(KeepTogether(_bloque_materia(m, mostrar_aula=False)))

    h.append(Paragraph("Avance de cada alumno", E["h2"]))
    filas = [["Alumno", "Aritmética", "Álgebra", "Geometría", "Resueltos", "Aciertos", "Temas débiles"]]
    for f in datos["filas_alumnos"]:
        a = f["alumno"]
        filas.append([Paragraph(a.get_full_name() or a.username, E["normal"])] +
                     ["Nivel %d" % n for n in f["niveles"]] +
                     [f["total"], _pct(f["pct"]), len(f["debiles"])])
    t = Table(filas, colWidths=[50 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 28 * mm], repeatRows=1)
    t.setStyle(_estilo_tabla())
    h.append(t)

    if datos["apoyo"]:
        h.append(Paragraph("Alumnos que necesitan apoyo (3 o más temas bajo %d%%)" % datos["umbral"], E["h2"]))
        filas = [["Alumno", "Temas para reforzar"]]
        for f in datos["apoyo"]:
            a = f["alumno"]
            filas.append([Paragraph(a.get_full_name() or a.username, E["normal"]),
                          Paragraph(", ".join(f["debiles"]), E["normal"])])
        t = Table(filas, colWidths=[55 * mm, 123 * mm], repeatRows=1)
        t.setStyle(_estilo_tabla())
        h.append(t)
    doc.build(h, onFirstPage=_pie, onLaterPages=_pie)
    return buf.getvalue()
