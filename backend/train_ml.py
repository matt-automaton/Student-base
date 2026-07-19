import os
import pandas as pd
from sqlalchemy import create_engine
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
import joblib

# 1. CONEXIÓN (Mantenemos tu configuración de Outer Heaven)
DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost/student_base_db"
engine = create_engine(DATABASE_URL)

# 1. Definimos pesos para crear un riesgo "realista" y balanceado
# La suma de influencias obligará a la IA a repartir su atención.
def calculate_balanced_target(row):
    # Calculamos una puntuación de riesgo (0 a 100)
    score = 0
    
    # Factor Asistencia (35% de influencia)
    if row['attendance'] < 65:
        score += 35
    elif row['attendance'] < 75:
        score += 15
    
    # Factor Académico (35% de influencia - repartido en 3 materias)
    avg_grade = (row['math_score'] + row['prog_score'] + row['db_score']) / 3
    if avg_grade < 40:
        score += 35
    elif avg_grade < 50:
        score += 15
    
    # Factor Base / Esfuerzo (20% de influencia)
    if row['entry_score'] < 450:
        score += 20
    
    # Factor Social (10% de influencia)
    if row['socio_numeric'] <= 2:
        score += 10 # Niveles D y E
    
    # Si la puntuación supera los 40 puntos, lo marcamos como At Risk (1)
    return 1 if score >= 40 else 0

def train_professional_model():
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    model_path = os.path.join(BASE_DIR, 'student_risk_model.pkl')
    print(">>> Extrayendo datos de inteligencia de la Base de Datos...")
    query = "SELECT * FROM students"
    df = pd.read_sql(query, engine)

    if len(df) < 200:
        print(f" Advertencia: Solo hay {len(df)} registros. Para resultados reales en DUOC UC, necesitas al menos 1000.")

    # 2. PREPROCESAMIENTO MEJORADO
    socio_map = {'A': 5, 'B': 4, 'C': 3, 'D': 2, 'E': 1}
    df['socio_numeric'] = df['socioeconomic_level'].map(socio_map)
    
# 🧠 REGLA DE ORO: Definimos el Target según el desempeño real
    # Si tiene menos de 60% de asistencia O el promedio de notas es rojo (< 40)
    df['avg_notes'] = df[['math_score', 'prog_score', 'db_score']].mean(axis=1)
    
    # Creamos el TARGET real para que la IA aprenda el patrón
    df['is_at_risk'] = df.apply(calculate_balanced_target, axis=1)
    # 3. SELECCIÓN DE CARACTERÍSTICAS
    features = ['socio_numeric', 'entry_score', 'math_score', 'prog_score', 'db_score', 'eng_score', 'attendance']
    X = df[features]
    y = df['is_at_risk']

    # 4. ENTRENAMIENTO CON CALIBRACIÓN REALISTA
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    # AGREGAMOS: class_weight='balanced' para que la IA no ignore a los pocos desertores
    # AGREGAMOS: min_samples_leaf para evitar que la IA memorice casos específicos
    model = RandomForestClassifier(
        n_estimators=200, 
        max_depth=10, 
        class_weight='balanced', 
        min_samples_leaf=5,
        random_state=42
    )
    
    print(f" Entrenando bosque con {len(X_train)} expedientes...")
    model.fit(X_train, y_train)

    # 5. EVALUACIÓN DE COMBATE Y ANÁLISIS DE SESGO
    y_pred = model.predict(X_test)
    print("\n--- REPORTE DE PRECISIÓN ---")
    print(classification_report(y_test, y_pred))
    
    #  INSPECCIÓN DE IMPORTANCIA (Aquí verás si el entry_score sigue mandando)
    print("\n--- IMPORTANCIA DE CARACTERÍSTICAS (Poder de Decisión) ---")
    importances = pd.Series(model.feature_importances_, index=features).sort_values(ascending=False)
    print(importances)

    # 6. EXPORTAR EL CEREBRO
    joblib.dump(model, model_path)
    print(f"Modelo guardado exitosamente en '{model_path}'")

if __name__ == "__main__":
    train_professional_model()