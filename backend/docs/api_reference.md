# Referencia de Endpoints — StudentBase API

> Documento técnico detallado de todos los endpoints REST del backend.  
> Base URL: `http://127.0.0.1:8000`

---

## GET `/`

**Health Check**

Verifica que la API esté en línea.

**Respuesta exitosa (200):**
```json
{
  "status": "Online",
  "system": "Outer Heaven Student Base",
  "message": "Bienvenido, Boss."
}
```

---

## GET `/students`

**Listar todos los estudiantes**

Retorna el listado completo de estudiantes con sus estadísticas académicas y puntaje de riesgo predicho por el modelo ML.

**Respuesta exitosa (200):**
```json
[
  {
    "student_id": "18231671-6",
    "first_name": "Leandro",
    "last_name": "Albornoz",
    "email": "leandro.albornoz@duocuc.cl",
    "socioeconomic_level": "C",
    "entry_score": 550,
    "predicted_risk_score": 0.32,
    "stats": {
      "math": 72.0,
      "prog": 68.0,
      "db": 55.0,
      "eng": 61.0,
      "attendance": 78.0
    }
  }
]
```

---

## GET `/students/{student_id}`

**Obtener detalle de un estudiante**

Busca un estudiante por su ID/RUN y recalcula su riesgo en tiempo real con el modelo ML.

**Parámetros de ruta:**
| Parámetro | Tipo | Descripción |
|---|---|---|
| `student_id` | string | RUN o ID único del estudiante |

**Respuesta exitosa (200):**
```json
{
  "student_id": "18231671-6",
  "first_name": "Leandro",
  "last_name": "Albornoz",
  "email": "leandro.albornoz@duocuc.cl",
  "socioeconomic_level": "C",
  "entry_score": 550,
  "predicted_risk_score": 0.32,
  "stats": {
    "math": 72,
    "prog": 68,
    "db": 55,
    "eng": 61,
    "attendance": 78
  }
}
```

**Error (404):**
```json
{ "detail": "Soldado no encontrado en la base" }
```

---

## POST `/students`

**Registrar un nuevo estudiante**

Crea un nuevo registro de estudiante. El sistema calcula automáticamente el `predicted_risk_score` usando el modelo ML (o la función heurística si el modelo no está disponible).

**Body (application/json):**
```json
{
  "student_id": "19000000-1",
  "first_name": "Ana",
  "last_name": "González",
  "email": "ana.gonzalez@duocuc.cl",
  "socioeconomic_level": "B",
  "entry_score": 620,
  "math_score": 75,
  "prog_score": 80,
  "db_score": 70,
  "eng_score": 65,
  "attendance": 90
}
```

| Campo | Tipo | Requerido | Descripción |
|---|---|---|---|
| `student_id` | string | ✅ | RUN o ID único |
| `first_name` | string | ✅ | Nombre |
| `last_name` | string | ✅ | Apellido |
| `email` | string | ✅ | Correo institucional |
| `socioeconomic_level` | string | ✅ | A, B, C, D o E |
| `entry_score` | int | ✅ | Puntaje de ingreso |
| `math_score` | int | ❌ | Nota Matemáticas (default: 0) |
| `prog_score` | int | ❌ | Nota Programación (default: 0) |
| `db_score` | int | ❌ | Nota Base de Datos (default: 0) |
| `eng_score` | int | ❌ | Nota Inglés (default: 0) |
| `attendance` | int | ❌ | Asistencia % (default: 0) |

**Respuesta exitosa (200):**
```json
{
  "message": "Soldado inscrito exitosamente",
  "student": { ... }
}
```

**Error si ya existe (400):**
```json
{ "detail": "El soldado ya está registrado en la base." }
```

---

## PUT `/students/{student_id}`

**Actualizar datos de un estudiante**

Actualiza parcialmente los datos de un estudiante. Solo se actualizan los campos enviados. Tras la actualización, se recalcula el `predicted_risk_score`.

**Body (application/json) — todos los campos son opcionales:**
```json
{
  "math_score": 85,
  "attendance": 95,
  "email": "nuevo@duocuc.cl"
}
```

**Respuesta exitosa (200):**
```json
{
  "message": "Datos actualizados",
  "student_id": "18231671-6"
}
```

---

## DELETE `/students/{student_id}`

**Eliminar un estudiante**

Elimina permanentemente el registro de un estudiante. Cascada en `academic_history`, `daily_activity_logs` y `student_embeddings`.

**Respuesta exitosa (200):**
```json
{ "message": "Registro del soldado 18231671-6 eliminado permanentemente." }
```

---

## GET `/risk-map`

**Datos para mapa de riesgo**

Retorna hasta 100 registros con promedio de notas y tiempo de WiFi por estudiante, agrupados por estado. Diseñado para alimentar gráficos de visualización.

**Respuesta exitosa (200):**
```json
[
  {
    "student_id": "18231671-6",
    "current_status": "Active",
    "promedio": 68.3,
    "wifi": 245
  }
]
```

---

## POST `/upload-students`

**Carga masiva desde Excel**

Recibe un archivo `.xlsx` y registra en lote a todos los estudiantes del archivo. Los estudiantes que ya existen en la base son omitidos (sin error).

**Body:** `multipart/form-data`  
| Campo | Tipo | Descripción |
|---|---|---|
| `file` | file | Archivo Excel (.xlsx) |

**Columnas requeridas en el Excel:**
`student_id`, `first_name`, `last_name`, `email`, `socioeconomic_level`, `entry_score`

**Respuesta exitosa (200):**
```json
{
  "message": "Proceso terminado. Insertados: 150",
  "errors": []
}
```

---

## POST `/admin/recalculate-risks`

**Recalcular riesgos de todos los alumnos**

⚠️ Operación costosa. Recorre toda la tabla `students` y recalcula el `predicted_risk_score` de cada alumno usando el modelo ML actual.

**Respuesta exitosa (200):**
```json
{
  "message": "Operación Exitosa: Se recalcularon los riesgos de 1002 soldados."
}
```

---

## GET `/rag/status`

**Estado del sistema RAG**

Verifica la conexión con Ollama, lista los modelos disponibles y cuenta los embeddings cacheados.

**Respuesta exitosa (200):**
```json
{
  "status": "Ollama Online",
  "embedding_model": "nomic-embed-text",
  "embedding_model_installed": true,
  "llm_model": "mistral-nemo:latest",
  "all_models": ["nomic-embed-text:latest", "mistral-nemo:latest"],
  "cached_embeddings_count": 1002
}
```

---

## POST `/rag/sync`

**Sincronizar embeddings**

Genera y almacena vectores de embedding para todos los estudiantes que aún no tienen uno en la tabla `student_embeddings`. Requiere Ollama online con `nomic-embed-text`.

**Respuesta exitosa (200):**
```json
{
  "message": "Sincronización de embeddings completada",
  "synced_count": 150
}
```

---

## POST `/rag/query`

**Consulta al Copilot IA**

Envía una pregunta en lenguaje natural. El sistema detecta el tipo de consulta, recupera el contexto relevante y genera una respuesta analítica usando el LLM.

**Body (application/json):**
```json
{
  "question": "¿Cuáles son los 5 estudiantes con mayor riesgo de deserción?",
  "limit": 5
}
```

| Campo | Tipo | Requerido | Descripción |
|---|---|---|---|
| `question` | string | ✅ | Pregunta en lenguaje natural |
| `limit` | int | ❌ | Número de resultados (default: 4, max: 20) |

**Respuesta exitosa (200):**
```json
{
  "answer": "Los 5 estudiantes con mayor probabilidad de deserción son: ...",
  "sources": [
    {
      "student_id": "19500000-1",
      "first_name": "Carlos",
      "last_name": "Riquelme",
      "predicted_risk_score": 0.91,
      "attendance": 45
    }
  ],
  "show_sources": true,
  "model_used": "mistral-nemo:latest"
}
```

**Tipos de consultas soportadas:**

| Tipo | Ejemplo |
|---|---|
| Mayor/menor riesgo | "¿Quiénes tienen más riesgo?" |
| Baja/alta asistencia | "¿Quiénes faltan más a clases?" |
| Peores/mejores notas | "¿Quiénes están reprobando?" |
| Conteo por rango | "¿Cuántos tienen riesgo entre 50% y 80%?" |
| Estadísticas generales | "¿Cuál es el promedio de asistencia?" |
| Semántica libre | "¿Qué estudiantes de nivel E tienen problemas?" |

---

## Códigos de Error Comunes

| Código | Significado |
|---|---|
| 400 | Datos inválidos o recurso duplicado |
| 404 | Estudiante no encontrado |
| 500 | Error interno del servidor (ver detalle en `detail`) |
