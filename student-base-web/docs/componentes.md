# Componentes React — Documentación Técnica

## Arquitectura de Componentes

```
App (raíz)
├── Sidebar
│   ├── [Header] Título + Subtítulo
│   ├── [Actions] Botones: Nuevo Alumno, Importar Excel, Copilot IA
│   ├── [Search] Input de búsqueda
│   └── StudentList
│       └── StudentListItem (×N, memoizado)
├── MainContent
│   └── StudentDetail
│       ├── [Header] Nombre + Badge de Riesgo
│       ├── [Col 1] Avatar + Perfil Socioeconómico
│       └── [Col 2] StatBar (×5) + Observaciones
└── CopilotPanel (condicional)
    ├── [Header] Título + Botón cerrar
    ├── [StatusBar] Ollama status + Botón Sync
    ├── [Messages] Chat history
    │   └── ChatMessage (user / assistant, con sources)
    └── [Input] Form de pregunta
```

---

## `App.jsx`

### Estado (useState)

| Estado | Tipo | Descripción |
|---|---|---|
| `students` | `Student[]` | Lista completa de estudiantes cargados del backend |
| `selectedId` | `string \| null` | ID del estudiante actualmente seleccionado |
| `searchTerm` | `string` | Texto del input de búsqueda |
| `visibleCount` | `number` | Cantidad de ítems renderizados (lazy loading, inicia en 50) |
| `showCopilot` | `boolean` | Visibilidad del panel del Copilot RAG |
| `copilotStatus` | `object \| null` | Estado del sistema Ollama (online/offline, modelos, embeddings) |
| `chatMessages` | `Message[]` | Historial de mensajes del chat del Copilot |
| `queryInput` | `string` | Texto del input del chat |
| `queryLoading` | `boolean` | Estado de carga mientras el LLM genera respuesta |
| `syncingEmbeddings` | `boolean` | Estado del botón de sincronización |

### Valores Derivados (useMemo)

| Valor | Derivado de | Descripción |
|---|---|---|
| `filteredStudents` | `students`, `searchTerm` | Estudiantes filtrados por nombre o RUN |
| `visibleStudents` | `filteredStudents`, `visibleCount` | Slice visible para lazy rendering |
| `selectedStudent` | `students`, `selectedId` | Objeto estudiante seleccionado |

### Handlers (useCallback)

| Handler | Descripción |
|---|---|
| `handleSelectStudent(id)` | Actualiza `selectedId` |
| `handleScroll(e)` | Incrementa `visibleCount` al llegar al final de la lista |
| `handleFileUpload(e)` | Lee archivo Excel, llama a `uploadStudentsExcel()`, recarga lista |
| `handleSyncEmbeddings()` | Llama a `syncRagEmbeddings()`, actualiza estado del Copilot |
| `handleSendQuery(e)` | Envía pregunta al Copilot RAG, actualiza historial de mensajes |

---

## `StudentListItem` (memo)

Ítem individual de la lista de estudiantes. Memoizado con `React.memo` para evitar re-renders innecesarios cuando el estudiante no está seleccionado.

### Props

| Prop | Tipo | Descripción |
|---|---|---|
| `s` | `Student` | Datos del estudiante |
| `isSelected` | `boolean` | Si este ítem está activo |
| `onClick` | `() => void` | Handler de selección |

### Renderizado

- **Nombre:** apellido, nombre (formato estándar chileno)
- **Badge ⚠ RIESGO:** visible solo si `predicted_risk_score > 0.5`
- **StatBar:** barra horizontal de asistencia (color `#6c757d`)

---

## `StudentList` (memo)

Contenedor scrollable de la lista de estudiantes. Memoizado con `React.memo`.

### Props

| Prop | Tipo | Descripción |
|---|---|---|
| `visibleStudents` | `Student[]` | Slice visible de estudiantes |
| `selectedId` | `string` | ID del seleccionado (para clase CSS `selected`) |
| `onSelect` | `(id: string) => void` | Callback de selección |
| `onScroll` | `(e) => void` | Callback de scroll para lazy loading |

---

## `StudentDetail.jsx`

Muestra el perfil completo del estudiante seleccionado.

### Props

| Prop | Tipo | Descripción |
|---|---|---|
| `student` | `Student \| undefined` | Datos del estudiante a mostrar |

### Lógica de Riesgo

```javascript
const riskColor = student.predicted_risk_score > 0.6 
  ? '#dc3545'   // Rojo  - Riesgo Crítico
  : student.predicted_risk_score > 0.3 
    ? '#ffc107'   // Amarillo - Riesgo Medio
    : '#28a745';  // Verde  - Normal

const riskLabel = // Texto del badge basado en los mismos umbrales

const isHighRisk = student.predicted_risk_score > 0.5;
// Controla el texto de las observaciones del sistema
```

### Estructura Visual

```
┌──────────────────────────────────────────┐
│ Nombre Apellido          [RIESGO CRÍTICO] │
│ email • ID                  Prob: XX%     │
├───────────────┬──────────────────────────┤
│  Avatar 🎓    │  Rendimiento por          │
│               │  Asignatura               │
│  PERFIL       │  ████ Mat   75%           │
│  Nivel C      │  ██   Prog  40%           │
│  Puntaje: 550 │  ███  BBDD  55%           │
│               │  ████ Ing   65%           │
│               │  █████ Asist 90%          │
│               │                          │
│               │  Observaciones del sist. │
│               │  "El alumno presenta..." │
└───────────────┴──────────────────────────┘
```

---

## `StatBar.jsx`

Componente genérico de barra de progreso.

### Props

| Prop | Tipo | Default | Descripción |
|---|---|---|---|
| `label` | `string` | — | Etiqueta de la métrica |
| `value` | `number` | — | Valor (0 a `max`) |
| `max` | `number` | 100 | Valor máximo |
| `color` | `string` | `#007bff` | Color hex del relleno |
| `vertical` | `boolean` | `false` | Orientación |

### Modo Horizontal (sidebar)

```
Asist. ████████░░░░ (barra de 6px alto, ancho proporcional)
```

### Modo Vertical (detalle)

```
│    │ ← Barra de 12px ancho, 150px alto
│████│
│████│  Rellena desde abajo: height = percentage%
│████│
└────┘
 75%
Mate.
```

Incluye `transition: height 0.5s ease` para animación suave al cambiar de estudiante.

---

## Tipos de Datos

### Tipo `Student` (inferido del backend)

```typescript
interface Student {
  student_id: string;            // RUN o ID único
  first_name: string;
  last_name: string;
  email?: string;
  socioeconomic_level: string;   // "A" | "B" | "C" | "D" | "E"
  entry_score: number;
  predicted_risk_score: number;  // 0.0 a 1.0
  stats: {
    math: number;       // 0–100
    prog: number;
    db: number;
    eng: number;
    attendance: number;
  };
}
```

### Tipo `ChatMessage`

```typescript
interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];      // Solo en mensajes del assistant
  showSources?: boolean;
}

interface Source {
  student_id: string;
  first_name: string;
  last_name: string;
  predicted_risk_score: number;
  attendance: number;
}
```

---

## Paleta de Colores CSS

| Variable | Valor | Uso |
|---|---|---|
| Fondo principal | `#1a1a2e` | Background del sidebar |
| Fondo secundario | `#16213e` | Cards y paneles |
| Acento azul | `#4e73df` | Matemáticas, botón primario |
| Acento verde | `#1cc88a` | Programación, badge "NORMAL" |
| Acento cyan | `#36b9cc` | Base de Datos |
| Acento amarillo | `#f6c23e` | Inglés, badge "RIESGO MEDIO" |
| Acento rojo | `#e74a3b` | Asistencia, badge "RIESGO CRÍTICO" |
| Texto primario | `#ffffff` | Encabezados |
| Texto secundario | `#6c757d` | Subetiquetas, labels |
