from django.contrib import admin

from .models import Insumo, Mesa, Plato, Receta
from .roles import ADMIN, roles_de

admin.site.site_header = "Tacorriendo · Administración"
admin.site.site_title = "Tacorriendo"
admin.site.index_title = "Configuración del negocio"
admin.site.site_url = "/operacion/panel/"


class RecetaEnPlato(admin.TabularInline):
    model = Receta
    extra = 1


@admin.register(Plato)
class PlatoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "categoria", "precio", "publicado", "disponible")
    list_filter = ("categoria", "publicado", "disponible")
    search_fields = ("nombre",)
    inlines = (RecetaEnPlato,)


@admin.register(Insumo)
class InsumoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "unidad", "stock", "minimo")
    readonly_fields = ("stock",)

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return (*self.readonly_fields, "unidad")
        return self.readonly_fields


@admin.register(Mesa)
class MesaAdmin(admin.ModelAdmin):
    list_display = ("numero", "activa")


def permiso_administracion(request):
    usuario = request.user
    return usuario.is_active and usuario.is_staff and ADMIN in roles_de(usuario)


admin.site.has_permission = permiso_administracion
