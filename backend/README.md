# 🎓 StudentBase — Backend API

**Sistema de Retención Estudiantil con IA y RAG**  
Proyecto de Título · Ingeniería en Informática · DUOC UC

---

## Descripción General

El backend de **StudentBase** es una API REST construida con **FastAPI** que centraliza la lógica del sistema de retención estudiantil. Integra tres grandes pilares tecnológicos:

1. **API CRUD** — Gestión completa de estudiantes (altas, bajas, consultas, actualizaciones).
2. **Motor de IA / ML** — Modelo de predicción de riesgo de deserción basado en Random Forest.
3. **Copilot RAG** — Sistema de preguntas y respuestas en lenguaje natural sobre la base estudiantil, usando recuperación semántica vectorial con Ollama.

---

## Arquitectura del Sistema

```mermaid
flowchart LR
    subgraph FE["🖥️ Frontend: student-base-web\n(React + Vite)"]
        App["App.jsx\n(Main Entry)"]
        SD["StudentDetail\n(Profile View)"]
        SB["StatBar\n(Dashboard Metrics)"]
        CI["Copilot IA\n(RAG panel)"]
        App --> SD
        SD --> SB
        SB -.-> CI
    end

    subgraph BE["⚙️ Backend: FastAPI\nPython Server"]
        API["REST API\nEndpoints"]
        ML["ML Risk Model\n(Random Forest)"]
        RAG["RAG Service\n(Ollama integration)"]
        ORM["SQLAlchemy\nORM"]
        API <--> ML
        API <--> ORM
        API --> RAG
        RAG <--> ORM
    end

    subgraph DB["🗄️ PostgreSQL + pgvector"]
        T1[(students)]
        T2[(academic_history)]
        T3[(daily_activity_logs)]
        T4[(student_embeddings)]
    end

    subgraph LLM["🤖 Ollama LLM Server"]
        EMB["nomic-embed-text\n(Embeddings)"]
        LM["LLM Models\n(mistral / llama3)"]
    end

    FE -- HTTP/REST --> BE
    BE -.-> FE
    ORM <--> DB
    RAG <--> LLM
```

---

## Stack Tecnológico

| Capa | Tecnología |
|---|---|
| Framework API | FastAPI 0.x |
| ORM | SQLAlchemy |
| Base de Datos | PostgreSQL 15 + pgvector |
| ML / IA | scikit-learn (Random Forest) + joblib |
| LLM / Embeddings | Ollama (nomic-embed-text + Mistral/Llama3) |
| Contenerización | Docker Compose |
| Lenguaje | Python 3.10+ |

---

## Estructura de Archivos

```
backend/
├── main.py              # FastAPI app: definición de endpoints y lógica de negocio
├── models.py            # Modelos SQLAlchemy (ORM) → tablas de la base de datos
├── schemas.py           # Schemas Pydantic para validación de entradas/salidas
├── database.py          # Configuración del engine y sesión SQLAlchemy
├── rag_service.py       # Servicio completo de RAG (embeddings + LLM via Ollama)
├── train_ml.py          # Script de entrenamiento del modelo Random Forest
├── cargar_datos.py      # Script de carga inicial de datos desde CSV
├── generar_datos.py     # Script de generación de datos sintéticos (Faker)
├── grades_sync.py       # Sincronización de notas académicas
├── requirements.txt     # Dependencias Python
├── student_risk_model.pkl  # Modelo ML entrenado (serializado)
├── docs/                # Documentación técnica detallada
└── img/                 # Diagramas y recursos visuales
```

---

## Instalación y Puesta en Marcha

### 1. Prerrequisitos

- Python 3.10+
- Docker Desktop
- Ollama instalado localmente

### 2. Levantar la Base de Datos

```bash
# Desde la raíz del proyecto
docker-compose up -d
```

Esto levanta PostgreSQL 15 con la extensión **pgvector** en el puerto `5433`.

### 3. Instalar Dependencias Python

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac
pip install -r requirements.txt
```

### 4. Cargar Datos Iniciales

```bash
python cargar_datos.py
```

Este script:
- Recrea el esquema de tablas en PostgreSQL
- Importa `students_batch_01.csv` (~1000 estudiantes)
- Importa `history_batch_02.csv` (historial académico)
- Importa `logs_batch_01.csv` (registros de actividad diaria)
- Ejecuta `poblar_stats_db()` para calcular promedios por alumno

### 5. Iniciar el Servidor API

```bash
uvicorn main:app --reload
```

La API estará disponible en: `http://127.0.0.1:8000`  
Documentación Swagger UI: `http://127.0.0.1:8000/docs`

---

## Modelo de Datos

### Diagrama Entidad-Relación

```mermaid
erDiagram
    students {
        VARCHAR student_id PK
        VARCHAR first_name
        VARCHAR last_name
        VARCHAR email
        DATE enrollment_date
        CHAR socioeconomic_level
        INTEGER entry_score
        VARCHAR current_status
        NUMERIC predicted_risk_score
        NUMERIC math_score
        NUMERIC prog_score
        NUMERIC db_score
        NUMERIC eng_score
        NUMERIC attendance
    }
    academic_history {
        INTEGER id PK
        VARCHAR student_id FK
        VARCHAR subject_name
        VARCHAR semester_period
        FLOAT final_grade
        FLOAT attendance_percentage
        VARCHAR status
        INTEGER credits
        INTEGER semester_number
    }
    daily_activity_logs {
        INTEGER id PK
        VARCHAR student_id FK
        DATE log_date
        INTEGER lms_logins
        INTEGER library_entrances
        INTEGER campus_wifi_minutes
        INTEGER late_submissions
    }
    student_embeddings {
        VARCHAR student_id PK
        TEXT summary_text
        VECTOR embedding
    }

    students ||--o{ academic_history : "has"
    students ||--o{ daily_activity_logs : "has"
    students ||--|| student_embeddings : "has"
```

### Tabla `students` (Entidad principal)

| Campo | Tipo | Descripción |
|---|---|---|
| `student_id` | VARCHAR(20) PK | RUN / ID único del estudiante |
| `first_name` | VARCHAR(100) | Nombre |
| `last_name` | VARCHAR(100) | Apellido |
| `email` | VARCHAR(150) | Correo institucional |
| `enrollment_date` | DATE | Fecha de matrícula |
| `socioeconomic_level` | CHAR(1) | Nivel socioeconómico: A (alto) → E (bajo) |
| `entry_score` | INTEGER | Puntaje PSU/PAES de ingreso |
| `current_status` | VARCHAR(50) | Estado: Active / Withdrawn / Graduated |
| `predicted_risk_score` | NUMERIC(3,2) | Probabilidad de deserción (0.0 a 1.0) |
| `math_score` | NUMERIC(4,1) | Promedio Matemáticas (0–100) |
| `prog_score` | NUMERIC(4,1) | Promedio Programación (0–100) |
| `db_score` | NUMERIC(4,1) | Promedio Base de Datos (0–100) |
| `eng_score` | NUMERIC(4,1) | Promedio Inglés (0–100) |
| `attendance` | NUMERIC(5,2) | Porcentaje de asistencia general |

### Tabla `academic_history`

Registro histórico de asignaturas cursadas: nombre, semestre, nota final, porcentaje de asistencia, estado (Aprobado / Reprobado).

### Tabla `daily_activity_logs`

Logs diarios de actividad en campus: inicios de sesión en LMS, entradas a biblioteca, minutos de WiFi, entregas atrasadas.

### Tabla `student_embeddings`

Almacena el resumen textual de cada estudiante y su vector de embedding de 768 dimensiones (generado por `nomic-embed-text` vía Ollama), usado para búsqueda semántica en el Copilot RAG.

---

## API Endpoints

### Gestión de Estudiantes

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Health check — estado del sistema |
| `GET` | `/students` | Listar todos los estudiantes |
| `GET` | `/students/{student_id}` | Obtener detalle de un estudiante |
| `POST` | `/students` | Registrar un nuevo estudiante |
| `PUT` | `/students/{student_id}` | Actualizar datos de un estudiante |
| `DELETE` | `/students/{student_id}` | Eliminar un estudiante |
| `GET` | `/risk-map` | Datos para gráfico de riesgo (promedio + WiFi) |
| `POST` | `/upload-students` | Carga masiva desde archivo Excel (.xlsx) |
| `POST` | `/admin/recalculate-risks` | Recalcula el riesgo de todos los alumnos |

### RAG / Copilot IA

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/rag/status` | Estado de Ollama y embeddings cacheados |
| `POST` | `/rag/sync` | Genera embeddings para alumnos sin vector |
| `POST` | `/rag/query` | Consulta en lenguaje natural al Copilot |

---

## Modelo de IA — Predicción de Riesgo

### Pipeline de Entrenamiento

```mermaid
flowchart TD
    A["📊 Step 1: Data Extraction\nExtraer registros de estudiantes\ndesde PostgreSQL"] -->
    B["🔧 Step 2: Feature Engineering\nFeatures seleccionadas:\nsocio_numeric · entry_score\nmath_score · prog_score\ndb_score · eng_score · attendance"]

    B --> C["🏷️ Step 3: Risk Labeling\nasistencia < 65% → +35 pts\nasistencia < 75% → +15 pts\npromedio notas < 40% → +35 pts\npromedio notas < 50% → +15 pts\nentry_score < 450 → +20 pts\nnivel D o E → +10 pts\nUmbral ≥ 40 pts → is_at_risk = 1"]

    C --> D["🌲 Step 4: Training\nRandom Forest Classifier\nn_estimators=200 · max_depth=10\nclass_weight=balanced"]

    D --> E["📈 Step 5: Evaluation\nClassification Report\n(Precision / Recall / F1)"]

    E --> F["💾 Step 6: Export\nstudent_risk_model.pkl"]

    subgraph INF["⚡ Real-time Inference (API)"]
        G["API Startup\nCarga student_risk_model.pkl"] -->
        H["Input: Student Features\n7 variables numéricas"] -->
        I["Output: Risk Probability\n0.0 a 1.0 por estudiante"]
    end

    F -.->|cargado en| G
```

El modelo se entrena con `train_ml.py` usando un **Random Forest Classifier**:

**Features de entrada (7 variables):**
- `socio_numeric` — Nivel socioeconómico convertido a número (A=5, B=4, C=3, D=2, E=1)
- `entry_score` — Puntaje PSU/PAES
- `math_score` — Promedio Matemáticas
- `prog_score` — Promedio Programación
- `db_score` — Promedio Base de Datos
- `eng_score` — Promedio Inglés
- `attendance` — Porcentaje de asistencia

**Regla de etiquetado del target (is_at_risk):**

| Factor | Condición | Puntos |
|---|---|---|
| Asistencia | `< 65%` | +35 |
| Asistencia | `< 75%` | +15 |
| Promedio Notas | `< 40%` | +35 |
| Promedio Notas | `< 50%` | +15 |
| Puntaje ingreso | `< 450` | +20 |
| Nivel socioecon. | D o E | +10 |

> **Umbral:** Si la puntuación acumulada ≥ 40 → `is_at_risk = 1`

**Hiperparámetros del modelo:**
```python
RandomForestClassifier(
    n_estimators=200,
    max_depth=10,
    class_weight='balanced',  # compensa clases desbalanceadas
    min_samples_leaf=5,
    random_state=42
)
```

**Salida del modelo:** `predict_proba()` → probabilidad de clase 1 (riesgo) entre `0.0` y `1.0`.

---

## Copilot RAG — Sistema de Consulta con IA

### Pipeline RAG

```mermaid
flowchart TD
    subgraph FLOW1["🔵 Flujo 1 — Sync / Indexing  (POST /rag/sync)"]
        direction TB
        DB1[("PostgreSQL\nstudents table")]
        SUM["Generar resumen textual\npor estudiante\n(perfil + notas + historial + logs)"]
        EMB["Enviar a Ollama\n(nomic-embed-text)\n→ vector 768 dims"]
        VEC[("student_embeddings\n(pgvector)")]

        DB1 --> SUM --> EMB --> VEC
    end

    subgraph FLOW2["🟢 Flujo 2 — Query / Inference  (POST /rag/query)"]
        direction TB
        Q["👤 Pregunta del usuario"]
        INT{"Detección de\nintención"}
        SEM["🔍 Búsqueda semántica\nEmbed pregunta +\ncoseno similarity en pgvector"]
        SQL["🗃️ Consulta SQL directa\nORDER BY risk/attendance…"]
        TOPK["Recuperar top-K\nperfiles de estudiantes"]
        PROMPT["Construir prompt con contexto"]
        LLM["🤖 Ollama LLM\n(mistral-nemo / llama3.1)"]
        ANS["✅ Respuesta + fuentes citadas"]

        Q --> INT
        INT -->|semántica| SEM
        INT -->|estructurada| SQL
        SEM --> TOPK
        SQL --> TOPK
        TOPK --> PROMPT --> LLM --> ANS
    end
```

El sistema RAG implementa dos flujos de recuperación:

#### Flujo 1 — Indexación de Embeddings (`/rag/sync`)
1. Recorre todos los estudiantes en la base de datos
2. Genera un **resumen textual** enriquecido por alumno (perfil + notas + historial + logs)
3. Envía el texto a Ollama (`nomic-embed-text`) para obtener un vector de 768 dimensiones
4. Almacena el vector en `student_embeddings` (pgvector)

#### Flujo 2 — Consulta (`/rag/query`)
1. Recibe la pregunta del usuario en lenguaje natural
2. **Detección de intención** (estructurada vs. semántica):
   - **Consultas estructuradas:** "¿Cuántos estudiantes tienen riesgo mayor al 50%?" → SQL directo con `COUNT` / `AVG`
   - **Consultas de ranking:** "¿Quiénes tienen más riesgo?" → `ORDER BY predicted_risk_score DESC`
   - **Consultas semánticas:** Embed de la pregunta + búsqueda por distancia coseno en pgvector
3. Recupera los top-K perfiles de estudiantes relevantes
4. Construye el prompt con el contexto
5. Envía a Ollama LLM (Mistral Nemo, Llama3.1 u otro disponible)
6. Retorna la respuesta + referencias a estudiantes fuente

**Modelos LLM soportados (por prioridad):**
1. `mistral-nemo`
2. `llama3.1`
3. `llama3` / `mistral`
4. Cualquier otro modelo no-embedding disponible en Ollama

---

## Configuración de la Base de Datos

```python
# database.py
DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5433/student_base_db"
```

| Parámetro | Valor |
|---|---|
| Host | `localhost` |
| Puerto | `5433` (mapeado desde Docker) |
| Usuario | `postgres` |
| Contraseña | `postgres` |
| Base de datos | `student_base_db` |

---

## Variables de Entorno Recomendadas (Producción)

Para un entorno productivo, se recomienda externalizar las credenciales:

```env
DATABASE_URL=postgresql+psycopg2://usuario:clave@host:puerto/db
OLLAMA_URL=http://localhost:11434
```

---

## Autores y Contexto Académico

- **Proyecto:** Sistema de Retención Estudiantil con IA
- **Institución:** DUOC UC
- **Contexto:** Proyecto de Título — Ingeniería en Informática
- **Tecnologías clave:** FastAPI, PostgreSQL + pgvector, Random Forest, RAG con Ollama
