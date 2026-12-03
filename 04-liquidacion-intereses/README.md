# APP-004 · Liquidación de intereses

- **Nivel:** intermedio-avanzado; aplicación autónoma de consola en Visual COBOL.
- **Estado:** consigna de construcción; implementación y ejecución pendientes.
- **Dominio:** convención sintética de entrenamiento, sin pretensión de representar un producto financiero real.
- **Coordinación:** [sistema de agentes](../agent-system/README.md).

## Objetivo y MVP

Liquidar interés simple sobre el capital de cada cuenta durante un período explícito.
El ejercicio introduce subprogramas, copybooks compartidos, parámetros por referencia y tablas `OCCURS`.
Usa sus propios archivos: no requiere ejecutar APP-003 ni acceder a sus datos.
El MVP lee un catálogo de tasas y un lote de cuentas; produce liquidaciones, rechazos y totales.
No usa fecha actual, servicios externos ni tasas variables durante el período.

## Archivos y modelo

Las rutas de entrada y el directorio de salida se reciben como argumentos de consola.
El contrato lógico es `intereses <tasas.csv> <cuentas.csv> <directorio-salida>`;
la sintaxis concreta se documentará al construir el ejecutable. El directorio de
salida debe existir y los nombres de los tres archivos son los de la tabla siguiente.
Los archivos son CSV ASCII de 7 bits, sin BOM, comillas, espacios de relleno ni separadores de miles.
Cada archivo usa uniformemente LF o CRLF; no se acepta CR aislado ni mezcla de terminadores.
El último registro puede terminar o no con salto de línea; un salto final no agrega una cuenta.
Toda línea física de datos vacía, también tras la cabecera o al final, genera
`E_COLUMNAS`. Un EOL que termina una fila no crea otra; dos EOL consecutivos al
final sí representan una fila vacía adicional.
Las cabeceras son obligatorias, sensibles a mayúsculas y exactamente las indicadas aquí.
Los campos no admiten comas ni saltos de línea en su contenido; no se implementa CSV con escape.

| Archivo | Cabecera exacta |
|---|---|
| `tasas.csv` | `codigo_tasa,porcentaje_anual` |
| `cuentas.csv` | `cuenta_id,capital,codigo_tasa,desde,hasta` |
| `liquidaciones.csv` | `cuenta_id,capital,codigo_tasa,porcentaje_anual,desde,hasta,dias,interes,capital_final` |
| `rechazos.csv` | `linea,cuenta_id,codigo_error` |
| `totales.csv` | `aceptadas,rechazadas,capital_total,interes_total,capital_final_total` |

`cuenta_id` contiene exactamente ocho dígitos y conserva sus ceros iniciales.
`codigo_tasa` contiene de uno a ocho caracteres `[A-Z0-9]`; la comparación es exacta.
`capital` usa punto y exactamente dos decimales, entre `0.00` y `999999.99`.
`porcentaje_anual` usa punto y exactamente cuatro decimales, entre `0.0000` y `100.0000`.
Importes y tasas no llevan signo ni ceros iniciales adicionales: `0.00` es válido; `00.00` no.
`desde` y `hasta` son fechas gregorianas reales `YYYYMMDD`, con años entre 1900 y 9999.
Las salidas usan ASCII y LF, cabeceras y salto final; importes con dos decimales y tasas con cuatro.
Los contadores y `dias` son enteros sin relleno. Las liquidaciones conservan el orden de aceptación.
`rechazos.csv` conserva el orden de entrada; `linea` es el número físico, contando la cabecera como 1.
En un rechazo, informar el primer campo como ID solo si tiene ocho dígitos; en otro caso dejarlo vacío.

## Reglas de negocio y errores

- **APP-004-BR-001:** el catálogo tiene de 1 a 100 tasas, con códigos únicos y todos sus registros válidos.
- **APP-004-BR-002:** el lote admite de 0 a 10000 registros de datos, incluidos los que se rechazarán.
  Un lote vacío contiene solo la cabecera; un archivo de cero bytes carece de
  cabecera y genera `F_FORMATO`.
- **APP-004-BR-003:** el período es `[desde,hasta)`: incluye `desde`, excluye `hasta` y dura de 1 a 366 días reales.
- **APP-004-BR-004:** aplicar `capital × (porcentaje_anual / 100) × dias / 365`. El divisor es siempre 365, también en años bisiestos.
- **APP-004-BR-005:** redondear el interés una sola vez al final de cada cuenta, a dos decimales, con HALF-UP. No redondear por día ni resultados intermedios.
- **APP-004-BR-006:** `capital_final = capital + interes_redondeado`; no capitalizar intereses durante el período.
- **APP-004-BR-007:** usar intermediarios y acumuladores amplios, sin truncar. El máximo de entrada no limita el tamaño del interés o capital final de salida.
- **APP-004-BR-008:** un registro de cuenta inválido genera un rechazo y el procesamiento sigue; cada registro obtiene un único resultado.
- **APP-004-BR-009:** validar en este orden: columnas, ID, capital, tasa, fechas, período y duplicidad. Informar solo el primer error.
- **APP-004-BR-010:** reservar un ID únicamente después de aceptar su registro. Una aparición inválida no impide aceptar otra válida posterior; repetir un ID aceptado genera rechazo.
- **APP-004-BR-011:** los totales monetarios suman solo cuentas aceptadas y sus intereses ya redondeados. Aceptadas más rechazadas coincide con registros leídos.
- **APP-004-BR-012:** los subprogramas preservan todos los campos de entrada; solo modifican sus áreas explícitas de salida y estado.

| Código | Alcance y condición |
|---|---|
| `F_LECTURA` | Fatal: error de apertura, lectura o cierre de una entrada. |
| `F_FORMATO` | Fatal de preflight: codificación, terminadores o cabecera inválidos. |
| `F_CATALOGO` | Fatal de preflight: catálogo vacío, registro inválido, código duplicado o más de 100 tasas. |
| `F_LIMITE` | Fatal de preflight: más de 10000 registros de cuentas. |
| `F_DESTINO` | Fatal: destino no escribible o alguno de los tres archivos de salida ya existe. |
| `F_ESCRITURA` | Fatal: error de creación, escritura, persistencia, cierre o publicación de una salida. |
| `E_COLUMNAS` / `E_ID` | Rechazo: número de columnas distinto de cinco / ID fuera de formato. |
| `E_CAPITAL` / `E_TASA` | Rechazo: capital inválido / tasa fuera de formato o ausente del catálogo. |
| `E_FECHA` / `E_PERIODO` | Rechazo: fecha inexistente o fuera de rango / duración fuera de 1 a 366 días. |
| `E_DUPLICADA` | Rechazo: ID ya aceptado en este lote. |

El preflight valida archivos, cabeceras, catálogo, límite del lote y destino antes de crear salidas.
Un fatal de preflight informa su código por stderr y no crea ni modifica archivos de salida.
Terminar con código de proceso 0 si no hay rechazos, 2 si hubo rechazos y 1 ante un error fatal.
Después del preflight se permite escribir incrementalmente en temporales
identificados como incompletos; publicar los tres archivos finales solo tras
completar el lote y comprobar sus cierres. Publicar incluso los que solo tengan
cabecera; `totales.csv` lleva una fila. No se exige atomicidad entre los tres
archivos: si falla una publicación, informar `F_ESCRITURA`, código 1 y las rutas
incompletas o ya publicadas. Solo devolver 0 o 2 tras publicar todos los resultados.
Los archivos de entrada nunca se modifican; no sobrescribir resultados para reintentar.

## Flujo y contratos entre programas

1. Hacer preflight y cargar el catálogo en una tabla `OCCURS 100`, con contador de posiciones ocupadas.
2. Leer cuentas, validar campos y resolver el código de tasa dentro del tramo ocupado de la tabla.
3. Calcular días mediante un subprograma y validar el período; comprobar duplicidad entre IDs aceptados.
4. Invocar el subprograma de interés y escribir el resultado temporal; acumular importes aceptados.
5. Escribir rechazos y totales temporales; comprobar cantidades, sumas de control,
   cierres y publicación de todos los archivos finales.

Definir dos contratos mediante copybooks usados tanto por el programa llamador como por cada llamado:

- `DIAS-PERIODO`: `USING BY REFERENCE entrada-fechas salida-dias estado`.
- `CALC-INTERES`: `USING BY REFERENCE entrada-calculo salida-importes estado`.

`entrada-fechas` contiene las dos fechas; `entrada-calculo`, capital en centavos, tasa en unidades de 0.0001 % y días.
`salida-importes` contiene interés y capital final en centavos. `estado` contiene `OK` o un código de error.
Los llamados validan sus dominios y devuelven errores de fecha/período/capital/tasa, sin acceder a archivos ni terminar el proceso.
Inicializar las áreas de salida en cada llamada; ante error, devolver salidas numéricas en cero y estado explícito.
Comprobar orden, tamaño y representación de cada parámetro BY REFERENCE; no depender de valores residuales de llamadas anteriores.
Para preservar exactitud puede usarse numerador entero: interés en centavos = `capital_centavos × tasa_unidades × dias / 365000000`.
El cociente y el resto permiten aplicar HALF-UP una sola vez; elegir campos capaces de contener el producto máximo.
El máximo del numerador entero es `99999999 × 1000000 × 366 = 36599999634000000`;
debe caber sin pérdida antes de dividir. Para 10000 cuentas en los límites máximos,
los acumuladores deben admitir capital total `9999999900.00`, interés total
`10027397200.00` y capital final total `20027397100.00`.

## Datos de ejemplo y resultados esperados

**Son datos de la consigna, no evidencia de una ejecución ya realizada.**

`tasas.csv`:

```csv
codigo_tasa,porcentaje_anual
BASE,36.5000
CERO,0.0000
MAX,100.0000
```

`cuentas.csv`:

```csv
cuenta_id,capital,codigo_tasa,desde,hasta
00000001,1000.00,BASE,20230101,20230111
00000002,1.00,BASE,20230101,20230106
00000003,0.05,BASE,20230101,20230111
00000004,1000.00,BASE,20240228,20240301
00000005,100.00,BASE,20230229,20230301
00000006,-1.00,BASE,20230101,20230102
00000007,100.00,AUSENTE,20230101,20230102
00000001,2.00,CERO,20230101,20230102
00000008,100.00,CERO,20230101,20230101
00000009,100.00,MAX,20230101,20240103
00000010,0.00,CERO,20230101,20230102
00000006,100.00,CERO,20230101,20230102
```

Liquidaciones aceptadas, en orden: ID `00000001` → 10 días, interés `10.00`, final `1010.00`;
`00000002` → 5 días, `0.01`, `1.01`; `00000003` → 10 días, `0.00`, `0.05`;
`00000004` → 2 días, `2.00`, `1002.00`; `00000010` → 1 día, `0.00`, `0.00`;
`00000006` → 1 día, `0.00`, `100.00`.
Los rechazos son línea 6 `E_FECHA`, 7 `E_CAPITAL`, 8 `E_TASA`, 9 `E_DUPLICADA`, 10 y 11 `E_PERIODO`.
La fila de totales debe ser `6,6,2101.05,12.01,2113.06`; el código de proceso esperado es 2.

## Criterios de aceptación adicionales

| ID | Caso y resultado exigido |
|---|---|
| `APP-004-AC-001` | El lote de ejemplo produce las seis liquidaciones, seis rechazos y totales indicados. |
| `APP-004-AC-002` | `1000.00`, `36.5000`, 10 días produce exactamente `10.00` de interés. |
| `APP-004-AC-003` | `1.00`, `36.5000`, 5 días da `0.005` exacto antes de redondear y `0.01` al final. |
| `APP-004-AC-004` | `0.05`, `36.5000`, 10 días da `0.0005` y redondea a `0.00`, sin mínimo artificial. |
| `APP-004-AC-005` | `20240228` a `20240301` son 2 días; `20230229` se rechaza como fecha inexistente. |
| `APP-004-AC-006` | Duraciones de 1 y 366 días se aceptan; 0, negativas o 367 días se rechazan. |
| `APP-004-AC-007` | Capital y tasa cero se aceptan; negativos, `1000000.00` y tasa `100.0001` se rechazan en su alcance correspondiente. |
| `APP-004-AC-008` | Una cuenta rechazada no reserva su ID: otra aparición válida puede aceptarse; una repetición posterior a esa aceptación genera `E_DUPLICADA`. |
| `APP-004-AC-009` | Catálogo duplicado, vacío, inválido o con 101 tasas falla antes de crear salidas. Con 100 tasas válidas funciona. |
| `APP-004-AC-010` | Lote vacío da contadores y totales cero; 10000 registros caben y 10001 generan `F_LIMITE`. |
| `APP-004-AC-011` | LF y CRLF producen los mismos resultados; BOM, cabecera alterada o mezcla de terminadores genera `F_FORMATO`. |
| `APP-004-AC-012` | Con `999999.99`, `100.0000` y 366 días, interés `1002739.72` y final `2002739.71`; los totales soportan 10000 cuentas distintas con esos valores. |
| `APP-004-AC-013` | Capturar entradas antes/después de cada llamado demuestra que BY REFERENCE no altera sus campos de entrada. |
| `APP-004-AC-014` | Repetir la misma ejecución en una carpeta de salida vacía produce archivos idénticos sin depender del reloj. |
| `APP-004-AC-015` | Agregar dos EOL al final de una fila válida agrega exactamente una rechazada `E_COLUMNAS`; un solo EOL no agrega filas. |
| `APP-004-AC-016` | Inducir un fallo de escritura, cierre o publicación produce `F_ESCRITURA`, salida 1 y rutas incompletas identificadas; nunca éxito parcial. |

## Temas COBOL, entregables y migración

Practicar `CALL`, `LINKAGE SECTION`, `PROCEDURE DIVISION USING`, copybooks, `OCCURS`, búsqueda acotada y `FILE STATUS`.
Entregar el proyecto en `cobol/`, fuentes en `cobol/src/`, copybooks en
`cobol/copybooks/`, subprogramas en `cobol/src/subprogramas/`, datos en `fixtures/`,
casos en `tests/` y capturas reales en `evidence/`, dentro de esta aplicación.
Documentar compilación en Visual COBOL, opciones numéricas y de formato, ejecución y verificación del contrato entre programas.
Quedan fuera del MVP interés compuesto, impuestos, tasas históricas, moneda múltiple y base de datos; pueden agregarse como ejercicios posteriores.
Esta consigna se mantiene oculta al analista durante su primera extracción; después se compara intención con comportamiento observado.
Las especificaciones de `specs/` se extraerán del COBOL implementado y sus ejecuciones; este README no sustituye esa evidencia.
El destino se implementará en `dotnet/`. El bibliotecario mapeará fuentes,
copybooks, subprogramas, especificaciones, pruebas y .NET únicamente cuando
existan e inspeccione esos artefactos. Estas rutas son entregables futuros.
