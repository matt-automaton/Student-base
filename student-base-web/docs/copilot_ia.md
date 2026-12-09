# 🤖 Copilot IA — Guía de Usuario y Funcionamiento

> **Proyecto:** StudentBase — Sistema de Retención Estudiantil con IA  
> **Módulo:** `student-base-web` · Asistente Conversacional Inteligente (RAG)  
> **Propósito:** Manual de usuario y explicación técnica del asistente en lenguaje natural para docentes y directivos.

---

## 1. ¿Qué es el Copilot IA?

El **Copilot IA** es un asistente virtual integrado en StudentBase que permite realizar consultas en lenguaje natural sobre la base de datos de estudiantes.

Utiliza una arquitectura **RAG (Retrieval-Augmented Generation)**:
1. **Recuperación Semántica y Estructurada:** Cuando el usuario hace una pregunta, el sistema busca en la base de datos PostgreSQL los registros más relevantes (mediante búsqueda vectorial por similitud de coseno en `pgvector` o mediante consultas SQL automáticas).
2. **Generación con LLM Local:** La información recuperada se inyecta como contexto en un Modelo de Lenguaje Grande (LLM) ejecutado localmente a través de **Ollama** (ej. Mistral Nemo o Llama 3.1), el cual formula una respuesta precisa y fundamentada.
3. **Streaming en Tiempo Real (SSE):** La respuesta se transmite token a token (palabra por palabra) a la interfaz mediante *Server-Sent Events*, ofreciendo una experiencia interactiva sin tiempos muertos.

---

## 2. Cómo Acceder al Copilot

1. En la barra lateral izquierda del sistema, haz clic en el botón con ícono de robot: **"🤖 Copilot IA (RAG)"**.
2. Se desplegará el panel lateral tipo **Drawer** en el costado derecho de la pantalla.
3. Observa el indicador de estado en la parte superior:
   - 🟢 **Ollama Online:** El servidor local de IA está activo y listo para responder.
   - 🔴 **Ollama Offline:** Indica que el servicio de Ollama no está ejecutándose en la URL configurada (`OLLAMA_URL`, `host.docker.internal:11434` o `http://localhost:11434`).

---

## 3. Elementos de la Interfaz del Copilot

```
┌─────────────────────────────────────────────────────────────┐
│ 🤖 Copilot IA          [ 📥 ]   [ 🧹 Limpiar ]   [ ✕ ]      │
├─────────────────────────────────────────────────────────────┤
│ 🟢 Ollama Online   [ mistral-nemo:latest ▼ ]   [ 🔄 Sync ]   │
│ 🧠 1,002 embeddings cacheados en base de datos              │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  🤖 Asistente:                                              │
│     ¡Hola! Soy tu Copilot de Retención Estudiantil...       │
│                                                             │
│  👤 Usuario:                                                │
│     ¿Cuáles son los estudiantes con mayor riesgo de         │
│     deserción en primer año?                                │
│                                                             │
│  🤖 Asistente:                                              │
│     Los alumnos con mayor riesgo presentan problemas de     │
│     asistencia crítica y baja nota en matemáticas:          │
│     1. González, Ana (Riesgo: 92%)                          │
│     2. Riquelme, Carlos (Riesgo: 88%)                       │
│                                                             │
│     Estudiantes consultados (Contexto):                     │
│     [👤 González, Ana (92% riesgo)]                         │
│     [👤 Riquelme, Carlos (88% riesgo)]                      │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│ [ Escribe una pregunta sobre los estudiantes...      ] [ ➤ ]│
└─────────────────────────────────────────────────────────────┘
```

### 3.1 Selector Dinámico de Modelos LLM
Permite alternar entre los distintos modelos disponibles en Ollama (por ejemplo: `mistral-nemo:latest`, `llama3.1:latest`, `qwen2.5:latest`).
- Al cambiar de modelo, el sistema envía una solicitud al backend (`POST /rag/unload-model`) para **descargar de la memoria RAM/VRAM** el modelo anterior, optimizando el consumo de recursos de la máquina del docente o evaluador.

### 3.2 Sincronización Vectorial (`🔄 Sync`)
Genera o actualiza los vectores de incrustación (*embeddings*) de 768 dimensiones para todos los alumnos que aún no los posean en la base de datos `pgvector`.
- Si se ingresan nuevos estudiantes manualmente o por Excel, basta presionar este botón para mantener la IA al día.

### 3.3 Streaming en Tiempo Real
A diferencia de las llamadas HTTP tradicionales donde se debe esperar la respuesta completa durante varios segundos, el Copilot de StudentBase utiliza **Server-Sent Events (SSE)** para ir mostrando la respuesta a medida que el LLM genera cada palabra.

### 3.4 Historial Multiturno y Contextual
El asistente recuerda las preguntas previas dentro de la misma sesión (persistidas en `localStorage` bajo `studentbase_copilot_chat` y enviando los últimos 6 mensajes al backend), permitiendo conversaciones fluidas y repreguntas (ej: *"¿Y cuál es su asistencia?"*, *"¿Qué nivel socioeconómico tienen ellos?"*). Además, permite exportar la conversación completa a Markdown (`.md`) desde el botón `📥`.

### 3.5 Citas y Navegación Directa (Sources)
Debajo de cada respuesta generada, el sistema lista las fuentes consultadas. Al hacer clic en el badge de cualquier estudiante (ej: `👤 González, Ana (92% riesgo)`), la aplicación web **selecciona y abre automáticamente la ficha técnica de ese alumno** en la vista principal.

---

## 4. Ejemplos de Preguntas que Puedes Hacerle al Copilot

### 📊 1. Consultas Estadísticas y Métricas Globales
- *"¿Cuántos estudiantes tenemos registrados en total?"*
- *"¿Cuál es el promedio general de asistencia de la institución?"*
- *"¿Cuál es la asignatura con peor rendimiento promedio?"*
- *"¿Cómo se distribuyen los estudiantes en los distintos tramos socioeconómicos?"*

### ⚠️ 2. Detección y Análisis de Riesgo Académico
- *"¿Quiénes son los 5 estudiantes con mayor probabilidad de deserción?"*
- *"¿Cuántos estudiantes se encuentran en riesgo crítico (superior al 70%)?"*
- *"¿Qué factores comunes presentan los alumnos con alto riesgo?"*
- *"¿Hay estudiantes con buena asistencia pero notas reprobadas en programación?"*

### 🔍 3. Consultas Específicas por Alumno
- *"Dime el perfil y situación académica de Camila Santander."*
- *"¿Por qué el estudiante 18231671-6 tiene un riesgo del 78%?"*
- *"¿Qué asignaturas tiene en riesgo el alumno Leandro Albornoz?"*

### 💡 4. Recomendaciones e Intervención Temprana
- *"¿Qué medidas de apoyo sugieres para los estudiantes vulnerables del tramo E con baja asistencia?"*
- *"¿A qué alumnos deberíamos citar a tutorías de refuerzo en Matemáticas esta semana?"*

---

## 5. Arquitectura del Flujo de Datos

```mermaid
sequenceDiagram
    autonumber
    actor Usuario as Docente / Usuario
    participant UI as ChatDrawer (React)
    participant API as Backend (FastAPI)
    participant PG as PostgreSQL (pgvector)
    participant LLM as Ollama (Mistral / Llama)

    Usuario->>UI: Escribe pregunta y presiona Enter
    UI->>UI: Renderiza burbuja de mensaje de usuario
    UI->>API: POST /rag/stream { question, history, model }
    
    rect rgb(240, 248, 255)
        note over API,PG: Fase de Recuperación (Retrieval)
        API->>API: Detecta intención (SQL vs. Vectorial)
        alt Pregunta Cuantitativa / Agregada
            API->>PG: Consulta SQL directa (COUNT, AVG, ORDER BY)
        else Pregunta Semántica / Descriptiva
            API->>LLM: Genera embedding de la pregunta (nomic-embed-text)
            API->>PG: Búsqueda HNSW por distancia coseno en student_embeddings
        end
        PG-->>API: Registros de estudiantes más relevantes
    end

    rect rgb(245, 255, 245)
        note over API,LLM: Fase de Generación (Generation & Streaming)
        API->>LLM: Envía Prompt con Contexto + Historial
        API-->>UI: Evento SSE 'sources' { sources, model_used }
        loop Por cada token generado
            LLM-->>API: Chunk de texto
            API-->>UI: Evento SSE 'token' { token }
            UI->>UI: Renderiza palabra en pantalla
        end
        API-->>UI: Evento SSE 'done' { done: true }
    end
```

---

## 6. Resolución de Problemas Comunes

| Síntoma | Causa Probable | Solución |
|---|---|---|
| **Punto rojo: Ollama Offline** | El servicio de Ollama no está corriendo. | Abre una terminal y ejecuta `ollama serve` (o inicia la aplicación Ollama en Windows). |
| **Error: Modelo no encontrado** | No se ha descargado el modelo LLM configurado. | Ejecuta en terminal: `ollama pull nomic-embed-text` y `ollama pull mistral-nemo`. |
| **0 embeddings cacheados** | No se ha ejecutado la indexación vectorial inicial. | Haz clic en el botón **"🔄 Sync"** dentro del panel del Copilot y espera la confirmación. |
| **El asistente no cita alumnos** | La pregunta fue general o teórica. | Formula preguntas específicas sobre la población estudiantil o su rendimiento. |
