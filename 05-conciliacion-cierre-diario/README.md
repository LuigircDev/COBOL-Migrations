# APP-005 · Conciliación y cierre diario

**Nivel:** avanzado. **Estado:** consigna definida; implementación pendiente.

## Objetivo

Construir una aplicación de consola en Visual COBOL que concilie movimientos internos con un archivo bancario, aplique coincidencias exactas y permita recuperar un cierre interrumpido sin duplicar movimientos.
Es un ejercicio avanzado, monousuario, con una moneda ficticia única y datos sintéticos. No calcula intereses ni implementa reglas legales o bancarias reales.
La aplicación es autónoma: sus fixtures, archivos y pruebas no requieren compilar ni ejecutar otras aplicaciones del recorrido.
El sistema compartido de agentes se encuentra en [agent-system](../agent-system/README.md).
Este README es la **consigna de construcción**. No constituye una especificación extraída del código ni demuestra una implementación existente.

## MVP y límites

- Consola con operaciones para inicializar un entorno vacío desde fixtures, conciliar una fecha y consultar el estado del cierre.
- Archivos indexados para cuentas e identidades de movimientos aplicados; journal durable para recuperación.
- Hasta 10.000 registros de datos por archivo de entrada; las cabeceras no cuentan para ese límite.
- Una sola instancia escritora por directorio de trabajo. Un segundo proceso debe rechazarse antes de leer/modificar el estado operativo.
- Ninguna modificación externa de cuentas, índices, journal o entradas durante una operación.
- Commit por movimiento; el lote completo no es una transacción atómica.
- No hay transferencias, monedas múltiples, comisiones, intereses, red ni base de datos externa.
- Los fallos inyectados ocurren entre pasos de persistencia completados, nunca a mitad de una escritura.
- La resistencia a corte eléctrico queda fuera del MVP hasta demostrar las garantías de escritura y flush del runtime utilizado.

Contratos lógicos de invocación, pendientes de construir:

```text
cierres <datos> inicializar <cuentas.csv>
cierres <datos> conciliar <cierre_id> <fecha> <internos.csv> <banco.csv> <directorio-reportes>
cierres <datos> estado <cierre_id>
```

El directorio de reportes debe existir; contiene los nombres finales de la sección
de reportes. Para pruebas, `conciliar` admite `--fallar-en after-intent`,
`--fallar-en after-balance` o `--fallar-en before-report`; una inyección produce
salida 1 y conserva el estado recuperable. Sin esa opción no se inyectan fallos.
`after-intent` y `after-balance` se disparan una sola vez sobre el primer
movimiento de la invocación que complete ese paso; `before-report`, después de
terminar todas las decisiones y antes de publicar el primer reporte.
`estado` emite una línea `ESTADO|<cierre_id>|<estado>`; un ID desconocido devuelve
salida 2 y `ERROR|CIERRE_NO_EXISTE` en stderr. Inicializar y conciliar emiten su
diagnóstico por stderr; las salidas de negocio de conciliación son los CSV.

## Contratos de entrada

Todos los CSV son ASCII, sin BOM, comillas, escape, espacios agregados ni campos vacíos.
Aceptar LF o CRLF, incluida una última línea sin terminador; rechazar líneas vacías y registros con columnas de más o de menos.
El separador es coma. Las cabeceras son obligatorias, exactas y sensibles a mayúsculas.
No interpretar separadores de miles, coma decimal, signos ni notación exponencial.

| Archivo | Cabecera exacta | Uso |
| --- | --- | --- |
| `cuentas.csv` | `cuenta,saldo_centavos` | Fixture de inicialización de cuentas. |
| `internos.csv` | `movimiento_id,fecha,cuenta,direccion,monto_centavos` | Movimientos internos candidatos. |
| `banco.csv` | `movimiento_id,fecha,cuenta,direccion,monto_centavos` | Movimientos informados por el banco. |

- `cuenta`: exactamente ocho dígitos ASCII; conservar ceros iniciales.
- `movimiento_id`: exactamente doce caracteres ASCII de `A-Z`, `a-z` o `0-9`; comparación sensible a mayúsculas.
- `fecha`: ocho dígitos `YYYYMMDD`, fecha gregoriana válida, año entre 1900 y 9999.
- `direccion`: `C` para crédito o `D` para débito desde la perspectiva de la cuenta.
- `monto_centavos`: exactamente ocho dígitos, entre `00000001` y `99999999` inclusive.
- `saldo_centavos`: exactamente ocho dígitos, entre `00000000` y `99999999` inclusive.
- La unidad máxima es 999999,99; los archivos expresan exclusivamente centavos enteros.
- Las cuentas del fixture deben ser únicas; una repetición es un error estructural incluso si sus saldos coinciden.
- Los IDs de movimiento son globales en el entorno persistente, incluyendo fechas y corridas diferentes.
- La inicialización asigna versión cero a cada cuenta y exige un directorio operativo sin estado previo.
- La versión de cuenta es un entero de doce dígitos (`PIC 9(12)`), entre cero y 999999999999; no admite vuelta a cero por desbordamiento.
- Las corridas posteriores utilizan las cuentas indexadas; no vuelven a importar ni restablecer el fixture.
- Conciliar exige `cierre_id`: doce caracteres ASCII alfanuméricos, sensibles a mayúsculas, con las mismas reglas léxicas que `movimiento_id`.
- `cierre_id` es la identidad lógica del cierre y es independiente de su fecha; varias identidades pueden trabajar la misma fecha.

### Fixture mínimo reproducible

`cuentas.csv`:
```csv
cuenta,saldo_centavos
00000001,00010000
00000002,00005000
```

`internos.csv` y `banco.csv` contienen, inicialmente, los mismos registros:
```csv
movimiento_id,fecha,cuenta,direccion,monto_centavos
MOV000000001,20261201,00000001,C,00002000
MOV000000002,20261201,00000002,D,00001000
```

Para la fecha solicitada `20261201`, los saldos finales son 12000 y 4000 centavos, con versión uno en ambas cuentas.
Se aplican dos movimientos: créditos por 2000 centavos y débitos por 1000 centavos; saldo agregado inicial 15000 y final 16000.
El fixture es independiente de la fecha del sistema: ejecutar con la fecha indicada explícitamente.

## Preflight y flujo de ejecución

1. Adquirir el bloqueo exclusivo del entorno; liberarlo al finalizar o terminar el proceso.
2. Validar argumentos, fecha solicitada y rutas; no aceptar que una salida coincida con una entrada o archivo operativo.
3. Leer y validar completos ambos CSV, sus límites y todos los registros antes de aplicar movimientos nuevos.
4. Detectar duplicados y conflictos internos; comprobar el contexto de `cierre_id`
   si existe. Para decisiones nuevas, comprobar conflictos con identidades globales.
5. Comprobar que ninguna ruta final de reportes exista; no truncar ni sobrescribir resultados anteriores.
6. Si existe un cierre incompleto, recuperar ese mismo `cierre_id` antes de iniciar otro; para un cierre nuevo persistir `BEGIN` con su contexto antes de cualquier decisión o efecto.
7. Conciliar por ID y aplicar candidatos en orden ascendente de bytes ASCII del `movimiento_id`, independiente del orden físico de los CSV.
8. Finalizados los movimientos, reconstruir reportes desde las decisiones históricas de ese cierre; publicar archivos completos y persistir `END` con estado y hashes de reportes.
9. Informar estado y código de salida; conservar progreso durable si no se completa la operación.

Un error de parsing, cabecera, codificación, límite o conflicto de identidad es fatal de preflight: no aplicar movimientos nuevos ni modificar saldos.
El preflight puede diagnosticar una recuperación pendiente; no descartar su journal ni inicializar de nuevo el entorno para resolverla.
Reutilizar un `cierre_id`, esté completo o incompleto, exige la misma fecha y los mismos hashes binarios de ambas entradas; cualquier cambio bloquea el intento antes de nuevos efectos.
Un `cierre_id` nuevo puede usar otros archivos y reevaluar IDs pendientes o rechazados; siempre se comprueba la identidad global de los movimientos previamente registrados.
Reintentar el mismo `cierre_id` conserva todas sus decisiones terminales y no las recalcula con los saldos actuales.
Cada invocación que vaya a publicar reportes debe elegir rutas finales nuevas. Reintentar con rutas ya publicadas falla sin sobrescribirlas.
Los reportes incompletos se escriben en archivos temporales exclusivos; un temporal no se trata como reporte final publicado.

## Reglas funcionales

| ID | Regla |
| --- | --- |
| APP-005-BR-001 | Conciliar por ID; solo es candidato un movimiento presente en ambos archivos con todos sus campos iguales. |
| APP-005-BR-002 | La fecha de ambos registros debe ser la fecha solicitada y la cuenta debe existir en el estado operativo. |
| APP-005-BR-003 | Para un mismo ID, repeticiones con fecha, cuenta, dirección y monto idénticos dentro de cada archivo cuentan una sola vez. |
| APP-005-BR-004 | Un mismo ID con contenido distinto dentro de un archivo es conflicto fatal de preflight. |
| APP-005-BR-005 | Un ID ya persistido con otros campos es conflicto fatal, aunque llegue en otra fecha o corrida; con los mismos campos nunca se reaplica. |
| APP-005-BR-006 | Si el ID existe una vez en cada archivo pero difieren sus campos, registrar diferencia funcional y no aplicarlo. |
| APP-005-BR-007 | Un ID aún no aplicado presente en un solo archivo queda pendiente; no se aplica ni se elimina del origen. |
| APP-005-BR-008 | Crédito suma y débito resta centavos; el saldo resultante debe permanecer entre cero y 99999999. |
| APP-005-BR-009 | Fondos insuficientes, desbordamiento de saldo, cuenta inexistente y fecha ajena se reportan sin aplicar ese movimiento. |
| APP-005-BR-010 | El orden ASCII del ID determina la evaluación de saldo de candidatos; un rechazo no modifica saldo ni versión. |
| APP-005-BR-011 | Un movimiento aplicado incrementa una sola vez la versión de su cuenta; repetirlo conserva saldo y versión. |
| APP-005-BR-012 | Un cierre no queda completo hasta terminar el procesamiento y publicar sus reportes reconstruibles. |

La diferencia entre dos archivos en BR-006 es reportable; no confundirla con dos contenidos para el mismo ID dentro de un archivo, que es fatal.
La comparación con identidades persistidas se realiza sobre todos los registros de entrada, incluso si no tienen contraparte o su fecha no corresponde.
Esta comprobación global corresponde a decisiones nuevas. Reproducir decisiones
terminales de un cierre existente usa su contexto histórico validado; los cambios
de saldo o las aplicaciones realizadas por cierres posteriores no reinterpretan
ni invalidan los resultados ya registrados de ese cierre.
Un candidato rechazado por saldo solo puede reevaluarse bajo un `cierre_id` nuevo; un candidato ya aplicado no vuelve a evaluarse como cargo nuevo.
En un cierre nuevo, un ID globalmente aplicado con campos idénticos se reporta `APLICADO/OK`, incluso si aparece en un solo archivo; esta prioridad precede a BR-007.
No anticipar créditos posteriores para permitir un débito anterior: el orden acordado forma parte del resultado.

## Recuperación e idempotencia

Mantener por cuenta su saldo y versión; mantener por movimiento identidad global y estado recuperable, y por cierre decisiones terminales y contexto.
Definir el hash SHA-256 de campos canónicos ASCII como `movimiento_id,fecha,cuenta,direccion,monto_centavos`, sin terminador de línea.
No usar el hash binario del archivo completo como identidad de un movimiento.
Persistir `BEGIN(cierre_id,fecha,hash_internos,hash_banco)` una sola vez antes de procesar el primer ID; registrar los campos canónicos necesarios para reconstruir sus decisiones.
El journal identifica el cierre en cada registro y conserva las siguientes transiciones:

1. `INTENT`: cierre, ID, hash de campos, cuenta, saldo/version previos y saldo/version nuevos. Persistir y completar el paso antes de continuar.
2. Actualización de la cuenta: escribir saldo nuevo y versión previa más uno; completar la persistencia de ambos como un registro de cuenta.
3. `DONE`: registrar durablemente identidad global y decisión terminal `APLICADO/OK` de ese cierre; mantener o reconstruir desde el journal su índice de identidad.

Para un ID sin efecto nuevo, persistir `RESULT(cierre_id,id,estado,motivo)` antes de avanzar al siguiente ID: incluye pendientes, rechazados e IDs ya aplicados por otro cierre.
La decisión aplicada de un `DONE` no requiere otro commit de resultado; `RESULT` tampoco modifica cuentas ni crea una identidad global de movimiento aplicado.
Un reintento omite decisiones terminales ya registradas; solo recupera `INTENT` incompletos y procesa IDs de ese cierre que todavía no tienen decisión.
Antes de `INTENT`, comprobar que la versión admite sumar uno; desbordamiento es fallo fatal de integridad con salida 1, sin escribir ese `INTENT` ni actualizar la cuenta.

| ID | Regla de recuperación |
| --- | --- |
| APP-005-BR-013 | `INTENT` sin `DONE` y cuenta igual al par saldo/version previo: aplicar el par nuevo y completar `DONE`. |
| APP-005-BR-014 | `INTENT` sin `DONE` y cuenta igual al par nuevo: completar `DONE` sin volver a aplicar el importe. |
| APP-005-BR-015 | `INTENT` sin `DONE` y cuenta distinta de ambos pares: abortar, conservar evidencia y no adivinar el saldo correcto. |
| APP-005-BR-016 | Comparar siempre saldo y versión juntos: la igualdad del saldo por sí sola no demuestra que una escritura ocurrió. |
| APP-005-BR-017 | Recuperar en orden de journal antes de iniciar efectos nuevos; no mantener varios `INTENT` pendientes sobre la misma cuenta. |
| APP-005-BR-018 | Índice de movimientos y reportes pueden reconstruirse desde el journal; no tomar un índice incompleto como autorización para reaplicar. |
| APP-005-BR-019 | Journal ilegible, transición imposible o escritura fallida impiden continuar y mantienen el cierre pendiente. |

El índice de identidad no introduce un cuarto commit independiente: debe poder repararse con registros `INTENT` y `DONE` conservados.
Reconstruir reportes desde `DONE` y `RESULT` del `cierre_id`, nunca reevaluando decisiones contra el saldo final; un crédito posterior no convierte un rechazo anterior en aplicación.
Persistir `END` únicamente tras publicar ambos reportes; identifica `COMPLETO` o `CON_DIFERENCIAS`. Sin `END`, el cierre sigue recuperable aunque todos los efectos estén confirmados.
Si se interrumpe entre publicación y `END`, reintentar con rutas nuevas y reconstruir los mismos bytes sin sobrescribir reportes publicados ni repetir efectos.
Un cierre con `END` se puede reproducir con rutas nuevas desde sus decisiones históricas, sin reevaluar ni modificar cuentas.
Un `DONE` histórico no exige que el saldo actual siga siendo su saldo nuevo: otros movimientos posteriores pueden haberlo cambiado legítimamente.
La recuperación no revierte movimientos ya confirmados para simular atomicidad del lote.
Inyectar terminación controlada en `after-intent`, `after-balance` y `before-report`, únicamente después de completar el paso durable correspondiente.
Para `before-report`, los movimientos ya están confirmados; el siguiente intento reconstruye reportes sin generar efectos nuevos.
Documentar primitivas y opciones de persistencia usadas. No afirmar tolerancia a escritura rasgada o pérdida de alimentación sin pruebas específicas del runtime y almacenamiento.

## Reportes y estados

Los CSV de salida son ASCII sin BOM, separados por coma y sin comillas, con LF y un LF final obligatorio, incluso después de la única fila de resumen.
No incluyen espacios agregados, columnas adicionales, líneas vacías ni timestamps. Los IDs conservan sus doce caracteres; `fecha` conserva sus ocho dígitos.
Producir `detalle.csv` con cabecera exacta `movimiento_id,estado,motivo` y una fila por ID de la unión deduplicada, en orden ASCII.
Usar estados `APLICADO`, `PENDIENTE` o `RECHAZADO`; motivos `OK`, `SIN_INTERNO`, `SIN_BANCO`, `CAMPOS_DISTINTOS`, `FECHA`, `CUENTA`, `SALDO` o `LIMITE`.
Prioridad para un ID aún no aplicado: falta de contraparte, campos distintos, fecha, cuenta, insuficiencia de saldo o límite superior.
Producir `resumen.csv` con cabecera exacta `fecha,estado,aplicados,pendientes,rechazados,creditos_centavos,debitos_centavos` y una sola fila.
Los conteos y totales corresponden a IDs únicos de las entradas de esa operación; incluyen los ya aplicados, sin distinguir la invocación que produjo el efecto.
Conteos y totales se expresan como dígitos ASCII sin signo ni relleno; cero se escribe `0`. Los totales son centavos enteros con capacidad de al menos doce dígitos.
Conservar en evidencia saldos/versiones finales y el vínculo entre reportes, entradas y journal; no sumar el saldo actual de cuentas como si fuese un total del lote.
- `COMPLETO`, salida `0`: todos los IDs conciliados sin diferencias y reportes finales publicados.
- `CON_DIFERENCIAS`, salida `2`: procesamiento terminado y reportes publicados, con al menos un pendiente o rechazado.
- `RECUPERACION_PENDIENTE`, salida `1`: error fatal, interrupción, bloqueo concurrente o recuperación inconsistente; no declarar cierre exitoso.
Para `estado`, una identidad con `BEGIN` sin `END` se informa como
`RECUPERACION_PENDIENTE`; con `END` devuelve su estado histórico. Consultar un
estado conocido termina con salida 0, aunque el estado sea de recuperación.
Un error fatal de preflight también usa salida `1`, explica que no hubo nuevos efectos y no crea reportes finales de negocio.
Separar el diagnóstico operativo de los CSV. Timestamps de auditoría quedan fuera de salidas comparadas o utilizan un reloj inyectado.
Mismas entradas y estado inicial deben producir los mismos resultados de negocio; el reintento del mismo `cierre_id` conserva sus decisiones y los bytes de ambos reportes.

## Casos y criterios de aceptación

| ID | Caso verificable |
| --- | --- |
| APP-005-AC-001 | Fixture mínimo: dos aplicados, saldos 12000/4000, versiones 1/1, créditos 2000, débitos 1000, estado `COMPLETO`, salida 0. |
| APP-005-AC-002 | ID sin contraparte en cada dirección: queda pendiente y no cambia la cuenta; cierre con diferencias y salida 2. |
| APP-005-AC-003 | Contrapartes con diferencias en fecha, cuenta, dirección o monto: rechazar sin aplicar; probar cada campo por separado. |
| APP-005-AC-004 | Repeticiones idénticas cuentan una vez; repetición conflictiva al final de un archivo bloquea todos los efectos nuevos. |
| APP-005-AC-005 | Cuenta inexistente, fecha ajena, débito sin fondos y crédito fuera de rango: rechazo funcional sin cambio de saldo/version. |
| APP-005-AC-006 | Dos candidatos sobre una cuenta prueban el orden por ID; reordenar filas no altera resultado. |
| APP-005-AC-007 | Repetir entradas con rutas nuevas de reportes conserva saldos, versiones y CSV de negocio; no duplica efectos. |
| APP-005-AC-008 | ID histórico idéntico no reaplica; con monto diferente es fatal antes de cualquier efecto nuevo. |
| APP-005-AC-009 | Fallar después de `INTENT`, reiniciar con entradas originales y confirmar un único efecto y un `DONE`. |
| APP-005-AC-010 | Fallar después de actualizar saldo, reiniciar y confirmar que solo se completa `DONE`. |
| APP-005-AC-011 | Fallar antes de reportar, reiniciar y reconstruir los reportes sin modificar saldos ni versiones. |
| APP-005-AC-012 | Cambiar bytes de las entradas de una operación interrumpida bloquea su recuperación; conservar journal y progreso. |
| APP-005-AC-013 | Cuenta diferente de ambos pares esperados aborta la recuperación; igualdad de saldo con versión distinta también. |
| APP-005-AC-014 | Segundo escritor es rechazado mientras el primero conserva el bloqueo; verificar liberación tras terminación. |
| APP-005-AC-015 | Probar 10000/10001 filas, cabecera errónea, ASCII inválido, monto cero, fecha imposible y columnas extra: preflight sin nuevos efectos. |
| APP-005-AC-016 | Una salida ya existente se conserva byte por byte; no se aplica ningún movimiento nuevo en ese intento. |
| APP-005-AC-017 | Débito con ID menor rechazado por saldo y crédito posterior aplicado: reintentar el mismo cierre conserva rechazo y CSV; un cierre nuevo puede aplicar ese débito si ahora alcanza el saldo. |
| APP-005-AC-018 | Cambiar fecha o hash de cualquiera de las entradas bajo el mismo `cierre_id`, completo o incompleto, bloquea el intento sin nuevos efectos. |
| APP-005-AC-019 | Cuenta con versión 999999999999: un candidato nuevo provoca fallo fatal de integridad antes de `INTENT`, sin saldo modificado ni versión reiniciada. |
| APP-005-AC-020 | Tras aplicar en un cierre nuevo un ID rechazado en un cierre anterior, reproducir el cierre anterior conserva su rechazo y sus reportes históricos sin modificar cuentas. |

## Temas COBOL y entregables

Practicar organización indexada, claves únicas, `FILE STATUS`, bloqueos, lectura secuencial, aritmética decimal exacta y control explícito de errores.
Entregar código COBOL, copybooks, comandos reproducibles, fixtures autónomos, pruebas de fallos y evidencia de lo efectivamente ejecutado.
Ubicar el proyecto y fuentes en `cobol/`, datos sintéticos en `fixtures/`, casos
en `tests/`, estado de escenarios en `data/`, reportes en `output/` y capturas
reales en `evidence/`. El destino posterior se construirá en `dotnet/`.
Estas rutas describen entregables futuros y no afirman artefactos existentes.
Documentar representación de versiones, límites acumulados, formato del journal y operaciones de persistencia; registrar `NOT_RUN` donde falte entorno.

## Extensiones y migración SDD

Después del MVP, explorar importaciones múltiples por cierre, conciliación parcial por reglas autorizadas y garantías verificadas ante pérdida de alimentación.
Mantener esas extensiones separadas del contrato del ejercicio; no introducirlas implícitamente durante la migración.
Ocultar esta consigna y el historial del autor al primer analista. Entregarle únicamente COBOL, copybooks, configuración y ejecuciones disponibles.
Crear `specs/` después de extraer y congelar el comportamiento observado; contrastar entonces con esta consigna y registrar diferencias.
El bibliotecario incorporará correspondencias COBOL → reglas extraídas → .NET → pruebas cuando existan artefactos inspeccionados; no afirmar que ya existen.
La migración debe preservar semántica, recuperación y resultados de negocio, con pruebas diferenciales e independencia de revisión declarada honestamente.
