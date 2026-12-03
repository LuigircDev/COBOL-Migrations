# APP-002 · Batch de cobranzas

- **Nivel:** básico/intermedio.
- **Estado:** pendiente de construcción y ejecución.
- **Tipo de documento:** consigna de construcción; no es una especificación extraída.
- **Modalidad:** aplicación autónoma de consola, un proceso por ejecución.

## Objetivo y contexto

Construir un proceso COBOL que lea cobranzas de ancho fijo y separe registros
aceptados de rechazos, con resultados reproducibles y totales de control.
Cada ejecución representa un lote independiente: no existe maestro de clientes
ni se consulta un servicio externo para comprobar sus identificadores.
El ejercicio practica archivos secuenciales, validación y recuperación por fila.

## MVP y forma de ejecución

El contrato de invocación es `batch <entrada> <aceptadas> <rechazos> <resumen>`.
La sintaxis concreta del ejecutable se documentará al construirlo.
Usar, por ejemplo, `fixtures/lote.txt`, `output/aceptadas.txt`,
`output/rechazos.csv` y `output/resumen.txt`, todos dentro de esta aplicación.
Las cuatro rutas deben ser distintas; las carpetas de salida deben existir.
No se permiten rutas de salida que coincidan con la entrada.
El MVP incluye validaciones, duplicados, controles y códigos de salida.
No incluye base de datos, concurrencia, reinicios ni acumulación entre lotes.

## Entrada: registros de 32 bytes

Los offsets son **1-based** y excluyen el terminador de línea.
Cada registro representa una cobranza; no hay encabezados ni trailers.
Los caracteres admitidos en campos son dígitos ASCII `0` a `9`.
El archivo es ASCII sin BOM; se admiten líneas terminadas en LF o CRLF,
incluso mezcladas. Un CR aislado es contenido y hace inválida la fila.

| Campo | Inicio | Fin | Longitud | Interpretación |
|---|---:|---:|---:|---|
| ID de cobranza | 1 | 10 | 10 | Identificador no nulo |
| ID de cliente | 11 | 16 | 6 | Identificador no nulo |
| Fecha | 17 | 24 | 8 | `YYYYMMDD` |
| Importe | 25 | 32 | 8 | Centavos enteros, sin separador |

Ejemplo exacto: `00000000010000012024022900000125`.
Representa cobranza `0000000001`, cliente `000001`, fecha `20240229`, importe `1.25`.
La fecha debe existir en el calendario gregoriano y estar entre `19000101`
y `20991231`, inclusive. No se compara con la fecha actual del equipo.
El importe está entre `00000001` y `99999999`: de `0.01` a `999999.99`.
Los identificadores no se convierten a una presentación sin ceros iniciales.

## Salidas y códigos

`aceptadas.txt` contiene los mismos 32 bytes de cada fila aceptada, en el orden
de entrada, con un LF tras cada registro y sin BOM. No lleva encabezado.
Si no hay aceptadas, su tamaño es cero.
`rechazos.csv` es ASCII sin BOM, separado por comas y terminado con LF.
Su primera línea es `linea,codigo,raw_hex`; cada fila posterior identifica
el número de línea física, el motivo y los bytes originales en hexadecimal.
`linea` se escribe en decimal sin ceros iniciales; los otros dos campos siempre
van entre comillas dobles; una comilla interna se duplicaría según CSV.
`raw_hex` usa dos dígitos hexadecimales mayúsculos por byte, sin EOL ni espacios.
Una línea vacía se representa con `raw_hex` vacío; no se altera su evidencia.
Ejemplo: `2,"LONGITUD",""` representa una segunda línea vacía.
`resumen.txt` contiene, en este orden, cinco líneas ASCII `clave=valor` con LF:
`leidas`, `aceptadas`, `rechazadas`, `total_centavos` y `total_importe`.
Los contadores y centavos son enteros decimales sin relleno; `total_importe`
usa punto y exactamente dos decimales. Un lote vacío tiene importes `0` y `0.00`.

| Código de proceso | Significado |
|---:|---|
| 0 | Lote completo, sin filas rechazadas; incluye archivo vacío |
| 2 | Lote completo, con una o más filas rechazadas |
| 1 | Fallo fatal de argumentos, límites o entrada/salida |

Los errores fatales se informan por stderr con operación, ruta y causa;
cuando existe un `FILE STATUS`, se incluye su valor real.

## Reglas de construcción

- **APP-002-BR-001:** contar una leída por línea física, aun si está vacía.
  El EOF tras el último LF no crea otra fila. Una última fila sin EOL se procesa.
- **APP-002-BR-002:** validar en este orden: longitud exacta, caracteres,
  ID cobranza no cero, ID cliente no cero, fecha, importe y duplicado.
  Informar solo el primer motivo: `LONGITUD`, `CARACTERES`, `ID_COBRANZA`,
  `ID_CLIENTE`, `FECHA`, `IMPORTE` o `DUPLICADO`.
- **APP-002-BR-003:** una fila inválida se rechaza y el lote continúa.
  No cuenta en importe total y no reserva su ID de cobranza.
- **APP-002-BR-004:** reservar el ID únicamente cuando la fila supera todas
  las validaciones y se acepta. Su siguiente aparición válida se rechaza como
  `DUPLICADO`, aunque cliente, fecha o importe difieran; nunca reemplaza la primera.
- **APP-002-BR-005:** la detección de duplicados es interna al lote y respeta
  el orden físico; no se deduplican clientes ni se ordena la salida.
- **APP-002-BR-006:** verificar `leidas = aceptadas + rechazadas` y sumar
  exclusivamente importes aceptados con aritmética decimal exacta de centavos.
- **APP-002-BR-007:** admitir como máximo 100000 líneas, 128 bytes de contenido
  por línea y 13000000 bytes de entrada incluyendo EOL. Superarlos es fatal.
  Una longitud entre 0 y 128 distinta de 32 produce rechazo por fila.
- **APP-002-BR-008:** los contadores admiten `0..100000` y el total admite
  `0..9999999900000` centavos (`99999999000.00`), sin truncamiento ni overflow.
  El máximo es conservador: los duplicados pueden reducir el total real.
- **APP-002-BR-009:** entrada inexistente o ilegible es fatal. Si cualquiera
  de las tres salidas ya existe, fallar antes de escribir y no sobrescribirla.
- **APP-002-BR-010:** comprobar argumentos, rutas, existencia de salidas y
  límites de entrada antes de publicar resultados; no modificar la entrada.
- **APP-002-BR-011:** comprobar cada apertura, lectura, escritura y cierre.
  EOF es terminación normal; cualquier otro error de I/O detiene el proceso.
  No presentar archivos incompletos como un lote terminado ni emitir código 0 o 2.
  Documentar temporales usados; ante fallo, conservar solo evidencia identificada
  como incompleta y permitir una nueva ejecución con otras rutas de salida.

## Flujo esperado

1. Validar invocación y precondiciones; comprobar límites sin publicar salidas.
2. Abrir archivos, inicializar contadores, total y conjunto de IDs aceptados.
3. Leer una fila, validar, registrar aceptación o rechazo y actualizar controles.
4. Al EOF, verificar invariantes, escribir resumen y comprobar todos los cierres.
5. Publicar resultados completos y devolver el código correspondiente.

## Fixture y criterios de aceptación

Guardar entradas sintéticas en `fixtures/` y resultados esperados en `fixtures/expected/`.
Las barras de los ejemplos siguientes separan campos para leerlos: no van en el archivo.

- **APP-002-AC-001:** `0000000001|000001|20240229|00000125` seguido de
  `0000000002|000002|20240301|00000275` da 2 leídas, 2 aceptadas, 0 rechazadas,
  total `400` centavos y `4.00`, código 0 y orden original.
- **APP-002-AC-002:** usar `20230229` en una fila produce `FECHA`; usar
  `20240229` la acepta. `18991231` y `21000101` se rechazan por `FECHA`.
- **APP-002-AC-003:** con IDs distintos, importes `00000000`, `00000001` y
  `99999999` dan 3 leídas, 2 aceptadas, 1 rechazada y total `100000000` / `1000000.00`.
- **APP-002-AC-004:** dos filas válidas con ID `0000000001` e importes `125`
  y `275` centavos aceptan solo la primera: total `125`, código 2, `DUPLICADO`.
- **APP-002-AC-005:** una fila del mismo ID con fecha inválida y después otra
  válida de `125` centavos producen un rechazo y una aceptación: total `125`.
- **APP-002-AC-006:** una fila válida con CRLF y otra con LF y EOF final dan
  exactamente 2 leídas; ambas salidas de registros usan exclusivamente LF.
- **APP-002-AC-007:** archivo vacío produce contadores cero y código 0;
  una línea vacía seguida de una válida de `0.01` da 2 leídas, 1 rechazo y total `1`.
- **APP-002-AC-008:** una última fila válida sin EOL se acepta una sola vez;
  un BOM inicial y un carácter no ASCII causan rechazo de la fila afectada.
- **APP-002-AC-009:** entrada inexistente o salida preexistente dan código 1;
  verificar que la salida preexistente conserva exactamente sus bytes.
- **APP-002-AC-010:** 100001 líneas o una línea de 129 bytes dan código 1;
  un fallo de escritura inducido también es fatal y no declara lote completo.

## Temas COBOL y entregables

Practicar `SELECT`, archivos secuenciales, `FILE STATUS`, `READ`, EOF, `WRITE`,
campos alfanuméricos, `PIC` numéricos, validación previa a conversiones y totales.
Entregar código en `cobol/`, fixtures, evidencia en `evidence/` y comandos reproducibles.
Documentar compilador, dialecto, layout y decisiones en archivos dentro de esta aplicación.
Como extensiones futuras: maestro de clientes, trailers de control y reinicio por checkpoints.

## Migración con SDD

Seguir [el sistema de agentes](../agent-system/README.md). Este README es la
consigna del autor y permanece oculto al analista durante la primera extracción.
Después de construir y ejecutar COBOL, generar `specs/` desde código y evidencia;
contrastar después con esta consigna y registrar divergencias sin ocultarlas.
El catálogo permanece vacío hasta registrar funcionalidades realmente extraídas.
La versión .NET en `dotnet/` deberá preservar bytes, reglas, controles y códigos;
QA comparará ambos ejecutables con los mismos fixtures y condiciones.
