# 📚 Referencia de Endpoints — StudentBase API

> **API REST del Sistema de Retención Estudiantil**  
> **Proyecto de Título · Ingeniería en Informática · DUOC UC**  
> **Base URL:** `http://127.0.0.1:8000`  
> **Documentación Interactiva (Swagger UI):** `http://127.0.0.1:8000/docs` *(habilitada cuando `ENABLE_DOCS=true`; en `docker-compose.yml` viene desactivada por defecto con `false`)*  
> **Documentación ReDoc:** `http://127.0.0.1:8000/redoc`

> **Autenticación y Seguridad (`require_auth` / `verify_api_key`):**  
> Todos los endpoints de negocio, analítica y RAG exigen autenticación mediante:
> - **Sesión Passkey (JWT):** cabecera `Authorization: Bearer <JWT_TOKEN>`, **o**
> - **API Key de sistema:** cabecera `X-API-Key: <API_KEY>` (o query param `?api_key=<API_KEY>`).  
> Si no se proveen credenciales válidas, la API responde `401 Unauthorized`.  
> Los endpoints `/rag/query` y `/rag/stream` aplican además *rate limiting* de **20 peticiones/minuto por IP** (`429 Too Many Requests` con cabecera `Retry-After: 60`).

---

## 1. Health Check y Estado General

### GET `/`

Verifica la disponibilidad y salud del servidor API.

**Respuesta Exitosa (200 OK):**
```json
{
  "status": "Online",
  "system": "StudentBase Academic System",
  "message": "Sistema de Retención Estudiantil Operativo."
}
```

---

## 2. Gestión de Estudiantes (CRUD)

### GET `/students`

Retorna la lista de estudiantes registrados con sus calificaciones, asistencia, riesgo predicho y factores explicables de IA (XAI).

**Parámetros de Consulta (Query Params):**
| Parámetro | Tipo | Requerido | Descripción |
|---|---|---|---|
| `search` | `string` | No | Filtra por coincidencia parcial en nombre, apellido o RUT. |
| `limit` | `integer` | No | Número máximo de registros a retornar. |
| `offset` | `integer` | No | Número de registros a omitir (para paginación tradicional). Default: `0`. |

**Respuesta Exitosa (200 OK):**
```json
[
  {
    "student_id": "19482103-2",
    "first_name": "Camila",
    "last_name": "Santander",
    "email": "c.santander@duocuc.cl",
    "socioeconomic_level": "D",
    "entry_score": 450,
    "predicted_risk_score": 0.78,
    "risk_factors": [
      "Asistencia crítica (42%)",
      "Reprobación en Matemáticas (30 pts)",
      "Puntaje de admisión bajo (450 pts)",
      "Vulnerabilidad socioeconómica (Tramo D)"
    ],
    "stats": {
      "math": 30.0,
      "prog": 45.0,
      "db": 38.0,
      "eng": 55.0,
      "attendance": 42.0
    }
  }
]
```

---

### GET `/students/{student_id}`

Obtiene el perfil detallado de un estudiante específico calculando su riesgo en tiempo real mediante `predict_student_risk()` (si el modelo `.pkl` no está cargado, retorna `0.0`; no persiste el valor en base de datos).

**Headers Requeridos:** `Authorization: Bearer <token>` o `X-API-Key: <key>`  
**Parámetros de Ruta:**
- `student_id` (string, obligatorio): RUN o ID único del estudiante (ej: `19482103-2`).

**Respuesta Exitosa (200 OK):** Mismo formato que el objeto individual de `GET /students`.

**Errores Posibles:**
- `401 Unauthorized`: Credenciales ausentes o inválidas.
- `404 Not Found`:
  ```json
  { "detail": "Estudiante no encontrado en el sistema" }
  ```

---

### POST `/students`

Matricula un nuevo estudiante en el sistema.
- Calcula de forma inmediata su probabilidad de riesgo (`predicted_risk_score`) usando el modelo de Random Forest (o heurística de onboarding).
- Encola una tarea asíncrona en segundo plano (`BackgroundTasks`) para generar su vector semántico en `student_embeddings` (pgvector).

**Cuerpo de la Petición (`application/json`):**
```json
{
  "student_id": "20123456-7",
  "first_name": "Ignacio",
  "last_name": "Valenzuela",
  "email": "i.valenzuela@duocuc.cl",
  "socioeconomic_level": "C",
  "entry_score": 620,
  "math_score": 75,
  "prog_score": 80,
  "db_score": 70,
  "eng_score": 65,
  "attendance": 88
}
```

**Respuesta Exitosa (200 OK):** Retorna el mensaje de confirmación junto con el objeto de entrada recibido (`StudentCreate`):
```json
{
  "message": "Estudiante matriculado exitosamente",
  "student": {
    "student_id": "20123456-7",
    "first_name": "Ignacio",
    "last_name": "Valenzuela",
    "email": "i.valenzuela@duocuc.cl",
    "socioeconomic_level": "C",
    "entry_score": 620,
    "math_score": 75,
    "prog_score": 80,
    "db_score": 70,
    "eng_score": 65,
    "attendance": 88
  }
}
```

**Errores Posibles:**
- `400 Bad Request`: Si el estudiante ya se encuentra matriculado.

---

### PUT `/students/{student_id}`

Actualiza datos personales, demográficos o calificaciones de un estudiante.
- Recalcula el riesgo automáticamente con el nuevo perfil.
- Encola la actualización de su embedding semántico en segundo plano.

**Cuerpo de la Petición (`application/json`):** Campos opcionales:
```json
{
  "math_score": 65,
  "attendance": 90,
  "email": "ignacio.nuevo@duocuc.cl"
}
```

**Respuesta Exitosa (200 OK):**
```json
{
  "message": "Datos actualizados exitosamente",
  "student_id": "20123456-7"
}
```

---

### DELETE `/students/{student_id}`

Elimina permanentemente el registro del estudiante de la base de datos (y en cascada sus relaciones asociadas).

**Respuesta Exitosa (200 OK):**
```json
{
  "message": "Registro del estudiante 20123456-7 eliminado exitosamente."
}
```

---

## 3. Analítica y Métricas Institucionales

### GET `/admin/dashboard-stats`

Genera métricas consolidadas y distribuciones para el Dashboard analítico. **Optimizado con agregaciones directas a nivel de motor SQL** para garantizar alta velocidad de respuesta sin traer miles de registros a memoria.

**Respuesta Exitosa (200 OK):**
```json
{
  "total_students": 1002,
  "risk_distribution": {
    "critical": 145,
    "high": 210,
    "medium": 320,
    "low": 327
  },
  "averages": {
    "risk": 0.38,
    "attendance": 76.4,
    "entry_score": 585.2
  },
  "subjects": {
    "math": 58.6,
    "prog": 64.2,
    "db": 62.1,
    "eng": 69.8
  },
  "attendance_by_risk": {
    "critical": 44.3,
    "high": 68.7,
    "medium": 81.2,
    "low": 92.5
  }
}
```

---

### GET `/risk-map`

Obtiene los puntos de dispersión para correlacionar el promedio académico con el uso de WiFi institucional (proxy de permanencia física en campus).

**Respuesta Exitosa (200 OK):**
```json
[
  {
    "student_id": "18231671-6",
    "current_status": "Active",
    "promedio": 68.5,
    "wifi": 340
  }
]
```

---

### POST `/admin/recalculate-risks`

Recorre todos los alumnos registrados y actualiza su predicción de riesgo mediante el modelo serializado `student_risk_model.pkl`.

**Respuesta Exitosa (200 OK):**
```json
{
  "message": "Operación Exitosa: Se recalcularon los riesgos de 1002 estudiantes."
}
```

---

### POST `/upload-students`

Permite la carga masiva de alumnos desde una planilla Excel (`.xlsx` o `.xls`, tamaño máximo **15 MB**).
- Valida extensión, tamaño y que existan las columnas obligatorias: `student_id`, `first_name`, `last_name`, `email`, `socioeconomic_level`, `entry_score`.
- Omite duplicados existentes en la base de datos.
- Predice el riesgo de cada alumno nuevo (con `.pkl` o heurística `calculate_onboarding_risk()`).
- Dispara en segundo plano la sincronización vectorial (`BackgroundTasks`).

**Headers Requeridos:** `Authorization: Bearer <token>` o `X-API-Key: <key>`  
**Content-Type:** `multipart/form-data`  
**Body:** `file`: Archivo binario Excel (`.xlsx` o `.xls`)

**Respuesta Exitosa (200 OK):**
```json
{
  "message": "Proceso terminado. Insertados: 120. Sincronización de embeddings iniciada en segundo plano.",
  "errors": [],
  "count_inserted": 120
}
```

**Errores Posibles:**
- `400 Bad Request`: Extensión no admitida o columnas obligatorias faltantes.
- `401 Unauthorized`: Credenciales ausentes o inválidas.
- `413 Payload Too Large`: El archivo excede el límite de 15 MB.

---

## 4. Copilot IA y RAG (Retrieval-Augmented Generation)

### GET `/rag/status`

Verifica el estado del servicio local Ollama, la disponibilidad de modelos y el conteo de embeddings en base de datos.

**Headers Requeridos:** `Authorization: Bearer <token>` o `X-API-Key: <key>`

**Respuesta Exitosa (200 OK — Ollama Online):**
```json
{
  "status": "Ollama Online",
  "embedding_model": "nomic-embed-text",
  "embedding_model_installed": true,
  "llm_model": "mistral-nemo:latest",
  "all_models": ["nomic-embed-text:latest", "mistral-nemo:latest", "llama3.1:latest"],
  "cached_embeddings_count": 1002
}
```

**Respuesta cuando Ollama no responde (200 OK):**
```json
{
  "status": "Ollama Offline",
  "message": "No se pudo conectar a Ollama en http://localhost:11434. Asegúrate de que esté iniciado.",
  "embedding_model": "nomic-embed-text",
  "embedding_model_installed": false,
  "llm_model": null,
  "cached_embeddings_count": 0
}
```

---

### POST `/rag/sync`

Sincroniza y genera los vectores de embedding (768 dimensiones) para los estudiantes que aún no se encuentran indexados en PostgreSQL `pgvector`.

**Cuerpo de la Petición (`application/json`, opcional):**
```json
{
  "force_reembed": false
}
```

**Respuesta Exitosa (200 OK):**
```json
{
  "message": "Sincronización de embeddings completada",
  "synced_count": 45,
  "force_reembed": false
}
```

---

### POST `/rag/query`

Consulta síncrona tradicional al Copilot IA sobre la base estudiantil (sujeta a *rate limit* de 20 req/min por IP).

**Headers Requeridos:** `Authorization: Bearer <token>` o `X-API-Key: <key>`  
**Cuerpo de la Petición (`application/json`):**
```json
{
  "question": "¿Quiénes son los estudiantes con mayor riesgo en primer año?",
  "limit": 4,
  "history": [
    { "role": "user", "content": "Hola" },
    { "role": "assistant", "content": "¡Hola! ¿En qué puedo ayudarte?" }
  ],
  "model": "mistral-nemo:latest"
}
```

**Respuesta Exitosa (200 OK):**
```json
{
  "answer": "Los estudiantes que presentan el mayor riesgo de deserción son...",
  "sources": [
    {
      "student_id": "19482103-2",
      "first_name": "Camila",
      "last_name": "Santander",
      "predicted_risk_score": 0.78,
      "attendance": 42
    }
  ],
  "show_sources": true,
  "model_used": "mistral-nemo:latest"
}
```

**Errores Posibles:**
- `400 Bad Request`: Si `question` está vacío.
- `401 Unauthorized`: Credenciales ausentes o inválidas.
- `429 Too Many Requests`: Límite de 20 consultas por minuto excedido.

---

### POST `/rag/stream`

**Streaming en tiempo real** de la respuesta del Copilot IA mediante **Server-Sent Events (SSE)** (sujeto a *rate limit* de 20 req/min por IP).

**Headers Requeridos:** `Authorization: Bearer <token>` o `X-API-Key: <key>`  
**Cuerpo de la Petición (`application/json`):** Idéntico a `POST /rag/query`.  
**Content-Type de Respuesta:** `text/event-stream`

**Flujo de Eventos SSE:**
```
event: sources
data: {"sources": [{"student_id": "19482103-2", "first_name": "Camila", "last_name": "Santander", "predicted_risk_score": 0.78, "attendance": 42}], "model_used": "mistral-nemo:latest"}

event: token
data: {"token": "Los "}

event: token
data: {"token": "estudiantes "}

event: done
data: {"done": true}
```

*(En caso de fallo en Ollama o ausencia de modelos, emite `event: error` con `{"error": "..."}` antes de `done`.)*

---

### POST `/rag/unload-model`

Solicita a Ollama descargar un modelo LLM de la memoria RAM/VRAM del servidor, liberando recursos computacionales inmediatamente tras su uso o al cambiar de modelo.

**Cuerpo de la Petición (`application/json`):**
```json
{
  "model": "mistral-nemo:latest"
}
```

**Respuesta Exitosa (200 OK):**
```json
{
  "message": "Modelo mistral-nemo:latest liberado de memoria.",
  "success": true
}
```

---

## 5. Autenticación Criptográfica Passwordless (WebAuthn / Passkeys)

StudentBase implementa el estándar W3C **WebAuthn / FIDO2** para autenticación biométrica y por llave de seguridad (Touch ID, Windows Hello, YubiKey), eliminando contraseñas vulnerables a phishing y fuerza bruta.

### POST `/api/v1/auth/register/options`

Genera el desafío criptográfico (*Challenge*) y parámetros para registrar una nueva Passkey desde el navegador del usuario.

**Cuerpo de la Petición (`application/json`):**
```json
{
  "email": "coordinador@duocuc.cl",
  "display_name": "Coordinador Académico"
}
```

**Respuesta Exitosa (200 OK):** Objeto PublicKeyCredentialCreationOptions con `challenge`, `rp` (Relying Party), `user` y algoritmos soportados (ES256, RS256).

---

### POST `/api/v1/auth/register/verify`

Valida la credencial pública firmada por el enclave de seguridad del dispositivo del usuario y emite un token JWT.

**Cuerpo de la Petición (`application/json`):**
```json
{
  "email": "coordinador@duocuc.cl",
  "display_name": "Coordinador Académico",
  "device_name": "Windows Hello / PC Oficina",
  "credential": { ... }
}
```

**Respuesta Exitosa (200 OK):**
```json
{
  "user": {
    "id": "a1b2c3d4-...",
    "email": "coordinador@duocuc.cl",
    "display_name": "Coordinador Académico"
  },
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "message": "Passkey registrado exitosamente. Sesión iniciada."
}
```

---

### POST `/api/v1/auth/login/options`

Genera el desafío criptográfico (*Challenge*) para iniciar sesión con una Passkey previamente vinculada.

**Cuerpo de la Petición (`application/json`):** `email` es opcional (soporta *discoverable credentials* / resident keys):
```json
{
  "email": "coordinador@duocuc.cl"
}
```

**Respuesta Exitosa (200 OK):** Objeto PublicKeyCredentialRequestOptions con el `challenge` a firmar por el hardware.

---

### POST `/api/v1/auth/login/verify`

Valida la aserción criptográfica firmada por el dispositivo del usuario mediante su clave privada y devuelve el token JWT de acceso.

**Cuerpo de la Petición (`application/json`):**
```json
{
  "email": "coordinador@duocuc.cl",
  "credential": { ... }
}
```

**Respuesta Exitosa (200 OK):** Mismo formato que `POST /api/v1/auth/register/verify`.

---

### GET `/api/v1/auth/me`

Retorna el perfil del usuario activo autenticado mediante el encabezado `Authorization: Bearer <JWT_TOKEN>`.

**Headers Requeridos:** `Authorization: Bearer <token>`

**Respuesta Exitosa (200 OK):**
```json
{
  "id": "a1b2c3d4-...",
  "email": "coordinador@duocuc.cl",
  "display_name": "Coordinador Académico",
  "credentials": [
    {
      "id": 1,
      "device_name": "MacBook Pro Touch ID",
      "created_at": "2026-10-20T10:00:00Z",
      "last_used_at": "2026-10-26T15:30:00Z"
    }
  ]
}
```

---

### DELETE `/api/v1/auth/passkeys/{passkey_id}`

Revoca una credencial Passkey específica registrada por el usuario.

**Parámetros de Ruta:** `passkey_id` (integer, obligatorio)  
**Headers Requeridos:** `Authorization: Bearer <token>`

**Respuesta Exitosa (200 OK):**
```json
{
  "status": "ok",
  "message": "Passkey revocado exitosamente."
}
```

**Errores Posibles:**
- `401 Unauthorized`: Token JWT ausente o inválido.
- `404 Not Found`: Credencial Passkey no encontrada o no pertenece al usuario.
