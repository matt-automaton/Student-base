# 🎓 StudentBase — Sistema Inteligente de Retención Estudiantil con Machine Learning y RAG

> **Proyecto de Título · Ingeniería en Informática · DUOC UC**  
> **Plataforma Integral de Alerta Temprana, Analítica Predictiva y Asistencia Académica Basada en Inteligencia Artificial**

[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11-blue?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.x-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19.x-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![Vite](https://img.shields.io/badge/Vite-7.x-646CFF?logo=vite&logoColor=white)](https://vitejs.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15%20%2B%20pgvector-336791?logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Ollama](https://img.shields.io/badge/Ollama-Local%20LLM%20%26%20RAG-black?logo=ollama&logoColor=white)](https://ollama.com)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://www.docker.com)

> 🎓 **Documentos Oficiales de Titulación (Duoc UC):**  
> - 📄 **[Memoria de Título Completa (Informe Técnico Formal)](docs/memoria_titulo.md)**: Documento de 9 capítulos con fundamentación teórica, requerimientos MoSCoW/ISO 25010, arquitectura C4, pruebas y análisis económico.
> - 🛡️ **[Guía de Defensa ante la Comisión Evaluadora](docs/guia_defensa_comision.md)**: Estructura del pitch de 20 minutos, guión paso a paso de Live Demo y banco de preguntas difíciles con respuestas fundamentadas.

---

## 📑 Tabla de Contenidos

1. [Resumen Ejecutivo del Proyecto](#-1-resumen-ejecutivo-del-proyecto)
2. [Problema que Resuelve](#-2-problema-que-resuelve)
3. [Arquitectura General del Sistema](#-3-arquitectura-general-del-sistema)
4. [Módulos del Repositorio](#-4-módulos-del-repositorio)
5. [Guía de Instalación y Puesta en Marcha](#-5-guía-de-instalación-y-puesta-en-marcha)
   - [5.1 Prerrequisitos](#51-prerrequisitos)
   - [5.2 Paso 1: Levantar la Base de Datos (Docker)](#paso-1-levantar-la-base-de-datos-con-docker)
   - [5.3 Paso 2: Iniciar el Backend (FastAPI + Python)](#paso-2-configurar-y-levantar-el-backend-fastapi)
   - [5.4 Paso 3: Iniciar el Frontend (React 19 + Vite)](#paso-3-levantar-el-frontend-react--vite)
   - [5.5 Paso 4: Configurar el Copilot IA (Ollama Local)](#paso-4-configurar-el-copilot-ia-ollama-local)
6. [Funcionalidades Principales](#-6-funcionalidades-principales)
7. [Inteligencia Artificial y Machine Learning](#-7-inteligencia-artificial-y-machine-learning)
   - [7.1 Modelo Predictivo de Riesgo (Random Forest)](#71-modelo-predictivo-de-riesgo-random-forest)
   - [7.2 Explicabilidad de Decisiones (Explainable AI - XAI)](#72-explicabilidad-de-decisiones-explainable-ai---xai)
   - [7.3 Motor RAG Híbrido con Streaming (SSE)](#73-motor-rag-híbrido-con-streaming-sse)
8. [Despliegue Híbrido e Infraestructura](#-8-despliegue-híbrido-e-infraestructura)
9. [Mapa de Documentación Técnica](#-9-mapa-de-documentación-técnica)

---

## 📌 1. Resumen Ejecutivo del Proyecto

**StudentBase** es una solución tecnológica diseñada para instituciones de educación superior que permite **detectar de forma precoz a estudiantes en riesgo de deserción académica**, intervenir oportunamente y optimizar la toma de decisiones institucionales mediante analítica de datos e inteligencia artificial generativa local.

El sistema fusiona tres disciplinas de vanguardia:
- **Analítica de Negocio y Dashboards:** Visualización agregada y en tiempo real de indicadores clave de rendimiento (KPIs) calculados directamente a nivel de base de datos.
- **Machine Learning Supervisado:** Clasificador Random Forest entrenado para evaluar variables académicas, conductuales y socioeconómicas, complementado con explicabilidad (XAI).
- **Recuperación Aumentada por Generación (RAG) 100% Local:** Asistente conversacional con enrutamiento híbrido (consultas SQL + similitud semántica de vectores de 768 dimensiones en `pgvector`) que no envía datos privados a nubes externas.

---

## 🎯 2. Problema que Resuelve

La deserción en la educación superior ocurre habitualmente en los primeros dos años de carrera y responde a una combinación multifactorial:
- Rendimiento crítico en asignaturas troncales (Matemáticas, Programación).
- Inasistencia progresiva a clases presenciales.
- Factores de vulnerabilidad socioeconómica y brechas en puntajes de ingreso.

**StudentBase** aborda este desafío sustituyendo las revisiones manuales tardías (al final de semestre) por un **sistema de alerta temprana continuo**, que entrega a coordinadores y docentes visibilidad preventiva para focalizar tutorías, apoyo financiero y acompañamiento pedagógico antes de que el estudiante abandone la carrera.

---

## 🏗️ 3. Arquitectura General del Sistema

![Diagrama de Arquitectura del Sistema](backend/img/architecture_diagram.png)

El proyecto opera bajo un modelo de capas desacopladas que garantiza alta escalabilidad, seguridad y modularidad:

<details open>
<summary>📐 Ver definición en diagrama Mermaid</summary>

```mermaid
flowchart TB
    subgraph CLIENT["🖥️ Capa de Presentación (Frontend)"]
        direction TB
        UI["React 19 + Vite (Vanilla CSS Tokens)"]
        DASH["Dashboard Analítico (KPIs SQL)"]
        LIST["Lista Virtualizada (Lazy Scrolling)"]
        DETAIL["Ficha de Estudiante (XAI + StatBar)"]
        MODAL["Modal CRUD (Crear/Editar Alumno)"]
        CHAT["ChatDrawer Copilot IA (Streaming SSE)"]
        UI --> DASH
        UI --> LIST
        UI --> DETAIL
        UI --> MODAL
        UI --> CHAT
    end

    subgraph API_GW["⚙️ Capa de Aplicación (Backend FastAPI)"]
        direction TB
        FASTAPI["FastAPI REST & SSE Server (:8000)"]
        ROUTER["Endpoints: /students, /dashboard-stats, /rag/..."]
        RF_MODEL["Modelo Random Forest (student_risk_model.pkl)"]
        XAI_MOD["Módulo de Explicabilidad (calculate_risk_factors)"]
        BG_TASKS["Tareas en Segundo Plano (BackgroundTasks)"]
        RAG_CORE["Motor RAG Híbrido (rag_service.py)"]
        
        FASTAPI --> ROUTER
        ROUTER <--> RF_MODEL
        ROUTER <--> XAI_MOD
        ROUTER --> BG_TASKS
        ROUTER <--> RAG_CORE
    end

    subgraph DATA["🗄️ Capa de Persistencia (PostgreSQL 15 + pgvector :5433)"]
        direction TB
        T_STUDENTS[("students (Alumnos y promedios)")]
        T_HIST[("academic_history (Notas por semestre)")]
        T_LOGS[("daily_activity_logs (LMS y WiFi)")]
        T_VEC[("student_embeddings (Vectores 768-dim + Índice HNSW)")]
    end

    subgraph LLM_SRV["🤖 Capa de Inteligencia Local (Ollama Server :11434)"]
        direction TB
        EMBED_MDL["nomic-embed-text (Generador de Embeddings)"]
        CHAT_MDL["Mistral-Nemo / Llama-3.1 (Modelo Generativo)"]
    end

    CLIENT -- "HTTP REST / SSE Stream" --> FASTAPI
    FASTAPI <--> DATA
    BG_TASKS -.->|Vectorización asíncrona| EMBED_MDL
    BG_TASKS -.->|Almacenar vector| T_VEC
    RAG_CORE <--> DATA
    RAG_CORE <--> LLM_SRV
```

</details>

---

## 📦 4. Módulos del Repositorio

| Módulo | Directorio | Tecnología | Descripción |
|---|---|---|---|
| **Backend API** | [`backend/`](backend/) | FastAPI · SQLAlchemy · Python 3.11 | API REST asíncrona, motor de inferencia ML, tareas en segundo plano y servicio RAG. |
| **Frontend Web** | [`student-base-web/`](student-base-web/) | React 19 · Vite · Vanilla CSS | Interfaz interactiva para coordinadores, con Dashboard analítico, ficha con XAI y Copilot lateral. |
| **Infraestructura** | [`docker-compose.yml`](docker-compose.yml) | Docker · pgvector | Contenedor de PostgreSQL 15 con soporte nativo de extensiones vectoriales. |
| **Despliegue e IaC** | [`terraform/`](terraform/) · [`docs/`](docs/) | Terraform · Azure SWA · Cloudflare | Aprovisionamiento como código para despliegue híbrido Cloud/On-Premise. |

---

## 🚀 5. Guía de Instalación y Puesta en Marcha

Sigue estos pasos ordenados para levantar el entorno completo de desarrollo en tu equipo:

### 5.1 Prerrequisitos
- **Python:** Versión 3.10 o superior (recomendado 3.11).
- **Node.js:** Versión 18.x o superior con **npm 9+**.
- **Docker Desktop:** Instalado y en ejecución.
- **Ollama:** Descargado e instalado desde [ollama.com](https://ollama.com).

---

### Paso 1: Levantar la Base de Datos con Docker

Abre una terminal en la raíz del repositorio y ejecuta:

```bash
docker-compose up -d
```

> **Verificación:** Se iniciará el contenedor `studentbase` con PostgreSQL 15 y `pgvector` en el puerto **`5433`**.

---

### Paso 2: Configurar y Levantar el Backend (FastAPI)

1. Ingresa a la carpeta `backend` y activa el entorno virtual de Python:

   **En Windows (PowerShell):**
   ```powershell
   cd backend
   # Si no tienes el venv creado:
   python -m venv .venv
   ..\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   **En Windows (CMD - Símbolo del Sistema):**
   ```cmd
   cd backend
   ..\.venv\Scripts\activate.bat
   pip install -r requirements.txt
   ```

   **En Linux / macOS:**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Cargar los datos iniciales en la base de datos** (ejecutar la primera vez):
   ```bash
   python cargar_datos.py
   ```
   *Este script crea las tablas, importa más de 1.000 estudiantes y calcula las estadísticas iniciales.*

3. **Iniciar el servidor backend:**
   ```bash
   uvicorn main:app --reload --port 8000
   ```

> **Acceso Backend:**
> - API Base: `http://127.0.0.1:8000`
> - Documentación interactiva (Swagger UI): `http://127.0.0.1:8000/docs`

---

### Paso 3: Levantar el Frontend (React + Vite)

Abre una **segunda terminal** en la raíz del proyecto:

```bash
cd student-base-web
npm install
npm run dev
```

> **Acceso Frontend:** Abre tu navegador en **`http://localhost:5173`**.

---

### Paso 4: Configurar el Copilot IA (Ollama Local)

Para habilitar las funciones del asistente conversacional con RAG:

1. Asegúrate de que el servicio de Ollama esté corriendo en segundo plano (puerto `11434`).
2. Abre una **tercera terminal** y descarga los modelos requeridos:
   ```bash
   # Modelo de representación vectorial (Embeddings)
   ollama pull nomic-embed-text

   # Modelo generativo de lenguaje (LLM recomendado)
   ollama pull mistral-nemo
   ```
3. En la interfaz web, presiona el botón **"🤖 Copilot IA (RAG)"** y haz clic en **"🔄 Sync"** para generar los vectores semánticos iniciales.

---

## ✨ 6. Funcionalidades Principales

### 📊 1. Dashboard Analítico Institucional
- **Métricas Agregadas en Tiempo Real:** Total de matrícula, tasa de riesgo promedio institucional, asistencia global media y puntaje de admisión promedio.
- **Distribución de Riesgo:** Segmentación en cuatro niveles (Crítico `≥70%`, Alto `40-69%`, Medio `15-39%`, Bajo `<15%`).
- **Correlación Asistencia vs. Riesgo:** Comparación visual directa de la tasa de asistencia presencial según la gravedad del riesgo de deserción.
- **Rendimiento por Materia:** Análisis comparativo de promedios en Matemáticas, Programación, Base de Datos e Inglés.

### 👤 2. Ficha de Alumno con Explainable AI (XAI)
- **Perfil Académico y Socioeconómico:** Calificaciones históricas, porcentaje de asistencia, nivel socioeconómico (A–E) y puntaje de admisión.
- **Explicabilidad Transparente:** Muestra exactamente qué factores dispararon el riesgo del alumno (ej: *"Asistencia crítica (42%)"*, *"Reprobación en Matemáticas (32 pts)"*, *"Vulnerabilidad socioeconómica (Tramo E)"*).
- **Semáforo Visual de Alerta:** Identificación visual mediante colores de alerta intuitivos.

### ✍️ 3. Gestión Completa de Alumnos (CRUD)
- Formulario modal accesible para matricular nuevos estudiantes, editar notas o actualizar datos personales.
- Al guardar o actualizar, el sistema recalcula el riesgo de deserción automáticamente y programa la actualización de sus vectores RAG en segundo plano sin congelar la interfaz.

### 📁 4. Carga Masiva desde Excel (.xlsx)
- Importación en bloque de cientos de estudiantes desde planillas Excel estándar.
- Detección de duplicados, cálculo de riesgo y vectorización en segundo plano mediante `BackgroundTasks`.

### 🤖 5. Copilot IA Conversacional (RAG)
- **Streaming en Tiempo Real (SSE):** Las respuestas se muestran palabra por palabra a medida que el LLM genera el texto.
- **Selector Dinámico de Modelos:** Permite alternar entre modelos instalados en Ollama y descargar el anterior de la memoria RAM/VRAM con un clic (`/rag/unload-model`).
- **Citas Directas:** Cada respuesta incluye las referencias a los estudiantes consultados; al hacer clic sobre una fuente, la interfaz navega directamente a la ficha técnica del alumno.

### 🌓 6. Modo Oscuro / Claro
- Alternancia de tema visual mediante un botón dedicado en el encabezado, con persistencia automática de la preferencia en `localStorage`.

---

## 🧠 7. Inteligencia Artificial y Machine Learning

### 7.1 Modelo Predictivo de Riesgo (Random Forest)
El sistema utiliza un algoritmo de ensamble **Random Forest Classifier** (`backend/train_ml.py`), entrenado sobre registros académicos históricos con hiperparámetros balanceados:

```python
RandomForestClassifier(
    n_estimators=200,
    max_depth=10,
    class_weight='balanced',
    min_samples_leaf=5,
    random_state=42
)
```

**Variables de Entrada (7 Features Numéricas):**
1. `socio_numeric`: Nivel socioeconómico convertido a escala ordinal (1=E hasta 5=A).
2. `entry_score`: Puntaje de ingreso a la educación superior (0 a 850 pts).
3. `math_score`: Promedio en Matemáticas (0 a 100).
4. `prog_score`: Promedio en Programación (0 a 100).
5. `db_score`: Promedio en Base de Datos (0 a 100).
6. `eng_score`: Promedio en Inglés (0 a 100).
7. `attendance`: Porcentaje de asistencia general (0 a 100%).

### 7.2 Explicabilidad de Decisiones (Explainable AI - XAI)
La función `calculate_risk_factors()` desglosa la predicción del modelo en observaciones transparentes para el docente, evitando el sesgo de "caja negra" y facilitando planes de intervención individualizados.

### 7.3 Motor RAG Híbrido con Streaming (SSE)
Combina dos estrategias de recuperación:
- **Consultas Estructuradas / Numéricas:** Enrutamiento directo a funciones de agregación SQL (`COUNT`, `AVG`, `GROUP BY`) para consultas estadísticas, eliminando cualquier margen de alucinación numérica.
- **Consultas Cualitativas / Semánticas:** Búsqueda por distancia coseno de vectores de 768 dimensiones en `pgvector` indexados mediante **HNSW (Hierarchical Navigable Small World)** para máxima velocidad.
- **Inferencia en Streaming:** Transmisión de tokens mediante Server-Sent Events hacia el cliente React.

---

## 🌐 8. Despliegue Híbrido e Infraestructura

Para combinar el poder de la nube con la privacidad de los datos locales:
- **Frontend Cloud:** Alojado en **Azure Static Web Apps** con CDN global y SSL gratuito, desplegado automáticamente mediante **GitHub Actions**.
- **Backend On-Premise:** Servidor local seguro que ejecuta FastAPI, PostgreSQL `pgvector` y Ollama.
- **Conectividad Segura:** Enlace HTTPS gestionado a través de **Cloudflare Tunnels** (`cloudflared`), permitiendo conectar el frontend de Azure con el backend on-premise sin abrir puertos en el router.
- **IaC:** Aprovisionamiento automático de la infraestructura en Azure con **Terraform** (`terraform/main.tf`).

> 📖 Consulta la [Guía Completa de Despliegue Híbrido](docs/despliegue_hibrido.md) para conocer el paso a paso.

---

## 📚 9. Mapa de Documentación Técnica

Para profundizar en cualquiera de las capas del sistema, consulta los documentos especializados:

| Documento | Ubicación | Contenido Principal |
|---|---|---|
| 🎓 **Memoria de Título (Informe Académico)** | [`docs/memoria_titulo.md`](docs/memoria_titulo.md) | **Documento maestro formal (Capítulos 1 al 9)**: Problemática nacional, marco teórico, requerimientos MoSCoW/ISO 25010, arquitectura C4, pruebas y análisis de costos. |
| 🛡️ **Guía de Defensa ante la Comisión** | [`docs/guia_defensa_comision.md`](docs/guia_defensa_comision.md) | **Estrategia para la defensa**: Pitch de 20 min, guión de Live Demo a prueba de fallos y banco de 8 preguntas complejas de la comisión con respuestas técnicas. |
| **API REST Reference** | [`backend/docs/api_reference.md`](backend/docs/api_reference.md) | Especificación exhaustiva de endpoints, query params, schemas JSON y códigos de estado. |
| **Base de Datos & pgvector** | [`backend/docs/base_de_datos.md`](backend/docs/base_de_datos.md) | Esquema relacional, DDL de tablas, índices HNSW y configuración Docker. |
| **Modelo de Machine Learning** | [`backend/docs/modelo_ml.md`](backend/docs/modelo_ml.md) | Pipeline de entrenamiento, target scoring, balanceo de clases y métricas de evaluación. |
| **Sistema RAG Copilot** | [`backend/docs/rag_sistema.md`](backend/docs/rag_sistema.md) | Arquitectura RAG, enrutamiento híbrido, generación de embeddings y streaming SSE. |
| **Componentes y Hooks Frontend** | [`student-base-web/docs/componentes.md`](student-base-web/docs/componentes.md) | Jerarquía de componentes React, props, estados, custom hooks y optimizaciones. |
| **Manual de Usuario Copilot** | [`student-base-web/docs/copilot_ia.md`](student-base-web/docs/copilot_ia.md) | Guía interactiva, tipos de preguntas, selector de modelos y solución de problemas. |
| **Despliegue Híbrido** | [`docs/despliegue_hibrido.md`](docs/despliegue_hibrido.md) | Configuración de Cloudflare Tunnels, Azure Static Web Apps, Terraform y CI/CD. |

---

## 👨‍💻 Contexto Académico

- **Institución:** DUOC UC
- **Carrera:** Ingeniería en Informática
- **Propósito:** Proyecto de Título
- **Objetivo:** Demostrar la aplicación práctica y rigurosa de Ingeniería de Software, Machine Learning, RAG Local y Arquitecturas Híbridas para solucionar un problema real de impacto social y educativo.
