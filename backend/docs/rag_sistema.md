# Sistema RAG — Documentación Técnica

## Copilot IA con Retrieval-Augmented Generation

**Archivo:** `rag_service.py`  
**Motor de embeddings:** Ollama + `nomic-embed-text`  
**Motor LLM:** Ollama (Mistral Nemo, Llama3.1, o equivalente)  
**Almacenamiento vectorial:** PostgreSQL + pgvector (768 dimensiones)

---

## 1. ¿Qué es RAG?

**RAG (Retrieval-Augmented Generation)** es una técnica de IA que combina:

1. **Recuperación** (*Retrieval*): Búsqueda de información relevante en una base de datos de conocimiento (en este caso, perfiles estudiantiles vectorizados).
2. **Generación** (*Generation*): Un LLM genera una respuesta coherente en lenguaje natural usando el contexto recuperado.

Esto permite que el Copilot IA responda preguntas complejas sobre los estudiantes **sin necesitar entrenamiento específico**, simplemente recuperando el contexto correcto.

---

## 2. Arquitectura del Sistema RAG

```
┌─────────────────────────────────────────────────────────────┐
│                    FLUJO DE INDEXACIÓN                      │
│                                                             │
│  PostgreSQL          Ollama               pgvector          │
│  students     →   nomic-embed-text  →   student_embeddings  │
│  (tabla)         (embedding 768-dim)    (vector almacenado) │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                    FLUJO DE CONSULTA                        │
│                                                             │
│  Pregunta → Detección Intención → Recuperación Contexto     │
│                                         ↓                   │
│                              (Semántica o Estructurada)     │
│                                         ↓                   │
│                           Construcción del Prompt           │
│                                         ↓                   │
│                      Ollama LLM (Mistral / Llama)           │
│                                         ↓                   │
│                    Respuesta + Fuentes (student IDs)         │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Generación de Resumen Textual por Alumno

La función `create_student_summary()` genera un perfil textual completo de cada estudiante, integrando:

- Datos demográficos (nombre, ID, email, nivel socioeconómico)
- Puntaje de ingreso
- Notas por asignatura (matemáticas, programación, BBDD, inglés)
- Porcentaje de asistencia
- Historial académico (asignaturas aprobadas/reprobadas)
- Actividad en el campus (logins LMS, tiempo WiFi, entregas atrasadas)
- Observación del sistema IA (alerta si riesgo > 50%)

**Ejemplo de resumen generado:**
```
Perfil Académico del Alumno: Carlos Riquelme.
ID / RUN: 19500000-1.
Email de contacto: c.riquelme@duocuc.cl.
Nivel socioeconómico: Nivel E.
Puntaje de ingreso universitario: 420 puntos.
Estado administrativo: Active.
Rendimiento Promedio Actual por Asignatura:
 - Matemáticas: 38%
 - Programación: 42%
 - Base de Datos (BBDD): 35%
 - Inglés: 40%
 - Asistencia general registrada: 48%
Probabilidad de deserción estimada por el cerebro IA: 91%.
Historial académico detallado: Tiene 8 asignaturas inscritas.
Ha aprobado 3 cursos y reprobado 5 cursos. Ramos reprobados: Cálculo I, Estadística, BBDD I, Inglés I, Programación I.
Comportamiento y registros de actividad del campus:
 - Logins totales en la plataforma LMS: 12 accesos.
 - Tiempo total conectado al WiFi institucional: 820 minutos.
 - Entregas de evaluaciones fuera de plazo / atrasadas: 7 entregas.
Observación del Sistema: El estudiante presenta un RIESGO CRÍTICO de deserción del 91%.
Se aconseja encarecidamente agendar tutorías académicas prioritarias...
```

---

## 4. Proceso de Embedding

```python
# Función: generate_embedding(text)
# Endpoint Ollama: POST /api/embeddings (fallback: /api/embed)
# Modelo: nomic-embed-text
# Dimensión del vector: 768

{
  "model": "nomic-embed-text",
  "prompt": "<resumen textual del alumno>"
}
# → retorna vector de 768 floats
```

El vector se almacena en la columna `embedding VECTOR(768)` usando pgvector.

---

## 5. Detección de Intención de Consulta

El sistema clasifica automáticamente cada pregunta en uno de estos tipos:

### A. Consultas de Conteo / Estadísticas Agregadas
| Patrón detectado | Acción SQL |
|---|---|
| "cuántos tienen riesgo entre X% y Y%" | `COUNT WHERE predicted_risk_score BETWEEN x AND y` |
| "cuántos con riesgo mayor a X%" | `COUNT WHERE predicted_risk_score > x` |
| "cuántos estudiantes hay en total" | `COUNT(*) FROM students` |
| "promedio de asistencia general" | `AVG(attendance) FROM students` |
| "distribución del riesgo" | `AVG, MIN, MAX, COUNT por rangos` |

### B. Consultas de Ranking Estructurado
| Patrón detectado | Acción SQL |
|---|---|
| "más riesgo" / "mayor riesgo" | `ORDER BY predicted_risk_score DESC` |
| "menos riesgo" / "bajo riesgo" | `ORDER BY predicted_risk_score ASC` |
| "baja asistencia" / "faltan más" | `ORDER BY attendance ASC` |
| "alta asistencia" / "más asisten" | `ORDER BY attendance DESC` |
| "peores notas" / "reprobando" | `ORDER BY (math+prog+db+eng) ASC` |
| "mejores notas" | `ORDER BY (math+prog+db+eng) DESC` |

### C. Búsqueda Semántica (Vector Search)
Cuando ningún patrón estructurado coincide, se usa búsqueda por similitud coseno:

```sql
-- Cosine distance con pgvector
SELECT s.*, se.summary_text
FROM student_embeddings se
JOIN students s ON s.student_id = se.student_id
ORDER BY se.embedding <=> <query_vector>
LIMIT k;
```

---

## 6. Construcción del Prompt

```python
system_prompt = """
Eres el Asistente IA de Outer Heaven StudentBase, un sistema avanzado de retención estudiantil.
Tu misión es responder preguntas sobre el rendimiento, asistencia y riesgo de deserción de los estudiantes
basándote ÚNICAMENTE en la información provista en el contexto.
Sé preciso, objetivo, analítico y estructura tus respuestas de manera profesional.
"""

user_prompt = f"""
Contexto de Estudiantes:
{context_chunks}  # Resúmenes textuales recuperados

Pregunta del Usuario: {question}

Respuesta analítica:
"""
```

---

## 7. Selección del LLM

El sistema selecciona automáticamente el mejor LLM disponible en Ollama:

```
Prioridad:
1. mistral-nemo (mejor balance calidad/velocidad)
2. llama3.1
3. llama3 o mistral (cualquiera disponible)
4. Primer modelo no-embedding disponible
```

**Requisito mínimo:** Cualquier modelo con ventana de contexto ≥ 4096 tokens.

---

## 8. Flujo Completo de Activación

### Paso 1: Instalar Ollama y modelos
```bash
# Instalar Ollama desde https://ollama.com
ollama pull nomic-embed-text
ollama pull mistral-nemo   # o llama3.1
```

### Paso 2: Verificar estado
```
GET /rag/status
→ { "status": "Ollama Online", "embedding_model_installed": true, "llm_model": "mistral-nemo" }
```

### Paso 3: Sincronizar embeddings
```
POST /rag/sync
→ { "synced_count": 1002 }
```

### Paso 4: Consultar al Copilot
```json
POST /rag/query
{
  "question": "¿Qué estudiantes de nivel E tienen riesgo crítico?",
  "limit": 5
}
```

---

## 9. Limitaciones y Consideraciones

| Limitación | Descripción |
|---|---|
| **Ollama local** | El sistema requiere Ollama corriendo localmente (`localhost:11434`) |
| **Embeddings no auto-actualizados** | Al actualizar notas de un alumno, el embedding no se regenera automáticamente. Requiere re-sync manual. |
| **Límite de contexto** | Por defecto, se recuperan máximo 20 estudiantes por consulta |
| **Idioma** | El sistema está optimizado para español; inglés funciona parcialmente |
| **Tiempo de respuesta** | LLMs locales pueden tardar 5–30 segundos según el hardware |
