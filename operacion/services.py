from collections import Counter

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import CambioEstado, Detalle, Insumo, Movimiento, Pedido, Plato, Receta

Estado = Pedido.Estado
TRANSICIONES = {
    Estado.ENVIADO: {Estado.PREPARACION, Estado.ANULADO},
    Estado.PREPARACION: {Estado.LISTO},
    Estado.LISTO: {Estado.ENTREGADO},
}


@transaction.atomic
def enviar_pedido(*, mesa, cantidades, observaciones, usuario, token):
    if not cantidades:
        raise ValidationError("Selecciona al menos un plato.")
    pedido, nuevo = Pedido.objects.get_or_create(token_envio=token, defaults={
        "mesa": mesa, "creado_por": usuario, "observaciones": observaciones,
    })
    if not nuevo:
        if pedido.creado_por_id != usuario.pk:
            raise ValidationError("El identificador de envío ya está en uso.")
        return pedido
    platos = Plato.objects.filter(publicado=True, disponible=True).in_bulk(cantidades)
    if platos.keys() != cantidades.keys():
        raise ValidationError("Uno de los platos ya no está disponible.")
    Detalle.objects.bulk_create([
        Detalle(pedido=pedido, plato=plato, nombre=plato.nombre, precio=plato.precio,
                cantidad=cantidades[plato.pk]) for plato in platos.values()
    ])
    CambioEstado.objects.create(pedido=pedido, estado=Estado.ENVIADO, usuario=usuario)
    return pedido


def registrar_saldo(*, insumo, tipo, cantidad, usuario, motivo="", pedido=None):
    saldo = insumo.stock + cantidad
    if saldo < 0:
        raise ValidationError(f"Existencias insuficientes de {insumo.nombre}. Hay {insumo.stock} {insumo.unidad}.")
    insumo.stock = saldo
    insumo.save(update_fields=["stock"])
    Movimiento.objects.create(insumo=insumo, tipo=tipo, cantidad=cantidad, saldo=saldo,
                             usuario=usuario, motivo=motivo, pedido=pedido)


@transaction.atomic
def movimiento_manual(*, insumo, tipo, cantidad, usuario, motivo):
    bloqueado = Insumo.objects.select_for_update().get(pk=insumo.pk)
    registrar_saldo(insumo=bloqueado, tipo=tipo, cantidad=cantidad, usuario=usuario, motivo=motivo)


def consumir_receta(pedido, usuario):
    cantidades_por_plato = Counter()
    for detalle in pedido.detalles.all():
        cantidades_por_plato[detalle.plato_id] += detalle.cantidad
    consumos = Counter()
    platos_con_receta = set()
    for linea in Receta.objects.filter(plato_id__in=cantidades_por_plato):
        platos_con_receta.add(linea.plato_id)
        consumos[linea.insumo_id] += linea.cantidad * cantidades_por_plato[linea.plato_id]
    if platos_con_receta != cantidades_por_plato.keys():
        raise ValidationError("Hay platos sin receta. Pide a administración que complete sus recetas.")
    insumos = Insumo.objects.select_for_update().filter(pk__in=consumos).order_by("pk")
    for insumo in insumos:
        registrar_saldo(insumo=insumo, tipo=Movimiento.Tipo.CONSUMO, cantidad=-consumos[insumo.pk],
                        usuario=usuario, pedido=pedido)


@transaction.atomic
def cambiar_estado(*, pedido_id, estado, usuario, motivo=""):
    pedido = Pedido.objects.select_for_update().get(pk=pedido_id)
    if estado == pedido.estado:
        return pedido
    if estado not in TRANSICIONES.get(pedido.estado, ()):
        raise ValidationError(f"El pedido ya está en estado «{pedido.get_estado_display()}».")
    if estado == Estado.ANULADO and not motivo.strip():
        raise ValidationError("Indica el motivo de anulación.")
    if estado == Estado.PREPARACION:
        consumir_receta(pedido, usuario)
    pedido.estado = estado
    pedido.save(update_fields=["estado"])
    CambioEstado.objects.create(pedido=pedido, estado=estado, usuario=usuario, motivo=motivo)
    return pedido
