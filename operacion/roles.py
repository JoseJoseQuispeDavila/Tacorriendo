from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

MOZO = "Mozo"
COCINA = "Cocina"
INVENTARIO = "Inventario"
ADMIN = "Administración"


def roles_de(usuario):
    if not usuario.is_authenticated:
        return set()
    if usuario.is_superuser:
        return {ADMIN}
    return set(usuario.groups.values_list("name", flat=True))


def requiere(*permitidos):
    def decorar(vista):
        @login_required
        @wraps(vista)
        def protegida(request, *args, **kwargs):
            if not roles_de(request.user).intersection((*permitidos, ADMIN)):
                raise PermissionDenied
            return vista(request, *args, **kwargs)
        return protegida
    return decorar


def navegacion(request):
    roles = roles_de(request.user)
    return {
        "es_mozo": bool(roles & {MOZO, ADMIN}),
        "es_cocina": bool(roles & {COCINA, ADMIN}),
        "es_inventario": bool(roles & {INVENTARIO, ADMIN}),
        "es_admin": ADMIN in roles and request.user.is_staff,
    }
