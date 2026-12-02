from django import forms

from .models import Insumo, Mesa, Movimiento


class FormPedido(forms.Form):
    mesa = forms.ModelChoiceField(label="Mesa", queryset=Mesa.objects.filter(activa=True))
    token = forms.UUIDField(widget=forms.HiddenInput)
    observaciones = forms.CharField(required=False, max_length=240, label="Observaciones",
                                    widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Ej. Sin cebolla"}))

    def __init__(self, *args, platos, **kwargs):
        super().__init__(*args, **kwargs)
        for plato in platos:
            self.fields[f"plato_{plato.pk}"] = forms.IntegerField(
                min_value=0, max_value=99, required=False, label=plato.nombre,
                widget=forms.NumberInput(attrs={"placeholder": "0", "inputmode": "numeric"}),
            )

    @property
    def cantidades(self):
        return {int(nombre.removeprefix("plato_")): cantidad
                for nombre, cantidad in self.cleaned_data.items()
                if nombre.startswith("plato_") and cantidad}


class FormMotivo(forms.Form):
    motivo = forms.CharField(label="Motivo", required=False, max_length=240)


class FormMovimiento(forms.Form):
    insumo = forms.ModelChoiceField(label="Insumo", queryset=Insumo.objects.order_by("nombre"))
    tipo = forms.ChoiceField(label="Tipo", choices=[])
    cantidad = forms.IntegerField(min_value=-999999, max_value=999999,
                                  label="Cantidad en la unidad base")
    motivo = forms.CharField(max_length=240, label="Motivo")

    def __init__(self, *args, es_admin, **kwargs):
        super().__init__(*args, **kwargs)
        permitidos = {Movimiento.Tipo.ENTRADA, Movimiento.Tipo.MERMA}
        if es_admin:
            permitidos.add(Movimiento.Tipo.AJUSTE)
        self.fields["tipo"].choices = [(tipo, etiqueta) for tipo, etiqueta in Movimiento.Tipo.choices
                                      if tipo in permitidos]

    def clean(self):
        datos = super().clean()
        tipo, cantidad = datos.get("tipo"), datos.get("cantidad")
        if cantidad == 0 or (cantidad is not None and cantidad < 0 and tipo != Movimiento.Tipo.AJUSTE):
            self.add_error("cantidad", "Ingresa una cantidad positiva. Los ajustes admiten ambos signos.")
        elif tipo == Movimiento.Tipo.MERMA and cantidad is not None:
            datos["cantidad"] = -cantidad
        return datos


class FormFechas(forms.Form):
    desde = forms.DateField(label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    hasta = forms.DateField(label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        datos = super().clean()
        if datos.get("desde") and datos.get("hasta") and datos["desde"] > datos["hasta"]:
            self.add_error("hasta", "La fecha final debe ser igual o posterior a la inicial.")
        return datos

    def aplicar(self, consulta):
        if self.cleaned_data.get("desde"):
            consulta = consulta.filter(fecha__date__gte=self.cleaned_data["desde"])
        if self.cleaned_data.get("hasta"):
            consulta = consulta.filter(fecha__date__lte=self.cleaned_data["hasta"])
        return consulta
