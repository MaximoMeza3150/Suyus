from django import template
from django.conf import settings

register = template.Library()


@register.filter
def casillas(racha):
    """Devuelve una lista de 10 valores: True si esa casilla ya está ganada."""
    meta = settings.ACIERTOS_PARA_SUBIR
    return [i < racha for i in range(meta)]


@register.filter
def letra(indice):
    """0 -> A, 1 -> B, ..."""
    return "ABCDE"[indice] if 0 <= indice < 5 else "?"
