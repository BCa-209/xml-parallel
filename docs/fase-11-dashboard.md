# Fase 11 — Dashboard de visualización y análisis de rendimiento

## 1. Objetivo

Implementar un dashboard que permita consultar, comparar y analizar los resultados de las ejecuciones del sistema distribuido Master-Worker. La interfaz presentará métricas de rendimiento, el estado de las ejecuciones y la configuración utilizada en cada prueba.

El dashboard será una herramienta de análisis experimental y observabilidad. No debe modificar la lógica de procesamiento ni sustituir los benchmarks controlados.

## 2. Alcance

- Visualizar ejecuciones secuenciales y distribuidas.
- Comparar configuraciones con 1, 2 y 4 Workers.
- Consultar tiempo de ejecución, speedup, eficiencia y throughput.
- Mostrar el estado de ejecuciones en curso.
- Consultar el historial de pruebas.
- Mostrar información operativa de los componentes, cuando esté disponible.
- Exportar resultados en CSV.

### Fuera de alcance

- Crear una interfaz avanzada con React, Angular o Vue.
- Implementar autenticación compleja.
- Reemplazar Kubernetes Dashboard.
- Construir una plataforma completa de monitoreo de producción.
- Modificar recursos de Kubernetes desde la interfaz.
- Usar métricas en vivo como sustituto de benchmarks controlados.

## 3. Tecnologías propuestas

| Componente | Tecnología | Responsabilidad |
|---|---|---|
| Dashboard | Streamlit | Interfaz, tablas y gráficos |
| API | FastAPI | Consultar ejecuciones y resultados |
| Persistencia | PostgreSQL | Guardar ejecuciones y métricas |
| Mensajería | RabbitMQ | Comunicación Master-Worker |
| Contenedores | Docker | Empaquetar dashboard y API |
| Orquestación | Kubernetes | Desplegar servicios |
| Gráficos | Plotly o Matplotlib | Representar métricas |

**Decisión recomendada:** Streamlit para la interfaz y FastAPI como capa de acceso a los datos. Streamlit no debe duplicar la lógica de negocio ni consultar directamente las tablas internas de RabbitMQ.

## 4. Arquitectura

```text
                    Usuario
                       |
                       v
             +-------------------+
             | Streamlit         |
             | Dashboard         |
             +-------------------+
                       |
                   HTTP / JSON
                       |
                       v
             +-------------------+
             | FastAPI           |
             | API de resultados |
             +-------------------+
                       |
                       v
             +-------------------+
             | PostgreSQL        |
             | Ejecuciones       |
             | Métricas          |
             +-------------------+

       Procesamiento distribuido independiente:

             +-------------------+
             | Master            |
             +-------------------+
                       |
                       v
             +-------------------+
             | RabbitMQ          |
             +-------------------+
                  |         |
                  v         v
              Worker 1  Worker N

       Docker y Kubernetes despliegan los servicios.
```

El dashboard consulta la API; la API obtiene los datos persistidos en PostgreSQL. El procesamiento continúa mediante Master, RabbitMQ y Workers.

## 5. Requerimientos funcionales

| Código | Requerimiento |
|---|---|
| RF-01 | Mostrar un resumen de las ejecuciones registradas. |
| RF-02 | Permitir seleccionar una ejecución y consultar su detalle. |
| RF-03 | Comparar el tiempo secuencial con el distribuido. |
| RF-04 | Mostrar resultados con 1, 2 y 4 Workers, si existen. |
| RF-05 | Presentar speedup, eficiencia y throughput. |
| RF-06 | Filtrar por tamaño de lote, número de Workers, fecha y estado. |
| RF-07 | Mostrar estados: pendiente, en proceso, completada o fallida. |
| RF-08 | Mostrar documentos procesados, válidos, inválidos y fallidos. |
| RF-09 | Consultar el historial de ejecuciones. |
| RF-10 | Exportar los resultados en CSV. |
| RF-11 | Indicar cuándo una métrica no está disponible; no sustituirla por cero. |
| RF-12 | Diferenciar benchmarks de información operativa en tiempo real. |

## 6. Requerimientos no funcionales

- **RNF-01 — Claridad:** gráficos y tablas con títulos, unidades y etiquetas.
- **RNF-02 — Consistencia:** los datos deben proceder de la API y de registros persistidos.
- **RNF-03 — Rendimiento:** las consultas no deben interferir con los Workers.
- **RNF-04 — Disponibilidad:** informar claramente si la API no responde.
- **RNF-05 — Portabilidad:** dashboard y API deben ejecutarse en contenedores.
- **RNF-06 — Configuración:** URLs y credenciales mediante variables de entorno o Secrets.
- **RNF-07 — Integridad:** una ejecución fallida no debe presentarse como benchmark exitoso.
- **RNF-08 — Reproducibilidad:** conservar la configuración de cada experimento.

## 7. Métricas

### 7.1 Tiempo de ejecución

Tiempo total empleado en procesar el lote, expresado en segundos.

\[
T_p = t_{\text{fin}} - t_{\text{inicio}}
\]

El criterio de medición debe ser idéntico para la versión secuencial y distribuida. Si se incluye lectura, validación, persistencia y consolidación en una versión, deben incluirse también en la otra.

### 7.2 Speedup

\[
S_p = \frac{T_{secuencial}}{T_p}
\]

Mide la aceleración respecto a la ejecución secuencial. Un valor mayor que 1 indica una mejora.

### 7.3 Eficiencia

\[
E_p = \frac{S_p}{P}
\]

Donde \(P\) es el número de Workers. Puede presentarse como proporción o porcentaje.

### 7.4 Throughput

\[
Throughput = \frac{N}{T_p}
\]

Donde \(N\) es la cantidad de documentos procesados. Unidad recomendada: documentos por segundo.

### 7.5 Métricas complementarias

- Total de documentos recibidos.
- Documentos procesados, válidos, inválidos y fallidos.
- Documentos pendientes.
- Cantidad de Workers configurados.
- Duración de la ejecución.
- Pods activos durante la prueba, si el dato se registra correctamente.

**Regla:** no calcular speedup ni eficiencia si no existe una ejecución secuencial comparable o si las pruebas no procesaron el mismo conjunto de datos bajo condiciones equivalentes.

## 8. Diseño del dashboard

### 8.1 Resumen

Mostrar indicadores generales:

- Total de ejecuciones registradas.
- Última ejecución completada.
- Último lote procesado.
- Cantidad total de documentos procesados.
- Mejor speedup entre pruebas comparables.
- Estado de los componentes principales, si la API proporciona esos datos.

### 8.2 Comparación de rendimiento

Incluir:

1. Gráfico de tiempo: secuencial frente a 1, 2 y 4 Workers.
2. Gráfico de speedup según la cantidad de Workers.
3. Gráfico de eficiencia.
4. Gráfico de throughput.
5. Tabla con los valores exactos y la configuración de cada prueba.

Los filtros deben permitir seleccionar el tamaño del lote. No comparar directamente ejecuciones con entradas o configuraciones incompatibles.

### 8.3 Historial de ejecuciones

| Campo | Descripción |
|---|---|
| ID | Identificador único |
| Fecha | Fecha y hora de inicio |
| Tipo | Secuencial o distribuida |
| Documentos | Tamaño del lote |
| Workers | Número de Workers |
| Estado | Pendiente, en proceso, completada o fallida |
| Duración | Tiempo total en segundos |

Al seleccionar una ejecución se mostrará su configuración y sus métricas detalladas.

### 8.4 Infraestructura

Mostrar, cuando los datos estén disponibles:

- Estado de Master.
- Estado de RabbitMQ.
- Número de Workers activos.
- Pods en ejecución, pendientes o fallidos.
- Reinicios de Pods.
- Fecha de última actualización.

Esta sección es operativa y debe mantenerse diferenciada de los resultados de benchmark.

## 9. Modelo de datos sugerido

Se recomienda conservar una entidad de ejecución y otra de métricas.

### Tabla `ejecuciones`

| Campo | Tipo sugerido | Descripción |
|---|---|---|
| id | UUID | Identificador de ejecución |
| tipo | VARCHAR | `secuencial` o `distribuida` |
| estado | VARCHAR | Estado de la ejecución |
| total_documentos | INTEGER | Tamaño del lote |
| workers | INTEGER | Workers configurados; 0 o NULL para secuencial |
| inicio | TIMESTAMP | Inicio |
| fin | TIMESTAMP | Fin |
| duracion_segundos | DOUBLE PRECISION | Tiempo total |
| version_codigo | VARCHAR | Versión o commit probado |
| configuracion | JSONB | Parámetros del experimento |

### Tabla `metricas_ejecucion`

| Campo | Tipo sugerido | Descripción |
|---|---|---|
| id | UUID | Identificador de métrica |
| ejecucion_id | UUID | Referencia a `ejecuciones` |
| procesados | INTEGER | Documentos procesados |
| validos | INTEGER | Documentos válidos |
| invalidos | INTEGER | Documentos inválidos |
| fallidos | INTEGER | Documentos fallidos |
| throughput | DOUBLE PRECISION | Documentos por segundo |
| speedup | DOUBLE PRECISION | Aceleración, si se puede calcular |
| eficiencia | DOUBLE PRECISION | Eficiencia, si se puede calcular |

La relación debe garantizar que cada métrica corresponda a una ejecución existente. Los valores derivados pueden almacenarse para conservar el resultado del experimento, pero deben poder verificarse a partir de los datos base.

## 10. Endpoints propuestos para FastAPI

| Método | Endpoint | Descripción |
|---|---|---|
| GET | `/api/health` | Verificar disponibilidad |
| GET | `/api/ejecuciones` | Listar ejecuciones con filtros |
| GET | `/api/ejecuciones/{id}` | Consultar detalle |
| GET | `/api/ejecuciones/{id}/metricas` | Consultar métricas |
| GET | `/api/comparaciones` | Obtener datos comparables |
| GET | `/api/infraestructura/estado` | Consultar estado operativo disponible |
| GET | `/api/ejecuciones/{id}/exportar` | Exportar resultados CSV |

La API debe validar filtros, devolver JSON estructurado y manejar identificadores inexistentes sin errores internos.

Ejemplo conceptual de respuesta:

```json
{
  "id": "uuid-de-ejemplo",
  "tipo": "distribuida",
  "estado": "completada",
  "total_documentos": 10000,
  "workers": 4,
  "duracion_segundos": 18.42,
  "metricas": {
    "procesados": 10000,
    "validos": 9700,
    "invalidos": 300,
    "throughput": 542.89
  }
}
```

Los valores son ilustrativos; no representan resultados reales.

## 11. Organización de carpetas sugerida

```text
proyecto/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   └── ejecuciones.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── repositories/
│   ├── requirements.txt
│   └── Dockerfile
│
├── dashboard/
│   ├── app.py
│   ├── pages/
│   │   ├── 01_resumen.py
│   │   ├── 02_comparacion.py
│   │   ├── 03_ejecuciones.py
│   │   └── 04_infraestructura.py
│   ├── services/
│   │   └── api_client.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── master/
├── worker/
├── shared/
├── database/
├── docker-compose.yml
└── k8s/
    ├── backend-deployment.yaml
    ├── backend-service.yaml
    ├── dashboard-deployment.yaml
    └── dashboard-service.yaml
```

Esta estructura debe adaptarse al repositorio existente para evitar duplicar modelos, conexiones o lógica de negocio.

## 12. Plan de implementación

### Paso 1 — Preparar los datos

- Identificar dónde se guardan actualmente los resultados.
- Asignar un identificador único a cada ejecución.
- Guardar tipo, tamaño del lote, Workers, tiempos y estado.
- Guardar conteos de documentos procesados, válidos, inválidos y fallidos.
- Identificar expresamente ejecuciones incompletas.

**Resultado:** PostgreSQL conserva los datos necesarios para reconstruir y comparar cada benchmark.

### Paso 2 — Implementar la API

- Crear esquemas de respuesta.
- Implementar endpoints de consulta.
- Agregar filtros por tipo, lote, Workers, estado y fecha.
- Implementar exportación CSV.
- Probar los endpoints con datos conocidos.

**Resultado:** API con respuestas correctas y consistentes.

### Paso 3 — Crear el dashboard

- Crear la página de resumen.
- Crear la página de comparación.
- Crear el historial.
- Crear el detalle de ejecución.
- Agregar filtros.
- Agregar estados vacíos y mensajes de error.

**Resultado:** consulta de resultados sin acceso directo a PostgreSQL.

### Paso 4 — Incorporar gráficos

- Graficar tiempo, speedup, eficiencia y throughput.
- Mostrar tablas con valores exactos.
- Añadir títulos, unidades y configuración de cada prueba.

**Resultado:** resultados interpretables y verificables numéricamente.

### Paso 5 — Contenerizar

- Crear Dockerfile del backend.
- Crear Dockerfile del dashboard.
- Configurar la URL de API mediante variables de entorno.
- Integrar los servicios en Docker Compose para pruebas locales.
- Verificar la comunicación entre contenedores.

**Resultado:** dashboard y API ejecutables de forma reproducible.

### Paso 6 — Desplegar en Kubernetes

- Crear Deployment y Service para la API.
- Crear Deployment y Service para Streamlit.
- Configurar variables mediante ConfigMaps y credenciales mediante Secrets.
- Definir solicitudes y límites de CPU y memoria.
- Verificar acceso al dashboard y conexión con la API.

**Resultado:** interfaz y API funcionando en Kubernetes.

### Paso 7 — Validar

- Registrar una ejecución secuencial.
- Registrar pruebas distribuidas con 1, 2 y 4 Workers.
- Comprobar que el dashboard muestra los datos persistidos.
- Verificar manualmente las fórmulas.
- Probar filtros y exportación CSV.
- Desconectar temporalmente la API y verificar el mensaje de error.
- Confirmar que una ejecución fallida no aparece como benchmark completado.

**Resultado:** datos visualizados coincidentes con PostgreSQL y cálculos independientes.

## 13. Pruebas de aceptación

| Código | Prueba | Criterio de aceptación |
|---|---|---|
| PA-01 | Consultar historial | Se muestran las ejecuciones almacenadas. |
| PA-02 | Consultar detalle | Configuración y métricas correctas. |
| PA-03 | Comparar Workers | Solo se comparan ejecuciones compatibles. |
| PA-04 | Verificar speedup | Coincide con el cálculo manual. |
| PA-05 | Verificar eficiencia | Coincide con el cálculo manual. |
| PA-06 | Verificar throughput | Coincide con procesados / duración. |
| PA-07 | Filtrar resultados | Se muestran los registros correspondientes. |
| PA-08 | Exportar CSV | El archivo contiene los datos seleccionados. |
| PA-09 | API no disponible | Se informa el error y no se inventan datos. |
| PA-10 | Ejecución fallida | No se presenta como benchmark exitoso. |
| PA-11 | Despliegue | Dashboard y API funcionan en Kubernetes. |

## 14. Criterios de calidad experimental

Para que los gráficos sean válidos en el informe:

1. Utilizar el mismo conjunto de documentos en las pruebas comparadas.
2. Mantener iguales las reglas de validación y el formato de salida.
3. Registrar cantidad de Workers y recursos asignados.
4. Ejecutar varias repeticiones por configuración; se recomiendan al menos cinco si el tiempo lo permite.
5. Informar el promedio y, si es posible, la desviación estándar.
6. Evitar otras cargas intensivas durante las mediciones.
7. Documentar si el tiempo incluye lectura, publicación de mensajes, procesamiento, persistencia y consolidación.
8. No eliminar resultados atípicos sin justificación.
9. Registrar versión del código y configuración.
10. Verificar que la salida distribuida sea equivalente a la secuencial.

Aumentar los Workers no garantiza una mejora. La sobrecarga de comunicación, la contención de CPU y la persistencia pueden reducir el rendimiento; el dashboard debe permitir observar esos casos.

## 15. Entregables

- Código fuente del dashboard Streamlit.
- API FastAPI para consultar ejecuciones y métricas.
- Modelos o migraciones de base de datos.
- Dockerfiles del dashboard y backend.
- Manifiestos Kubernetes para ambos servicios.
- Capturas de las páginas principales.
- CSV exportado desde el dashboard.
- Evidencias de las pruebas de aceptación.
- Descripción de métricas y fórmulas.

## 16. Criterio de finalización

La fase se considera terminada cuando:

- El dashboard está desplegado y accesible.
- La API obtiene los datos persistidos en PostgreSQL.
- Se consulta el historial y el detalle de las ejecuciones.
- Se comparan pruebas secuenciales y distribuidas equivalentes.
- Las métricas se muestran con unidades y cálculos verificables.
- Los resultados se exportan en CSV.
- Los errores de conexión y ejecuciones incompletas se muestran correctamente.
- La interfaz no interfiere con el procesamiento distribuido ni altera los benchmarks.

## 17. Evidencia de implementación y validación

- **Migración y repositorio:** [002_dashboard_metrics.sql](../persistence/migrations/002_dashboard_metrics.sql), [repositories.py](../persistence/repositories.py) y [import_to_db.py](../benchmarks/import_to_db.py).
- **API FastAPI (`backend/`):** [main.py](../backend/app/main.py), [ejecuciones.py](../backend/app/api/ejecuciones.py), [ejecuciones.py (schemas)](../backend/app/schemas/ejecuciones.py) y [Dockerfile](../backend/Dockerfile).
- **Dashboard Streamlit (`dashboard/`):** [app.py](../dashboard/app.py), [api_client.py](../dashboard/services/api_client.py), páginas [01_resumen.py](../dashboard/pages/01_resumen.py), [02_comparacion.py](../dashboard/pages/02_comparacion.py), [03_ejecuciones.py](../dashboard/pages/03_ejecuciones.py), [04_infraestructura.py](../dashboard/pages/04_infraestructura.py) y [Dockerfile](../dashboard/Dockerfile).
- **Manifiestos Kubernetes (`k8s/`):** [backend-deployment.yaml](../k8s/backend-deployment.yaml), [backend-service.yaml](../k8s/backend-service.yaml), [dashboard-deployment.yaml](../k8s/dashboard-deployment.yaml) (`NodePort 30851`) y [dashboard-service.yaml](../k8s/dashboard-service.yaml).
- **Pruebas de aceptación (`PA-01..PA-10`):** [test_dashboard_api.py](../tests/integration/test_dashboard_api.py) — **25/25 pruebas aprobadas** en `pytest -v`.
- **Despliegue en Minikube (`PA-11`):** Pods `backend` y `dashboard` en estado `1/1 Running` comunicándose internamente vía `http://backend:8000`.
