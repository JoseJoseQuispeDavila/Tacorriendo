import uuid
from io import BytesIO

import qrcode
from qrcode.image.pure import PyPNGImage
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Case, IntegerField, Sum, When
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import FormFechas, FormMotivo, FormMovimiento, FormPedido
from .models import Insumo, Mesa, Movimiento, Pedido, Plato
from .roles import ADMIN, COCINA, INVENTARIO, MOZO, requiere, roles_de
from .services import cambiar_estado, enviar_pedido, movimiento_manual

Estado = Pedido.Estado


@require_GET
def carta(request, mesa=None):
    contexto = {"platos": Plato.objects.filter(publicado=True).order_by(
        Case(When(categoria__iexact="Tacos", then=0), default=1, output_field=IntegerField()),
        "categoria", "nombre",
    )}
    if mesa is not None:
        contexto["mesa"] = get_object_or_404(Mesa, numero=mesa, activa=True)
    return render(request, "carta.html", contexto)


@require_GET
def codigo_qr(request, mesa):
    get_object_or_404(Mesa, numero=mesa, activa=True)
    ruta = reverse("carta_mesa", kwargs={"mesa": mesa})
    destino = f"{settings.PUBLIC_URL}{ruta}" if settings.PUBLIC_URL else request.build_absolute_uri(ruta)
    codigo = qrcode.make(destino, box_size=8, image_factory=PyPNGImage)
    contenido = BytesIO()
    codigo.save(contenido)
    return HttpResponse(contenido.getvalue(), content_type="image/png")


@login_required
@require_GET
def inicio(request):
    roles = roles_de(request.user)
    for rol, ruta in ((ADMIN, "panel"), (MOZO, "pedidos"), (COCINA, "cocina"), (INVENTARIO, "inventario")):
        if rol in roles:
            return redirect(ruta)
    return render(request, "403.html", status=403)


def pedidos_con_detalle():
    return Pedido.objects.select_related("mesa", "creado_por").prefetch_related("detalles").order_by("-pk")


@requiere()
@require_GET
def panel(request):
    return render(request, "panel.html", {
        "enviados": Pedido.objects.filter(estado=Estado.ENVIADO).count(),
        "preparando": Pedido.objects.filter(estado=Estado.PREPARACION).count(),
        "listos": Pedido.objects.filter(estado=Estado.LISTO).count(),
        "bajos": sum(insumo.bajo for insumo in Insumo.objects.all()),
        "recientes": pedidos_con_detalle()[:5],
        "mesas": Mesa.objects.filter(activa=True).order_by("numero"),
    })


@requiere(MOZO)
@require_http_methods(["GET", "POST"])
def pedidos(request):
    platos = list(Plato.objects.filter(publicado=True, disponible=True))
    inicial = {"token": uuid.uuid4(), "mesa": request.GET.get("mesa")}
    for plato in platos:
        campo = f"plato_{plato.pk}"
        valor = request.GET.get(campo, "")
        if valor.isascii() and valor.isdigit() and len(valor) <= 2:
            inicial[campo] = int(valor)
    formulario = FormPedido(request.POST if request.method == "POST" else None,
                            platos=platos, initial=inicial)
    if request.method == "POST" and formulario.is_valid():
        try:
            pedido = enviar_pedido(
                mesa=formulario.cleaned_data["mesa"], cantidades=formulario.cantidades,
                observaciones=formulario.cleaned_data["observaciones"], usuario=request.user,
                token=formulario.cleaned_data["token"],
            )
        except ValidationError as error:
            formulario.add_error(None, error)
        else:
            messages.success(request, f"Pedido {pedido.codigo} registrado.")
            return redirect("pedidos")
    filas = [(plato, formulario[f"plato_{plato.pk}"]) for plato in platos]
    fechas = FormFechas(request.GET or None)
    consulta = pedidos_con_detalle().prefetch_related("cambios__usuario")
    if fechas.is_valid():
        consulta = fechas.aplicar(consulta)
    return render(request, "pedidos.html", {
        "formulario": formulario, "filas": filas, "pedidos": consulta[:60], "fechas": fechas,
    })


@requiere(COCINA)
@require_GET
def cocina(request):
    activos = pedidos_con_detalle().filter(estado__in=[Estado.ENVIADO, Estado.PREPARACION, Estado.LISTO])
    return render(request, "cocina.html", {
        "columnas": [(estado, activos.filter(estado=estado).order_by("pk"))
                     for estado in (Estado.ENVIADO, Estado.PREPARACION, Estado.LISTO)],
    })


@requiere(MOZO, COCINA)
@require_POST
def actualizar_pedido(request, pk, estado):
    roles = roles_de(request.user)
    if estado in (Estado.PREPARACION, Estado.LISTO) and roles & {ADMIN, COCINA}:
        ruta = "cocina"
    elif estado in (Estado.ENTREGADO, Estado.ANULADO) and roles & {ADMIN, MOZO}:
        ruta = "pedidos"
    elif estado in Estado.values:
        return render(request, "403.html", status=403)
    else:
        raise Http404
    formulario = FormMotivo(request.POST)
    if not formulario.is_valid():
        messages.error(request, "El motivo admite hasta 240 caracteres.")
        return redirect(ruta)
    try:
        pedido = cambiar_estado(pedido_id=pk, estado=estado, usuario=request.user,
                                motivo=formulario.cleaned_data["motivo"])
    except Pedido.DoesNotExist as error:
        raise Http404 from error
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, f"{pedido.codigo} · {pedido.get_estado_display()}")
    return redirect(ruta)


@requiere(INVENTARIO)
@require_http_methods(["GET", "POST"])
def inventario(request):
    formulario = FormMovimiento(request.POST if request.method == "POST" else None,
                                es_admin=ADMIN in roles_de(request.user))
    if request.method == "POST" and formulario.is_valid():
        try:
            movimiento_manual(usuario=request.user, **formulario.cleaned_data)
        except ValidationError as error:
            formulario.add_error(None, error)
        else:
            messages.success(request, "Movimiento registrado.")
            return redirect("inventario")
    fechas = FormFechas(request.GET or None)
    movimientos = Movimiento.objects.select_related("insumo", "usuario", "pedido").order_by("-pk")
    if fechas.is_valid():
        movimientos = fechas.aplicar(movimientos)
    mermas = (movimientos.filter(tipo=Movimiento.Tipo.MERMA)
              .values("insumo__nombre", "insumo__unidad")
              .annotate(total=Sum("cantidad") * -1).order_by("insumo__nombre"))
    return render(request, "inventario.html", {
        "formulario": formulario, "insumos": Insumo.objects.order_by("nombre"),
        "movimientos": movimientos[:100], "mermas": mermas, "fechas": fechas,
    })
