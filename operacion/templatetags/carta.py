from django import template

register = template.Library()

FOTOS = {
    "Taco al pastor": "pastor", "Taco de carne": "carne", "Taco de champiñones": "hongos",
    "Agua de jamaica": "jamaica", "Agua de jamaica grande": "jamaica",
}


@register.filter
def foto(nombre):
    return FOTOS.get(nombre, "")
