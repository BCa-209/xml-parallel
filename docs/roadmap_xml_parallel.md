# Roadmap de implementación --- XML-PARALLEL

**Proyecto:** Sistema distribuido para procesar comprobantes
electrónicos XML\
**Tecnologías:** Python, RabbitMQ, Docker, Kubernetes (Minikube),
PostgreSQL y Matplotlib\
**Objetivo:** Procesar entre 10 000 y 50 000 comprobantes XML simulados
en paralelo, consolidar los resultados sin pérdida ni duplicidad y
comparar el rendimiento con una implementación secuencial.

------------------------------------------------------------------------

## 1. Alcance y criterios de éxito

### 1.1 Funcionalidad que se implementará

El sistema recibirá un lote de comprobantes XML simulados. Para cada
comprobante:

1.  Leerá y analizará el XML.
2.  Validará que el documento sea XML bien formado.
3.  Comprobará la presencia y validez de campos definidos por el
    proyecto.
4.  Extraerá identificador, emisor, fecha, moneda, subtotal, IGV y
    total.
5.  Calculará o verificará importes.
6.  Clasificará el comprobante como válido o inválido y registrará los
    motivos.
7.  Guardará un resultado por comprobante y generará un resumen del
    lote.

**Importante:** los documentos serán datos sintéticos de demostración,
no comprobantes tributarios reales ni una validación oficial de SUNAT.
Las reglas de validación deben documentarse y mantenerse iguales en las
versiones secuencial y distribuida.

### 1.2 Criterios de aceptación

-   [ ] El generador produce lotes reproducibles de 10 000, 25 000 y 50
    000 XML.
-   [x] La versión secuencial procesa el lote completo y genera
    resultados verificables.
-   [ ] La versión distribuida produce exactamente los mismos resultados
    lógicos que la secuencial.
-   [ ] Se pueden ejecutar pruebas con 1, 2 y 4 Workers.
-   [ ] Una tarea no confirmada se vuelve a procesar si el Worker que la
    recibió desaparece.
-   [ ] Los reintentos no crean resultados duplicados.
-   [ ] El sistema registra errores y permite identificar tareas
    pendientes o fallidas.
-   [ ] Se demuestra la recuperación después de eliminar un Pod Worker.
-   [ ] Se calculan tiempo, speedup, eficiencia y throughput mediante
    mediciones repetidas.

La comparación exacta debe realizarse sobre resultados normalizados y
ordenados por un identificador estable; no sobre el orden de llegada de
los mensajes, porque este puede variar.

------------------------------------------------------------------------

## 2. Arquitectura objetivo

``` text
                    Usuario / cliente
                           |
                           v
                    API o proceso Master
                    - recibe lote
                    - registra ejecución
                    - publica tareas
                    - consulta progreso
                           |
                           v
                  RabbitMQ (cola durable)
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
          Worker 1      Worker 2      Worker P
             |             |             |
             +-------------+-------------+
                           |
                           v
                    PostgreSQL
                 - tareas / estados
                 - resultados únicos
                 - resumen del lote
                           |
                           v
                    Consolidación
                           |
                           v
                 Reporte y métricas
```

### Responsabilidad de cada componente

  -----------------------------------------------------------------------
  Componente                          Responsabilidad
  ----------------------------------- -----------------------------------
  Generador                           Crear XML sintéticos válidos e
                                      inválidos con una semilla
                                      reproducible.

  Secuencial                          Procesar el mismo lote sin
                                      concurrencia y producir la
                                      referencia.

  Master                              Crear una ejecución, registrar
                                      tareas, publicarlas y controlar el
                                      progreso.

  RabbitMQ                            Mantener la cola y entregar tareas
                                      a los consumidores.

  Worker                              Procesar una tarea y persistir su
                                      resultado.

  PostgreSQL                          Conservar estados y resultados con
                                      restricciones de integridad.

  Kubernetes                          Desplegar, descubrir, escalar y
                                      recuperar Pods.

  Benchmark                           Ejecutar escenarios y guardar
                                      mediciones comparables.
  -----------------------------------------------------------------------

**Decisión de diseño:** cada mensaje debe representar una tarea
identificada de forma única. El mensaje incluirá como mínimo `run_id`,
`task_id` y los datos necesarios para localizar o procesar el XML. Para
evitar mensajes excesivamente grandes, se puede almacenar el XML en un
volumen compartido o en almacenamiento accesible por los Workers y
enviar por RabbitMQ solo su identificador y ubicación. Para una primera
versión pequeña, también puede enviarse el contenido XML en el mensaje.

------------------------------------------------------------------------

# 3. Roadmap por fases

## Fase 0 --- Definición y preparación del entorno

**Objetivo:** cerrar las decisiones técnicas antes de programar.

### Tareas

-   [x] Crear el repositorio Git `xml-parallel`.
-   [x] Crear un `README.md` inicial con objetivo, alcance y
    tecnologías.
-   [x] Definir la estructura de carpetas del proyecto.
-   [x] Elegir una versión de Python y fijarla en el proyecto.
-   [x] Crear un entorno virtual (`venv`).
-   [x] Definir dependencias y fijar versiones.
-   [x] Instalar Docker y verificar que puede ejecutar contenedores.
-   [ ] Instalar `kubectl` y Minikube.
-   [ ] Verificar que Kubernetes inicia y que `kubectl get nodes`
    muestra el nodo listo.
-   [ ] Reservar recursos para Minikube sin agotar la memoria del
    equipo.
-   [x] Registrar las versiones de las herramientas en el README.

### Decisiones que deben quedar documentadas

-   Lenguaje: Python.
-   Broker: RabbitMQ.
-   Base de datos: PostgreSQL.
-   Orquestador local: Minikube.
-   Procesamiento: una tarea por comprobante en la primera versión.
-   Identificador de tarea: UUID o identificador determinista compuesto
    por ejecución y comprobante.
-   Reintentos: limitados; después de superar el máximo, enviar la tarea
    a una cola de mensajes fallidos (DLQ).

### Entregables

-   Repositorio creado.
-   Entorno local operativo.
-   Documento `docs/decisiones-tecnicas.md`.

### Validación para avanzar

Todos los comandos básicos de Docker, `kubectl` y Minikube deben
funcionar antes de empezar la integración.

------------------------------------------------------------------------

## Fase 1 --- Diseño del formato XML y generación de datos

**Objetivo:** producir un conjunto de comprobantes de prueba controlado
y reproducible.

### Tareas

-   [x] Definir un esquema XML simplificado para el comprobante.
-   [x] Definir campos obligatorios y sus tipos.
-   [x] Definir reglas de negocio: identificador, fecha, moneda,
    importes e IGV.
-   [x] Definir casos válidos e inválidos.
-   [x] Crear el generador de XML.
-   [x] Permitir elegir la cantidad de documentos.
-   [x] Permitir establecer una semilla aleatoria.
-   [x] Guardar los documentos en directorios separados por ejecución.
-   [x] Generar un manifiesto CSV o JSON con los identificadores y datos
    esperados.
-   [x] Registrar cuántos documentos son válidos y cuántos inválidos.

### Casos de prueba sugeridos

  -----------------------------------------------------------------------
  Caso                                Ejemplo de condición
  ----------------------------------- -----------------------------------
  XML válido                          Estructura y campos correctos.

  XML mal formado                     Etiqueta sin cerrar o estructura
                                      inválida.

  Campo obligatorio ausente           Falta el identificador o la fecha.

  Importe inválido                    Total negativo o formato no
                                      numérico.

  Inconsistencia aritmética           Subtotal + IGV no coincide con el
                                      total, según la regla definida.

  Identificador repetido              Dos archivos del mismo lote
                                      comparten identificador.

  Fecha inválida                      Fecha que no cumple el formato
                                      acordado.
  -----------------------------------------------------------------------

### Acciones de implementación

1.  Crear `generator/`.
2.  Implementar una plantilla XML.
3.  Implementar funciones para generar cada tipo de caso.
4.  Implementar `--count`, `--seed` y `--output`.
5.  Generar primero 100 documentos.
6.  Revisar manualmente varios archivos.
7.  Ejecutar de nuevo con la misma semilla y comprobar que el lote sea
    reproducible.
8.  Generar lotes de 10 000, 25 000 y 50 000 documentos.

### Entregables

-   Generador de comprobantes.
-   Esquema o especificación del XML.
-   Lotes de prueba o instrucciones para regenerarlos.
-   Manifiesto de datos esperados.

### Validación para avanzar

La cantidad de documentos generados debe coincidir con la solicitada y
los casos válidos e inválidos deben estar distribuidos según la
configuración del generador.

------------------------------------------------------------------------

## Fase 2 --- Implementación secuencial de referencia

**Objetivo:** construir primero la lógica correcta, sin RabbitMQ ni
Kubernetes.

### Tareas

-   [x] Crear una función que lea un comprobante.
-   [x] Implementar el análisis XML.
-   [x] Implementar las validaciones estructurales.
-   [x] Implementar las validaciones de negocio.
-   [x] Extraer y normalizar los campos.
-   [x] Generar un resultado uniforme para documentos válidos e
    inválidos.
-   [x] Procesar el lote completo secuencialmente.
-   [x] Guardar los resultados en JSON o PostgreSQL.
-   [x] Medir tiempo total y cantidad procesada.
-   [x] Implementar pruebas unitarias para cada regla.
-   [x] Implementar pruebas de integración con lotes pequeños.

### Contrato de resultado sugerido

Cada comprobante debe producir un registro con campos equivalentes a:

``` json
{
  "document_id": "COMP-000001",
  "valid": true,
  "issuer_id": "20123456789",
  "issue_date": "2026-01-15",
  "currency": "PEN",
  "subtotal": 100.00,
  "tax": 18.00,
  "total": 118.00,
  "errors": []
}
```

Para documentos inválidos, `valid` será `false` y `errors` contendrá
códigos de error estables. No se deben usar mensajes variables como base
de la comparación exacta.

### Acciones

1.  Implementar `processor/` con la lógica compartida.
2.  Crear `sequential/main.py`.
3.  Ejecutar con 100 documentos y revisar los resultados.
4.  Ejecutar con 10 000 documentos.
5.  Guardar el tiempo y el resultado de referencia.
6.  Repetir la prueba varias veces.
7.  Confirmar que cada documento tenga un resultado.

### Entregables

-   Procesador reutilizable.
-   Ejecutable secuencial.
-   Pruebas unitarias y de integración.
-   Archivo de referencia con resultados normalizados.
-   Medición inicial del tiempo secuencial.

### Validación para avanzar

La versión secuencial debe ser correcta y determinista. No se debe
comenzar a distribuir trabajo mientras existan diferencias o reglas de
validación ambiguas.

------------------------------------------------------------------------

## Fase 3 --- Diseño de persistencia e integridad

**Objetivo:** asegurar que los resultados sobrevivan a reinicios y que
los reintentos no generen duplicados.

### Modelo de datos mínimo

  -----------------------------------------------------------------------
  Tabla                   Campos relevantes       Propósito
  ----------------------- ----------------------- -----------------------
  `runs`                  `run_id`, `status`,     Una ejecución o lote.
                          `created_at`,           
                          `finished_at`           

  `tasks`                 `task_id`, `run_id`,    Estado de cada tarea.
                          `document_id`,          
                          `status`, `attempts`    

  `results`               `task_id`,              Resultado consolidado.
                          `document_id`, `valid`, 
                          `result_json`           
  -----------------------------------------------------------------------

### Tareas

-   [ ] Crear el esquema de PostgreSQL.
-   [ ] Definir claves primarias y foráneas.
-   [ ] Añadir una restricción `UNIQUE` para impedir más de un resultado
    por tarea.
-   [ ] Definir estados: `pending`, `processing`, `completed`, `failed`.
-   [ ] Implementar transacciones para guardar resultado y cambiar el
    estado.
-   [ ] Definir cómo se recuperan tareas que quedan en estado
    `processing`.
-   [ ] Definir una política de reintentos y una cola DLQ.
-   [ ] Definir cómo se determina que un lote terminó.

### Regla crítica de procesamiento

El Worker debe guardar el resultado de forma idempotente. Si recibe
nuevamente la misma tarea, la restricción única y la lógica
transaccional deben impedir que se cree un segundo resultado.

**No se debe afirmar que RabbitMQ y PostgreSQL forman una única
transacción distribuida.** En esta arquitectura se busca entrega al
menos una vez y persistencia idempotente. Puede haber reentregas; el
objetivo es que no produzcan duplicados en los resultados consolidados.

### Entregables

-   Esquema SQL o migraciones.
-   Capa de acceso a datos.
-   Pruebas de inserción repetida y transacciones.
-   Documento `docs/integridad-y-estados.md`.

### Validación para avanzar

Enviar dos veces la misma tarea no debe crear dos resultados. Una
interrupción durante una operación de guardado no debe dejar un
resultado parcialmente escrito.

------------------------------------------------------------------------

## Fase 4 --- Implementación del broker y comunicación asíncrona

**Objetivo:** permitir que Master y Workers intercambien tareas mediante
RabbitMQ.

### Tareas

-   [ ] Levantar RabbitMQ localmente.
-   [ ] Crear una cola durable de tareas.
-   [ ] Definir mensajes persistentes.
-   [ ] Crear el productor de mensajes en el Master.
-   [ ] Crear el consumidor de mensajes en el Worker.
-   [ ] Configurar confirmación manual (`ACK`) después de persistir el
    resultado.
-   [ ] Configurar reentrega de mensajes no confirmados.
-   [ ] Configurar reintentos limitados.
-   [ ] Configurar DLQ para tareas que no pueden completarse.
-   [ ] Definir nombres de colas y variables de entorno.
-   [ ] Registrar errores de conexión y reconexión.

### Flujo que debe implementarse

1.  Master registra el lote y sus tareas en la base de datos.
2.  Master publica los mensajes en RabbitMQ.
3.  RabbitMQ entrega cada mensaje a un Worker disponible.
4.  Worker procesa el XML.
5.  Worker guarda el resultado y marca la tarea como completada mediante
    una transacción.
6.  Worker envía `ACK`.
7.  Si el Worker cae antes del `ACK`, RabbitMQ puede volver a entregar
    el mensaje.
8.  El siguiente Worker verifica el estado y procesa o reconoce la tarea
    sin duplicar el resultado.

### Precaución sobre publicación

La publicación de mensajes y el registro de tareas en PostgreSQL son
operaciones separadas. Para una solución más robusta, implementar un
patrón **Transactional Outbox**: registrar la tarea y un evento
pendiente en la misma transacción de PostgreSQL; un publicador envía los
eventos a RabbitMQ y los marca como publicados. Así se reduce el riesgo
de registrar una tarea que nunca se publique.

### Entregables

-   Servicio RabbitMQ operativo.
-   Productor y consumidor funcionales.
-   Prueba de varios Workers conectados al mismo broker.
-   Pruebas de ACK, reentrega y DLQ.

### Validación para avanzar

Las tareas deben distribuirse entre consumidores sin que el Master tenga
que invocar directamente a cada Worker. Una tarea sin ACK debe poder
volver a la cola.

------------------------------------------------------------------------

## Fase 5 --- Implementación del Master-Worker completo

**Objetivo:** conectar el generador, el coordinador, RabbitMQ, los
Workers y la persistencia.

### Tareas del Master

-   [ ] Recibir o localizar un lote.
-   [ ] Crear un `run_id`.
-   [ ] Registrar todas las tareas.
-   [ ] Publicar las tareas pendientes.
-   [ ] Consultar el avance del lote.
-   [ ] Detectar tareas completadas, pendientes y fallidas.
-   [ ] Consolidar resultados desde PostgreSQL.
-   [ ] Generar un resumen final.
-   [ ] Exponer el estado del procesamiento.

### Tareas del Worker

-   [ ] Conectarse al broker mediante configuración externa.
-   [ ] Consumir tareas.
-   [ ] Validar el formato del mensaje.
-   [ ] Obtener el XML.
-   [ ] Ejecutar el procesador compartido con la versión secuencial.
-   [ ] Guardar el resultado idempotentemente.
-   [ ] Confirmar el mensaje solo después de guardar correctamente.
-   [ ] Manejar excepciones y reintentos.
-   [ ] Registrar identificador de tarea, duración y resultado.

### Pruebas

-   [ ] Ejecutar con un Worker.
-   [ ] Ejecutar con dos Workers.
-   [ ] Ejecutar con cuatro Workers.
-   [ ] Comparar resultados con la referencia secuencial.
-   [ ] Verificar que todas las tareas alcancen un estado terminal.
-   [ ] Verificar que el resumen no cuente duplicados.

### Entregables

-   Master funcional.
-   Worker funcional.
-   Procesamiento distribuido local.
-   Resultados comparables con la versión secuencial.

### Validación para avanzar

El resultado lógico consolidado debe coincidir con el secuencial para el
mismo lote, independientemente del número de Workers.

------------------------------------------------------------------------

## Fase 6 --- Contenerización con Docker

**Objetivo:** empaquetar los servicios para ejecutarlos de manera
reproducible.

### Tareas

-   [ ] Crear `Dockerfile` para Master.
-   [ ] Crear `Dockerfile` para Worker.
-   [ ] Usar una imagen base ligera y una versión fija de Python.
-   [ ] Instalar dependencias desde un archivo bloqueado.
-   [ ] Ejecutar los procesos con un usuario no privilegiado.
-   [ ] Añadir `.dockerignore`.
-   [ ] Configurar variables de entorno para broker y base de datos.
-   [ ] No fijar IP, contraseñas ni parámetros de entorno dentro del
    código.
-   [ ] Añadir comprobaciones de salud cuando correspondan.
-   [ ] Construir las imágenes.
-   [ ] Probarlas fuera de Kubernetes, conectadas a RabbitMQ y
    PostgreSQL.
-   [ ] Documentar cómo construir y ejecutar cada imagen.

### Variables de entorno orientativas

``` text
RABBITMQ_HOST
RABBITMQ_PORT
RABBITMQ_USER
RABBITMQ_PASSWORD
RABBITMQ_QUEUE
DATABASE_HOST
DATABASE_PORT
DATABASE_NAME
DATABASE_USER
DATABASE_PASSWORD
WORKER_PREFETCH_COUNT
MAX_RETRIES
```

Las contraseñas no deben guardarse en un `ConfigMap` ni en el
repositorio. En Kubernetes se utilizará un `Secret`.

### Entregables

-   `Dockerfile.master`.
-   `Dockerfile.worker`.
-   `.dockerignore`.
-   Imágenes construibles.
-   Instrucciones de ejecución local.

### Validación para avanzar

Master y Worker deben funcionar en contenedores y comunicarse mediante
nombres de servicio, no mediante direcciones IP escritas en el código.

------------------------------------------------------------------------

## Fase 7 --- Despliegue y orquestación con Kubernetes

**Objetivo:** desplegar todos los componentes y administrar las réplicas
de Workers.

### Recursos Kubernetes

  -----------------------------------------------------------------------
  Manifiesto              Recurso                 Propósito
  ----------------------- ----------------------- -----------------------
  `namespace.yaml`        Namespace               Aislar los recursos del
                                                  proyecto.

  `configmap.yaml`        ConfigMap               Configuración no
                                                  sensible.

  `secret.yaml`           Secret                  Credenciales.

  `postgres.yaml`         StatefulSet / Service / Base de datos
                          PVC                     persistente.

  `rabbitmq.yaml`         StatefulSet o           Broker y almacenamiento
                          Deployment / Service /  persistente.
                          PVC                     

  `master.yaml`           Deployment / Service    Coordinador.

  `worker.yaml`           Deployment              Réplicas de
                                                  trabajadores.
  -----------------------------------------------------------------------

### Tareas

-   [ ] Crear el Namespace del proyecto.
-   [ ] Crear ConfigMap y Secret.
-   [ ] Desplegar PostgreSQL con almacenamiento persistente.
-   [ ] Desplegar RabbitMQ con almacenamiento persistente.
-   [ ] Crear Services para PostgreSQL y RabbitMQ.
-   [ ] Desplegar Master.
-   [ ] Crear Service para Master si necesita acceso desde fuera del
    clúster.
-   [ ] Desplegar Workers.
-   [ ] Configurar `requests` y `limits` de CPU y memoria.
-   [ ] Configurar `readinessProbe` y `livenessProbe` adecuadas.
-   [ ] Comprobar DNS interno y conectividad.
-   [ ] Verificar logs y eventos.
-   [ ] Probar escalado manual de Workers.

### Comandos de verificación

``` bash
kubectl apply -f k8s/
kubectl get pods -n xml-parallel
kubectl get services -n xml-parallel
kubectl logs deployment/worker -n xml-parallel
kubectl scale deployment/worker --replicas=4 -n xml-parallel
```

Los nombres de recursos y el Namespace deben coincidir con los definidos
en los manifiestos.

### Escenarios obligatorios

-   [ ] P = 1 Worker.
-   [ ] P = 2 Workers.
-   [ ] P = 4 Workers.
-   [ ] Escalar de 1 a 4 y comprobar que aparecen las réplicas.
-   [ ] Escalar de 4 a 1 y comprobar que el sistema sigue operativo.

### Entregables

-   Directorio `k8s/` completo.
-   Instrucciones de despliegue.
-   Evidencias de Pods y Services funcionando.

### Validación para avanzar

Todos los servicios deben comunicarse dentro del clúster y el Deployment
debe mantener la cantidad de Workers solicitada.

------------------------------------------------------------------------

## Fase 8 --- Tolerancia a fallos y pruebas de integridad

**Objetivo:** demostrar que la caída de un Worker no causa pérdida ni
duplicación de resultados.

### Pruebas que deben ejecutarse

  -----------------------------------------------------------------------
  Prueba                  Acción                  Resultado esperado
  ----------------------- ----------------------- -----------------------
  Caída de Worker         Eliminar un Pod         Kubernetes crea un
                          mientras procesa.       reemplazo.

  Mensaje sin ACK         Interrumpir un Worker   El mensaje vuelve a
                          antes de confirmar.     estar disponible.

  Reentrega               Procesar nuevamente una No aparece un segundo
                          tarea ya guardada.      resultado.

  Caída temporal del      Interrumpir la conexión El consumidor se
  broker                  de un consumidor.       reconecta y continúa.

  Error permanente        Enviar un XML           Se registra el error y
                          irrecuperablemente      se aplica la política
                          inválido o mensaje      de DLQ.
                          defectuoso.             

  Reinicio de Pod         Reiniciar un Worker.    Las tareas pendientes
                                                  siguen disponibles.
  -----------------------------------------------------------------------

### Procedimiento para la demostración de caída

1.  Iniciar un lote suficientemente grande para que el procesamiento
    siga activo.
2.  Consultar los Pods y localizar uno de los Workers.
3.  Eliminar ese Pod con `kubectl delete pod`.
4.  Observar que Kubernetes crea un Pod de reemplazo.
5.  Revisar los logs del broker y de los Workers.
6.  Esperar a que el lote termine.
7.  Comparar el número de tareas registradas con los resultados únicos.
8.  Comparar el resultado consolidado con la referencia secuencial.

### Comprobaciones obligatorias

-   Total de tareas registradas.
-   Total de resultados únicos.
-   Total de tareas completadas.
-   Total de tareas fallidas o en DLQ.
-   Cantidad de identificadores duplicados.
-   Diferencias entre el resultado secuencial y el distribuido.

**Criterio de aprobación:** ninguna tarea aceptada puede desaparecer
silenciosamente. Cada una debe terminar como completada o quedar
registrada explícitamente como fallida, con información suficiente para
investigar o reintentar.

### Entregables

-   Pruebas automatizadas o guiones reproducibles.
-   Logs de la caída y recuperación.
-   Consultas de verificación de duplicados.
-   Evidencias de resultados íntegros.

------------------------------------------------------------------------

## Fase 9 --- Benchmark y análisis de rendimiento

**Objetivo:** medir el efecto de aumentar el número de Workers y
explicar los costos de distribución.

### Matriz de pruebas

Ejecutar cada configuración con el mismo conjunto de datos y las mismas
reglas.

    Tamaño del lote  Secuencial   P = 1   P = 2   P = 4
  ----------------- ------------ ------- ------- -------
             10 000      Sí        Sí      Sí      Sí
             25 000      Sí        Sí      Sí      Sí
             50 000      Sí        Sí      Sí      Sí

-   [ ] Ejecutar una prueba de calentamiento que no se incluya en las
    mediciones.
-   [ ] Realizar al menos 3 repeticiones por configuración;
    preferiblemente 5.
-   [ ] Usar el mismo lote, semilla y configuración de validación.
-   [ ] Medir desde el inicio acordado hasta la consolidación final.
-   [ ] Registrar CPU y memoria.
-   [ ] Registrar mensajes procesados, reintentos y errores.
-   [ ] Guardar cada ejecución en CSV o JSON.
-   [ ] Calcular promedios y dispersión.
-   [ ] Generar gráficos comparativos.

### Métricas

**Tiempo de ejecución**

`T_p = tiempo total de procesamiento distribuido con P Workers`

**Speedup**

`S_p = T_secuencial / T_p`

**Eficiencia**

`E_p = S_p / P`

Para expresarla como porcentaje:

`Eficiencia (%) = E_p * 100`

**Throughput**

`Throughput = cantidad de comprobantes procesados / tiempo total en segundos`

### Datos que conviene registrar

``` text
run_id
dataset_size
worker_replicas
repetition
elapsed_seconds
processed_documents
valid_documents
invalid_documents
throughput
speedup
efficiency
cpu_usage
memory_usage
retry_count
failure_count
```

### Gráficos requeridos

-   [ ] Tiempo de ejecución frente al número de Workers.
-   [ ] Speedup frente al número de Workers.
-   [ ] Eficiencia frente al número de Workers.
-   [ ] Throughput frente al número de Workers.
-   [ ] Opcional: uso de CPU y memoria por configuración.

### Análisis que debe incluir el informe

-   ¿Aumenta el throughput al aumentar los Workers?
-   ¿El tiempo disminuye proporcionalmente?
-   ¿Qué parte del tiempo corresponde a comunicación y persistencia?
-   ¿RabbitMQ o PostgreSQL se convierten en cuellos de botella?
-   ¿Los Workers reciben cargas equilibradas?
-   ¿La CPU llega a saturarse?
-   ¿Qué configuración ofrece el mejor resultado observado?

**Cuidado con la comparación:** define el inicio y el final de cada
medición. Si el tiempo secuencial incluye lectura de archivos, el tiempo
distribuido también debe incluir una etapa equivalente. No compares solo
el tiempo de cálculo de una versión con el tiempo completo de la otra.

### Entregables

-   Script de benchmark.
-   Datos CSV/JSON.
-   Gráficos.
-   Análisis de resultados y limitaciones.

------------------------------------------------------------------------

## Fase 10 --- Documentación, informe y sustentación

**Objetivo:** entregar un proyecto reproducible y demostrar sus
propiedades técnicas.

### Repositorio

-   [ ] Revisar que el repositorio no contenga contraseñas, credenciales
    ni archivos temporales.
-   [ ] Documentar requisitos y versiones.
-   [ ] Documentar cómo generar datos.
-   [ ] Documentar cómo ejecutar la versión secuencial.
-   [ ] Documentar cómo desplegar en Kubernetes.
-   [ ] Documentar cómo cambiar P entre 1, 2 y 4.
-   [ ] Documentar cómo ejecutar las pruebas de fallos.
-   [ ] Documentar cómo reproducir los benchmarks.
-   [ ] Añadir capturas o evidencias relevantes.

### Informe técnico de máximo 5 páginas

Estructura sugerida:

1.  **Introducción y objetivos:** problema, alcance y volumen de datos.
2.  **Arquitectura:** diagrama Master-Worker, RabbitMQ, PostgreSQL y
    Kubernetes.
3.  **Implementación:** Docker, manifiestos, comunicación asíncrona y
    sincronización.
4.  **Tolerancia a fallos:** ACK, reentrega, idempotencia y evidencia de
    recuperación.
5.  **Resultados y conclusiones:** tablas, gráficos, speedup,
    eficiencia, throughput y cuellos de botella.

### Sustentación de 10 minutos

  Tiempo        Demostración
  ------------- ------------------------------------------
  0:00--1:30    Problema, objetivo y arquitectura.
  1:30--3:00    Despliegue y estado de los servicios.
  3:00--4:30    Ejecución con P = 1.
  4:30--6:00    Ejecución con P = 4.
  6:00--8:00    Eliminación de un Worker y recuperación.
  8:00--9:30    Resultados de integridad y rendimiento.
  9:30--10:00   Conclusiones.

### Entregables finales

-   Repositorio Git completo.
-   Informe técnico de hasta 5 páginas.
-   Gráficos y datos de rendimiento.
-   Evidencias de tolerancia a fallos.
-   Guion de sustentación.

------------------------------------------------------------------------

# 4. Estructura de carpetas propuesta

``` text
xml-parallel/
├── generator/
│   ├── generate.py
│   └── templates/
├── processor/
│   ├── xml_parser.py
│   ├── validator.py
│   └── models.py
├── sequential/
│   └── main.py
├── master/
│   ├── main.py
│   ├── dispatcher.py
│   ├── publisher.py
│   └── aggregator.py
├── worker/
│   ├── main.py
│   ├── consumer.py
│   └── processor.py
├── persistence/
│   ├── database.py
│   ├── repositories.py
│   └── migrations/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── failure/
├── benchmarks/
│   ├── run_benchmark.py
│   ├── analyze.py
│   └── results/
├── docker/
│   ├── Dockerfile.master
│   └── Dockerfile.worker
├── k8s/
│   ├── namespace.yaml
│   ├── configmap.yaml
│   ├── secret.example.yaml
│   ├── postgres.yaml
│   ├── rabbitmq.yaml
│   ├── master.yaml
│   └── worker.yaml
├── docs/
│   ├── decisiones-tecnicas.md
│   ├── formato-xml.md
│   ├── integridad-y-estados.md
│   └── arquitectura.md
├── .gitignore
├── .dockerignore
├── requirements.txt
└── README.md
```

Esta estructura es una propuesta inicial. Puede ajustarse cuando se
definan las interfaces entre módulos; evita crear archivos vacíos solo
para completar el árbol.

------------------------------------------------------------------------

# 5. Orden de ejecución y dependencias

No conviene desarrollar todas las fases simultáneamente. Sigue este
orden:

``` text
Fase 0: entorno y decisiones
          |
          v
Fase 1: generador XML
          |
          v
Fase 2: procesador secuencial
          |
          v
Fase 3: persistencia e integridad
          |
          v
Fase 4: RabbitMQ
          |
          v
Fase 5: Master-Worker local
          |
          v
Fase 6: Docker
          |
          v
Fase 7: Kubernetes
          |
          v
Fase 8: tolerancia a fallos
          |
          v
Fase 9: benchmarks
          |
          v
Fase 10: informe y sustentación
```

------------------------------------------------------------------------

# 6. Riesgos técnicos que debes controlar

  -----------------------------------------------------------------------
  Riesgo                  Consecuencia            Medida de control
  ----------------------- ----------------------- -----------------------
  ACK antes de guardar el Pérdida de trabajo si   Guardar primero y
  resultado               el Worker cae.          confirmar después.

  Reentrega de mensajes   Procesamiento repetido. Idempotencia y
                                                  restricción única.

  Publicación fallida     Tareas registradas que  Transactional Outbox o
                          nunca llegan a la cola. reconciliación.

  XML defectuoso          Worker bloqueado o      Validación, timeout y
                          tarea que falla         DLQ.
                          repetidamente.          

  Base de datos saturada  Workers esperando       Medir, limitar
                          escrituras.             concurrencia y
                                                  optimizar consultas.

  Broker saturado         Aumento de latencia y   Medir profundidad de
                          cola pendiente.         cola y ajustar
                                                  consumidores.

  Recursos insuficientes  Pods lentos o reinicios Requests, limits y
                          por falta de memoria.   lotes progresivos.

  Benchmark inconsistente Conclusiones            Mismo lote, mismo
                          incorrectas.            alcance de medición y
                                                  varias repeticiones.
  -----------------------------------------------------------------------

------------------------------------------------------------------------

# 7. Checklist de finalización

El proyecto estará listo cuando puedas marcar todos estos puntos:

## Funcionalidad

-   [ ] Generar 50 000 comprobantes sintéticos.
-   [ ] Procesarlos secuencialmente.
-   [ ] Procesarlos con Master-Worker.
-   [ ] Consolidar resultados.

## Correctitud

-   [ ] Coincidencia exacta con la referencia secuencial.
-   [ ] Sin resultados duplicados.
-   [ ] Sin tareas perdidas silenciosamente.
-   [ ] Reintentos y errores registrados.

## Infraestructura

-   [ ] Imágenes Docker construibles.
-   [ ] Despliegue completo mediante `kubectl apply -f k8s/`.
-   [ ] Escalado a 1, 2 y 4 Workers.
-   [ ] Recuperación de un Pod Worker eliminado.

## Rendimiento

-   [ ] Mediciones secuenciales y distribuidas.
-   [ ] Speedup calculado.
-   [ ] Eficiencia calculada.
-   [ ] Throughput calculado.
-   [ ] Gráficos y análisis de cuellos de botella.

## Entrega

-   [ ] Repositorio documentado.
-   [ ] Informe de máximo 5 páginas.
-   [ ] Evidencias de pruebas.
-   [ ] Demostración preparada.

------------------------------------------------------------------------

## 8. Recomendación de ejecución

La prioridad no es conseguir el mayor speedup desde el primer momento.
La prioridad es construir un sistema correcto y verificable.

Trabaja con hitos:

1.  **Hito 1:** 100 XML procesados correctamente en modo secuencial.
2.  **Hito 2:** 10 000 XML procesados y resultados de referencia
    guardados.
3.  **Hito 3:** Master y un Worker procesan tareas mediante RabbitMQ.
4.  **Hito 4:** cuatro Workers procesan el lote sin duplicar resultados.
5.  **Hito 5:** Docker y Kubernetes despliegan el sistema.
6.  **Hito 6:** la caída de un Worker no provoca pérdida de resultados.
7.  **Hito 7:** benchmarks reproducibles y sustentación completada.

**Regla de avance:** no pases al siguiente hito hasta que el anterior
tenga una prueba reproducible que demuestre que funciona.
