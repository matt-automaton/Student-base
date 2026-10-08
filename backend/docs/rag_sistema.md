# 🧠 Sistema RAG — Documentación Técnica

> **Proyecto:** StudentBase — Sistema de Retención Estudiantil con IA  
> **Módulo:** `backend/rag_service.py` · Copilot IA con Retrieval-Augmented Generation  
> **Propósito:** Documento de arquitectura, algoritmos de recuperación híbrida y streaming de inferencia local.

---

## 1. Fundamentos y Justificación Tecnológica

**RAG (Retrieval-Augmented Generation)** es una arquitectura avanzada de inteligencia artificial que combina dos etapas esenciales:
1. **Recuperación (Retrieval):** Localización precisa de los registros de estudiantes más relevantes a la consulta del usuario.
2. **Generación (Generation):** Formulación de una respuesta coherente y estructurada en lenguaje natural por parte de un Modelo de Lenguaje Grande (LLM), utilizando los datos recuperados como contexto fáctico delimitado (*grounding*).

### ¿Por qué RAG Local con Ollama y pgvector?
- 🔒 **Soberanía y Privacidad de Datos:** La información académica y socioeconómica de los estudiantes nunca sale a servicios externos en la nube (como OpenAI o Anthropic). Todo se procesa de forma estrictamente local.
- 💰 **Cero Costo Operacional recurrente:** No existen tarifas por token ni suscripciones API de terceros.
- 🎯 **Reducción Drástica de Alucinaciones:** Al delimitar la respuesta al contexto inyectado desde PostgreSQL, el LLM basa sus aseveraciones en datos reales y auditables.
- ⚡ **Velocidad y Streaming (SSE):** Respuestas instantáneas mediante Server-Sent Events sin bloqueos HTTP.

---

## 2. Diagrama de la Arquitectura RAG

![Diagrama de la Arquitectura RAG](../img/rag_pipeline_diagram.png)

<details open>
<summary>📐 Ver definición en diagrama Mermaid</summary>

```mermaid
flowchart TD
    subgraph INDEX["🔵 Flujo 1: Indexación y Sincronización Asíncrona"]
        direction TB
        A[("PostgreSQL<br/>(students)")] --> B["Generar Resumen Textual Enriquecido<br/>create_student_summary()"]
        B --> C["Ollama Local<br/>(nomic-embed-text)"]
        C --> D["Vector de 768 dimensiones"]
        D --> E[("student_embeddings<br/>(PostgreSQL pgvector + HNSW)")]
    end

    subgraph QUERY["🟢 Flujo 2: Inferencia Híbrida y Streaming SSE"]
        direction TB
        Q["👤 Pregunta del Docente en Lenguaje Natural"] --> INT{"Detección de Intención<br/>(Heurística / Semántica)"}
        
        INT -->|Pregunta Cuantitativa / Conteo| SQL["Consultas SQL Agregadas Directas<br/>(COUNT, AVG, MAX, GROUP BY)"]
        INT -->|Pregunta de Ranking Extremo| RNK["Consultas SQL Ordenadas<br/>(ORDER BY risk DESC / attendance ASC)"]
        INT -->|Pregunta Cualitativa / Perfil| SEM["Búsqueda Vectorial Semántica<br/>Cosine Distance en pgvector con índice HNSW"]
        
        SQL --> CTX["Construcción de Contexto Delimitado"]
        RNK --> CTX
        SEM --> CTX
        
        CTX --> PRM["Inyección en System Prompt + Historial Multiturno"]
        PRM --> LLM["🤖 Inferencia con LLM en Ollama<br/>(mistral-nemo / llama3.1)"]
        LLM --> SSE["📡 Streaming Token a Token (Server-Sent Events)<br/>event: sources ➔ event: token ➔ event: done"]
    end
```

</details>

---

## 3. Flujo de Indexación Vectorial

### 3.1 Construcción del Documento Semántico (`create_student_summary`)
Para que un vector capture fielmente la situación del alumno, se construye una síntesis textual completa que integra:
- Identificación: Nombre completo, RUN, correo institucional.
- Datos sociodemográficos: Nivel socioeconómico (A–E), puntaje de admisión (PAES/PSU).
- Rendimiento por materias: Calificaciones de Matemáticas, Programación, Base de Datos e Inglés.
- Asistencia global y clasificaciones: Indicador de riesgo predicho por Random Forest (Crítico, Alto, Medio, Bajo).
- Historial académico de semestres anteriores (materias aprobadas/reprobadas).
- Actividad en campus: Inicios de sesión en LMS, uso de WiFi institucional y entregas atrasadas.

### 3.2 Generación de Embeddings
- El texto es enviado al endpoint local de Ollama: `POST http://localhost:11434/api/embeddings`.
- Modelo utilizado: **`nomic-embed-text`**, el cual genera representaciones densas de **768 dimensiones**.
- Los vectores se persisten en la tabla `student_embeddings` utilizando el tipo de dato nativo `VECTOR(768)`.

### 3.3 Indexación con HNSW en PostgreSQL
Para optimizar las búsquedas vectoriales sobre miles de registros, la base de datos cuenta con un índice **HNSW (Hierarchical Navigable Small World)**:
```sql
CREATE INDEX IF NOT EXISTS student_embeddings_hnsw_idx 
ON student_embeddings 
USING hnsw (embedding vector_cosine_ops);
```
Este índice permite búsquedas de vecinos más cercanos (*Nearest Neighbor*) con complejidad sublineal $O(\log N)$.

---

## 4. Enrutamiento Híbrido de Consultas

Una de las grandes fortalezas del servicio es su capacidad de discriminar la mejor estrategia de recuperación según la naturaleza de la pregunta:

| Tipo de Pregunta | Ejemplo | Estrategia de Recuperación |
|---|---|---|
| **Cuantitativa / Agregada** | *"¿Cuántos alumnos tienen riesgo mayor a 70%?"* | Agregación SQL directa (`COUNT`, `AVG`). Evita sesgos de aproximación del LLM. |
| **Ranking Extremo** | *"¿Quiénes son los 5 estudiantes con peor rendimiento?"* | Consulta SQL directa con `ORDER BY predicted_risk_score DESC LIMIT 5`. |
| **Búsqueda Cualitativa** | *"Alumnos con dificultades emocionales o vulnerabilidad alta y baja asistencia"* | Similitud de coseno en `pgvector`: `ORDER BY embedding <=> query_vector LIMIT K`. |
| **Búsqueda Nominal** | *"Háblame del estado de Camila Santander"* | Búsqueda por coincidencia de texto en base de datos combinada con su contexto vectorial. |

---

## 5. Streaming de Respuestas (Server-Sent Events)

El endpoint `POST /rag/stream` implementa un generador asíncrono en Python (`stream_rag_copilot`) que produce chunks formateados según el protocolo SSE estándar:

1. **Evento `sources`:** Envía de inmediato la lista de estudiantes recuperados para que el frontend dibuje sus badges clickeables antes de que el texto termine.
   ```
   event: sources
   data: [{"student_id": "19482103-2", "name": "Camila Santander", "risk": 0.78}]
   ```
2. **Eventos `token` repetidos:** Envía cada fragmento léxico generado por el LLM en tiempo real.
   ```
   event: token
   data: {"token": "El "}
   ```
3. **Evento `done`:** Notifica a la interfaz que la inferencia ha culminado exitosamente.
   ```
   event: done
   data: {"done": true, "model_used": "mistral-nemo:latest"}
   ```

---

## 6. Gestión Dinámica de Modelos y Memoria

Para equipos con recursos moderados (ej. laptops de evaluación docente con 16 GB de RAM o tarjetas gráficas de 4–8 GB de VRAM), el sistema incluye mecanismos de control de recursos:

- **Autodetección de Modelos:** Al iniciar, inspecciona los modelos disponibles en Ollama y filtra automáticamente aquellos que correspondan a embeddings para listar únicamente modelos generativos.
- **Descarga de Memoria (`POST /rag/unload-model`):** Permite desasignar el modelo LLM activo de la GPU/RAM enviando una solicitud con `keep_alive = 0`, garantizando que la máquina anfitriona recupere memoria de inmediato al terminar la sesión de preguntas.
