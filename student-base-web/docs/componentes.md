# 🧩 Componentes React — Documentación Técnica

> **Proyecto:** StudentBase — Sistema de Retención Estudiantil con IA  
> **Módulo:** `student-base-web` (Frontend React 19 + Vite)  
> **Propósito:** Documento de referencia de la jerarquía de componentes, hooks personalizados y flujo de datos de la interfaz de usuario.

---

## 1. Arquitectura General del Frontend

El frontend está estructurado bajo un patrón de **separación de responsabilidades (Separation of Concerns)**:
- **Componentes de Presentación e Interacción:** Ubicados en `src/components/`, se encargan del renderizado, estilos y captura de eventos.
- **Lógica de Negocio y Estado Reutilizable (Custom Hooks):** Ubicados en `src/hooks/`, desacoplan la gestión de estado de la vista (`useStudents`, `useRagChat`, `useToasts`).
- **Capa de Comunicación HTTP (API Services):** Ubicada en `src/services/api.js`, encapsula todas las llamadas REST y Server-Sent Events (SSE) hacia el backend FastAPI.

### Jerarquía de Componentes

```
App (Raíz - Layout & Orquestación)
├── LoginScreen (Pantalla de bienvenida y autenticación biométrica Passkey FIDO2)
├── ToastContainer (Notificaciones flotantes globales)
├── AuthModal (Gestión y registro de llaves Passkey vinculadas al usuario)
├── Sidebar (Barra de navegación y gestión)
│   ├── SidebarHeader (Título + Toggle Modo Oscuro / Claro)
│   ├── AuthUserCard (Tarjeta de perfil activo; abre AuthModal)
│   ├── SidebarActions
│   │   ├── Botón "+ Nuevo Alumno" (Abre StudentModal en modo 'create')
│   │   ├── Botón "Importar Excel" (Input tipo file oculto para carga masiva)
│   │   ├── Botón "Dashboard General" (Alterna vista entre Detalle y Métricas)
│   │   └── Botón "Copilot IA (RAG)" (Abre ChatDrawer lateral)
│   ├── SearchInput (Búsqueda con debounce 300ms hacia el backend por Nombre o RUT)
│   └── StudentList (Contenedor virtualizado con scroll infinito)
│       └── StudentListItem (×N, memoizado para alta eficiencia)
├── MainContent (Área de Trabajo Principal)
│   ├── Dashboard (Vista analítica: KPIs, Distribución de Riesgo, Desempeño por Materia)
│   └── StudentDetail (Ficha individual: Datos demográficos, XAI Factores de Riesgo, Acciones)
│       └── StatBar (×5, Barras de rendimiento y asistencia con animación CSS)
├── ChatDrawer (Drawer lateral: Chat RAG con Streaming SSE, Selector de Modelos y Citas)
└── StudentModal (Modal accesible para Crear y Editar Alumnos con validación)
```

---

## 2. Componente Raíz: `App.jsx`

`App.jsx` actúa como el orquestador principal. Centraliza los hooks de estado y coordina la interacción entre el Sidebar, el contenido principal (Detalle vs. Dashboard) y los paneles emergentes (Modal y ChatDrawer).

### Estados Principales

| Estado | Tipo | Valor Inicial | Descripción |
|---|---|---|---|
| `viewMode` | `'student' \| 'dashboard'` | `'student'` | Controla si se visualiza la ficha del alumno o el panel de métricas globales. |
| `darkMode` | `boolean` | `localStorage('theme') === 'dark'` | Controla el tema visual activo (`light` / `dark`), persistido en el navegador. |

### Efectos y Persistencia
- **Tema Visual (`useEffect`):** Aplica el atributo `data-theme="dark"` o `data-theme="light"` en `document.documentElement` y almacena la preferencia en `localStorage`.

---

## 3. Custom Hooks (Lógica de Estado Desacoplada)

### 3.1 `useStudents(toast, enabled = true)` (`src/hooks/useStudents.js`)

Centraliza la carga, búsqueda con debounce (300 ms), paginación virtual (scroll infinito) y operaciones CRUD de los estudiantes cuando `enabled` es `true`.

**Valores y Funciones Retornadas:**
- `students`: Lista de alumnos obtenidos de la API (`getStudents(debouncedSearch)`).
- `loading`: Booleano que indica si la carga está en curso.
- `selectedId` / `setSelectedId`: ID del alumno seleccionado actualmente y su setter.
- `searchTerm` / `setSearchTerm`: Cadena de búsqueda (dispara fetch tras 300 ms de debounce).
- `setVisibleCount`: Setter de la cantidad visible en el scroll infinito (inicia en 50).
- `visibleStudents`: Arreglo memoizado (`useMemo`) con los primeros `visibleCount` estudiantes.
- `selectedStudent`: Objeto completo del estudiante seleccionado.
- `showModal` / `setShowModal` / `modalMode` / `editingStudentData`: Control de apertura del modal (`'create'` o `'edit'`).
- `openCreateModal()` / `openEditModal(student)`: Abre el modal configurando los valores iniciales.
- `handleSaveStudent(formData)`: Llama a `createStudent` o `updateStudent`, refresca el listado y notifica mediante toast.
- `handleDelete(studentId)`: Solicita confirmación y ejecuta `deleteStudent(studentId)`.
- `handleExcelUpload(file)`: Envía el archivo `.xlsx` a `/upload-students` y refresca el listado.

### 3.2 `useRagChat(toast, enabled = true)` (`src/hooks/useRagChat.js`)

Controla el estado del asistente Copilot IA, la comunicación con Ollama, el historial de conversación multiturno (persistido en `localStorage` bajo `studentbase_copilot_chat`) y el streaming SSE.

**Valores y Funciones Retornadas:**
- `showCopilot` / `setShowCopilot`: Visibilidad del drawer lateral de chat.
- `copilotStatus`: Objeto con el estado de Ollama (`Ollama Online` / `Ollama Offline`), modelos disponibles y total de embeddings indexados.
- `availableLlmModels`: Lista de modelos LLM detectados en Ollama (filtrando modelos de embeddings).
- `selectedModel`: Modelo actualmente seleccionado por el usuario.
- `chatMessages`: Historial de mensajes (`{ role: 'user' | 'assistant', content, sources, showSources, streaming, animate }`).
- `queryInput` / `setQueryInput`: Texto actual del input del chat.
- `queryLoading`: Booleano que indica si el LLM está respondiendo.
- `syncingEmbeddings`: Booleano que indica si hay una sincronización vectorial en progreso.
- `handleSyncEmbeddings()`: Dispara la vectorización masiva (`/rag/sync`).
- `handleModelChange(newModel)`: Cambia el modelo y solicita al backend descargar el anterior de la memoria RAM/VRAM (`/rag/unload-model`).
- `handleSendMessage(e)`: Inicia el streaming en tiempo real vía `streamRagQuery` enviando los últimos 6 mensajes de historial.
- `handleClearChat()`: Reinicia la conversación al saludo inicial y limpia `localStorage`.

### 3.3 `useToasts()` (`src/hooks/useToasts.js`)

Sistema ligero de notificaciones contextuales tipo Toast.
- `toasts`: Arreglo de toasts activos (`{ id, message, type: 'success' | 'error' | 'warning' | 'info' }`).
- `addToast(message, type = 'info', duration = 4000)`: Agrega una nueva notificación y programa su auto-cierre.
- `removeToast(id)`: Remueve manualmente una notificación por su ID.
- Helpers: `toastSuccess(msg, dur)`, `toastError(msg, dur)`, `toastWarning(msg, dur)`, `toastInfo(msg, dur)`.

### 3.4 `usePasskeyAuth(toastsHook)` (`src/hooks/usePasskeyAuth.js`)

Gestor de autenticación biométrica y criptográfica basada en el estándar W3C WebAuthn / FIDO2.
- `user`: Datos del usuario autenticado (`{ id, email, display_name, credentials }`).
- `isAuthenticated`: Booleano derivado (`Boolean(user)`) que indica si existe una sesión válida.
- `authLoading`: Booleano de carga inicial al verificar el token JWT guardado.
- `authenticating`: Booleano que indica una ceremonia WebAuthn en curso.
- `showAuthModal` / `setShowAuthModal`: Controla la apertura del modal de administración de Passkeys.
- `authMode` / `setAuthMode`: Modo del modal (`'login' | 'register' | 'manage'`).
- `isWebAuthnSupported`: Indica si el navegador soporta WebAuthn.
- `loginWithPasskey(email)`: Solicita el desafío al backend y ejecuta la verificación biométrica del hardware (Windows Hello, Touch ID, PIN o YubiKey).
- `registerWithPasskey(email, displayName, deviceName)`: Enrola un nuevo dispositivo criptográfico en la cuenta.
- `logout()`: Cierra la sesión, limpia el token de `localStorage` y regresa a la pantalla de bienvenida.
- `revokePasskey(passkeyId)`: Revoca una llave de seguridad registrada.

---

## 4. Detalle de Componentes de Presentación

### 4.1 `Dashboard.jsx` (`src/components/Dashboard.jsx`)

Panel analítico para directivos y coordinadores que resume el estado académico institucional en tiempo real.
- **Consumo de datos:** Llama al endpoint optimizado `GET /admin/dashboard-stats`.
- **Métricas Clave (KPI Cards):**
  - Total de alumnos matriculados.
  - Tasa promedio de riesgo de deserción (%).
  - Asistencia promedio institucional (%).
  - Puntaje promedio de ingreso (PAES/PSU).
- **Gráficos y Distribuciones:**
  - **Distribución de Riesgo:** Desglose en 4 categorías (Crítico `≥70%`, Alto `40-69%`, Medio `15-39%`, Bajo `<15%`).
  - **Correlación Asistencia vs. Riesgo:** Comparativa del promedio de asistencia para cada nivel de riesgo.
  - **Rendimiento por Asignatura:** Barras comparativas para Matemáticas, Programación, Base de Datos e Inglés.

### 4.2 `StudentDetail.jsx` (`src/components/StudentDetail.jsx`)

Ficha técnica completa del estudiante seleccionado.

**Props:**
| Prop | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `student` | `object \| null` | Sí | Objeto del estudiante con sus notas, riesgo y factores XAI. |
| `onEdit` | `(student) => void` | Sí | Callback para abrir el formulario de edición. |
| `onDelete` | `(studentId) => void` | Sí | Callback para solicitar la eliminación del estudiante. |

**Secciones de la Ficha:**
1. **Cabecera:** Nombre completo, RUN, correo electrónico institucional y badge de riesgo semafórico (combinando score y factores XAI):
   - 🔴 **RIESGO CRÍTICO:** `predicted_risk_score >= 0.5` o factor crítico XAI (`crítica`, `reprobación`, `crítico`)
   - 🟡 **RIESGO MEDIO:** `predicted_risk_score >= 0.25` o factor de advertencia XAI (`deficiente`, `baja`, `bajo`, `vulnerabilidad`)
   - 🟢 **NORMAL:** En otro caso
2. **Acciones Directas:** Botones "Editar Ficha" y "Eliminar Alumno".
3. **Explicabilidad de IA (XAI / Risk Factors):** Lista de razones específicas generadas por el backend (ej: *"Asistencia crítica (42%)"*, *"Reprobación en Matemáticas (32 pts)"*, *"Vulnerabilidad socioeconómica (Tramo E)"*).
4. **Perfil Demográfico:** Nivel socioeconómico (A–E) y puntaje de admisión.
5. **Rendimiento Académico (`StatBar`):** Visualización gráfica vertical de notas por materia y porcentaje de asistencia general.

### 4.3 `StatBar.jsx` (`src/components/StatBar.jsx`)

Componente reutilizable de barra de progreso estilizada.

**Props:**
| Prop | Tipo | Default | Descripción |
|---|---|---|---|
| `label` | `string` | — | Nombre de la métrica (ej: "Matemáticas"). |
| `value` | `number` | `0` | Valor numérico actual (0 a 100). |
| `max` | `number` | `100` | Escala máxima de la barra. |
| `color` | `string` | `'#007bff'` | Color hexadecimal de relleno de la barra. |
| `vertical` | `boolean` | `false` | Orientación: horizontal (para listas) o vertical (para fichas). |

### 4.4 `StudentList.jsx` y `StudentListItem` (`src/components/StudentList.jsx`)

Lista de estudiantes con scroll virtualizado (lazy rendering). Carga los alumnos en bloques de 50 a medida que el usuario hace scroll hacia abajo, garantizando fluidez con miles de registros.
- **Memoización:** `StudentListItem` está envuelto en `React.memo` para evitar re-renderizados innecesarios de elementos que no han cambiado de estado de selección.

### 4.5 `ChatDrawer.jsx` (`src/components/ChatDrawer.jsx`)

Panel deslizable lateral que contiene la interfaz conversacional con el Copilot IA (RAG).
- **Cabecera y Selector de Modelos:** Muestra el estado del servicio Ollama (punto verde/rojo), permite seleccionar el modelo de lenguaje activo (ej: `mistral-nemo:latest`, `llama3.1:latest`), exportar la conversación en Markdown (`.md`) y limpiar el historial.
- **Botón de Sincronización:** Permite vectorizar alumnos nuevos en segundo plano.
- **Área de Chat con Streaming SSE:** Renderiza los tokens de la respuesta en tiempo real conforme el LLM los produce.
- **Insignias de Alumnos Citados (Sources):** Cuando la IA cita a estudiantes específicos, genera badges clickeables que seleccionan automáticamente la ficha de ese estudiante en la aplicación.

### 4.6 `StudentModal.jsx` (`src/components/StudentModal.jsx`)

Ventana modal para la matriculación de nuevos estudiantes o la edición de datos académicos y demográficos existentes.
- Incluye validación de campos obligatorios (RUN, Nombre, Apellido, Email, Tramo Socioeconómico, Puntaje de Admisión).
- Permite registrar o actualizar notas de asignaturas (0–100) y asistencia (0–100%).
- Notifica al backend para que el riesgo se recalcule automáticamente y se actualicen los embeddings RAG en segundo plano.

### 4.7 `Toast.jsx` (`src/components/Toast.jsx`)

Contenedor de notificaciones flotantes en la esquina superior derecha de la pantalla. Provee confirmación visual tras operaciones como subida de Excel, creación de alumnos, eliminación o sincronización RAG.

### 4.8 `LoginScreen.jsx` (`src/components/LoginScreen.jsx`)

Pantalla de bienvenida y control de acceso institucional cuando el usuario no posee una sesión activa.
- Permite seleccionar el perfil o ingresar correo institucional.
- Dispara el flujo de desafío y aserción biométrica del estándar W3C WebAuthn (`loginWithPasskey`).
- Si el usuario no posee llaves registradas, le asiste para enrolar su primera Passkey.

### 4.9 `AuthModal.jsx` (`src/components/AuthModal.jsx`)

Modal de administración de llaves criptográficas y seguridad de la cuenta.
- Permite vincular nuevos dispositivos (Touch ID, Windows Hello, teléfonos móviles vía código QR o YubiKey) mediante `registerPasskey`.
- Lista las llaves activas, mostrando su nombre de dispositivo, fecha de enrolamiento y última fecha de uso.
- Permite revocar credenciales comprometidas o en desuso mediante `deletePasskey`.

---

## 5. Optimizaciones de Rendimiento

1. **Memoización con `useMemo` y `useCallback`:** Evita la recalculación del filtrado de búsqueda en cada render y mantiene estables las referencias de las funciones manejadoras.
2. **Componentes Memoizados con `React.memo`:** Previene el re-renderizado de los elementos de la lista que no están involucrados en la interacción actual.
3. **Carga Perezosa (Lazy Scrolling):** Limita el DOM a 50 elementos iniciales, incrementando en bloques de 50 según el scroll del contenedor.
4. **Server-Sent Events (SSE):** Reduce la latencia percibida del usuario al recibir las respuestas del modelo LLM palabra por palabra en lugar de esperar la generación completa.
