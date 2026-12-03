# Equipo agéntico de migración COBOL a .NET

Definición compartida de ocho roles para practicar desarrollo en Visual COBOL, extracción de especificaciones y migración a C#/.NET. El orquestador coordina; los especialistas producen artefactos; las pruebas y la revisión independiente sustentan la equivalencia.

![Equipo de migración y Orquestador](assets/equipo-agentes.png)

## Punto de entrada para cualquier plataforma

En una sesión nueva, indicar:

> Leé `agent-system/README.md`, `agent-system/contracts/operating-contract.md`, `agent-system/contracts/handoffs.md`, `agent-system/workflow.md` y `agent-system/agents/orchestrator.md`. Actuá como orquestador del equipo. Confirmá capacidades disponibles, elegí la aplicación y avanzá dentro del alcance pedido. Conservá los contratos y reportá la evidencia real.

Los archivos Markdown y JSON son canónicos. No dependen de nombres de modelos, APIs de agentes, archivos de configuración de un proveedor ni bases de datos externas. La plataforma debe cargar estas instrucciones: la carpeta por sí sola no registra agentes automáticamente.

Este repositorio contiene **definiciones y utilidades ejecutables**, no un servidor de agentes ni un scheduler que invoque modelos. El anfitrión hace la delegación, la ejecución y el control de permisos. Si no ofrece subagentes, puede ejecutar los roles por turnos y declarar la independencia que realmente tuvo la revisión. Ver [adaptación](adapters/README.md).

## Organización

| Ruta | Uso |
|---|---|
| [system.json](system.json) | Roles, capacidades por rol y aplicaciones registradas. |
| [agents/](agents/) | Definición de los ocho roles. |
| [workflow.md](workflow.md) | Secuencia, avances automáticos y devolución de hallazgos. |
| [contracts/](contracts/) | Reglas compartidas y encargos/resultados. |
| [tools.json](tools.json) | Contratos de herramientas; distinguir host, proyecto y scripts reales. |
| [catalog/](catalog/) | Mapa funcional COBOL ↔ especificación ↔ .NET ↔ pruebas. |
| [templates/](templates/) | Ejemplos de encargo y resultado para completar. |
| [adapters/](adapters/) | Contrato de integración del anfitrión, sin duplicar roles. |
| [scripts/system.py](scripts/system.py) | Utilidades Python 3.10+ sin paquetes externos. |
| [tests/test_system.py](tests/test_system.py) | Pruebas de las utilidades en directorios temporales. |

## Comandos

Desde la raíz `COBOL-Migrations`, en Windows, Linux o macOS, con Python 3.10 o posterior:

```text
python agent-system/scripts/system.py validate
python agent-system/scripts/system.py doctor
python agent-system/scripts/system.py brief --role librarian --application APP-001 --objective "Inventariar las funcionalidades existentes"
python agent-system/scripts/system.py catalog query --text descuento
python agent-system/scripts/system.py catalog check
python -m unittest discover -s agent-system/tests -v
```

`brief` imprime un encargo para copiar a cualquier plataforma. Con `--output archivo.md` lo guarda sin sobrescribir. Los roles se consultan en `system.json`; generar el encargo no ejecuta un agente.

Para `cobol-analyst`, el brief por defecto corresponde a la primera extracción: omite el catálogo y excluye sus consultas. El host debe entregar solo fuentes, configuración y ejecuciones, sin heredar la consigna del autor. Después de congelar el análisis, `--analysis-pass refinement` permite preparar el contraste con el catálogo y otros artefactos.

```text
python agent-system/scripts/system.py snapshot --application APP-001 --output 01-calculadora-descuentos/evidence/baseline.json
python agent-system/scripts/system.py compare --expected referencia.txt --actual resultado.txt --output comparacion.json
```

Los argumentos de archivos de entrada y salida de `compare` y `--output` son relativos al directorio de ejecución o absolutos. Las referencias del catálogo son relativas a la raíz del repositorio. El script detecta esa raíz a partir de su ubicación; `--root RUTA`, antes del subcomando, permite comprobar otra copia de las aplicaciones.

`compare` comprueba bytes de dos archivos, sin normalización implícita; no ejecuta aplicaciones. QA debe capturar también errores, códigos de salida, estados y otros efectos relevantes. Un resultado `PASS` de `validate` o `catalog check` significa integridad estructural, no equivalencia de programas.

Los reportes con `--output` no sobrescriben archivos existentes. Usar nombres por ejecución. Los snapshots guardan rutas y hashes, no contenido; excluyen directorios de compilación, evidencia y archivos de secretos reconocidos. Su alcance y exclusiones quedan en el reporte.

## Primer uso

1. Ejecutar `validate` y `doctor`. `doctor` detecta ejecutables en PATH; no prueba compatibilidad del SDK ni del compilador con un proyecto.
2. Elegir `APP-001` a `APP-005` y asignar un encargo al orquestador o un especialista.
3. Configurar los comandos de compilación/ejecución cuando exista el primer proyecto. No están implementados todavía; Visual COBOL puede requerir su consola de desarrollo.
4. Actualizar el catálogo desde evidencia. Inicialmente está vacío: las cinco aplicaciones solo tienen su descripción.

Las decisiones y tareas viven en cada aplicación, junto con sus especificaciones, código y evidencia. Esta carpeta conserva únicamente el sistema compartido. El flujo no exige firmas rutinarias; una comprobación requerida sin ejecutar impide declarar completo ese resultado. Las decisiones de negocio no resueltas se consultan al usuario.
