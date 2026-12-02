from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Mesa(models.Model):
    numero = models.PositiveSmallIntegerField(unique=True, validators=[MinValueValidator(1)])
    activa = models.BooleanField(default=True)

    def __str__(self):
        return f"Mesa {self.numero}"


class Insumo(models.Model):
    class Unidad(models.TextChoices):
        GRAMOS = "g", "Gramos"
        MILILITROS = "ml", "Mililitros"
        UNIDADES = "u", "Unidades"

    nombre = models.CharField(max_length=100, unique=True)
    unidad = models.CharField(max_length=2, choices=Unidad)
    stock = models.PositiveIntegerField(default=0, editable=False)
    minimo = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.nombre

    @property
    def bajo(self):
        return self.stock <= self.minimo


class Plato(models.Model):
    categoria = models.CharField(max_length=60)
    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.CharField(max_length=240)
    precio = models.DecimalField(max_digits=7, decimal_places=2, validators=[MinValueValidator(0)])
    publicado = models.BooleanField(default=True)
    disponible = models.BooleanField(default=True)

    class Meta:
        ordering = ["categoria", "nombre"]

    def __str__(self):
        return self.nombre


class Receta(models.Model):
    plato = models.ForeignKey(Plato, on_delete=models.CASCADE, related_name="receta")
    insumo = models.ForeignKey(Insumo, on_delete=models.PROTECT)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["plato", "insumo"], name="receta_insumo_unico"),
            models.CheckConstraint(condition=models.Q(cantidad__gt=0), name="receta_cantidad_positiva"),
        ]


class Pedido(models.Model):
    class Estado(models.TextChoices):
        ENVIADO = "enviado", "Enviado"
        PREPARACION = "preparacion", "En preparación"
        LISTO = "listo", "Listo"
        ENTREGADO = "entregado", "Entregado"
        ANULADO = "anulado", "Anulado"

    mesa = models.ForeignKey(Mesa, on_delete=models.PROTECT)
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    token_envio = models.UUIDField(unique=True, editable=False)
    observaciones = models.CharField(max_length=240, blank=True)
    estado = models.CharField(max_length=15, choices=Estado, default=Estado.ENVIADO, db_index=True)
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)

    @property
    def codigo(self):
        return f"TC-{self.pk:04d}"

    @property
    def total(self):
        return sum(detalle.subtotal for detalle in self.detalles.all())


class Detalle(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="detalles")
    plato = models.ForeignKey(Plato, on_delete=models.PROTECT)
    nombre = models.CharField(max_length=100)
    cantidad = models.PositiveSmallIntegerField()
    precio = models.DecimalField(max_digits=7, decimal_places=2)

    @property
    def subtotal(self):
        return self.cantidad * self.precio


class CambioEstado(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, related_name="cambios")
    estado = models.CharField(max_length=15, choices=Pedido.Estado)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    motivo = models.CharField(max_length=240, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)


class Movimiento(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "entrada", "Entrada"
        MERMA = "merma", "Merma"
        AJUSTE = "ajuste", "Ajuste"
        CONSUMO = "consumo", "Consumo"

    insumo = models.ForeignKey(Insumo, on_delete=models.PROTECT)
    tipo = models.CharField(max_length=8, choices=Tipo)
    cantidad = models.IntegerField(help_text="Variación con signo")
    saldo = models.PositiveIntegerField()
    pedido = models.ForeignKey(Pedido, on_delete=models.PROTECT, null=True, blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    motivo = models.CharField(max_length=240, blank=True)
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pedido", "insumo"], name="consumo_unico_por_pedido"),
            models.CheckConstraint(condition=~models.Q(cantidad=0), name="movimiento_cantidad_no_nula"),
        ]
