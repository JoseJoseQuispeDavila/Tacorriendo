from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path

from operacion import views

urlpatterns = [
    path("", views.carta, name="carta"),
    path("carta/mesa/<int:mesa>/", views.carta, name="carta_mesa"),
    path("carta/mesa/<int:mesa>/qr.png", views.codigo_qr, name="qr"),
    path("ingreso/", auth.LoginView.as_view(template_name="ingreso.html"), name="ingreso"),
    path("salir/", auth.LogoutView.as_view(), name="salir"),
    path("operacion/", views.inicio, name="inicio"),
    path("operacion/panel/", views.panel, name="panel"),
    path("operacion/pedidos/", views.pedidos, name="pedidos"),
    path("operacion/cocina/", views.cocina, name="cocina"),
    path("operacion/inventario/", views.inventario, name="inventario"),
    path("operacion/pedido/<int:pk>/<slug:estado>/", views.actualizar_pedido, name="estado"),
    path("administracion/", admin.site.urls),
]
