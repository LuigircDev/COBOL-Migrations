# Adaptadores del host

Este directorio describe cómo conectar el sistema portable con las capacidades reales del host. `adapter.example.json` es un ejemplo declarativo deshabilitado; no implementa un proveedor, no contiene APIs ejecutables y no concede permisos.

El host debe resolver los IDs de `../tools.json` a herramientas existentes, describir sus argumentos reales y conservar resultados y errores sin fabricar evidencia. Una capacidad ausente se informa como no disponible. `agent.delegate` es opcional: sin ella, el orquestador ejecuta el flujo secuencialmente y declara cualquier limitación de independencia.

Contratos disponibles:

```text
fs.read             fs.search           fs.write
process.run         agent.delegate
cobol.build         cobol.run
dotnet.build        dotnet.test
system.validate     context.brief
catalog.query       catalog.check
evidence.snapshot   evidence.compare
```

Para adaptar un host:

1. Consultar las herramientas realmente disponibles y sus permisos.
2. Asociar únicamente las capacidades comprobadas a los IDs anteriores. Conservar `null` y `enabled: false` para las ausentes.
3. Resolver rutas respecto del proyecto seleccionado; no asumir directorios globales ni credenciales.
4. Probar las asociaciones pertinentes y registrar qué se ejecutó. La existencia de este JSON no verifica ninguna asociación.
5. Mantener las restricciones del host sobre procesos, escritura, delegación y acciones externas. Solicitar una autorización externa cuando ese host la requiera; no derivarla del rol asignado.

Los comandos CLI de `../scripts/system.py` proporcionan apoyo local mediante Python estándar. Preparar un brief no llama a un modelo; registrar un snapshot no compila COBOL; comparar dos archivos no reemplaza el conjunto de pruebas ni la revisión de equivalencia. El host debe implementar explícitamente cualquier ejecución adicional.
