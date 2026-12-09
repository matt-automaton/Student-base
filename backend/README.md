# ⚙️ StudentBase — Backend API

> **API REST del Sistema de Retención Estudiantil con Machine Learning y RAG**  
> **Proyecto de Título · Ingeniería en Informática · DUOC UC**

---

## 1. Descripción General

El backend de **StudentBase** es el núcleo de cómputo del sistema de retención académica. Construido sobre **FastAPI** y **Python 3.10+**, integra tres componentes principales:

1. 🚀 **API REST de Alta Eficiencia:** Gestión integral (CRUD) de estudiantes, historiales académicos y analítica institucional con agregaciones directas en SQL.
2. 🌲 **Motor de Machine Learning con Explainable AI (XAI):** Modelo de clasificación basado en **Random Forest** que predice la probabilidad de deserción (0.0 a 1.0) y genera una explicación en lenguaje natural de los factores críticos que motivaron dicha predicción.
3. 🤖 **Servicio RAG con Streaming en Tiempo Real:** Asistente conversacional inteligente que combina recuperación semántica con vectores de 768 dimensiones en PostgreSQL (`pgvector`), enrutamiento híbrido de consultas y streaming token por token hacia el frontend mediante Server-Sent Events (SSE).

---

## 2. Diagrama de Arquitectura del Sistema

![Diagrama de Arquitectura del Sistema](img/architecture_diagram.png)

<details open>
<summary>📐 Ver definición en diagrama Mermaid</summary>

```mermaid
flowchart LR
    subgraph FE["🖥️ Frontend: student-base-web<br/>(React 19 + Vite)"]
        direction TB
        App["App.jsx (Layout & Theme)"]
        Dash["Dashboard.jsx (KPIs SQL)"]
        Detail["StudentDetail.jsx (Ficha + XAI)"]
        Chat["ChatDrawer.jsx (Streaming SSE)"]
        App --> Dash
        App --> Detail
        App --> Chat
    end

    subgraph BE["⚙️ Backend: FastAPI Server<br/>(Puerto 8000)"]
        direction TB
        API["FastAPI Endpoints"]
        ML["Random Forest Classifier<br/>(student_risk_model.pkl)"]
        XAI["Módulo de Explicabilidad<br/>(calculate_risk_factors)"]
        BG["Tareas en Segundo Plano<br/>(BackgroundTasks)"]
        RAG["Servicio RAG Híbrido<br/>(rag_service.py)"]
        ORM["SQLAlchemy ORM"]
        
        API <--> ML
        API <--> XAI
        API --> BG
        API <--> ORM
        API <--> RAG
    end

    subgraph DB["🗄️ PostgreSQL 15 + pgvector<br/>(Docker :5433)"]
        T1[(students)]
        T2[(academic_history)]
        T3[(daily_activity_logs)]
        T4[(student_embeddings<br/>Índice HNSW)]
    end

    subgraph OLLAMA["🤖 Servidor Ollama Local<br/>(Puerto 11434)"]
        EMB["nomic-embed-text<br/>(768 dimensions)"]
        LLM["Modelos Generativos<br/>(Mistral-Nemo / Llama-3.1)"]
    end

    FE -- "HTTP REST / SSE" --> API
    ORM <--> DB
    BG -.->|Vectorización asíncrona| EMB
    BG -.->|Persistencia| T4
    RAG <--> DB
    RAG <--> OLLAMA
```
</details>

---

## 3. Stack Tecnológico

| Componente | Tecnología | Rol en el Sistema |
|---|---|---|
| **Lenguaje** | Python 3.10+ / 3.11 | Lenguaje base del servidor y pipeline de datos. |
| **Framework Web** | FastAPI 0.x | Enrutamiento REST asíncrono, validación automática y documentación interactiva OpenAPI. |
| **Servidor ASGI** | Uvicorn | Servidor web asíncrono de alto rendimiento. |
| **ORM** | SQLAlchemy | Mapeo objeto-relacional y consultas optimizadas a la base de datos. |
| **Base de Datos** | PostgreSQL 15 + pgvector | Almacenamiento relacional de estudiantes y almacenamiento vectorial con índice HNSW. |
| **Machine Learning** | scikit-learn + Joblib | Entrenamiento y serialización del modelo Random Forest Classifier. |
| **Modelos de IA / RAG** | Ollama Local | Inferencia de lenguaje natural (`mistral-nemo`) y generación de embeddings (`nomic-embed-text`). |
| **Procesamiento de Datos** | Pandas + OpenPyXL | Lectura y transformación de planillas Excel en la carga masiva. |
| **Contenerización** | Docker + Docker Compose | Despliegue reproducible de la base de datos PostgreSQL con extensión vectorial. |

---

## 4. Estructura del Código

```
backend/
├── main.py                 # Aplicación FastAPI: definición de endpoints, CORS y BackgroundTasks
├── models.py               # Modelos SQLAlchemy: tablas students, academic_history, student_embeddings
├── schemas.py              # Esquemas Pydantic: validación de request y response bodies
├── database.py             # Configuración del motor PostgreSQL y SessionLocal
├── rag_service.py          # Servicio de IA RAG: embeddings, enrutamiento híbrido y streaming SSE
├── train_ml.py             # Script de entrenamiento y evaluación del modelo Random Forest
├── cargar_datos.py         # Script de inicialización y migración inicial de datos desde CSVs
├── generar_datos.py        # Generador de datos académicos sintéticos (Faker)
├── grades_sync.py          # Sincronizador de calificaciones históricas
├── requirements.txt        # Dependencias de Python
├── student_risk_model.pkl  # Modelo Random Forest serializado y listo para inferencia
├── test_main.py            # Suite de pruebas unitarias y de integración
├── Dockerfile              # Empaquetado del backend para entornos de producción
├── docs/                   # Documentación técnica detallada
│   ├── api_reference.md    # Especificación exhaustiva de endpoints y schemas
│   ├── base_de_datos.md    # Esquema relacional y configuración de pgvector
│   ├── modelo_ml.md        # Pipeline de Machine Learning y features
│   └── rag_sistema.md      # Arquitectura del Copilot IA y RAG híbrido
└── img/                    # Diagramas y recursos visuales
```

---

## 5. Instalación y Puesta en Marcha

### Prerrequisitos
- Python 3.10 o superior (recomendado Python 3.11).
- Docker Desktop instalado y corriendo.
- Ollama instalado localmente ([ollama.com](https://ollama.com)).

### Paso 1: Levantar la Base de Datos con Docker

Desde la raíz del repositorio:
```bash
docker-compose up -d
```
> Esto inicia PostgreSQL 15 con la extensión `pgvector` preinstalada en el puerto local **`5433`**.

### Paso 2: Configurar el Entorno Virtual de Python

#### En Windows (PowerShell):
```powershell
cd backend
python -m venv .venv
..\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

#### En Windows (Símbolo del Sistema / CMD):
```cmd
cd backend
..\.venv\Scripts\activate.bat
pip install -r requirements.txt
```

#### En Linux / macOS:
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Paso 3: Cargar los Datos Iniciales

Ejecuta el script de carga para crear las tablas en PostgreSQL, poblar más de 1.000 estudiantes con su historial académico y calcular sus promedios iniciales:
```bash
python cargar_datos.py
```

### Paso 4: Descargar los Modelos en Ollama

En una terminal independiente, asegúrate de contar con los modelos requeridos:
```bash
ollama pull nomic-embed-text
ollama pull mistral-nemo
```

### Paso 5: Iniciar el Servidor de Desarrollo

```bash
uvicorn main:app --reload --port 8000
```

- **API Base:** `http://127.0.0.1:8000`
- **Documentación Swagger UI:** `http://127.0.0.1:8000/docs`
- **Documentación ReDoc:** `http://127.0.0.1:8000/redoc`

---

## 6. Endpoints Principales

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Health check del sistema y confirmación operativa. |
| `GET` | `/students` | Lista paginada y filtrable de estudiantes con riesgo y factores XAI. |
| `GET` | `/students/{student_id}` | Obtiene la ficha de un estudiante recalculando su riesgo en tiempo real. |
| `POST` | `/students` | Registra un nuevo alumno y encola la generación de su vector RAG. |
| `PUT` | `/students/{student_id}` | Actualiza notas o datos y sincroniza embeddings en segundo plano. |
| `DELETE` | `/students/{student_id}` | Elimina el registro del alumno de la base de datos. |
| `GET` | `/admin/dashboard-stats` | KPIs y distribuciones consolidadas directamente mediante agregaciones SQL. |
| `GET` | `/risk-map` | Coordenadas para el gráfico de correlación de riesgo y permanencia en campus. |
| `POST` | `/admin/recalculate-risks` | Recalcula el riesgo de toda la base con el modelo Random Forest. |
| `POST` | `/upload-students` | Carga masiva de estudiantes desde planilla Excel (.xlsx). |
| `GET` | `/rag/status` | Estado del servicio Ollama y conteo de vectores en PostgreSQL. |
| `POST` | `/rag/sync` | Vectoriza a los estudiantes pendientes en segundo plano. |
| `POST` | `/rag/query` | Consulta síncrona al Copilot IA con recuperación contextual. |
| `POST` | `/rag/stream` | **Streaming SSE en tiempo real** de la respuesta del Copilot IA. |
| `POST` | `/rag/unload-model` | Descarga el modelo LLM de la memoria RAM/VRAM para optimizar recursos. |

---

## 7. Modelo de Machine Learning y Explicabilidad (XAI)

### Pipeline del Modelo (`train_ml.py`)
- **Algoritmo:** `RandomForestClassifier(n_estimators=300, max_depth=12, class_weight={0: 1.0, 1: 1.5}, min_samples_split=4, min_samples_leaf=2)`.
- **Variables Predictoras (7 Features):**
  1. `socio_numeric`: Nivel socioeconómico convertido a escala numérica (A=5, B=4, C=3, D=2, E=1).
  2. `entry_score`: Puntaje de ingreso a la educación superior (PSU/PAES).
  3. `math_score`: Calificación promedio en Matemáticas (0 a 100).
  4. `prog_score`: Calificación promedio en Programación (0 a 100).
  5. `db_score`: Calificación promedio en Base de Datos (0 a 100).
  6. `eng_score`: Calificación promedio en Inglés (0 a 100).
  7. `attendance`: Porcentaje de asistencia presencial a clases (0 a 100%).

### Módulo de Explicabilidad (XAI)
Para evitar el problema de la "caja negra" ante directivos y docentes, la función `calculate_risk_factors()` analiza las reglas determinantes del caso y retorna una lista de factores específicos que justifican el riesgo:
- *"Asistencia crítica (42%)"*
- *"Reprobación en Matemáticas (32 pts)"*
- *"Vulnerabilidad socioeconómica (Tramo E)"*
- *"Puntaje de admisión bajo (460 pts)"*

---

## 8. Pruebas Automatizadas

El proyecto cuenta con una suite de pruebas en `test_main.py` para validar la inicialización de la API, las reglas de riesgo de onboarding, la lógica de explicabilidad XAI y la robustez del modelo predictivo.

Para ejecutarlas:
```bash
pytest
```
o mediante Python directamente:
```bash
python -m unittest test_main.py
```

---

## 9. Enlaces de Interés

- 🎓 [Memoria Formal de Título (Informe Académico Duoc UC)](../docs/memoria_titulo.md)
- 🛡️ [Guía de Defensa ante la Comisión Evaluadora](../docs/guia_defensa_comision.md)
- 📖 [Referencia Completa de Endpoints REST](docs/api_reference.md)
- 🗄️ [Documentación del Esquema de Base de Datos y pgvector](docs/base_de_datos.md)
- 🌲 [Documentación del Modelo de Machine Learning](docs/modelo_ml.md)
- 🧠 [Documentación Técnica del Sistema RAG](docs/rag_sistema.md)
- 🌐 [Guía de Despliegue Híbrido (Cloudflare + Azure)](../docs/despliegue_hibrido.md)
