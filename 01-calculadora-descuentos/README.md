# APP-001 — Calculadora de descuentos

**Nivel:** básico. **Estado:** consigna definida; implementación pendiente.

## Objetivo

Construir una aplicación de consola en Visual COBOL que reciba un importe y un
porcentaje, calcule el descuento monetario y devuelva el total a cobrar. Es un
ejercicio de precisión decimal, validación y redondeo; usa una moneda ficticia
con dos decimales y no aplica impuestos ni reglas fiscales.

La dificultad está en preservar exactamente el comportamiento numérico al
migrarlo a C#/.NET. Una diferencia de un centavo cuenta como una divergencia.

## Alcance obligatorio

- Una ejecución procesa una operación, sin archivos ni persistencia.
- Recibir exactamente dos argumentos: importe base y porcentaje de descuento.
- Validar ambos argumentos antes de efectuar el cálculo.
- Mostrar base, porcentaje, descuento y total con formato estable.
- Separar validación, cálculo y presentación en párrafos identificables.
- Entregar errores y códigos de salida que permitan pruebas automatizadas.

El nombre lógico del ejecutable será `descuentos`; la extensión y la forma de
invocarlo se documentarán cuando se configure el proyecto real. Ejemplo de uso
esperado, todavía no disponible:

```text
descuentos 100.00 10.00
```

## Contrato de entrada

| Argumento | Sintaxis admitida | Rango numérico |
|---|---|---|
| `base` | Entre 1 y 12 dígitos enteros; parte decimal opcional de 1 o 2 dígitos. | `0.00` a `999999.99`, inclusive. |
| `porcentaje` | Misma sintaxis decimal que la base. | `0.00` a `100.00`, inclusive. |

El separador decimal es el punto, independientemente de la configuración regional.
Se permiten ceros iniciales y espacios o tabulaciones exteriores; se eliminan
solo esos caracteres exteriores. `100`, `100.0`, `100.00` y `000100.00`
representan el mismo importe. Los espacios interiores no se permiten.
Cada argumento recibido admite como máximo 32 caracteres ASCII, contando los
espacios y tabulaciones antes de recortarlos. Exceder ese límite o incluir
caracteres no ASCII genera `BASE_FORMATO` o `PORCENTAJE_FORMATO`, según el argumento.

No se admiten signos, separadores de miles, comas, notación científica, un punto
sin dígitos a algún lado, más de dos decimales, entradas vacías ni caracteres
distintos de los definidos. `-1.00`, `+1`, `1,50`, `.50`, `1.`, `1e2` y `1.001`
son errores de formato. Una entrada demasiado larga se rechaza; nunca se trunca
para convertirla en una entrada válida.

Validar en este orden: cantidad de argumentos, formato de base, rango de base,
formato de porcentaje y rango de porcentaje. Informar solo el primer error.

## Reglas de negocio

| ID | Regla |
|---|---|
| APP-001-BR-001 | Base y porcentaje deben respetar el contrato de entrada; cero es válido para ambos. |
| APP-001-BR-002 | Calcular `descuento_bruto = base × porcentaje / 100` con precisión suficiente, sin truncamientos intermedios. |
| APP-001-BR-003 | Redondear únicamente el descuento bruto a dos decimales usando HALF-UP: un medio centavo exacto se redondea hacia arriba. Los valores admitidos son no negativos. |
| APP-001-BR-004 | Calcular `total = base − descuento_redondeado`. No calcular y redondear el total por una fórmula alternativa. |
| APP-001-BR-005 | El descuento debe quedar entre cero y la base; el total debe quedar entre cero y la base. Un resultado que incumpla esto es un error interno, sin salida de negocio. |
| APP-001-BR-006 | La misma entrada numérica produce el mismo resultado, con independencia del idioma, la fecha o la configuración regional del equipo. |

Una representación posible es base en centavos y porcentaje en centésimas de
porcentaje. En ese caso, el producto máximo antes de dividir es
`99999999 × 10000 = 999999990000`; los campos intermedios deben soportarlo.
Esta es una ayuda para construir la referencia, no una obligación de traducir
los mismos tipos o párrafos a C#.

## Contrato de salida

En una operación válida, escribir únicamente estas cuatro líneas en stdout,
en este orden, sin separadores de miles ni espacios finales:

```text
BASE=100.00
PORCENTAJE=10.00
DESCUENTO=10.00
TOTAL=90.00
```

Todos los valores tienen exactamente dos decimales. La última línea termina en
salto de línea. Se permite LF o CRLF según el entorno; QA puede normalizar solo
esa diferencia al comparar, conservando también la captura original. No se
permiten otras normalizaciones ni tolerancias monetarias implícitas.

En un error de entrada, stdout queda vacío y stderr contiene una única línea
`ERROR|CODIGO`, con uno de estos códigos: `ARGUMENTOS`, `BASE_FORMATO`,
`BASE_RANGO`, `PORCENTAJE_FORMATO` o `PORCENTAJE_RANGO`. Para un fallo aritmético
controlado, usar `ERROR|CALCULO`. No imprimir prompts ni mensajes de depuración.

| Código de salida | Significado |
|---|---|
| `0` | Operación válida; salida completa. |
| `2` | Cantidad de argumentos, formato o rango inválidos. |
| `1` | Fallo interno de cálculo; no se produce un resultado monetario. |

## Casos mínimos de aceptación

Los resultados de esta tabla son expectativas de la consigna; todavía no son
evidencia obtenida de un ejecutable.

| ID | Base / porcentaje | Resultado esperado |
|---|---|---|
| APP-001-AC-001 | `100.00` / `10.00` | Descuento `10.00`; total `90.00`; salida `0`. |
| APP-001-AC-002 | `0` / `100` | Descuento `0.00`; total `0.00`. |
| APP-001-AC-003 | `100.00` / `0` | Descuento `0.00`; total `100.00`. |
| APP-001-AC-004 | `999999.99` / `100.00` | Descuento `999999.99`; total `0.00`; sin desbordamiento. |
| APP-001-AC-005 | `0.05` / `10.00` | Descuento bruto `0.005`; descuento `0.01`; total `0.04`. |
| APP-001-AC-006 | `1.05` / `50.00` | Descuento `0.53`; total `0.52`. Verifica el orden de redondeo y resta. |
| APP-001-AC-007 | `123.45` / `12.34` | Descuento bruto `15.233730`; descuento `15.23`; total `108.22`. |
| APP-001-AC-008 | `000100.0` / `010.00` | Mismo resultado y formato que AC-001. |
| APP-001-AC-009 | `1000000.00` / `10` | `ERROR|BASE_RANGO`; stdout vacío; salida `2`. |
| APP-001-AC-010 | `100` / `100.01` | `ERROR|PORCENTAJE_RANGO`; ninguna salida monetaria. |
| APP-001-AC-011 | Base `-1`, `abc`, `1,50`, `.50`, `1.001` o vacía | En cada caso, `ERROR|BASE_FORMATO`; salida `2`. |
| APP-001-AC-012 | Falta un argumento o hay tres | `ERROR|ARGUMENTOS`; salida `2`. |
| APP-001-AC-013 | Base y porcentaje inválidos simultáneamente | Informar el error de base antes que el de porcentaje. |

También cubrir los límites inmediatos del redondeo, los espacios exteriores y
los errores de formato del porcentaje; un argumento de 32 caracteres con un
valor recortado válido se acepta y uno de 33 se rechaza. Los errores no deben reutilizar valores
residuales de una operación anterior.

## Temas COBOL a practicar

- Estructura de un programa, argumentos y `WORKING-STORAGE`.
- Cláusulas `PIC`, decimales implícitos, tamaños y campos intermedios.
- Representación decimal exacta; uso razonado de `COMPUTE` y `ROUNDED`.
- Validaciones previas a conversiones numéricas y manejo de tamaño insuficiente.
- Párrafos, flujo de control, formateo y códigos de retorno.

## Entregables y criterio de terminación

Crear dentro de esta aplicación el proyecto y fuentes COBOL en `cobol/`, los
casos y datos sintéticos en `tests/` y las capturas reales en `evidence/`.
Documentar compilador, opciones, comandos reales de construcción y ejecución.
La referencia está terminada cuando compila, satisface los casos requeridos y
sus salidas, errores y códigos de retorno pueden reproducirse.

Las rutas anteriores describen entregables futuros; todavía no afirman que
existan. Quedan fuera del MVP las pantallas gráficas, bases de datos, impuestos,
descuentos encadenados y operaciones masivas. Pueden agregarse después como
extensiones con requisitos propios.

## Trabajo posterior de migración con SDD

Aplicar el [sistema de agentes compartido](../agent-system/README.md). Este README
es la **consigna de construcción**, destinada al desarrollador COBOL y al
Orquestador. No se entrega al analista en su primera extracción.

Después de congelar la referencia COBOL, el analista recibe solo fuentes,
configuración y ejecuciones. Las especificaciones reconstruidas se guardan en
`specs/`; se contrastan después con esta consigna. El destino se implementa en
`dotnet/`, y el Bibliotecario registra las correspondencias realmente
inspeccionadas, con versiones y pruebas. La migración debe preservar los
resultados, el orden de validación y los contratos de salida; no exige copiar
la estructura interna del programa COBOL.
