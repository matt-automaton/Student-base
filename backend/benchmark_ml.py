"""Benchmark de evaluación para student_risk_model.pkl sin reentrenar."""

import os
import time

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split

from train_ml import define_real_dropout_target, get_engine

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FEATURES = ["socio_numeric", "entry_score", "math_score", "prog_score", "db_score", "eng_score", "attendance"]
SOCIO_MAP = {"A": 5, "B": 4, "C": 3, "D": 2, "E": 1}


def run_benchmark():
    model_path = os.path.join(BASE_DIR, "student_risk_model.pkl")
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"No se encontró el modelo serializado en: {model_path}")

    model = joblib.load(model_path)
    engine = get_engine()

    try:
        df = pd.read_sql("SELECT * FROM students", engine)
    except Exception as exc:
        raise RuntimeError(
            "No se pudo consultar la tabla 'students' en PostgreSQL. "
            "Asegúrate de tener la base de datos levantada (ej: `docker compose up -d db`)."
        ) from exc

    if df.empty:
        raise RuntimeError("La tabla 'students' está vacía; no hay datos para evaluar.")

    df["socio_numeric"] = df["socioeconomic_level"].map(SOCIO_MAP).fillna(3)
    df["is_at_risk"] = df.apply(define_real_dropout_target, axis=1)

    X = df[FEATURES]
    y = df["is_at_risk"]

    _, X_test, _, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y if len(y.unique()) > 1 else None,
    )

    # Latencia en lote (batch)
    t0 = time.perf_counter()
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1] if len(model.classes_) > 1 else y_pred
    batch_ms = (time.perf_counter() - t0) * 1000

    # Latencia individual (como predict_student_risk en main.py)
    sample_row = X_test.iloc[[0]]
    n_runs = 100
    t1 = time.perf_counter()
    for _ in range(n_runs):
        model.predict_proba(sample_row)[0][1]
    single_ms = ((time.perf_counter() - t1) * 1000) / n_runs

    print("=========================================================")
    print("  BENCHMARK DE MODELO ML (sin reentrenamiento)")
    print("=========================================================")
    print(f"Registros totales en BD : {len(df)}")
    print(f"Conjunto de test (20%)  : {len(X_test)}")
    print(f"Accuracy                : {accuracy_score(y_test, y_pred):.4f}")
    print(f"Recall (clase 1 riesgo) : {recall_score(y_test, y_pred, zero_division=0):.4f}")
    if len(y_test.unique()) > 1:
        print(f"ROC-AUC                 : {roc_auc_score(y_test, y_proba):.4f}")
    print(f"Latencia batch ({len(X_test)} reg): {batch_ms:.2f} ms")
    print(f"Latencia 1 alumno (prom): {single_ms:.2f} ms")

    print("\n--- CLASSIFICATION REPORT ---")
    print(classification_report(y_test, y_pred))

    print("--- MATRIZ DE CONFUSIÓN ---")
    print(confusion_matrix(y_test, y_pred))

    print("\n--- IMPORTANCIA DE FEATURES ---")
    importances = pd.Series(model.feature_importances_, index=FEATURES).sort_values(ascending=False)
    for feat, imp in importances.items():
        print(f"  {feat:<15} {imp * 100:5.2f}%")


if __name__ == "__main__":
    run_benchmark()

