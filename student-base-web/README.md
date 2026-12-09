# 🖥️ StudentBase Web — Frontend

> **Sistema de Retención Estudiantil con IA y Analítica Académica**  
> **Proyecto de Título · Ingeniería en Informática · DUOC UC**

---

## 1. Descripción General

**student-base-web** es la interfaz de usuario moderna de StudentBase, construida con **React 19 + Vite**. Proporciona a los directivos, docentes y coordinadores académicos una plataforma integral de alerta temprana y retención estudiantil:

- 📊 **Dashboard Analítico en Tiempo Real:** Visualización agregada a nivel de base de datos de la distribución de riesgo de deserción, asistencia promedio institucional y desempeño por asignatura.
- 👤 **Ficha Académica Individual con XAI (Explainable AI):** Vista detallada de cada estudiante que incluye sus calificaciones, asistencia, nivel socioeconómico y una lista explícita de **factores de riesgo** que motivaron la predicción del modelo de Machine Learning.
- ✍️ **Gestión Completa de Estudiantes (CRUD):** Modal accesible para matricular nuevos alumnos, editar calificaciones o datos demográficos, y dar de baja registros con confirmación segura y notificaciones tipo Toast.
- 📁 **Importación Masiva desde Excel (.xlsx):** Carga rápida de listas completas de estudiantes con recálculo de riesgo y vectorización en segundo plano mediante `BackgroundTasks`.
- 🤖 **Copilot IA Conversacional (RAG):** Drawer lateral con streaming en tiempo real (Server-Sent Events), selector dinámico de modelos de lenguaje locales (Ollama), historial de diálogo multiturno y citas directas con navegación inmediata a la ficha del alumno.
- 🌓 **Modo Oscuro / Modo Claro:** Selector de tema visual con persistencia automática en `localStorage`.

---

## 2. Stack Tecnológico

| Capa / Herramienta | Versión | Propósito |
|---|---|---|
| **React** | 19.x | Biblioteca principal de interfaz de usuario reactiva. |
| **Vite** | 7.x | Entorno de desarrollo ultrarrápido con Hot Module Replacement (HMR) y empaquetador de producción. |
| **SWC** | 4.x | Compilador nativo de alto rendimiento (`@vitejs/plugin-react-swc`). |
| **Vanilla CSS** | CSS3 Moderno | Sistema de diseño basado en variables CSS (`:root` y `[data-theme="dark"]`), flexbox, grid y transiciones fluidas sin dependencias externas pesadas. |
| **Server-Sent Events (SSE)** | Nativo (Fetch API + ReadableStream) | Streaming en tiempo real de respuestas del asistente de IA palabra por palabra. |

---

## 3. Arquitectura y Estructura del Código

![Diagrama de Arquitectura del Sistema](img/architecture_diagram.png)

El proyecto está diseñado siguiendo principios de modularidad, alta cohesión y bajo acoplamiento:

```
student-base-web/
├── index.html                    # Entrada HTML principal
├── package.json                  # Dependencias y scripts de Node.js
├── vite.config.js                # Configuración de compilación de Vite
├── .env                          # Variables de entorno locales
├── src/
│   ├── main.jsx                  # Punto de entrada de React (createRoot)
│   ├── App.jsx                   # Componente raíz: orquestación de vistas y estado global
│   ├── App.css                   # Layout general, sidebar y variables de interfaz
│   ├── index.css                 # Reset CSS y definición de paleta de colores / tokens
│   ├── components/               # Componentes de interfaz de usuario
│   │   ├── LoginScreen.jsx       # Pantalla de bienvenida y autenticación biométrica Passkey
│   │   ├── LoginScreen.css       # Estilos visuales de la pantalla de acceso
│   │   ├── AuthModal.jsx         # Modal de gestión y registro de llaves WebAuthn
│   │   ├── AuthModal.css         # Estilos del modal de seguridad y passkeys
│   │   ├── Dashboard.jsx         # Panel de analítica global con KPIs y métricas
│   │   ├── Dashboard.css         # Estilos visuales del Dashboard
│   │   ├── StudentDetail.jsx     # Ficha detallada del estudiante con factores XAI
│   │   ├── StudentDetail.css     # Estilos de la ficha de estudiante
│   │   ├── StudentModal.jsx      # Modal de creación y edición de alumnos
│   │   ├── StudentModal.css      # Estilos del formulario modal
│   │   ├── StudentList.jsx       # Lista scrollable con renderizado virtualizado
│   │   ├── ChatDrawer.jsx        # Panel lateral deslizable del Copilot IA
│   │   ├── StatBar.jsx           # Barras de progreso de notas y asistencia
│   │   ├── Toast.jsx             # Notificaciones emergentes temporales
│   │   └── Toast.css             # Estilos de las alertas Toast
│   ├── hooks/                    # Custom Hooks (Lógica de estado desacoplada)
│   │   ├── usePasskeyAuth.js     # Autenticación biométrica WebAuthn y JWT
│   │   ├── useStudents.js        # Gestión de lista, filtrado, paginación y CRUD
│   │   ├── useRagChat.js         # Comunicación RAG, streaming SSE y selector de modelos
│   │   └── useToasts.js          # Cola y temporización de notificaciones visuales
│   └── services/
│       └── api.js                # Capa de servicio HTTP hacia la API REST y SSE
├── docs/                         # Documentación técnica específica del frontend
│   ├── componentes.md            # Especificación exhaustiva de componentes y hooks
│   └── copilot_ia.md             # Manual de uso y arquitectura del Copilot IA
└── public/                       # Recursos estáticos
```

---

## 4. Instalación y Puesta en Marcha

### Prerrequisitos
- **Node.js:** Versión 18.x o superior.
- **npm:** Versión 9.x o superior.
- **Backend StudentBase:** Ejecutándose en `http://127.0.0.1:8000` (ver documentación en `backend/`).

### Paso 1: Configurar Variables de Entorno
Crea un archivo `.env` en la raíz de `student-base-web/`:

```env
# URL base de la API FastAPI
VITE_API_URL=http://127.0.0.1:8000

# Opcional: true para activar datos simulados sin requerir backend
VITE_USE_MOCK=false
```

### Paso 2: Instalar Dependencias

```bash
cd student-base-web
npm install
```

### Paso 3: Iniciar Servidor de Desarrollo

```bash
npm run dev
```

La aplicación estará disponible de inmediato en: **`http://localhost:5173`**

### Paso 4: Generar Compilado para Producción

```bash
npm run build
```
Los archivos optimizados y minificados se generarán en el directorio `dist/`, listos para ser desplegados en cualquier CDN o servicio en la nube (ej: Azure Static Web Apps).

---

## 5. Módulos y Funcionalidades Clave

### 5.1 Dashboard Analítico General (`Dashboard.jsx`)
Permite a las autoridades de la institución monitorear la salud académica global:
- **KPIs Principales:** Total de estudiantes, Riesgo Promedio, Asistencia Media y Puntaje de Admisión Promedio.
- **Distribución de Riesgo:** Porcentaje y recuento de alumnos en riesgo Crítico (`≥70%`), Alto (`40-69%`), Medio (`15-39%`) y Bajo (`<15%`).
- **Correlación Asistencia vs. Riesgo:** Comparación visual directa de la tasa de asistencia para cada nivel de vulnerabilidad.
- **Desempeño por Materia:** Gráfica de barras que contrasta el promedio en Matemáticas, Programación, Base de Datos e Inglés.

### 5.2 Ficha de Alumno con Explainable AI (`StudentDetail.jsx`)
- **Semáforo de Riesgo:** Insignia de alta visibilidad que cataloga al estudiante de forma inmediata según su nivel de probabilidad de deserción calculada por el modelo Random Forest.
- **Factores de Riesgo Explicables (XAI):** A diferencia de modelos de "caja negra", el sistema entrega una justificación textual comprensible (ej: *"Asistencia crítica (42%)"*, *"Reprobación en Matemáticas (32 pts)"*, *"Vulnerabilidad socioeconómica (Tramo E)"*).
- **Métricas Visuales (`StatBar.jsx`):** Barras verticales animadas con colores asociados al estado de aprobación.

### 5.3 Gestión de Alumnos en Modal (`StudentModal.jsx`)
- Modal de alta usabilidad para ingresar nuevos estudiantes o modificar notas de asignaturas.
- Al guardar, la predicción de riesgo y los vectores semánticos se actualizan automáticamente en el backend.

### 5.4 Copilot IA con Streaming (`ChatDrawer.jsx`)
- Panel interactivo con **Server-Sent Events (SSE)** que escribe las respuestas en tiempo real conforme el LLM local las va procesando.
- Permite seleccionar el modelo de lenguaje de preferencia (`mistral-nemo`, `llama3.1`, etc.) y descargar el anterior de la memoria RAM/VRAM con un solo clic.
- Genera insignias interactivas de estudiantes citados que, al ser presionadas, navegan directamente al perfil correspondiente.

---

## 6. Rendimiento y Buenas Prácticas

1. **Lazy Rendering:** La lista de estudiantes carga en bloques de 50 alumnos mediante scroll infinito, permitiendo una experiencia fluida incluso con miles de registros.
2. **React.memo:** Evita repintados innecesarios en la lista de alumnos cuando solo uno cambia de estado.
3. **Caché y Filtrado en Memoria (`useMemo`):** La búsqueda por nombre o RUN es instantánea y no sobrecarga la red ni el backend.
4. **Resiliencia con Modo Mock:** Si el backend o la base de datos se encuentran en mantenimiento, activando `VITE_USE_MOCK=true` es posible continuar navegando y presentando la interfaz con datos de demostración coherentes.

---

## 7. Enlaces a Documentación Detallada

- 🎓 [Memoria Formal de Título (Informe Académico Duoc UC)](../docs/memoria_titulo.md)
- 🛡️ [Guía de Defensa ante la Comisión Evaluadora](../docs/guia_defensa_comision.md)
- 📖 [Documentación Técnica de Componentes y Hooks](docs/componentes.md)
- 🤖 [Guía de Usuario y Funcionamiento del Copilot IA](docs/copilot_ia.md)
- 🌐 [Guía de Despliegue Híbrido (Azure + Cloudflare + On-Premise)](../docs/despliegue_hibrido.md)
- ⚙️ [Documentación del Backend API](../backend/README.md)
