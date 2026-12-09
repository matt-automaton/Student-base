# Base de Datos — Documentación Técnica

## Esquema Relacional de StudentBase

**Motor:** PostgreSQL 15  
**Extensiones:** `pgvector` y `unaccent`  
**Contenerización:** Docker (imagen `pgvector/pgvector:pg15`)  
**Puerto mapeado:** `127.0.0.1:5433` (host) → `5432` (contenedor)

---

## Configuración Docker

```yaml
# docker-compose.yml (servicio db)
services:
  db:
    image: pgvector/pgvector:pg15
    container_name: studentbase-db
    restart: always
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: student_base_db
    ports:
      - "127.0.0.1:5433:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d student_base_db"]
      interval: 5s
      timeout: 5s
      retries: 5
```

> **Nota:** `docker-compose.yml` orquesta además los servicios `backend` (FastAPI en `127.0.0.1:8000`) y `tunnel` (`cloudflare/cloudflared`).

**Persistencia:** Los datos se almacenan en el volumen `postgres_data` y sobreviven reinicios del contenedor.

---

## Tablas del Sistema

### 1. `students` — Tabla Principal

```sql
CREATE TABLE students (
    student_id         VARCHAR(20) PRIMARY KEY,
    first_name         VARCHAR(100),
    last_name          VARCHAR(100),
    email              VARCHAR(150),
    enrollment_date    DATE,
    socioeconomic_level CHAR(1),          -- A, B, C, D, E
    entry_score        INTEGER,           -- PSU/PAES
    current_status     VARCHAR(50),       -- Active / Withdrawn / Graduated
    attendance         NUMERIC(5,2),      -- 0.00 a 100.00 %
    predicted_risk_score NUMERIC(3,2),    -- 0.00 a 1.00
    math_score         NUMERIC(4,1),      -- 0.0 a 100.0
    prog_score         NUMERIC(4,1),
    db_score           NUMERIC(4,1),
    eng_score          NUMERIC(4,1)
);
```

**Índices:** `student_id` (PRIMARY KEY, índice automático)

---

### 2. `academic_history` — Historial Académico

```sql
CREATE TABLE academic_history (
    id                   SERIAL PRIMARY KEY,
    student_id           VARCHAR(20) REFERENCES students(student_id) ON DELETE CASCADE,
    subject_name         VARCHAR(255),   -- Nombre de la asignatura
    semester_period      VARCHAR(10),    -- Ej: "2024-1", "2024-2"
    final_grade          NUMERIC(3,1),   -- 0.0 a 100.0
    attendance_percentage INTEGER,       -- 0 a 100 %
    status               VARCHAR(50),    -- Aprobado / Reprobado
    credits              INTEGER,        -- Créditos de la asignatura
    semester_number      INTEGER         -- Número de semestre (1, 2, 3...)
);
```

**Relación:** N estudiantes → M asignaturas cursadas (1 a muchos con `students`)

---

### 3. `daily_activity_logs` — Registros de Actividad

```sql
CREATE TABLE daily_activity_logs (
    id                    SERIAL PRIMARY KEY,
    student_id            VARCHAR(20) REFERENCES students(student_id) ON DELETE CASCADE,
    log_date              DATE,
    lms_logins            INTEGER,         -- Accesos al sistema LMS (Moodle, etc.)
    library_entrances     INTEGER,         -- Creada por cargar_datos.py (no declarada en models.py)
    campus_wifi_minutes   INTEGER,         -- Minutos conectado al WiFi institucional
    late_submissions      INTEGER          -- Entregas de tareas atrasadas ese día
);
```

> **Nota de esquema ORM vs carga inicial:** `cargar_datos.py` crea las tablas con `NUMERIC(...)` y agrega `library_entrances` en `daily_activity_logs`. Cuando `main.py` inicializa tablas nuevas con SQLAlchemy (`models.py`), usa `Float`/`Integer` y no incluye `library_entrances`.

**Relación:** 1 estudiante → muchos registros diarios (serie temporal)

---

### 4. `student_embeddings` — Vectores Semánticos

```sql
CREATE TABLE student_embeddings (
    student_id   VARCHAR(20) PRIMARY KEY REFERENCES students(student_id) ON DELETE CASCADE,
    summary_text TEXT NOT NULL,              -- Resumen textual del perfil del alumno
    embedding    vector(768) NOT NULL        -- Vector de embedding (pgvector)
);
```

**Relación:** 1 a 1 con `students`  
**Índice vectorial:** pgvector usa distancia coseno para búsquedas de similitud con índice HNSW.

---

### 5. `users` — Cuentas de Acceso Institucional

```sql
CREATE TABLE users (
    id           VARCHAR(36) PRIMARY KEY,     -- UUID v4
    email        VARCHAR(255) UNIQUE NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active    BOOLEAN DEFAULT TRUE
);
```

---

### 6. `passkey_credentials` — Llaves Criptográficas WebAuthn

```sql
CREATE TABLE passkey_credentials (
    id            SERIAL PRIMARY KEY,
    user_id       VARCHAR(36) REFERENCES users(id) ON DELETE CASCADE,
    credential_id VARCHAR(512) UNIQUE NOT NULL, -- Identificador único emitido por el hardware
    public_key    TEXT NOT NULL,                -- Clave pública COSE / PEM
    sign_count    INTEGER DEFAULT 0 NOT NULL,   -- Contador anti-repetición (replay prevention)
    device_name   VARCHAR(100),                 -- Ej: "Windows Hello / PC Oficina"
    transports    VARCHAR(100),                 -- internal, usb, nfc, ble
    aaguid        VARCHAR(64),
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_used_at  TIMESTAMP
);
```

**Relación:** 1 usuario → N credenciales biométricas / llaves FIDO2.

---

### 7. `auth_challenges` — Desafíos Criptográficos Efímeros

```sql
CREATE TABLE auth_challenges (
    id             SERIAL PRIMARY KEY,
    challenge      VARCHAR(255) UNIQUE NOT NULL,   -- Cadena aleatoria en base64url
    email          VARCHAR(255),
    user_id        VARCHAR(36),                    -- Referencia lógica (sin FK) a users.id
    challenge_type VARCHAR(50) NOT NULL,           -- 'registration' | 'authentication'
    expires_at     TIMESTAMP NOT NULL
);
```

---

## Diagrama de Relaciones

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
        INTEGER attendance_percentage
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
    users {
        VARCHAR id PK
        VARCHAR email UK
        VARCHAR display_name
        TIMESTAMP created_at
        BOOLEAN is_active
    }
    passkey_credentials {
        INTEGER id PK
        VARCHAR user_id FK
        VARCHAR credential_id UK
        TEXT public_key
        INTEGER sign_count
        VARCHAR device_name
        VARCHAR transports
        VARCHAR aaguid
        TIMESTAMP created_at
        TIMESTAMP last_used_at
    }
    auth_challenges {
        INTEGER id PK
        VARCHAR challenge UK
        VARCHAR email
        VARCHAR user_id
        VARCHAR challenge_type
        TIMESTAMP expires_at
    }

    students ||--o{ academic_history : "has"
    students ||--o{ daily_activity_logs : "has"
    students ||--|| student_embeddings : "has"
    users ||--o{ passkey_credentials : "owns"
```

```
students
    │
    ├── 1:N ──► academic_history
    │             (subject_name, final_grade, status, ...)
    │
    ├── 1:N ──► daily_activity_logs
    │             (lms_logins, wifi_minutes, late_submissions, ...)
    │
    └── 1:1 ──► student_embeddings
                  (summary_text, embedding vector(768))

users
    │
    └── 1:N ──► passkey_credentials
                  (credential_id, public_key, sign_count, device_name, ...)

auth_challenges (tabla efímera independiente; almacena email / user_id sin FK)
```

**CASCADE DELETE:** Eliminar un estudiante elimina en cascada sus registros en `academic_history`, `daily_activity_logs` y `student_embeddings`. Eliminar un usuario elimina en cascada sus credenciales en `passkey_credentials`.

---

## Carga Inicial de Datos

El script `cargar_datos.py` ejecuta el protocolo de carga en este orden:

```
1. Crear extensiones vector (pgvector) y unaccent
2. DROP + CREATE de las tablas de negocio (daily_activity_logs, academic_history, student_embeddings, students)
3. Importar students_batch_01.csv
   → ~1000 estudiantes
   → Campos: student_id, first_name, last_name, email, enrollment_date,
              socioeconomic_level, entry_score, current_status, predicted_risk_score
4. Importar history_batch_02.csv
   → Historial académico multi-semestre
5. Importar logs_batch_01.csv
   → Registros de actividad diaria (~100K+ filas)
6. Ejecutar poblar_stats_db() (generar_datos.py)
   → Calcula promedios de notas y asistencia
   → Actualiza students con math_score, prog_score, db_score, eng_score, attendance
```

---

## Consultas SQL Relevantes

### Estudiantes con riesgo crítico (≥ 50%)
```sql
SELECT student_id, first_name, last_name, predicted_risk_score
FROM students
WHERE predicted_risk_score >= 0.50
ORDER BY predicted_risk_score DESC;
```

### Promedio general por asignatura
```sql
SELECT
    ROUND(AVG(math_score), 1) as promedio_matematicas,
    ROUND(AVG(prog_score), 1) as promedio_programacion,
    ROUND(AVG(db_score), 1)   as promedio_bbdd,
    ROUND(AVG(eng_score), 1)  as promedio_ingles,
    ROUND(AVG(attendance), 1) as promedio_asistencia
FROM students;
```

### Estadísticas del historial académico
```sql
SELECT
    s.student_id,
    s.first_name,
    s.last_name,
    COUNT(*) as total_asignaturas,
    SUM(CASE WHEN ah.status = 'Aprobado' THEN 1 ELSE 0 END) as aprobadas,
    SUM(CASE WHEN ah.status = 'Reprobado' THEN 1 ELSE 0 END) as reprobadas,
    ROUND(AVG(ah.final_grade), 1) as promedio_general
FROM students s
JOIN academic_history ah ON s.student_id = ah.student_id
GROUP BY s.student_id, s.first_name, s.last_name
ORDER BY promedio_general ASC;
```

### Actividad en campus por alumno
```sql
SELECT
    student_id,
    SUM(lms_logins) as total_logins,
    SUM(campus_wifi_minutes) as total_wifi_min,
    SUM(late_submissions) as total_atrasos,
    COUNT(DISTINCT log_date) as dias_registrados
FROM daily_activity_logs
GROUP BY student_id
ORDER BY total_logins DESC;
```

### Búsqueda vectorial (ejemplo pgvector)
```sql
-- Top 5 alumnos más similares semánticamente a un vector dado
SELECT s.student_id, s.first_name, s.last_name,
       se.embedding <=> '[0.1, 0.2, ...]'::vector AS distancia
FROM student_embeddings se
JOIN students s ON s.student_id = se.student_id
ORDER BY distancia ASC
LIMIT 5;
```
