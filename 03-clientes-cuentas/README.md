# APP-003 · Clientes y cuentas
- **Nivel:** intermedio.
- **Estado:** pendiente de construcción y ejecución.
- **Tipo de documento:** consigna de construcción; no es una especificación extraída.
- **Modalidad:** consola autónoma, monousuario, un comando por ejecución.

## Objetivo y contexto

Construir un pequeño sistema persistente con maestros COBOL indexados de clientes
y cuentas. Practicar claves, estados y validación antes de escribir, conservando
la integridad referencial y el historial de registros cerrados o inactivos.
No depende del batch anterior ni comparte sus archivos de datos.

## MVP y forma de ejecución

Usar `clientes <directorio-datos> <comando> [argumentos]` como contrato de invocación.
Documentar la sintaxis concreta al construir el ejecutable; nombres con espacios
se pasan como un solo argumento mediante las comillas de la consola.
El directorio puede ser, por ejemplo, `data/escenario-01/` dentro de esta aplicación.
Cada comando termina antes de ejecutar otro; el MVP no admite procesos concurrentes.
Los listados incluyen registros activos/inactivos o abiertos/cerrados y se ordenan por ID.
No hay transferencias, transacciones multicuenta, borrado físico ni reactivaciones.
No se requiere menú interactivo, confirmaciones ni reloj del sistema.

## Datos persistentes e interfaces

El origen usa dos archivos **INDEXADOS**, `clientes.dat` y `cuentas.dat`, con
claves primarias únicas. Sus archivos auxiliares dependen del runtime COBOL.
Las longitudes siguientes describen campos lógicos del registro, no el formato
propietario de los contenedores indexados ni sus archivos auxiliares.

| Maestro | Campo | Longitud lógica | Contenido |
|---|---|---:|---|
| Clientes | ID cliente, clave | 6 | Dígitos ASCII, distinto de `000000` |
| Clientes | Estado | 1 | `A` activo, `I` inactivo |
| Clientes | Nombre | 40 | Nombre normalizado, rellenado a derecha con espacios |
| Cuentas | ID cuenta, clave | 8 | Dígitos ASCII, distinto de `00000000` |
| Cuentas | ID cliente | 6 | Referencia a un cliente existente |
| Cuentas | Estado | 1 | `A` abierta, `C` cerrada |
| Cuentas | Saldo | 8 | Centavos enteros `00000000..99999999` |

Para este ejercicio usar campos `DISPLAY` ASCII en registros de 47 y 23 posiciones
respectivamente; documentar la configuración del runtime que lo hace efectivo.
Los IDs se reciben y muestran con longitud exacta y todos sus ceros iniciales.
Los importes de comandos son ocho dígitos de centavos; no llevan signo ni separador.
El saldo admite `0.00..999999.99`; acreditar y debitar exigen `0.01..999999.99`.
El nombre, tras quitar exclusivamente espacios ASCII exteriores, tiene 3 a 40
caracteres de `A-Z`, `a-z`, espacio, guion o punto. No admitir tabulaciones ni tildes.
Conservar mayúsculas, espacios interiores consecutivos, guiones y puntos.

| Comando | Argumentos adicionales | Resultado de éxito |
|---|---|---|
| `inicializar` | ninguno | Crea ambos maestros vacíos |
| `alta-cliente` | `<cliente6> <nombre>` | Cliente activo nuevo |
| `consultar-cliente` | `<cliente6>` | ID, estado y nombre |
| `actualizar-nombre` | `<cliente6> <nombre>` | Sustituye nombre de cliente activo |
| `inactivar-cliente` | `<cliente6>` | Cambia estado a inactivo |
| `abrir-cuenta` | `<cuenta8> <cliente6>` | Cuenta abierta con saldo cero |
| `consultar-cuenta` | `<cuenta8>` | ID, cliente, estado y saldo |
| `cerrar-cuenta` | `<cuenta8>` | Cambia estado a cerrada |
| `acreditar` | `<cuenta8> <centavos8>` | Incrementa saldo |
| `debitar` | `<cuenta8> <centavos8>` | Reduce saldo |
| `listar-clientes` | ninguno | Todos los clientes por ID |
| `listar-cuentas` | ninguno | Todas las cuentas por ID |

## Salidas observables

stdout es ASCII sin BOM y usa LF; no incluye preguntas, menús ni mensajes de progreso.
Preparar consultas y listados completos antes de emitirlos; si se detecta un error
de integridad durante el recorrido o un cierre de archivo fallido, stdout sigue vacío.
Una consulta/listado de cliente genera `CLIENTE|000001|A|Ana Perez`.
Una cuenta genera `CUENTA|00000001|000001|A|00000125`, con saldo en centavos.
El nombre se muestra sin relleno exterior. Los caracteres admitidos nunca contienen `|`.
Los listados vacíos tienen salida vacía; toda fila no vacía termina con LF.
Una mutación exitosa emite `OK|<comando>|<id>`; inicializar emite `OK|inicializar`.
El código de proceso es 0 para éxito, 2 para rechazo funcional o argumentos
inválidos y 1 para fallos de archivos o entorno. En error stdout queda vacío.
stderr contiene `ERROR|<motivo>` y, para archivos, operación, ruta y `FILE STATUS`
real cuando exista. Un rechazo funcional no modifica ningún registro.

## Reglas de construcción

- **APP-003-BR-001:** validar cantidad de argumentos, formato de IDs y formato
  de nombre/importe antes de buscar registros; un ID de longitud incorrecta
  no se rellena ni convierte. Informar `ARGUMENTOS`, `ID`, `NOMBRE` o `IMPORTE`.
- **APP-003-BR-002:** un alta usa una clave nunca registrada; claves existentes
  activas o históricas se rechazan como `DUPLICADO`. Nunca reutilizar IDs.
- **APP-003-BR-003:** consultar o modificar una clave inexistente devuelve
  `NO_EXISTE`. Para abrir cuenta, comprobar primero duplicado de cuenta,
  luego existencia del cliente y después estado activo del cliente.
- **APP-003-BR-004:** actualizar nombre requiere cliente activo; un cliente
  inactivo produce `CLIENTE_INACTIVO`. Consultar/listar permite todos los estados.
- **APP-003-BR-005:** abrir cuenta requiere cliente activo y crea saldo cero.
  Ninguna cuenta puede referenciar un cliente inexistente.
- **APP-003-BR-006:** acreditar/debitar requieren cuenta abierta y cliente
  existente activo; una vez comprobada la integridad persistida, verificar
  estado de cuenta y luego de cliente antes de comprobar el nuevo saldo.
  Una cuenta cerrada produce `CUENTA_CERRADA` y no acepta movimientos.
- **APP-003-BR-007:** todo movimiento es estrictamente positivo. Debitar más
  que el saldo devuelve `FONDOS_INSUFICIENTES`; acreditar por encima del máximo
  devuelve `SALDO_EXCEDIDO`. Ambos conservan íntegramente el saldo anterior.
- **APP-003-BR-008:** cerrar cuenta requiere estado abierto y saldo exactamente
  cero; de lo contrario devolver `CUENTA_CERRADA` o `SALDO_NO_CERO`, en ese orden.
  No cerrar ni vaciar saldo automáticamente; conservar el registro cerrado.
- **APP-003-BR-009:** inactivar requiere cliente activo, ninguna cuenta abierta
  vinculada y todas sus cuentas con saldo cero. Comprobar primero la integridad
  de las cuentas vinculadas y después la ausencia de cuentas abiertas
  (`CUENTAS_ABIERTAS`); sin cuentas se permite. Una cuenta cerrada con saldo
  no cero es un error fatal de integridad, no un rechazo funcional de inactivación.
  No cerrar cuentas automáticamente. Un cliente ya inactivo rechaza la operación
  con `CLIENTE_INACTIVO`.
- **APP-003-BR-010:** comprobar todas las precondiciones antes de `WRITE` o
  `REWRITE`; cada comando modifica como máximo un registro de un maestro.
  No se infieren transacciones multicuenta ni recuperación ante caída en este MVP.
- **APP-003-BR-011:** `inicializar` requiere directorio existente y ambos
  maestros y sus auxiliares ausentes; si existe alguno, fallar sin sobrescribir.
  Documentar los nombres auxiliares del runtime para comprobar esta precondición.
  Si la creación parcial falla, reportarla y no declarar inicialización exitosa.
- **APP-003-BR-012:** otros comandos exigen ambos maestros existentes, legibles
  y compatibles. Nunca recrear un archivo ausente, corrupto o incompatible.
  Una referencia inexistente o estado/saldo persistido imposible es error fatal
  de integridad; no repararlo ni saltarlo silenciosamente en un listado.
  Comprobar integridad de los registros leídos y sus relaciones antes de evaluar
  precondiciones funcionales: cuenta cerrada con saldo no cero, cuenta que apunta
  a un cliente ausente o cuenta abierta de cliente inactivo son fallos fatales,
  aunque otra condición pudiera producir `CUENTA_CERRADA` o `CLIENTE_INACTIVO`.
  La ausencia de una clave solicitada por el usuario sigue siendo `NO_EXISTE`;
  distinguirla de una referencia persistida rota.
- **APP-003-BR-013:** comprobar aperturas, búsquedas, recorridos, escrituras y
  cierres mediante `FILE STATUS`. Fin normal de recorrido no es error.
  Ante I/O fatal, detener e informar la operación; no prometer reversión si
  una escritura pudo completarse. Documentar cómo inspeccionar el estado resultante.

## Flujo esperado

1. Validar comando y argumentos; abrir y comprobar maestros cuando corresponda.
2. Buscar claves, validar relaciones y evaluar las precondiciones del comando.
3. Calcular el nuevo estado en memoria sin truncamiento ni desbordamiento.
4. Escribir solo tras validar; comprobar resultado y cerrar archivos.
5. Emitir salida de éxito solo después de los cierres comprobados.

## Fixture y criterios de aceptación

Guardar escenarios reproducibles en `fixtures/`; cada escenario empieza en un
directorio vacío propio y conserva comandos y resultados en `evidence/`.
Fixture base: inicializar; crear `000001` / `Ana Perez` y `000002` / `Luis Diaz`;
abrir `00000001` y `00000002` para `000001`, ambas con saldo cero.
Cada criterio usa una copia independiente del fixture base, salvo preparación
expresa; los criterios no heredan los cambios de casos anteriores.

- **APP-003-AC-001:** el fixture conserva ceros iniciales, clientes activos y
  cuentas abiertas; después de terminar y relanzar el proceso los datos persisten.
- **APP-003-AC-002:** alta repetida de `000001` rechaza como `DUPLICADO`;
  consulta de `000099` devuelve `NO_EXISTE`; el maestro no cambia.
- **APP-003-AC-003:** nombre `  Ana  Perez  ` queda `Ana  Perez`; longitud 2,
  41 caracteres o `José` se rechazan. Longitudes normalizadas 3 y 40 se aceptan.
- **APP-003-AC-004:** abrir cuenta para `000099` rechaza sin crearla;
  inactivar `000002` sin cuentas permite luego probar `CLIENTE_INACTIVO` al abrir.
- **APP-003-AC-005:** acreditar `00000125` y después `00000275` en `00000001`
  deja `00000400`; debitar `00000150` deja `00000250`, exactamente `2.50`.
- **APP-003-AC-006:** preparar el fixture acreditando `00000250` en `00000001`;
  debitar `00000251` de ese saldo rechaza sin cambio;
  acreditar/debitar `00000000`, un negativo o un importe con punto también rechaza.
- **APP-003-AC-007:** desde saldo cero, acreditar `99999999` deja `999999.99`;
  acreditar `00000001` adicional rechaza; debitar `99999999` devuelve saldo cero.
- **APP-003-AC-008:** preparar el fixture acreditando `00000250` en `00000001`;
  cerrar esa cuenta rechaza; debitar ese saldo
  permite cerrarla. Un movimiento posterior rechaza y la consulta aún la muestra.
- **APP-003-AC-009:** inactivar `000001` con una cuenta abierta de saldo cero
  rechaza; cerrar ambas cuentas con saldo cero permite inactivarlo sin borrarlas.
- **APP-003-AC-010:** listar tras altas en orden inverso devuelve claves ascendentes;
  los históricos permanecen visibles y no permiten reutilizar sus identificadores.
- **APP-003-AC-011:** maestro ausente/corrupto, directorio inválido o error de
  escritura inducido devuelve 1; no se recrean archivos ni se declara éxito.
- **APP-003-AC-012:** repetir `inicializar` o encontrar solo un maestro existente
  falla sin sobrescribir; verificar bytes y registros previos en almacenamiento sano.
- **APP-003-AC-013:** un fixture de integridad controlado con cuenta cerrada de
  saldo no cero o referencia persistida rota produce código 1 antes de rechazos
  funcionales, sin modificar ni reparar registros.

## Temas COBOL, entregables y límites

Practicar `ORGANIZATION INDEXED`, claves, acceso aleatorio/dinámico, `START`,
`READ NEXT`, `WRITE`, `REWRITE`, búsquedas referenciales y `FILE STATUS`.
Entregar código en `cobol/`, comandos de construcción, fixtures y evidencia.
Documentar formato lógico, runtime, nombres auxiliares y configuración dentro de esta aplicación.
No modificar archivos indexados a mano para simular operaciones de negocio.
Extensiones futuras separadas: reactivación, historial de movimientos, concurrencia
y transferencias con atomicidad; no incorporarlas a esta etapa.

## Migración con SDD

Seguir [el sistema de agentes](../agent-system/README.md). Este README es la
consigna del autor; ocultarlo al analista durante su primera extracción.
Generar `specs/` después desde código COBOL y ejecuciones; contrastar la consigna
solo después y registrar divergencias. El catálogo sigue vacío hasta esa extracción.
Implementar .NET en `dotnet/` con almacenamiento configurable que preserve claves,
persistencia, estados, orden, importes y errores. No exigir copiar el formato
propietario indexado: comparar contratos mediante comandos y datos equivalentes.
