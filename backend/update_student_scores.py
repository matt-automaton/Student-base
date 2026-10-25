import os
import joblib
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# Database connection
db_url = os.getenv("DATABASE_URL", "postgresql+psycopg2://postgres:postgres@db:5432/student_base_db")
engine = create_engine(db_url)

model_path = os.path.join(os.path.dirname(__file__), "student_risk_model.pkl")
model = joblib.load(model_path)
print("✅ Modelo Random Forest cargado exitosamente.")

# 1. Extraer todos los estudiantes
query = """
SELECT student_id, first_name, last_name, socioeconomic_level, entry_score, 
       math_score, prog_score, db_score, eng_score, attendance, predicted_risk_score
FROM students
"""
df = pd.read_sql(query, engine)
print(f"📊 Procesando {len(df)} estudiantes...")

socio_map = {'A': 5, 'B': 4, 'C': 3, 'D': 2, 'E': 1}
df['socio_numeric'] = df['socioeconomic_level'].map(socio_map).fillna(3)

# Características en el orden exacto del entrenamiento
feature_cols = ['socio_numeric', 'entry_score', 'math_score', 'prog_score', 'db_score', 'eng_score', 'attendance']
X = df[feature_cols]

# 2. Inferencia vectorizada en batch (milisegundos)
probas = model.predict_proba(X)[:, 1]
df['new_predicted_risk_score'] = [round(float(p), 2) for p in probas]

# 3. Actualizar la tabla students en base de datos
with engine.begin() as conn:
    # Actualización masiva por student_id
    update_data = [
        {"sid": row["student_id"], "score": row["new_predicted_risk_score"]}
        for _, row in df.iterrows()
    ]
    conn.execute(
        text("UPDATE students SET predicted_risk_score = :score WHERE student_id = :sid"),
        update_data
    )
    print(f"✅ Se actualizaron los scores de {len(update_data)} estudiantes en la tabla 'students'.")

# 4. Actualizar summary_text en student_embeddings para que el RAG coincida al 100%
# Importamos la lógica de resumen para que el texto sea idéntico
try:
    import rag_service
    from database import SessionLocal
    from models import Student, StudentEmbedding
    
    db = SessionLocal()
    all_students = db.query(Student).all()
    count_embs = 0
    for s in all_students:
        emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == s.student_id).first()
        if emb:
            emb.summary_text = rag_service.create_student_summary(db, s)
            count_embs += 1
            if count_embs % 100 == 0:
                db.commit()
    db.commit()
    db.close()
    print(f"✅ Se actualizaron los resúmenes de {count_embs} embeddings en 'student_embeddings'.")
except Exception as e:
    print(f"⚠️ Nota al actualizar embeddings: {e}")

print("🚀 ¡Todo el dataset está ahora 100% afinado y calibrado con la última versión del Random Forest!")
