# Modelo de IA — Documentación Técnica

## Predicción de Riesgo de Deserción Estudiantil

**Archivo:** `train_ml.py`  
**Modelo serializado:** `student_risk_model.pkl`  
**Algoritmo:** Random Forest Classifier (scikit-learn)

---

## 1. Motivación

El modelo de Machine Learning resuelve el problema de clasificación binaria:

> **¿Está en riesgo de desertar este estudiante?**  
> Salida: probabilidad entre `0.0` (sin riesgo) y `1.0` (riesgo máximo)

El modelo reemplaza la función heurística de negocio (`calculate_onboarding_risk`) con una predicción más sofisticada que pondera múltiples factores académicos simultáneamente.

---

## 2. Features (Variables de Entrada)

El modelo recibe exactamente 7 variables numéricas en el siguiente orden:

| # | Feature | Rango | Descripción |
|---|---|---|---|
| 1 | `socio_numeric` | 1–5 | Nivel socioeconómico (E=1, D=2, C=3, B=4, A=5) |
| 2 | `entry_score` | 0–850 | Puntaje PSU/PAES de ingreso a la universidad |
| 3 | `math_score` | 0–100 | Promedio en Matemáticas |
| 4 | `prog_score` | 0–100 | Promedio en Programación |
| 5 | `db_score` | 0–100 | Promedio en Base de Datos |
| 6 | `eng_score` | 0–100 | Promedio en Inglés |
| 7 | `attendance` | 0–100 | Porcentaje de asistencia general |

---

## 3. Construcción del Target (Etiquetado)

El target binario `is_at_risk` (`0` = Estable, `1` = En Riesgo) se calcula en `define_real_dropout_target()` (`train_ml.py`) considerando primero el estado administrativo y luego un sistema de puntos de riesgo (`risk_points`):

```
1. Regla por estado administrativo (current_status):
   - Si status ∈ {'dropout', 'desertor', 'baja'}      → is_at_risk = 1
   - Si status ∈ {'graduated', 'egresado', 'graduado'} → is_at_risk = 0

2. En otro caso, se acumulan puntos de riesgo (risk_points = 0):
   - Asistencia:
       attendance < 60%  → risk_points += 3
       elif attendance < 75% → risk_points += 1
   - Asignaturas reprobadas (math, prog, db, eng < 40):
       risk_points += 2 por cada asignatura reprobada
   - Promedio de las 4 asignaturas (avg_grade < 45):
       risk_points += 2
   - Puntaje de ingreso:
       entry_score < 500 → risk_points += 1
   - Nivel socioeconómico:
       socioeconomic_level ∈ {'D', 'E'} → risk_points += 1

UMBRAL: is_at_risk = 1 si risk_points >= 3, else 0
```

Este diseño garantiza que la deserción esté relacionada con múltiples factores académicos y demográficos combinados, no con uno solo.

---

## 4. Configuración del Modelo

```python
RandomForestClassifier(
    n_estimators=300,               # 300 árboles de decisión
    max_depth=12,                   # Profundidad máxima por árbol
    class_weight={0: 1.0, 1: 1.5},  # Penaliza falsos negativos para priorizar Recall en alumnos vulnerables
    min_samples_split=4,            # Mínimo de muestras para dividir nodo interno
    min_samples_leaf=2,             # Mínimo de muestras en hojas (evita memorización)
    random_state=42,                # Reproducibilidad experimental
    n_jobs=-1                       # Paralelización multihilo en CPU
)
```

**División del dataset:**
```python
train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
# 80% entrenamiento, 20% evaluación
# stratify=y → mantiene la proporción exacta de clases en ambos subconjuntos
```

---

## 5. Proceso de Entrenamiento

```mermaid
flowchart TD
    A["Step 1: Data Extraction\nExtraer tabla students desde PostgreSQL\n(fallback: students_batch_01.csv)"] --> B["Step 2: Feature Engineering\nsocio_numeric, entry_score,\nmath_score, prog_score, db_score,\neng_score, attendance"]
    B --> C["Step 3: Risk Labeling\ndropout -> 1 | graduated -> 0\nasistencia < 60% -> +3 | < 75% -> +1\ncada ramo < 40 -> +2 | avg 4 ramos < 45 -> +2\nentry_score < 500 -> +1 | tramo D/E -> +1\nUmbral: risk_points >= 3 -> is_at_risk = 1"]
    C --> D["Step 4: Training\nRandomForestClassifier\nn_estimators=300, max_depth=12\nclass_weight={0: 1.0, 1: 1.5}\nstratified split 80/20"]
    D --> E["Step 5: Evaluation\nclassification_report\nconfusion_matrix, ROC-AUC"]
    E --> F["Step 6: Export\nstudent_risk_model.pkl"]

    subgraph INF["Real-time Inference via API (main.py)"]
        G["API Startup\nCarga student_risk_model.pkl"] --> H["Input: 7 Student Features"]
        H --> I["Output: Risk Probability 0.0 - 1.0\n(fallback escritura: calculate_onboarding_risk)"]
    end

    F -.->|loaded at startup| G
```

```
1. Conectar a PostgreSQL y extraer tabla students
2. Mapear socioeconomic_level → socio_numeric
3. Calcular is_at_risk para cada registro
4. Separar features (X) y target (y)
5. Train/test split estratificado 80/20
6. Entrenar RandomForestClassifier
7. Evaluar con classification_report y confusion_matrix
8. Imprimir importancia de features
9. Serializar modelo → student_risk_model.pkl
```

---

## 6. Inferencia en Tiempo Real

En `main.py`, al iniciar la API:

```python
model = joblib.load("student_risk_model.pkl")
```

Por cada estudiante consultado:

```python
features = pd.DataFrame([{
    'socio_numeric': socio_map.get(student.socioeconomic_level, 3),
    'entry_score': student.entry_score,
    'math_score': student.math_score,
    'prog_score': student.prog_score,
    'db_score': student.db_score,
    'eng_score': student.eng_score,
    'attendance': student.attendance
}])

probability = model.predict_proba(features)[0][1]  # Probabilidad de clase 1
risk_score = round(float(probability), 2)
```

---

## 7. Fallback Heurístico

Si el modelo `.pkl` no está disponible (`model is None`), los endpoints de escritura y recálculo (`POST /students`, `PUT /students/{student_id}`, `POST /admin/recalculate-risks` y `POST /upload-students`) usan `calculate_onboarding_risk()`. En consultas de lectura (`GET /students/{student_id}`), `predict_student_risk()` retorna `0.0` si `model is None`:

```python
risk_score = 0.10  # 10% base

if entry_score < 500: risk_score += 0.30
elif entry_score < 600: risk_score += 0.15

if socioeconomic_level in ['D', 'E']: risk_score += 0.20
elif socioeconomic_level == 'C': risk_score += 0.05

return min(risk_score, 1.0)
```

---

## 8. Interpretación del Score de Riesgo

En `/admin/dashboard-stats` (`main.py`), el backend agrupa el `predicted_risk_score` en **4 niveles**:

| Rango | Categoría en API | Acción Recomendada |
|---|---|---|
| `< 0.15` | `low` (Bajo) | Sin intervención especial |
| `0.15 – 0.39` | `medium` (Medio) | Seguimiento preventivo |
| `0.40 – 0.69` | `high` (Alto) | Monitoreo y tutoría focalizada |
| `>= 0.70` | `critical` (Crítico) | Consejería académica urgente |

---

## 9. Requisitos para Reentrenar

Para reentrenar el modelo con datos actualizados:

```bash
# Desde backend/
python train_ml.py
```

Se necesita:
- PostgreSQL corriendo con datos en tabla `students`
- Al menos 200 registros (recomendado: 1000+)
- Las columnas de notas (`math_score`, `prog_score`, etc.) deben estar pobladas

Tras el reentrenamiento, el nuevo `student_risk_model.pkl` es automáticamente cargado al reiniciar la API.
