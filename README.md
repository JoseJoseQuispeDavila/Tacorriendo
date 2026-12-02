# Tacorriendo

Aplicación web para la gestión de pedidos e inventario de una taquería. Proyecto de Ingeniería de Software (SIS021), semestre 2026-II. El alcance se basa en el Aporte I del equipo.

## Demostración en Windows

1. Ejecuta `Iniciar.cmd` y abre [la carta](http://127.0.0.1:8016/) o [el acceso del personal](http://127.0.0.1:8016/ingreso/).
2. Usa las cuentas de `.credenciales-demo.txt`. El inicializador crea contraseñas aleatorias para administración, mozo, cocina e inventario. Guarda este archivo localmente.
3. Como mozo, envía dos tacos al pastor para la mesa 3 con la nota «Sin cebolla».
4. Como cocina, actualiza la cola, inicia la preparación y marca la comanda como lista.
5. Como mozo, actualiza pedidos y confirma la entrega.
6. En inventario, comprueba el consumo de 160 g de carne y 2 tortillas, junto con los demás insumos de la receta. La receta estándar se descuenta completa y la observación queda visible en cocina. Ajusta diferencias físicas desde la cuenta de administración si corresponde.
7. Desde el panel administrativo abre la carta y el código QR de la mesa 3. El cliente puede abrir la carta sin cuenta.

Los platos, las recetas, el stock inicial y las cuentas de esta instalación son datos ficticios. Para probar con varios roles a la vez, abre perfiles de navegador distintos o cierra sesión entre cada paso.

### Prueba en un celular conectado a la misma red

Usa la IP local del equipo anfitrión como valor de `TACO_HOSTS` y como origen de `TACO_PUBLIC_URL`. Ejecuta el servidor de demostración con esa IP como dirección de escucha y confirma que el laboratorio permite la conexión entre dispositivos. Por ejemplo, sustituye la dirección de esta configuración por la del equipo.

```powershell
$env:TACO_HOSTS = "192.168.1.30"
$env:TACO_PUBLIC_URL = "http://192.168.1.30:8016"
.\.venv\Scripts\python.exe manage.py runserver --insecure --noreload 192.168.1.30:8016
```

Las cuentas de demostración se configuran para una prueba local controlada. Para usar el sistema con una operación real, configura cuentas individuales, PostgreSQL, un servidor WSGI y HTTPS. Establece `TACO_ENV=produccion`, `TACO_SECRET`, `TACO_HOSTS`, `TACO_PUBLIC_URL` y las variables `TACO_DB_NAME`, `TACO_DB_USER`, `TACO_DB_PASSWORD`, `TACO_DB_HOST` y `TACO_DB_PORT`. Sirve el contenido generado por `manage.py collectstatic` con el servidor de despliegue. La aplicación usa SQLite por defecto en la demostración. Consulta los requisitos de los motores en la [documentación de Django](https://docs.djangoproject.com/en/5.2/ref/databases/).

## Arquitectura y reglas

- Django renderiza las pantallas y controla las sesiones, la protección CSRF y los permisos en el servidor. Cliente accede a la carta pública. Mozo, cocina, inventario y administración tienen permisos distintos.
- `operacion/models.py` vincula mesa, pedido, detalle, plato, receta e insumo. Pedido y movimiento conservan la autoría. El detalle guarda el nombre y precio al enviar la comanda.
- `operacion/services.py` concentra las transiciones y movimientos. Iniciar cocina actualiza el estado y registra cada insumo en una transacción. El bloqueo de escritura de SQLite o el bloqueo de filas con PostgreSQL serializa los intentos. Si falta stock, se revierte toda la operación.
- La disponibilidad de carta se gestiona desde administración. Cocina comprueba las existencias al iniciar preparación. Las cantidades de inventario se registran como enteros en gramos, mililitros o unidades.

## Trazabilidad con la rúbrica

| Requisitos del Aporte I | Pantalla o regla | Evidencia de esta versión |
| --- | --- | --- |
| RF-01 a RF-02 | Carta pública por categoría y mesa, QR por mesa | Carga de carta y respuesta PNG en el flujo integrado |
| RF-03 a RF-07 | Comandas por mesa, historial e inicio, entrega y anulación según el estado | Flujo completo con roles, reintento de envío y anulación con motivo |
| RF-09 a RF-14 | Insumos, recetas, movimientos, mínimos y administración | Consumo de receta, reversión por stock insuficiente, mínimos, mermas y verificación de permisos |
| RF-15 | Fechas e informe de mermas por insumo | Suma de dos mermas en la pantalla de inventario |
| RF-16 y RNF-02 | Autenticación y autorización por rol | Acciones rechazadas a usuarios sin permisos |
| RNF-01 y RNF-04 | Diseño adaptable y transacciones de inventario | Diseño de una columna en móvil y prueba de concurrencia con una base SQLite en archivo |
| ODS 12 | Registro de mermas por insumo con unidad de medida | El reporte proporciona datos para comparar períodos. El impacto requiere una línea base y datos del negocio |

RF-08 (seguimiento por el cliente) y RF-17 (instalación como PWA) quedaron condicionados a validación en el Aporte I. La entrega académica también requiere los diagramas UML, un repositorio del equipo con evidencia de aportes individuales, mediciones en laboratorio, validación con el negocio y manuales finales.

## Pruebas

```powershell
$env:TACO_TEST_DB = Join-Path ([IO.Path]::GetTempPath()) ("tacorriendo-" + [guid]::NewGuid() + ".sqlite3")
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test --noinput -v 2
```

Genera el respaldo de SQLite con el servidor detenido. Copia `tacorriendo.sqlite3` y, para comprobar una restauración, apunta `TACO_SQLITE_PATH` a la copia. Compara al menos una comanda, su historial y los saldos asociados. Para PostgreSQL usa un respaldo y restauración compatibles con su versión y configuración.
