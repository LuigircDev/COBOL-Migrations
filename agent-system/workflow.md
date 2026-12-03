# Flujo por funcionalidad

La unidad de trabajo es una funcionalidad identificada en `catalog/features.json`, dentro de una aplicación. `system.json` define el sistema, `tools.json` los contratos de herramientas y `agents/*.md` los roles. El catálogo conecta comportamiento original, especificación, destino y evidencia; no certifica equivalencia.

Durante el inventario inicial o la construcción de un ejercicio se admiten tareas sin `feature_ids`. El bibliotecario asigna esos IDs al descubrir el alcance; los faltantes se registran sin inventar referencias a código futuro. Una tarea pequeña no necesita convocar los ocho roles: el orquestador selecciona los necesarios, conservando la separación entre implementación y revisión.

## Secuencia

1. **Preparar.** El `orchestrator` delimita objetivo, versiones y criterios de cierre. Consulta al `librarian`, identifica dependencias y entrega una tarea según `contracts/handoffs.md`.
2. **Construir la referencia.** El `cobol-developer` desarrolla el ejercicio COBOL cuando corresponda. El `test-engineer` registra entradas, salidas, errores y efectos observables de su ejecución. No se utiliza la implementación .NET para inventar resultados esperados.
3. **Reconstruir comportamiento.** El `cobol-analyst` vincula reglas y estructuras con ubicaciones del código. Distingue observación ejecutada, lectura estática e hipótesis. El `spec-engineer` convierte esa evidencia en reglas verificables y registra ambigüedades.
4. **Migrar.** El `dotnet-developer` implementa el contrato. Las dudas vuelven al autor del análisis o de la especificación; las respuestas actualizan sus artefactos y el mapa del `librarian`.
5. **Verificar.** El `test-engineer` ejecuta comprobaciones pertinentes y comparación diferencial con las mismas entradas y estados iniciales. El `equivalence-reviewer` examina reglas, evidencia y discrepancias. Cada hallazgo vuelve al autor responsable y se vuelve a verificar tras la corrección.
6. **Cerrar.** El `orchestrator` comprueba criterios técnicos, alcance y evidencia vigente. El `librarian` actualiza correspondencias, cobertura parcial y pendientes. El cierre declara qué se verificó, con qué versiones y qué quedó sin ejecutar.

El recorrido avanza automáticamente cuando cumple sus criterios técnicos. No requiere firmas humanas por fase ni gates clínicos, de seguridad o cumplimiento por rutina. Se incorporan comprobaciones específicas cuando el alcance real las exige. Una falta de herramientas no justifica declarar una prueba aprobada.

## Ejecución portable

El host proporciona herramientas y, opcionalmente, delegación mediante `adapters/`. El paquete no incluye un ejecutor LLM ni un scheduler. Si faltan subagentes, el trabajo continúa secuencialmente con roles explícitos. Cambiar de rol dentro de una misma instancia no constituye revisión independiente: se informa esa limitación y no se declara cumplido un criterio que la requiera.

Solo se solicita una decisión humana sobre semántica que la evidencia no permite resolver o sobre cambios de negocio. Los permisos externos siguen las reglas del host; el sistema no concede ni presupone autorizaciones.

## CLI de apoyo

Desde la carpeta `agent-system`, con Python disponible:

```text
python scripts/system.py validate
python scripts/system.py doctor
python scripts/system.py brief --role cobol-analyst --application APP-001 --objective "Extraer reglas de la funcionalidad asignada"
python scripts/system.py catalog query --application APP-001 --text "importe"
python scripts/system.py catalog check
python scripts/system.py snapshot --application APP-001 --output evidence/app-001-snapshot.json
python scripts/system.py compare --expected evidence/expected.txt --actual evidence/actual.txt --output evidence/comparison.json
```

`brief` admite `--output RUTA`; los filtros de `catalog query` y la salida de `compare` son opcionales. Estas utilidades ayudan a validar configuración, preparar contexto, consultar correspondencias y registrar/comparar evidencia. No ejecutan una migración, no delegan a un modelo y no demuestran por sí solas equivalencia funcional. Un snapshot registra la referencia capturada; no sustituye una ejecución.
