import os

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split
from sqlalchemy import create_engine

# 1. CONEXIÓN A BASE DE DATOS
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_engine():
    # Intentar conexión con la configuración de database.py
    try:
        from database import engine
        return engine
    except Exception:
        pass
    
    # Fallbacks de conexión local
    for url in [
        "postgresql+psycopg2://postgres:postgres@localhost:5433/student_base_db",
        "postgresql+psycopg2://postgres:postgres@localhost:5432/student_base_db"
    ]:
        try:
            eng = create_engine(url)
            with eng.connect():
                return eng
        except Exception:
            continue
    return create_engine("postgresql+psycopg2://postgres:postgres@localhost:5433/student_base_db")


def define_real_dropout_target(row):
    """
    Define el target de deserción y riesgo ('is_at_risk') a partir del estado real
    histórico registrado en la base de datos ('Dropout', 'At Risk') y desempeño crítico.
    """
    status = str(row.get('current_status', '')).strip().lower()
    
    # 1. Si el alumno ya desertó o fue clasificado con riesgo real en el sistema
    if status in ['dropout', 'desertor', 'at risk', 'baja', 'suspendido']:
        return 1
    
    # 2. Si es egresado o graduado, es éxito comprobado (0)
    if status in ['graduated', 'egresado', 'graduado']:
        return 0
    
    # 3. Para alumnos 'Active', evaluar si presentan fallo crítico clínico (asistencia < 50% y notas reprobadas)
    attendance = float(row.get('attendance') or 0.0)
    math = float(row.get('math_score') or 0.0)
    prog = float(row.get('prog_score') or 0.0)
    db_s = float(row.get('db_score') or 0.0)
    avg_notes = (math + prog + db_s) / 3.0
    
    if attendance < 50.0 and avg_notes < 35.0:
        return 1
        
    return 0


def train_professional_model():
    model_path = os.path.join(BASE_DIR, 'student_risk_model.pkl')
    engine = get_engine()
    
    print("=========================================================")
    print(">>> ENTRENAMIENTO DE MODELO ML CON DATOS REALES DE DESERCIÓN <<<")
    print("=========================================================")
    print(">>> Extrayendo datos de inteligencia de la Base de Datos...")
    
    try:
        query = "SELECT * FROM students"
        df = pd.read_sql(query, engine)
    except Exception as e:
        print(f"⚠️ Error al consultar la BD ({e}). Intentando cargar desde students_batch_01.csv...")
        csv_path = os.path.join(BASE_DIR, "students_batch_01.csv")
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path, sep=';', header=None, 
                             names=['student_id','first_name','last_name','email','enrollment_date',
                                    'socioeconomic_level','entry_score','current_status','predicted_risk_score'],
                             encoding='utf-8-sig')
            df['attendance'] = 65.0
            df['math_score'] = 50.0
            df['prog_score'] = 50.0
            df['db_score'] = 50.0
            df['eng_score'] = 50.0
        else:
            raise RuntimeError("No se pudo obtener datos para el entrenamiento.")

    print(f" Total de expedientes extraídos: {len(df)}")

    # 2. PREPROCESAMIENTO Y MAPEADO
    socio_map = {'A': 5, 'B': 4, 'C': 3, 'D': 2, 'E': 1}
    df['socio_numeric'] = df['socioeconomic_level'].map(socio_map).fillna(3)
    
    # 3. TARGET REAL
    df['is_at_risk'] = df.apply(define_real_dropout_target, axis=1)
    
    risk_count = df['is_at_risk'].sum()
    total_count = len(df)
    print(f" Casos At-Risk / Dropout reales identificados: {risk_count} ({round(risk_count / total_count * 100, 1)}%)")
    print(f" Casos Estables / Graduados identificados: {total_count - risk_count} ({round((total_count - risk_count) / total_count * 100, 1)}%)")

    # 4. SELECCIÓN DE CARACTERÍSTICAS
    features = ['socio_numeric', 'entry_score', 'math_score', 'prog_score', 'db_score', 'eng_score', 'attendance']
    X = df[features]
    y = df['is_at_risk']

    # 5. SPLIT ESTRATIFICADO
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, 
        test_size=0.2, 
        random_state=42, 
        stratify=y if len(y.unique()) > 1 else None
    )
    
    # 6. CONFIGURACIÓN Y FIT DEL RANDOM FOREST
    model = RandomForestClassifier(
        n_estimators=250, 
        max_depth=12, 
        class_weight='balanced', 
        min_samples_leaf=3,
        random_state=42,
        n_jobs=-1
    )
    
    print(f" Entrenando bosque con {len(X_train)} expedientes de entrenamiento...")
    model.fit(X_train, y_train)

    # 7. EVALUACIÓN DE RENDIMIENTO
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1] if len(model.classes_) > 1 else y_pred
    
    print("\n--- REPORTE DE PRECISIÓN Y RETENCIÓN ---")
    print(classification_report(y_test, y_pred))
    
    try:
        auc = roc_auc_score(y_test, y_proba)
        print(f" Área bajo la curva ROC (ROC-AUC): {round(auc, 4)}")
    except Exception:
        pass
        
    print("\n--- MATRIZ DE CONFUSIÓN ---")
    print(confusion_matrix(y_test, y_pred))
    
    # 8. PODER DE DECISIÓN DE CARACTERÍSTICAS
    print("\n--- IMPORTANCIA DE CARACTERÍSTICAS (Poder de Decisión) ---")
    importances = pd.Series(model.feature_importances_, index=features).sort_values(ascending=False)
    print(importances)

    # 9. EXPORTAR MODELO ENTRENADO
    joblib.dump(model, model_path)
    print(f"\n[OK] Modelo Random Forest exportado exitosamente en: '{model_path}'")

if __name__ == "__main__":
    train_professional_model()