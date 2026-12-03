# Catálogo funcional COBOL ↔ .NET

El bibliotecario mantiene el mapa entre funcionalidades, implementación COBOL,
implementación .NET, especificaciones y pruebas. El catálogo permite navegar en
ambos sentidos y localizar el impacto de un cambio. Las reglas de negocio las
interpreta el analista; las especificaciones las mantiene el especificador; la
equivalencia la comprueban QA y el revisor.

`features.json` es la fuente del catálogo. Su estado inicial está vacío porque
todavía no se inspeccionaron implementaciones para registrar funcionalidades.
La existencia de las carpetas de práctica no demuestra que exista código.

## Formato

La raíz contiene `schema_version`, actualmente `"1.0"`, y `features`, una lista
de fichas. Cada ficha tiene estos campos:

| Campo | Contenido |
|---|---|
| `id` | Identificador estable y único, por ejemplo `FUN-001`. No se reutiliza para otra funcionalidad. |
| `application_id` | ID de una aplicación declarada en `agent-system/system.json`. |
| `name` | Nombre funcional breve. |
| `aliases` | Lista de términos alternativos usados por el negocio o el código. |
| `description` | Alcance de la funcionalidad, respaldado por el análisis o la especificación. |
| `legacy` | Referencias inspeccionadas a archivos, programas, párrafos, secciones o copybooks COBOL. |
| `target` | Referencias inspeccionadas a archivos, tipos o métodos .NET que ya existen. |
| `specs` | Referencias inspeccionadas a especificaciones y reglas. |
| `tests` | Referencias inspeccionadas a pruebas que cubren la funcionalidad. |
| `depends_on` | Lista de IDs de funcionalidades existentes de las que depende esta funcionalidad. |
| `verification` | Objeto con `status` y `evidence`; representa resultados de QA registrados. |
| `gaps` | Lista de textos con faltantes, dudas, destinos propuestos o revisiones pendientes. |

Las listas `legacy`, `target`, `specs`, `tests` y `verification.evidence` usan
exactamente el mismo formato de referencia:

| Campo | Contenido |
|---|---|
| `path` | Ruta relativa a la raíz `COBOL-Migrations`, con separadores `/`. Debe apuntar a un archivo existente dentro de la carpeta de la aplicación. |
| `locator` | Fragmento literal exacto presente en el archivo. Usar `""` para referenciar el archivo completo. No es una expresión regular ni un número de línea. |
| `sha256` | SHA-256 del contenido binario del archivo inspeccionado, representado con 64 caracteres hexadecimales. |

El chequeo literal de `locator` usa texto UTF-8 (con o sin BOM). En archivos
con otra codificación, usar una referencia al archivo completo con `locator`
vacío y documentar la codificación y ubicación semántica en la especificación;
el hash sigue calculándose sobre los bytes originales.

El hash corresponde al archivo completo aunque `locator` identifique solo un
método o párrafo. Conviene elegir fragmentos distintivos: encontrar una palabra
genérica no identifica de forma inequívoca una implementación.

Solo se agregan a estas listas referencias existentes e inspeccionadas. Una clase
proyectada, una prueba pendiente o un archivo que todavía no existe se describe
en `gaps`, no como una referencia confirmada.

## Aplicaciones e independencia de los ejercicios

El manifiesto `agent-system/system.json` declara las aplicaciones en
`applications`, con su `id` y `path`. El recorrido inicial es:

| ID | Carpeta de la aplicación |
|---|---|
| `APP-001` | `01-calculadora-descuentos` |
| `APP-002` | `02-batch-cobranzas` |
| `APP-003` | `03-clientes-cuentas` |
| `APP-004` | `04-liquidacion-intereses` |
| `APP-005` | `05-conciliacion-cierre-diario` |

Todas las referencias de una ficha, incluidos los resultados de QA en
`verification.evidence`, deben quedar dentro de la carpeta declarada para su
`application_id`. Una ficha no puede atribuirse archivos de otro ejercicio.
Los prefijos de carpeta del ejemplo siguiente deben ajustarse si cambia el
manifiesto.

## Ejemplo exclusivamente ilustrativo

**La ficha siguiente es ficticia. No describe archivos inspeccionados, una
implementación existente ni una ejecución de pruebas. El hash de ceros es un
marcador ilustrativo y no debe copiarse al catálogo real.**

```json
{
  "id": "FUN-001",
  "application_id": "APP-001",
  "name": "Calcular descuento monetario",
  "aliases": ["descuento", "bonificación"],
  "description": "Ejemplo de una funcionalidad cuyo alcance debe confirmarse con evidencia.",
  "legacy": [
    {
      "path": "01-calculadora-descuentos/cobol/Programa.cbl",
      "locator": "CALCULAR-DESCUENTO.",
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  ],
  "target": [],
  "specs": [],
  "tests": [],
  "depends_on": [],
  "verification": {
    "status": "NOT_RUN",
    "evidence": []
  },
  "gaps": [
    "Ejemplo ficticio: falta inspeccionar el COBOL y registrar su hash real.",
    "Destino .NET propuesto: una operación de cálculo; todavía no es una referencia.",
    "Faltan especificación, pruebas y resultados de QA."
  ]
}
```

Las relaciones son muchos a muchos: una funcionalidad puede necesitar varios
programas y métodos, y el mismo archivo o símbolo puede aparecer en varias
fichas. Cada ficha conserva su alcance y su evidencia. Compartir un nombre o
una referencia no demuestra que dos implementaciones sean equivalentes.

## Consultas y chequeo

Ejecutar desde la raíz `COBOL-Migrations`, con Python disponible:

```powershell
python agent-system/scripts/system.py catalog query
python agent-system/scripts/system.py catalog query --text descuento
python agent-system/scripts/system.py catalog query --application APP-001
python agent-system/scripts/system.py catalog query --text Programa.cbl --application APP-001
python agent-system/scripts/system.py catalog check
```

`query` permite buscar funcionalidades por texto y limitar la consulta a una
aplicación. Buscar una ruta o un símbolo registrado permite recorrer el mapa
desde el código hacia las funcionalidades. Para cambios de dependencias,
considerar también los consumidores transitivos de las funcionalidades
encontradas, siguiendo en sentido inverso los enlaces `depends_on`.

`check` detecta referencias con rutas ausentes, archivos cuyo hash cambió,
fragmentos `locator` que ya no están presentes y dependencias inválidas. También
permite detectar referencias que incumplen el aislamiento por aplicación.
El chequeo del catálogo comprueba integridad de referencias; no interpreta el
COBOL ni demuestra equivalencia funcional, cobertura suficiente o corrección de
las pruebas.

## Actualización incremental

Ante un cambio, el bibliotecario:

1. Identifica archivos y símbolos modificados en el diff y localiza sus fichas.
2. Revisa las funcionalidades relacionadas, sus consumidores transitivos y los
   programas afectados por cambios en copybooks u otras dependencias.
3. Registra en `gaps` las relaciones que necesitan revisión y el motivo. Conserva
   la evidencia anterior como evidencia histórica, sin presentarla como vigente.
4. Reinspecciona los archivos, corrige las referencias y registra los nuevos hashes
   después de revisar su contenido. Actualizar solo el hash no resuelve un cambio
   de comportamiento ni confirma una correspondencia.
5. Solicita al analista, especificador o QA la revisión que corresponda y enlaza
   sus resultados cuando existan.

Una referencia obsoleta no se elimina para ocultar el faltante. Si fue retirada
deliberadamente, se actualiza el mapa y se documenta la decisión o el faltante
en la ficha.

## Resultados de verificación

`verification.status` admite `NOT_RUN`, `PASS` o `FAIL`:

- `NOT_RUN`: no hay una comprobación aplicable y vigente para el estado registrado.
- `PASS`: hay un resultado de QA satisfactorio respaldado por referencias no vacías
  en `legacy`, `target`, `tests` y `verification.evidence`.
- `FAIL`: QA registró discrepancias o fallos; los resultados y sus referencias
  permiten investigarlos.

`PASS` requiere todas esas referencias, pero su sola presencia no basta para
demostrar equivalencia. La evidencia debe identificar las versiones COBOL y .NET,
los casos ejecutados y los resultados obtenidos. El bibliotecario registra la
conclusión de QA; no la emite por su cuenta.

Si un cambio deja sin vigencia la verificación de una funcionalidad, se actualiza
su estado a `NOT_RUN`, se identifica en `gaps` qué debe repetirse y se conserva
el vínculo con la evidencia histórica. No hace falta repetir controles ajenos al
cambio si QA justifica su reutilización.

## Entrega al orquestador

El bibliotecario devuelve funcionalidades afectadas, ubicaciones comprobadas,
dependencias, evidencia, referencias desactualizadas y preguntas pendientes.
Mantener el catálogo no requiere una firma ni crea una aprobación adicional.
