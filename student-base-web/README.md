# 🖥️ StudentBase Web — Frontend

**Interfaz de Usuario del Sistema de Retención Estudiantil**  
Proyecto de Título · Ingeniería en Informática · DUOC UC

---

## Descripción General

**student-base-web** es la interfaz de usuario del sistema StudentBase, construida con **React 19 + Vite**. Permite a los docentes y coordinadores académicos:

- Visualizar el listado completo de estudiantes con sus indicadores de riesgo
- Ver el perfil detallado de cada alumno (notas, asistencia, nivel socioeconómico)
- Importar nuevos alumnos desde archivos Excel
- Interactuar con el **Copilot IA (RAG)** para consultar en lenguaje natural sobre la base estudiantil

---

## Stack Tecnológico

| Tecnología | Versión | Uso |
|---|---|---|
| React | 19.x | Framework de UI |
| Vite | 7.x | Build tool y dev server |
| SWC | 4.x | Compilador rápido (vía @vitejs/plugin-react-swc) |
| Vanilla CSS | — | Estilos personalizados |
| Fetch API | nativa | Comunicación con el backend |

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

## Estructura de Archivos

```
student-base-web/
├── index.html                    # Entry point HTML
├── package.json                  # Dependencias y scripts
├── vite.config.js                # Configuración de Vite
├── src/
│   ├── main.jsx                  # Bootstrap de React (ReactDOM.render)
│   ├── App.jsx                   # Componente raíz: lógica principal y layout
│   ├── App.css                   # Estilos del componente raíz y layout
│   ├── index.css                 # Estilos globales y reset
│   ├── components/
│   │   ├── StudentDetail.jsx     # Tarjeta de detalle de un estudiante
│   │   ├── StudentDetail.css     # Estilos del detalle
│   │   └── StatBar.jsx           # Barra de progreso para estadísticas
│   └── services/
│       └── api.js                # Capa de servicio: llamadas al backend
├── public/                       # Archivos estáticos
├── docs/                         # Documentación técnica detallada
└── img/                          # Diagramas y recursos visuales
```

---

## Instalación y Desarrollo

### Prerrequisitos

- Node.js 18+
- npm 9+
- Backend corriendo en `http://127.0.0.1:8000`

### Instalar Dependencias

```bash
cd student-base-web
npm install
```

### Iniciar Servidor de Desarrollo

```bash
npm run dev
```

La aplicación estará disponible en: `http://localhost:5173`

### Build de Producción

```bash
npm run build
# Los archivos compilados quedan en /dist
```

---

## Componentes Principales

### `App.jsx` — Componente Raíz

Componente principal que orquesta toda la aplicación. Contiene:

- **Estado global:** lista de estudiantes, estudiante seleccionado, término de búsqueda, mensajes del Copilot
- **Lazy rendering:** carga de 50 en 50 estudiantes mediante scroll infinito (`visibleCount`)
- **Filtrado en memoria:** búsqueda por nombre o RUN usando `useMemo`
- **Panel del Copilot:** chat de preguntas y respuestas con el RAG

**Hooks utilizados:**
| Hook | Uso |
|---|---|
| `useState` | Estado del estudiante seleccionado, mensajes del chat, término de búsqueda |
| `useEffect` | Carga inicial de estudiantes y estado del RAG |
| `useMemo` | Filtrado y virtualización de la lista de estudiantes |
| `useCallback` | Handlers de selección y scroll optimizados |
| `useRef` | Referencia al input de archivo oculto |
| `memo` | Evita re-renders de `StudentListItem` y `StudentList` |

---

### `StudentDetail.jsx` — Tarjeta de Detalle

Muestra el perfil completo del estudiante seleccionado:

- **Encabezado:** nombre, email, badge de riesgo con color semafórico
- **Perfil socioeconómico:** nivel (A–E) y puntaje de ingreso
- **Rendimiento académico:** barras verticales (`StatBar`) para Matemáticas, Programación, BBDD, Inglés y Asistencia
- **Observaciones del sistema:** texto de alerta si riesgo > 50%

**Lógica de colores del badge de riesgo:**

| Rango | Color | Etiqueta |
|---|---|---|
| `> 0.6` | 🔴 `#dc3545` | RIESGO CRÍTICO |
| `0.3 – 0.6` | 🟡 `#ffc107` | RIESGO MEDIO |
| `< 0.3` | 🟢 `#28a745` | NORMAL |

---

### `StatBar.jsx` — Barra de Estadística

Componente genérico reutilizable para visualizar métricas como barras de progreso.

**Props:**

| Prop | Tipo | Default | Descripción |
|---|---|---|---|
| `label` | string | — | Etiqueta descriptiva |
| `value` | number | — | Valor actual |
| `max` | number | 100 | Valor máximo |
| `color` | string | `#007bff` | Color de relleno |
| `vertical` | boolean | false | Orientación de la barra |

**Modos:**
- **Horizontal** (lista de estudiantes): barra delgada de 6px de alto
- **Vertical** (detalle del alumno): columna de 150px de alto, rellena de abajo hacia arriba

Incluye transición CSS `height 0.5s ease` para animación suave.

---

## Capa de Servicio (`api.js`)

Centraliza todas las llamadas HTTP al backend:

| Función | Método | Endpoint | Descripción |
|---|---|---|---|
| `getStudents()` | GET | `/students` | Lista todos los estudiantes |
| `uploadStudentsExcel(file)` | POST | `/upload-students` | Carga masiva desde Excel |
| `getRagStatus()` | GET | `/rag/status` | Estado de Ollama y embeddings |
| `syncRagEmbeddings()` | POST | `/rag/sync` | Sincronizar embeddings |
| `queryRag(question)` | POST | `/rag/query` | Consulta al Copilot IA |

**Modo Mock:** El archivo incluye `MOCK_STUDENTS` con datos de prueba y la bandera `USE_MOCK = false` para desarrollo sin backend.

**URL base:** `http://127.0.0.1:8000` (configurable en la constante `API_URL`)

---

## Panel Copilot IA (RAG)

El panel lateral del Copilot se activa con el botón **"🤖 Copilot IA (RAG)"** en la barra lateral.

### Funcionalidades:
1. **Estado en tiempo real:** muestra si Ollama está online, el modelo LLM activo y la cantidad de embeddings cacheados
2. **Sincronización:** botón "🔄 Sync" para regenerar embeddings cuando hay nuevos alumnos
3. **Chat conversacional:** historial de mensajes usuario/asistente con scroll
4. **Fuentes citadas:** cada respuesta incluye badges clickeables de los estudiantes consultados para ir directamente a su perfil

### Flujo de una consulta:
```
1. Usuario escribe pregunta y envía
2. App agrega mensaje al chat (estado local)
3. queryRag(question) → POST /rag/query
4. Backend procesa: detecta intención → recupera contexto → LLM genera respuesta
5. App muestra respuesta + badges de fuentes
6. Click en badge → selecciona ese estudiante en la lista
```

---

## Optimizaciones de Performance

| Técnica | Implementación |
|---|---|
| **Lazy rendering** | Lista virtual con `visibleCount = 50`, carga 50 más al llegar al final |
| **Memoización** | `React.memo` en `StudentListItem` y `StudentList` evita re-renders |
| **Filtrado memoizado** | `useMemo` para `filteredStudents` y `visibleStudents` |
| **Handlers estables** | `useCallback` para `handleSelectStudent` y `handleScroll` |
| **Animación CSS** | Transiciones en `StatBar` para barras de progreso fluidas |

---

## CORS

El frontend corre en `http://localhost:5173`. El backend tiene configurado CORS para permitir peticiones desde esta URL:

```python
# backend/main.py
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
```

---

## Scripts Disponibles

```bash
npm run dev      # Servidor de desarrollo con HMR
npm run build    # Build de producción en /dist
npm run preview  # Preview del build de producción
npm run lint     # Linting con ESLint
```

---

## Autores y Contexto Académico

- **Proyecto:** Sistema de Retención Estudiantil con IA
- **Institución:** DUOC UC
- **Contexto:** Proyecto de Título — Ingeniería en Informática
- **Tecnologías clave:** React 19, Vite 7, RAG Copilot IA integrado
