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

El target binario `is_at_risk` (0 = Estable, 1 = En Riesgo) se calcula con un sistema de puntaje ponderado:

```
score = 0 (riesgo base)

Factor Asistencia (peso 35%):
  attendance < 65%  → score += 35
  attendance < 75%  → score += 15

Factor Académico (peso 35%, promedio de mat+prog+db):
  avg_grade < 40%   → score += 35
  avg_grade < 50%   → score += 15

Factor Ingreso (peso 20%):
  entry_score < 450 → score += 20

Factor Social (peso 10%):
  socio_level ∈ {D, E} → score += 10

UMBRAL: is_at_risk = 1 si score >= 40, else 0
```

Este diseño garantiza que la deserción esté relacionada con múltiples factores combinados, no con uno solo.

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

![Pipeline de Machine Learning](../img/ml_pipeline_diagram.png)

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

Si el modelo `.pkl` no está disponible (error de carga), el sistema usa `calculate_onboarding_risk()`:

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

| Rango | Etiqueta | Color en UI | Acción Recomendada |
|---|---|---|---|
| 0.0 – 0.30 | NORMAL | 🟢 Verde | Sin intervención especial |
| 0.31 – 0.60 | RIESGO MEDIO | 🟡 Amarillo | Monitoreo y seguimiento |
| 0.61 – 1.0 | RIESGO CRÍTICO | 🔴 Rojo | Consejería académica urgente |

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
