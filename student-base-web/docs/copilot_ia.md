# Copilot IA — Guía de Usuario

## Sistema de Consulta en Lenguaje Natural (RAG)

El **Copilot IA** es el asistente de inteligencia artificial integrado en StudentBase que permite hacer preguntas sobre la base estudiantil en lenguaje natural (español e inglés).

---

## Cómo Activar el Copilot

1. Haz clic en el botón **"🤖 Copilot IA (RAG)"** en la barra lateral izquierda
2. El panel se abrirá a la derecha de la pantalla
3. Verifica que el indicador muestre **"Ollama Online"** (punto verde)

---

## Panel del Copilot

```
┌─────────────────────────────────────┐
│ 🤖 Copilot IA  Outer Heaven Ret.  ✕│
├─────────────────────────────────────┤
│ 🟢 Ollama: mistral-nemo  [1002 Emb] │ [🔄 Sync]
├─────────────────────────────────────┤
│                                     │
│  IA: ¡Hola, Boss! Soy tu Copilot... │
│                                     │
│     Usuario: ¿Quiénes tienen más...?│
│                                     │
│  IA: Los 5 estudiantes con mayor... │
│     👤 González, Ana (91% riesgo)   │
│     👤 Riquelme, Carlos (88% riesgo)│
│                                     │
├─────────────────────────────────────┤
│ [Pregunta sobre estudiantes...] [→] │
└─────────────────────────────────────┘
```

---

## Indicadores de Estado

| Indicador | Estado | Significado |
|---|---|---|
| 🟢 Punto verde | Ollama Online | Todo listo para consultar |
| 🔴 Punto rojo | Ollama Offline | Inicia Ollama localmente |
| `X Emb` | X embeddings | Estudiantes indexados para búsqueda |
| Botón `🔄 Sync` visible | Solo cuando Ollama online | Permite sincronizar nuevos alumnos |

---

## Sincronización de Embeddings

Antes de usar el Copilot por primera vez (o cuando se agregan nuevos alumnos), debes sincronizar:

1. Haz clic en **"🔄 Sync"**
2. Espera el mensaje de confirmación: `✅ Éxito: X nuevos embeddings creados`
3. Ya puedes hacer consultas

> **Nota:** La sincronización solo procesa alumnos que aún no tienen embedding. Los que ya están indexados se omiten automáticamente.

---

## Tipos de Preguntas Soportadas

### 📊 Estadísticas Generales

```
"¿Cuántos estudiantes hay en total?"
"¿Cuál es el promedio de asistencia general?"
"¿Cuál es el promedio de notas de Matemáticas?"
"¿Cómo está distribuido el riesgo de deserción?"
```

### 🔴 Riesgo de Deserción

```
"¿Cuáles son los 5 estudiantes con mayor riesgo?"
"¿Quiénes tienen el menor riesgo de desertar?"
"¿Cuántos estudiantes tienen riesgo mayor al 70%?"
"¿Cuántos tienen riesgo entre 50% y 80%?"
"¿Cuántos estudiantes son de riesgo crítico?"
```

### 📅 Asistencia

```
"¿Quiénes tienen la peor asistencia?"
"¿Cuáles son los 3 alumnos que más faltan?"
"¿Quiénes tienen la mayor asistencia?"
"¿Cuál es el promedio de asistencia?"
```

### 📝 Rendimiento Académico

```
"¿Quiénes están reprobando?"
"¿Cuáles son los alumnos con mejores notas?"
"¿Quiénes tienen peores promedios en programación?"
"Dame los 5 con mejor rendimiento general"
```

### 🔍 Consultas Semánticas Libres

```
"¿Qué estudiantes de nivel socioeconómico E tienen problemas?"
"¿Quiénes tienen baja nota en Base de Datos Y baja asistencia?"
"Busca estudiantes similares a Carlos Riquelme"
"¿Qué alumno con puntaje de ingreso bajo tiene buen rendimiento?"
```

---

## Interacción con los Resultados

Las respuestas que incluyen estudiantes específicos muestran **badges de fuente** clickeables:

```
Fuentes consultadas (Contexto):
[👤 González, Ana (91% riesgo)] [👤 Riquelme, Carlos (88% riesgo)]
```

> Haz clic en cualquier badge para **navegar directamente al perfil de ese estudiante** en la vista principal.

---

## Prerrequisitos Técnicos

Para que el Copilot funcione correctamente:

1. **Ollama instalado** → https://ollama.com/download
2. **Modelo de embeddings:** `ollama pull nomic-embed-text`
3. **Modelo LLM (uno de los siguientes):**
   - `ollama pull mistral-nemo` (recomendado)
   - `ollama pull llama3.1`
   - `ollama pull llama3`
   - `ollama pull mistral`
4. **Ollama corriendo** en `http://localhost:11434`
5. **Embeddings sincronizados** (primer uso: clic en 🔄 Sync)

---

## Solución de Problemas

| Problema | Causa | Solución |
|---|---|---|
| Punto rojo, "Desconectado" | Ollama no está iniciado | Ejecuta `ollama serve` en una terminal |
| "La base de datos de embeddings está vacía" | Sin embeddings sincronizados | Clic en 🔄 Sync |
| Respuesta muy lenta (>30s) | LLM local sobrecargado | Usar hardware con GPU o modelo más pequeño |
| "No se encontró ningún LLM" | Solo hay modelos de embedding | Instalar `ollama pull mistral-nemo` |
| Respuestas imprecisas | Embeddings desactualizados | Re-sincronizar después de actualizar notas |
