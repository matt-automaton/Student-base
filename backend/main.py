from fastapi import FastAPI, HTTPException, Depends, UploadFile, File
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import engine, SessionLocal
import models
from models import Student
from schemas import StudentCreate, StudentUpdate
import pandas as pd
import io
import joblib
from pydantic import BaseModel
import rag_service

# 1. CONFIGURACIÓN
app = FastAPI(title="Student Base API", version="1.0.0")

try:
    model = joblib.load("student_risk_model.pkl")
    print("Cerebro de IA (Random Forest) cargado exitosamente.")
except Exception as e:
    print(f"❌ Error al cargar el modelo: {e}")
    model = None

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def predict_student_risk(student_data):
    """
    Recibe un objeto de base de datos y devuelve la probabilidad de riesgo.
    """
    if model is None:
        return 0.0
    
    # Mapeo táctico socioeconómico (igual al del entrenamiento)
    socio_map = {'A': 5, 'B': 4, 'C': 3, 'D': 2, 'E': 1}
    socio_num = socio_map.get(student_data.socioeconomic_level, 3)

    # Creamos el set de características (Features)
    # IMPORTANTE: El orden debe ser el mismo que en train_ml.py
    features = pd.DataFrame([{
        'socio_numeric': socio_num,
        'entry_score': student_data.entry_score,
        'math_score': student_data.math_score,
        'prog_score': student_data.prog_score,
        'db_score': student_data.db_score,
        'eng_score': student_data.eng_score,
        'attendance': student_data.attendance
    }])

    # Obtenemos la probabilidad de la clase 1 (Riesgo)
    # predict_proba devuelve [prob_clase_0, prob_clase_1]
    prediction_proba = model.predict_proba(features)[0][1]
    
    return round(float(prediction_proba), 2)

# Habilitar CORS
origins = [
    "http://localhost:5173",  # La dirección de tu Frontend Vite
    "http://127.0.0.1:5173",  # Por si acaso
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Tables creation
try:
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        conn.commit()
except Exception as e:
    print(f"Warning: Could not create pgvector extension: {e}")

models.Base.metadata.create_all(bind=engine)

# --- LÓGICA DE NEGOCIO (EL CEREBRO) ---
def calculate_onboarding_risk(entry_score: int, socioeconomic_level: str) -> float:
    """
    Calcula el riesgo inicial basado en datos demográficos estáticos.
    Retorna un valor entre 0.0 y 1.0
    """
    risk_score = 0.10  # Riesgo base (10%)
    
    # Regla 1: Puntaje de ingreso bajo
    if entry_score < 500:
        risk_score += 0.30
    elif entry_score < 600:
        risk_score += 0.15
        
    # Regla 2: Vulnerabilidad económica
    level = socioeconomic_level.upper()
    if level in ["D", "E"]:
        risk_score += 0.20
    elif level == "C":
        risk_score += 0.05
        
    # El riesgo no puede superar 1.0 (100%)
    return min(risk_score, 1.0)

# --- RUTAS (ENDPOINTS) ---

@app.get("/")
def read_root():
    return {"status": "Online", "system": "Outer Heaven Student Base", "message": "Bienvenido, Boss."}

@app.get("/students")
def get_students(db: Session = Depends(get_db)):
    try:
        students = db.query(Student).all()
        results = []
        for s in students:
            results.append({
                "student_id": s.student_id,
                "first_name": s.first_name,
                "last_name": s.last_name,
                "email": s.email,
                "socioeconomic_level": s.socioeconomic_level,
                "entry_score": s.entry_score,
                "predicted_risk_score": float(s.predicted_risk_score) if s.predicted_risk_score is not None else 0.0,
                "stats": {
                    "math": float(s.math_score) if s.math_score is not None else 0.0,
                    "prog": float(s.prog_score) if s.prog_score is not None else 0.0,
                    "db": float(s.db_score) if s.db_score is not None else 0.0,
                    "eng": float(s.eng_score) if s.eng_score is not None else 0.0,
                    "attendance": float(s.attendance) if s.attendance is not None else 0.0
                }
            })
        
        import json
        from fastapi import Response
        return Response(content=json.dumps(results), media_type="application/json")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/risk-map")
def get_risk_map(db: Session = Depends(get_db)):
    """Trae los datos críticos para el gráfico de riesgo."""
    try:
        query = """
        SELECT 
            s.student_id, 
            s.current_status,
            ROUND(AVG(ah.final_grade), 1) as promedio,
            ROUND(AVG(dal.campus_wifi_minutes), 0) as wifi
        FROM students s
        JOIN academic_history ah ON s.student_id = ah.student_id
        JOIN daily_activity_logs dal ON s.student_id = dal.student_id
        GROUP BY s.student_id, s.current_status
        LIMIT 100
        """
        result = db.execute(text(query))
        return [dict(row) for row in result.mappings()]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/students")
def create_student(student: StudentCreate, db: Session = Depends(get_db)):
    """Registra un nuevo estudiante (soldado)."""
    # Verificar si ya existe
    existing = db.query(Student).filter(Student.student_id == student.student_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="El soldado ya está registrado en la base.")
    
    try:
        db_student = Student(
            student_id=student.student_id,
            first_name=student.first_name,
            last_name=student.last_name,
            email=student.email,
            socioeconomic_level=student.socioeconomic_level,
            entry_score=student.entry_score,
            predicted_risk_score=0.0,
            math_score=student.math_score if student.math_score is not None else 0,
            prog_score=student.prog_score if student.prog_score is not None else 0,
            db_score=student.db_score if student.db_score is not None else 0,
            eng_score=student.eng_score if student.eng_score is not None else 0,
            attendance=student.attendance if student.attendance is not None else 0,
            current_status="Active"
        )
        if model is not None:
            db_student.predicted_risk_score = predict_student_risk(db_student)
        else:
            db_student.predicted_risk_score = calculate_onboarding_risk(
                student.entry_score, 
                student.socioeconomic_level
            )
        db.add(db_student)
        db.commit()
        db.refresh(db_student)
        return {"message": "Soldado inscrito exitosamente", "student": student}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/students/{student_id}")
def read_student(student_id: str, db: Session = Depends(get_db)):
    """Busca un soldado específico por su ID."""
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Soldado no encontrado en la base")
        
    try:
        riesgo_ia = predict_student_risk(student)
        return {
            "student_id": student.student_id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "email": student.email,
            "socioeconomic_level": student.socioeconomic_level,
            "entry_score": student.entry_score,
            "predicted_risk_score": riesgo_ia,
            "stats": {
                "math": student.math_score,
                "prog": student.prog_score,
                "db": student.db_score,
                "eng": student.eng_score,
                "attendance": student.attendance
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/students/{student_id}")
def delete_student(student_id: str, db: Session = Depends(get_db)):
    """Elimina un soldado de la base de datos (Baja Deshonrosa)."""
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Soldado no encontrado")
        
    try:
        db.delete(student)
        db.commit()
        return {"message": f"Registro del soldado {student_id} eliminado permanentemente."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/students/{student_id}")
def update_student(student_id: str, student_update: StudentUpdate, db: Session = Depends(get_db)):
    """Actualiza la información de un soldado."""
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Soldado no encontrado")
        
    try:
        if student_update.first_name is not None:
            student.first_name = student_update.first_name
        if student_update.last_name is not None:
            student.last_name = student_update.last_name
        if student_update.email is not None:
            student.email = student_update.email
        if student_update.socioeconomic_level is not None:
            student.socioeconomic_level = student_update.socioeconomic_level
        if student_update.entry_score is not None:
            student.entry_score = student_update.entry_score
        
        # Stats
        if student_update.math_score is not None:
            student.math_score = student_update.math_score
        if student_update.prog_score is not None:
            student.prog_score = student_update.prog_score
        if student_update.db_score is not None:
            student.db_score = student_update.db_score
        if student_update.eng_score is not None:
            student.eng_score = student_update.eng_score
        if student_update.attendance is not None:
            student.attendance = student_update.attendance

        # Recalcular Riesgo
        if model is not None:
            student.predicted_risk_score = predict_student_risk(student)
        else:
            student.predicted_risk_score = calculate_onboarding_risk(student.entry_score, student.socioeconomic_level)
        
        db.commit()
        return {"message": "Datos actualizados", "student_id": student_id}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/admin/recalculate-risks")
def recalculate_all_risks(db: Session = Depends(get_db)):
    """
    ALERTA: Recorre TODOS los alumnos y actualiza su riesgo 
    usando la nueva lógica de negocio (Python).
    """
    try:
        students = db.query(Student).all()
        updated_count = 0
        
        for student in students:
            if model is not None:
                new_risk = predict_student_risk(student)
            else:
                new_risk = calculate_onboarding_risk(
                    entry_score=int(student.entry_score),
                    socioeconomic_level=str(student.socioeconomic_level)
                )
            student.predicted_risk_score = new_risk
            updated_count += 1
            
        db.commit()
        return {"message": f"Operación Exitosa: Se recalcularon los riesgos de {updated_count} soldados."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload-students")
async def upload_students(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Recibe un Excel, lo lee con Pandas y carga los alumnos masivamente.
    Si el alumno ya existe, lo omite.
    """
    try:
        contents = await file.read()
        df = pd.read_excel(io.BytesIO(contents))
        
        required_columns = ["student_id", "first_name", "last_name", "email", "socioeconomic_level", "entry_score"]
        if not all(col in df.columns for col in required_columns):
            raise HTTPException(status_code=400, detail="El Excel no tiene las columnas correctas.")

        count_inserted = 0
        errors = []
        
        for index, row in df.iterrows():
            try:
                # Verificamos si existe
                check = db.query(Student).filter(Student.student_id == str(row['student_id'])).first()
                
                if not check:
                    new_student = Student(
                        student_id=str(row['student_id']),
                        first_name=row['first_name'],
                        last_name=row['last_name'],
                        email=row['email'],
                        socioeconomic_level=row['socioeconomic_level'],
                        entry_score=row['entry_score'],
                        predicted_risk_score=0.0,
                        math_score=0,
                        prog_score=0,
                        db_score=0,
                        eng_score=0,
                        attendance=0,
                        current_status="Active"
                    )
                    if model is not None:
                        new_student.predicted_risk_score = predict_student_risk(new_student)
                    else:
                        new_student.predicted_risk_score = calculate_onboarding_risk(row['entry_score'], row['socioeconomic_level'])
                    db.add(new_student)
                    count_inserted += 1
            except Exception as e:
                errors.append(f"Error en fila {index}: {str(e)}")

        db.commit()
        return {
            "message": f"Proceso terminado. Insertados: {count_inserted}",
            "errors": errors
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# --- RAG ENDPOINTS ---

class RagQueryRequest(BaseModel):
    question: str
    limit: int = 4

@app.get("/rag/status")
def get_rag_status(db: Session = Depends(get_db)):
    """Checks the local Ollama RAG integration status."""
    try:
        status = rag_service.check_rag_status()
        # Count total embeddings cached in database
        try:
            cached_count = db.query(models.StudentEmbedding).count()
        except Exception:
            cached_count = 0
        status["cached_embeddings_count"] = cached_count
        return status
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/rag/sync")
def sync_rag_embeddings(db: Session = Depends(get_db)):
    """Syncs/generates local text embeddings in database for all students."""
    try:
        synced = rag_service.sync_embeddings(db)
        return {"message": "Sincronización de embeddings completada", "synced_count": synced}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/rag/query")
def query_rag(payload: RagQueryRequest, db: Session = Depends(get_db)):
    """Queries the local vector database and LLM to answer retention questions."""
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="La pregunta no puede estar vacía.")
    try:
        result = rag_service.query_rag_copilot(db, payload.question, payload.limit)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))