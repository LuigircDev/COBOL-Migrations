# Entregas entre roles

Usar objetos JSON independientes para tarea y resultado. `../templates/task.json` y `../templates/result.json` son plantillas sin ejecución asociada. Los identificadores de aplicación y funcionalidad se comprueban contra el catálogo cuando se asigna trabajo real. Las listas vacías de la plantilla no representan cobertura ni evidencia.

## Tarea

| Campo obligatorio | Contenido |
| --- | --- |
| `schema_version` | Versión del formato. |
| `task_id` | Identificador único y estable de la tarea. |
| `application_id` | Aplicación destinataria. |
| `feature_ids` | Lista de funcionalidades del catálogo incluidas. |
| `role` | Uno de los ocho IDs de rol canónicos. |
| `objective` | Resultado concreto esperado. |
| `inputs` | Referencias disponibles y sus versiones cuando corresponda. |
| `outputs` | Artefactos esperados y ubicaciones acordadas. |
| `depends_on` | IDs de tareas que deben cerrar antes de ejecutar. |
| `done_when` | Lista de criterios observables de cierre. |

El orquestador completa el alcance antes de delegar. No presenta una ruta esperada como un archivo existente. Las tareas independientes pueden ejecutarse en paralelo si el host dispone de delegación; las dependientes esperan sus entradas.

## Resultado

| Campo obligatorio | Contenido |
| --- | --- |
| `schema_version` | Versión del formato. |
| `task_id` | ID de la tarea recibida. |
| `role` | Rol que produjo el resultado. |
| `status` | `DONE`, `BLOCKED` o `NEEDS_DECISION`. |
| `artifacts` | Artefactos realmente producidos o actualizados. |
| `evidence` | Referencias verificables a comprobaciones y versiones. |
| `findings` | Hallazgos con evidencia, impacto y responsable de corregirlos. |
| `not_run` | Comprobaciones no ejecutadas, motivo e impacto. |
| `next_action` | Próximo paso concreto o cierre explícito. |

Cada hallazgo identifica la regla o funcionalidad afectada, su origen y el criterio para verificar la corrección. El orquestador lo devuelve al autor responsable; no lo resuelve silenciosamente cambiando el contrato. El bibliotecario incorpora las referencias confirmadas al mapa funcional.

Si una herramienta falla, se conserva el error real y se informa el impedimento. Si falta una capacidad, se registra como no ejecutada. Una salida de ejemplo nunca se reutiliza como evidencia de una ejecución real.
