import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from operacion.models import Insumo, Mesa, Movimiento, Plato, Receta
from operacion.roles import ADMIN, COCINA, INVENTARIO, MOZO
from operacion.services import movimiento_manual


class Command(BaseCommand):
    help = "Inicializa una carta, recetas y cuentas ficticias para la demostración local."

    def handle(self, *args, **options):
        if not settings.DEMO_LOCAL:
            raise CommandError("Los datos de demostración requieren TACO_ENV=demo.")
        ruta = settings.BASE_DIR / ".credenciales-demo.txt"
        with transaction.atomic():
            cuentas = self.crear_cuentas()
            self.crear_carta(cuentas[0][0])
            if any(clave for _, clave in cuentas):
                previa = ruta.read_text(encoding="utf-8").splitlines() if ruta.exists() else []
                claves = dict(linea.split("  ", 1) for linea in previa if "  " in linea)
                for usuario, clave in cuentas:
                    if clave:
                        claves[usuario.username] = clave
                ruta.write_text("\n".join(f"{usuario}  {clave}" for usuario, clave in claves.items()) + "\n",
                                encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Datos de demostración disponibles. Cuentas: {ruta}"))

    def crear_cuentas(self):
        cuentas = []
        for rol, nombre in ((ADMIN, "admin_demo"), (MOZO, "mozo_demo"),
                            (COCINA, "cocina_demo"), (INVENTARIO, "inventario_demo")):
            grupo, _ = Group.objects.get_or_create(name=rol)
            usuario, nuevo = get_user_model().objects.get_or_create(username=nombre)
            clave = ""
            if nuevo:
                clave = secrets.token_urlsafe(15)
                usuario.set_password(clave)
                usuario.is_staff = usuario.is_superuser = rol == ADMIN
                usuario.save()
                usuario.groups.add(grupo)
            cuentas.append((usuario, clave))
        return cuentas

    def crear_carta(self, usuario):
        for numero in range(1, 7):
            Mesa.objects.get_or_create(numero=numero)
        insumos = {}
        for nombre, unidad, stock, minimo in (
            ("Carne sazonada", "g", 3000, 500), ("Tortilla", "u", 45, 10),
            ("Piña", "g", 800, 100), ("Cebolla", "g", 650, 100),
            ("Champiñones", "g", 300, 300), ("Agua de jamaica", "ml", 3000, 500),
        ):
            insumo, nuevo = Insumo.objects.get_or_create(nombre=nombre, defaults={"unidad": unidad, "minimo": minimo})
            if nuevo:
                movimiento_manual(insumo=insumo, tipo=Movimiento.Tipo.ENTRADA, cantidad=stock,
                                  usuario=usuario, motivo="Inventario inicial de demostración")
            insumos[nombre] = insumo
        for nombre, categoria, descripcion, precio, disponible, receta in (
            ("Taco al pastor", "Tacos", "Carne sazonada, piña, cebolla y tortilla de maíz.",
             "8.50", True, {"Carne sazonada": 80, "Tortilla": 1, "Piña": 20, "Cebolla": 10}),
            ("Taco de champiñones", "Tacos", "Champiñones salteados y cebolla en tortilla de maíz.",
             "7.50", True, {"Champiñones": 70, "Tortilla": 1, "Cebolla": 10}),
            ("Taco de carne", "Tacos", "Carne sazonada y cebolla en tortilla de maíz.",
             "9.00", True, {"Carne sazonada": 80, "Tortilla": 1, "Cebolla": 10}),
            ("Agua de jamaica", "Bebidas", "Vaso de 350 ml, servido frío.", "5.00", True, {"Agua de jamaica": 350}),
            ("Agua de jamaica grande", "Bebidas", "Vaso de 500 ml, servido frío.",
             "7.00", False, {"Agua de jamaica": 500}),
        ):
            plato, nuevo = Plato.objects.get_or_create(nombre=nombre, defaults={
                "categoria": categoria, "descripcion": descripcion, "precio": precio, "disponible": disponible,
            })
            if nuevo:
                Receta.objects.bulk_create([
                    Receta(plato=plato, insumo=insumos[insumo], cantidad=cantidad)
                    for insumo, cantidad in receta.items()
                ])
