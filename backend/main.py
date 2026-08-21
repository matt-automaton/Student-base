import io
import os
from typing import List, Optional

import joblib
import pandas as pd
from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import SessionLocal, engine
import models
from models import Student
import rag_service
from schemas import (
    DashboardStatsResponse,
    RagQueryRequest,
    RagSyncRequest,
    StudentCreate,
    StudentResponseSchema,
    StudentUpdate,
    UnloadModelRequest,
)

# Helper for background tasks
async def background_sync_rag_embeddings():
    """Background task to synchronize vector embeddings for new or updated students without blocking HTTP responses."""
    db = SessionLocal()
    try:
        print("🚀 [BackgroundTasks] Iniciando sincronización de embeddings RAG en segundo plano...")
        synced = await rag_service.sync_embeddings(db, force_reembed=False)
        print(f"✅ [BackgroundTasks] Sincronización completada: {synced} embeddings procesados.")
    except Exception as e:
        print(f"❌ [BackgroundTasks] Error sincronizando embeddings: {e}")
    finally:
        db.close()

async def background_upsert_student_embedding(student_id: str):
    """Background task to synchronize embedding for a single student."""
    db = SessionLocal()
    try:
        student = db.query(Student).filter(Student.student_id == student_id).first()
        if student:
            await rag_service.upsert_student_embedding(db, student)
    except Exception as e:
        print(f"⚠️ [BackgroundTasks] Error sincronizando embedding para estudiante {student_id}: {e}")
    finally:
        db.close()

# 1. CONFIGURACIÓN
app = FastAPI(title="Student Base API", version="1.0.0")

# Configuración de CORS parametrizable
allowed_origins_raw = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [o.strip() for o in allowed_origins_raw.split(",") if o.strip()]
is_wildcard = allowed_origins == ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if not is_wildcard else ["*"],
    allow_credentials=not is_wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)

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

# Tables creation
try:
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        conn.commit()
except Exception as e:
    print(f"Warning: Could not create pgvector extension: {e}")

models.Base.metadata.create_all(bind=engine)

# Create HNSW index on embeddings for fast cosine similarity search
try:
    with engine.connect() as conn:
        conn.execute(text("CREATE INDEX IF NOT EXISTS student_embeddings_hnsw_idx ON student_embeddings USING hnsw (embedding vector_cosine_ops);"))
        conn.commit()
except Exception as e:
    print(f"Note: HNSW index creation skipped or already present: {e}")

# Attempt to enable PostgreSQL unaccent extension safely
try:
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent;"))
        conn.commit()
except Exception as _e:
    print(f"⚠️ Note: Could not enable 'unaccent' extension automatically (may require DB superuser): {_e}")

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

@app.get("/students", response_model=List[StudentResponseSchema])
def get_students(
    limit: Optional[int] = Query(None, description="Número máximo de registros a retornar"),
    offset: Optional[int] = Query(0, description="Número de registros a omitir"),
    search: Optional[str] = Query(None, description="Búsqueda por nombre, apellido o RUT"),
    db: Session = Depends(get_db)
):
    try:
        query = db.query(Student)
        if search:
            clean_s = search.strip()
            query = query.filter(
                (Student.first_name.ilike(f"%{clean_s}%")) |
                (Student.last_name.ilike(f"%{clean_s}%")) |
                (Student.student_id.ilike(f"%{clean_s}%"))
            )
        if offset and offset > 0:
            query = query.offset(offset)
        if limit and limit > 0:
            query = query.limit(limit)
        
        students = query.all()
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
        return results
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
        rows = [dict(row) for row in result.mappings()]
        if rows:
            return rows
    except Exception:
        db.rollback()

    # Fallback to computing metrics directly from the students table
    try:
        students = db.query(Student).limit(100).all()
        results = []
        for s in students:
            scores = [sc for sc in [s.math_score, s.prog_score, s.db_score, s.eng_score] if sc is not None]
            avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
            results.append({
                "student_id": s.student_id,
                "current_status": s.current_status or "Active",
                "promedio": avg_score,
                "wifi": int(s.attendance or 0) * 5
            })
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/admin/dashboard-stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Generates consolidated metrics and distributions for the analytical dashboard."""
    try:
        students = db.query(Student).all()
        total_students = len(students)
        if total_students == 0:
            return {
                "total_students": 0,
                "risk_distribution": {"critical": 0, "high": 0, "medium": 0, "low": 0},
                "averages": {"risk": 0.0, "attendance": 0.0, "entry_score": 0.0},
                "subjects": {"math": 0.0, "prog": 0.0, "db": 0.0, "eng": 0.0},
                "attendance_by_risk": {"critical": 0.0, "high": 0.0, "medium": 0.0, "low": 0.0}
            }
        
        critical_count = 0
        high_count = 0
        medium_count = 0
        low_count = 0
        
        sum_risk = 0.0
        sum_attendance = 0.0
        sum_entry = 0.0
        
        sum_math = 0.0
        sum_prog = 0.0
        sum_db = 0.0
        sum_eng = 0.0
        
        attendance_by_risk_sums = {"critical": 0.0, "high": 0.0, "medium": 0.0, "low": 0.0}
        attendance_by_risk_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        
        for s in students:
            risk = float(s.predicted_risk_score) if s.predicted_risk_score is not None else 0.0
            sum_risk += risk
            
            # Risk tiers
            if risk >= 0.70:
                tier = "critical"
                critical_count += 1
            elif risk >= 0.40:
                tier = "high"
                high_count += 1
            elif risk >= 0.15:
                tier = "medium"
                medium_count += 1
            else:
                tier = "low"
                low_count += 1
                
            att = float(s.attendance) if s.attendance is not None else 0.0
            sum_attendance += att
            
            attendance_by_risk_sums[tier] += att
            attendance_by_risk_counts[tier] += 1
            
            sum_entry += float(s.entry_score) if s.entry_score is not None else 0.0
            
            sum_math += float(s.math_score) if s.math_score is not None else 0.0
            sum_prog += float(s.prog_score) if s.prog_score is not None else 0.0
            sum_db += float(s.db_score) if s.db_score is not None else 0.0
            sum_eng += float(s.eng_score) if s.eng_score is not None else 0.0
            
        # Calculate averages
        avg_risk = round(sum_risk / total_students, 2)
        avg_attendance = round(sum_attendance / total_students, 2)
        avg_entry = round(sum_entry / total_students, 1)
        
        avg_math = round(sum_math / total_students, 1)
        avg_prog = round(sum_prog / total_students, 1)
        avg_db = round(sum_db / total_students, 1)
        avg_eng = round(sum_eng / total_students, 1)
        
        attendance_by_risk = {}
        for tier in ["critical", "high", "medium", "low"]:
            cnt = attendance_by_risk_counts[tier]
            attendance_by_risk[tier] = round(attendance_by_risk_sums[tier] / cnt, 1) if cnt > 0 else 0.0
            
        return {
            "total_students": total_students,
            "risk_distribution": {
                "critical": critical_count,
                "high": high_count,
                "medium": medium_count,
                "low": low_count
            },
            "averages": {
                "risk": avg_risk,
                "attendance": avg_attendance,
                "entry_score": avg_entry
            },
            "subjects": {
                "math": avg_math,
                "prog": avg_prog,
                "db": avg_db,
                "eng": avg_eng
            },
            "attendance_by_risk": attendance_by_risk
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/students")
def create_student(
    student: StudentCreate, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db)
):
    """Registra un nuevo estudiante y encola la generación de embeddings en background."""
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
        
        # Encolar actualización del embedding en segundo plano
        background_tasks.add_task(background_upsert_student_embedding, db_student.student_id)
            
        return {"message": "Soldado inscrito exitosamente", "student": student}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/students/{student_id}", response_model=StudentResponseSchema)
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
def update_student(
    student_id: str, 
    student_update: StudentUpdate, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db)
):
    """Actualiza la información de un soldado y encola la actualización del embedding."""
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

        # Encolar actualización de embeddings en segundo plano
        background_tasks.add_task(background_upsert_student_embedding, student_id)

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
async def upload_students(
    file: UploadFile = File(...), 
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db)
):
    """
    Recibe un Excel, lo lee con Pandas y carga los alumnos masivamente.
    Sincroniza los embeddings en segundo plano si se insertan nuevos registros.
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

        # Disparar vectorización en background para los nuevos alumnos
        if count_inserted > 0:
            background_tasks.add_task(background_sync_rag_embeddings)

        return {
            "message": f"Proceso terminado. Insertados: {count_inserted}. Sincronización de embeddings iniciada en segundo plano.",
            "errors": errors,
            "count_inserted": count_inserted
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# --- RAG ENDPOINTS ---

@app.get("/rag/status")
async def get_rag_status(db: Session = Depends(get_db)):
    """Checks the local Ollama RAG integration status asynchronously."""
    try:
        status = await rag_service.check_rag_status()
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
async def sync_rag_embeddings(payload: Optional[RagSyncRequest] = None, force: Optional[bool] = None, db: Session = Depends(get_db)):
    """Syncs/generates local text embeddings in database for all students asynchronously."""
    try:
        should_force = (payload and payload.force_reembed) or (force is True)
        synced = await rag_service.sync_embeddings(db, force_reembed=should_force)
        return {"message": "Sincronización de embeddings completada", "synced_count": synced, "force_reembed": should_force}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/rag/query")
async def query_rag(payload: RagQueryRequest, db: Session = Depends(get_db)):
    """Queries the local vector database and LLM to answer retention questions asynchronously."""
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="La pregunta no puede estar vacía.")
    try:
        history_list = [h.dict() for h in payload.history] if payload.history else None
        result = await rag_service.query_rag_copilot(db, payload.question, payload.limit, history_list, selected_model=payload.model)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/rag/stream")
async def stream_rag(payload: RagQueryRequest, db: Session = Depends(get_db)):
    """Streams the local RAG answer in real-time token by token via Server-Sent Events (SSE)."""
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="La pregunta no puede estar vacía.")
    try:
        history_list = [h.dict() for h in payload.history] if payload.history else None
        return StreamingResponse(
            rag_service.stream_rag_copilot(
                db, 
                payload.question, 
                payload.limit, 
                history_list, 
                selected_model=payload.model
            ),
            media_type="text/event-stream"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/rag/unload-model")
async def unload_rag_model(payload: UnloadModelRequest):
    """Unloads a model from Ollama memory (RAM/VRAM) asynchronously."""
    try:
        success = await rag_service.unload_ollama_model(payload.model)
        return {"message": f"Modelo {payload.model or 'anterior'} liberado de memoria.", "success": success}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))