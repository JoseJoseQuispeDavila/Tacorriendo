from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .models import CambioEstado, Insumo, Mesa, Movimiento, Pedido, Plato, Receta
from .roles import COCINA, INVENTARIO, MOZO
from .services import cambiar_estado, enviar_pedido

Estado = Pedido.Estado


def datos_prueba():
    usuario = get_user_model().objects.create_user(username="prueba")
    mesa = Mesa.objects.create(numero=3)
    carne = Insumo.objects.create(nombre="Carne", unidad="g", stock=300, minimo=100)
    tortillas = Insumo.objects.create(nombre="Tortilla", unidad="u", stock=3, minimo=1)
    plato = Plato.objects.create(nombre="Taco", categoria="Tacos", descripcion="Con carne", precio=8)
    Receta.objects.create(plato=plato, insumo=carne, cantidad=80)
    Receta.objects.create(plato=plato, insumo=tortillas, cantidad=1)
    return usuario, mesa, plato, carne, tortillas


class OperacionTest(TestCase):
    def setUp(self):
        self.usuario, self.mesa, self.plato, self.carne, self.tortillas = datos_prueba()
        self.usuario.groups.add(Group.objects.create(name=MOZO))
        self.cocinero = get_user_model().objects.create_user(username="cocinero")
        self.cocinero.groups.add(Group.objects.create(name=COCINA))
        self.almacen = get_user_model().objects.create_user(username="almacen")
        self.almacen.groups.add(Group.objects.create(name=INVENTARIO))

    def enviar(self):
        return enviar_pedido(mesa=self.mesa, cantidades={self.plato.pk: 2}, observaciones="Sin cebolla",
                             usuario=self.usuario, token=uuid4())

    def test_flujo_integrado_desde_las_pantallas(self):
        self.assertContains(self.client.get(reverse("carta")), self.plato.nombre)
        qr = self.client.get(reverse("qr", args=[self.mesa.numero]))
        self.assertTrue(qr.content.startswith(b"\x89PNG\r\n\x1a\n"))

        self.client.force_login(self.usuario)
        datos = {"mesa": self.mesa.pk, "token": uuid4(), f"plato_{self.plato.pk}": 2, "observaciones": "Sin cebolla"}
        for _ in range(2):
            self.assertRedirects(self.client.post(reverse("pedidos"), datos), reverse("pedidos"))
        pedido = Pedido.objects.get()
        self.carne.refresh_from_db()
        self.assertEqual(self.carne.stock, 300)

        self.client.force_login(self.cocinero)
        self.assertContains(self.client.get(reverse("cocina")), "Sin cebolla")
        for _ in range(2):
            self.assertRedirects(self.client.post(reverse("estado", args=[pedido.pk, Estado.PREPARACION])),
                                 reverse("cocina"))
        self.carne.refresh_from_db()
        self.tortillas.refresh_from_db()
        self.assertEqual((self.carne.stock, self.tortillas.stock), (140, 1))
        self.assertEqual(Movimiento.objects.filter(pedido=pedido).count(), 2)
        self.assertRedirects(self.client.post(reverse("estado", args=[pedido.pk, Estado.LISTO])), reverse("cocina"))

        self.client.force_login(self.usuario)
        self.assertContains(self.client.get(reverse("pedidos")), "Marcar entregado")
        self.assertRedirects(self.client.post(reverse("estado", args=[pedido.pk, Estado.ENTREGADO])),
                             reverse("pedidos"))
        self.assertEqual(pedido.cambios.get(estado=Estado.ENTREGADO).usuario, self.usuario)

        self.client.force_login(self.almacen)
        self.assertContains(self.client.get(reverse("inventario")), "Reponer")

    def test_stock_insuficiente_revierte_el_desglose_entero(self):
        pedido = self.enviar()
        Insumo.objects.filter(pk=self.tortillas.pk).update(stock=1)
        with self.assertRaisesMessage(ValidationError, "Existencias insuficientes"):
            cambiar_estado(pedido_id=pedido.pk, estado=Estado.PREPARACION, usuario=self.cocinero)
        pedido.refresh_from_db()
        self.carne.refresh_from_db()
        self.assertEqual((pedido.estado, self.carne.stock), (Estado.ENVIADO, 300))
        self.assertFalse(Movimiento.objects.exists())

    def test_anulacion_registra_motivo_sin_descontar(self):
        pedido = self.enviar()
        self.client.force_login(self.usuario)
        ruta = reverse("estado", args=[pedido.pk, Estado.ANULADO])
        self.client.post(ruta, {})
        self.assertFalse(pedido.cambios.filter(estado=Estado.ANULADO).exists())
        self.client.post(ruta, {"motivo": "Cambio del cliente"}, follow=True)
        self.assertEqual(pedido.cambios.get(estado=Estado.ANULADO).motivo, "Cambio del cliente")
        self.assertFalse(Movimiento.objects.exists())
        self.client.force_login(self.cocinero)
        self.assertNotContains(self.client.get(reverse("cocina")), pedido.codigo)

    def test_permisos_se_verifican_en_servidor(self):
        self.assertEqual(self.client.get(reverse("inventario")).status_code, 302)
        self.client.force_login(self.cocinero)
        self.assertEqual(self.client.get(reverse("pedidos")).status_code, 403)
        pedido = self.enviar()
        self.assertEqual(self.client.post(reverse("estado", args=[pedido.pk, Estado.ANULADO])).status_code, 403)
        self.client.force_login(self.almacen)
        self.assertContains(self.client.post(reverse("inventario"), {
            "insumo": self.carne.pk, "tipo": "ajuste", "cantidad": 10, "motivo": "Conteo",
        }), "opción válida")
        self.assertFalse(Movimiento.objects.exists())

    def test_inventario_suma_mermas_y_rechaza_saldo_negativo(self):
        self.client.force_login(self.almacen)
        ruta = reverse("inventario")
        for cantidad in (5, 10):
            self.assertRedirects(self.client.post(ruta, {
                "insumo": self.carne.pk, "tipo": "merma", "cantidad": cantidad, "motivo": "Descarte",
            }), ruta)
        self.assertContains(self.client.get(ruta), "Carne · 15 g")
        self.assertContains(self.client.post(ruta, {
            "insumo": self.carne.pk, "tipo": "merma", "cantidad": 1000, "motivo": "Descarte",
        }), "Existencias insuficientes")


class ConcurrenciaTest(TransactionTestCase):
    def test_dos_inicios_simultaneos_descuentan_una_vez(self):
        if connection.vendor == "sqlite" and connection.creation.is_in_memory_db(connection.settings_dict["NAME"]):
            self.skipTest("Define TACO_TEST_DB para probar concurrencia con SQLite en archivo.")
        usuario, mesa, plato, carne, tortillas = datos_prueba()
        pedido = enviar_pedido(mesa=mesa, cantidades={plato.pk: 2}, observaciones="", usuario=usuario, token=uuid4())
        puerta = Barrier(2, timeout=5)

        def iniciar():
            try:
                puerta.wait()
                return cambiar_estado(pedido_id=pedido.pk, estado=Estado.PREPARACION, usuario=usuario).estado
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as ejecutor:
            self.assertEqual(list(ejecutor.map(lambda _: iniciar(), range(2))), [Estado.PREPARACION] * 2)
        carne.refresh_from_db()
        tortillas.refresh_from_db()
        self.assertEqual((carne.stock, tortillas.stock), (140, 1))
        self.assertEqual(Movimiento.objects.filter(pedido=pedido).count(), 2)
        self.assertEqual(CambioEstado.objects.filter(pedido=pedido, estado=Estado.PREPARACION).count(), 1)
