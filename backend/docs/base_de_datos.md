# Base de Datos — Documentación Técnica

## Esquema Relacional de StudentBase

**Motor:** PostgreSQL 15  
**Extensión:** pgvector  
**Contenerización:** Docker (imagen `pgvector/pgvector:pg15`)  
**Puerto mapeado:** 5433 (host) → 5432 (contenedor)

---

## Configuración Docker

```yaml
# docker-compose.yml
services:
  db:
    image: pgvector/pgvector:pg15
    container_name: studentbase
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: student_base_db
    ports:
      - "5433:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
```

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
    library_entrances     INTEGER,         -- Entradas físicas a biblioteca
    campus_wifi_minutes   INTEGER,         -- Minutos conectado al WiFi institucional
    late_submissions      INTEGER          -- Entregas de tareas atrasadas ese día
);
```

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
**Índice vectorial:** pgvector usa distancia coseno para búsquedas de similitud.

---

## Diagrama de Relaciones

![Diagrama Entidad-Relación de la Base de Datos](../img/er_diagram.png)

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
```

**CASCADE DELETE:** Eliminar un estudiante elimina automáticamente todos sus registros asociados en las 3 tablas dependientes.

---

## Carga Inicial de Datos

El script `cargar_datos.py` ejecuta el protocolo de carga en este orden:

```
1. Crear extensión pgvector
2. DROP + CREATE de todas las tablas (esquema limpio)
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
