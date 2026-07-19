# 🎓 StudentBase — Sistema de Retención Estudiantil con IA

**Proyecto de Título · Ingeniería en Informática · DUOC UC**

---

## Resumen del Proyecto

**StudentBase** es un sistema de información académico diseñado para apoyar la toma de decisiones en materia de retención estudiantil. Combina tecnologías de inteligencia artificial y recuperación de información para:

1. **Predecir el riesgo de deserción** de cada estudiante mediante un modelo de Machine Learning (Random Forest)
2. **Centralizar el perfil académico** de los alumnos (notas, asistencia, nivel socioeconómico, historial)
3. **Proveer un Copilot IA** que permite consultar la base estudiantil en lenguaje natural usando RAG (*Retrieval-Augmented Generation*)

---

## Arquitectura General

```
┌─────────────────┐     HTTP/REST      ┌─────────────────────┐
│  student-base-  │ ←────────────────→ │   Backend FastAPI   │
│      web        │                    │   (Python 3.10+)    │
│  React 19+Vite  │                    ├─────────────────────┤
└─────────────────┘                    │  Random Forest ML   │
                                       │  RAG Service        │
                                       │  SQLAlchemy ORM     │
                                       └──────────┬──────────┘
                                                  │
                              ┌───────────────────┼────────────────────┐
                              │                   │                    │
                    ┌─────────▼──────┐  ┌─────────▼──────┐  ┌────────▼───────┐
                    │  PostgreSQL 15 │  │   Ollama LLM   │  │  student_risk_ │
                    │  + pgvector   │  │  (local GPU/CPU)│  │  model.pkl     │
                    └───────────────┘  └────────────────┘  └────────────────┘
```

---

## Módulos del Proyecto

| Módulo | Tecnología | Documentación |
|---|---|---|
| `backend/` | FastAPI + Python | [README del backend](backend/README.md) |
| `student-base-web/` | React 19 + Vite | [README del frontend](student-base-web/README.md) |

---

## Inicio Rápido

### 1. Levantar la base de datos

```bash
docker-compose up -d
```

### 2. Iniciar el Backend

```bash
cd backend
pip install -r requirements.txt
python cargar_datos.py   # Solo la primera vez
uvicorn main:app --reload
```

Backend disponible en: `http://127.0.0.1:8000`  
Swagger UI: `http://127.0.0.1:8000/docs`

### 3. Iniciar el Frontend

```bash
cd student-base-web
npm install
npm run dev
```

Frontend disponible en: `http://localhost:5173`

### 4. Activar el Copilot IA (opcional)

```bash
# Instalar Ollama desde https://ollama.com
ollama pull nomic-embed-text
ollama pull mistral-nemo
```

---

## Funcionalidades Principales

- ✅ Listado de estudiantes con indicador de riesgo de deserción
- ✅ Perfil académico detallado por alumno (notas + asistencia)
- ✅ Predicción de riesgo mediante Random Forest (7 features)
- ✅ Carga masiva de alumnos desde archivo Excel (.xlsx)
- ✅ Copilot IA con RAG para consultas en lenguaje natural
- ✅ Búsqueda semántica vectorial con pgvector
- ✅ Scroll infinito y filtrado en tiempo real en el frontend

---

## Tecnologías

**Backend:** Python · FastAPI · SQLAlchemy · PostgreSQL · pgvector · scikit-learn · Ollama  
**Frontend:** React 19 · Vite · Vanilla CSS  
**Infraestructura:** Docker Compose · PostgreSQL 15 pgvector image
