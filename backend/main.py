import io
import os
import time
from collections import defaultdict
from typing import List, Optional

import joblib
import pandas as pd
from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func, text
from sqlalchemy.orm import Session

from auth_service import (
    create_access_token,
    generate_passkey_login_options,
    generate_passkey_registration_options,
    get_current_user,
    get_current_user_optional,
    verify_passkey_login,
    verify_passkey_registration,
)
from database import SessionLocal, engine
import models
from models import PasskeyCredential, Student, User
import rag_service
from schemas import (
    AuthResponseSchema,
    DashboardStatsResponse,
    PasskeyLoginOptionsRequest,
    PasskeyLoginVerifyRequest,
    PasskeyRegisterOptionsRequest,
    PasskeyRegisterVerifyRequest,
    RagQueryRequest,
    RagSyncRequest,
    StudentCreate,
    StudentResponseSchema,
    StudentUpdate,
    UnloadModelRequest,
    UserResponseSchema,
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

# 1. CONFIGURACIÓN Y SEGURIDAD
ENABLE_DOCS = os.getenv("ENABLE_DOCS", "true").lower() in ("true", "1")
app = FastAPI(
    title="Student Base API",
    version="1.0.0",
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url="/redoc" if ENABLE_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
)

# In-memory Rate Limiter para mitigar ataques DoS / agotamiento de CPU/GPU
class SimpleRateLimiter:
    def __init__(self, requests_limit: int, window_seconds: int):
        self.limit = requests_limit
        self.window = window_seconds
        self.records = defaultdict(list)

    def is_allowed(self, client_ip: str) -> bool:
        now = time.time()
        self.records[client_ip] = [t for t in self.records[client_ip] if now - t < self.window]
        if len(self.records[client_ip]) >= self.limit:
            return False
        self.records[client_ip].append(now)
        return True

rag_limiter = SimpleRateLimiter(requests_limit=20, window_seconds=60)      # Max 20 consultas RAG / min por IP
write_limiter = SimpleRateLimiter(requests_limit=40, window_seconds=60)    # Max 40 escrituras / min por IP

def get_client_ip(request: Request) -> str:
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip.strip()
    x_forwarded_for = request.headers.get("X-Forwarded-For")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"

API_KEY = os.getenv("API_KEY", os.getenv("STUDENTBASE_API_KEY", "")).strip()

async def require_auth(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Control de Acceso Unificado (Fail-Closed):
    Permite el acceso si:
    1. El usuario está autenticado con su sesión Passkey (Bearer token JWT), O
    2. Se proporciona una cabecera 'X-API-Key' válida para tareas de backend/integración externa.
    """
    # 1. Acceso vía sesión de usuario (Passkey)
    if current_user:
        return current_user

    # 2. Acceso vía API Key de sistema (solo si API_KEY está configurada y coincide)
    if API_KEY:
        key = request.headers.get("X-API-Key") or request.query_params.get("api_key")
        if key and key == API_KEY:
            return {"system": True}

    # Denegación explícita (Fail-Closed)
    raise HTTPException(
        status_code=401,
        detail="Acceso no autorizado. Inicia sesión con tu Passkey o provee credenciales válidas.",
        headers={"WWW-Authenticate": "Bearer"},
    )

# Alias para compatibilidad
verify_api_key = require_auth

def check_rag_rate_limit(request: Request):
    ip = get_client_ip(request)
    if not rag_limiter.is_allowed(ip):
        raise HTTPException(
            status_code=429,
            detail="Límite de consultas excedido. Por favor espera un momento antes de consultar al Copilot IA.",
            headers={"Retry-After": "60"}
        )

# Cabeceras de seguridad HTTP (Hardening)
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

# Configuración de CORS parametrizable
allowed_origins_raw = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [o.strip().rstrip("/") for o in allowed_origins_raw.split(",") if o.strip()]
is_wildcard = allowed_origins == ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if not is_wildcard else ["*"],
    allow_origin_regex=r"^https://.*\.azurestaticapps\.net$" if not is_wildcard else None,
    allow_credentials=not is_wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(BASE_DIR, "student_risk_model.pkl")

try:
    model = joblib.load(model_path)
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

# Inicialización segura de extensiones y tablas en base de datos
for ddl_cmd in [
    "CREATE EXTENSION IF NOT EXISTS vector;",
    "CREATE EXTENSION IF NOT EXISTS unaccent;",
]:
    try:
        with engine.connect() as conn:
            conn.execute(text(ddl_cmd))
            conn.commit()
    except Exception as e:
        print(f"⚠️ Nota de extensión '{ddl_cmd}' en BD: {e}")

try:
    models.Base.metadata.create_all(bind=engine)
except Exception as e:
    print(f"⚠️ Nota al crear tablas en BD: {e}")

try:
    with engine.connect() as conn:
        conn.execute(text("CREATE INDEX IF NOT EXISTS student_embeddings_hnsw_idx ON student_embeddings USING hnsw (embedding vector_cosine_ops);"))
        conn.commit()
except Exception as e:
    print(f"⚠️ Nota al crear índice HNSW: {e}")

# --- LÓGICA DE NEGOCIO Y EXPLICABILIDAD (XAI) ---
def calculate_risk_factors(student: Student) -> List[str]:
    """
    Identifica y explica los principales factores de riesgo académico y demográfico
    que gatillan la predicción del modelo (Explainable AI / XAI).
    """
    factors = []
    
    # Factor 1: Asistencia
    att = float(student.attendance or 0)
    if att < 50:
        factors.append(f"Asistencia crítica ({att:.0f}%)")
    elif att < 70:
        factors.append(f"Asistencia baja ({att:.0f}%)")
        
    # Factor 2: Asignaturas reprobadas / en riesgo
    grades = [
        ("Matemáticas", student.math_score),
        ("Programación", student.prog_score),
        ("Base de Datos", student.db_score),
        ("Inglés", student.eng_score),
    ]
    for subject, score in grades:
        if score is not None and score < 40:
            factors.append(f"Reprobación en {subject} ({score} pts)")
        elif score is not None and score < 50:
            factors.append(f"Rendimiento deficiente en {subject} ({score} pts)")

    # Factor 3: Puntaje de ingreso
    entry = student.entry_score or 0
    if entry < 500:
        factors.append(f"Puntaje de admisión bajo ({entry} pts)")
        
    # Factor 4: Nivel socioeconómico vulnerable
    socio = str(student.socioeconomic_level or "").upper()
    if socio in ["D", "E"]:
        factors.append(f"Vulnerabilidad socioeconómica (Tramo {socio})")
        
    if not factors:
        factors.append("Rendimiento académico y asistencia estables")
        
    return factors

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

# --- RUTAS DE AUTENTICACIÓN (PASSKEYS / WEBAUTHN) ---

@app.post("/api/v1/auth/register/options")
def passkey_register_options(req: PasskeyRegisterOptionsRequest, request: Request, db: Session = Depends(get_db)):
    """Genera las opciones criptográficas para registrar un Passkey en el navegador o teléfono móvil."""
    try:
        client_origin = request.headers.get("origin") or request.headers.get("referer")
        options = generate_passkey_registration_options(
            db=db,
            email=req.email,
            display_name=req.display_name,
            client_origin=client_origin,
        )
        return options
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generando opciones de registro: {e}")


@app.post("/api/v1/auth/register/verify", response_model=AuthResponseSchema)
def passkey_register_verify(req: PasskeyRegisterVerifyRequest, request: Request, db: Session = Depends(get_db)):
    """Verifica y almacena el nuevo Passkey creado desde el dispositivo del usuario y genera un JWT."""
    client_origin = request.headers.get("origin") or request.headers.get("referer")
    user = verify_passkey_registration(
        db=db,
        email=req.email,
        credential_data=req.credential,
        device_name=req.device_name,
        display_name=req.display_name,
        client_origin=client_origin,
    )
    token = create_access_token(user_id=user.id, email=user.email)
    return {
        "user": user,
        "token": token,
        "message": "Passkey registrado exitosamente. Sesión iniciada.",
    }


@app.post("/api/v1/auth/login/options")
def passkey_login_options(req: PasskeyLoginOptionsRequest, request: Request, db: Session = Depends(get_db)):
    """Genera el desafío (Challenge) para autenticarse con el Passkey registrado."""
    try:
        client_origin = request.headers.get("origin") or request.headers.get("referer")
        options = generate_passkey_login_options(
            db=db,
            email=req.email,
            client_origin=client_origin,
        )
        return options
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generando opciones de autenticación: {e}")


@app.post("/api/v1/auth/login/verify", response_model=AuthResponseSchema)
def passkey_login_verify(req: PasskeyLoginVerifyRequest, request: Request, db: Session = Depends(get_db)):
    """Valida la firma criptográfica emitida por el teléfono o dispositivo y abre la sesión."""
    client_origin = request.headers.get("origin") or request.headers.get("referer")
    user = verify_passkey_login(
        db=db,
        credential_data=req.credential,
        email=req.email,
        client_origin=client_origin,
    )
    token = create_access_token(user_id=user.id, email=user.email)
    return {
        "user": user,
        "token": token,
        "message": "Autenticación biométrica exitosa. ¡Bienvenido!",
    }


@app.get("/api/v1/auth/me", response_model=UserResponseSchema)
def get_auth_me(current_user: User = Depends(get_current_user)):
    """Retorna la información del usuario autenticado y sus Passkeys vinculados."""
    return current_user


@app.delete("/api/v1/auth/passkeys/{passkey_id}")
def delete_passkey(passkey_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Permite revocar un Passkey registrado por el usuario."""
    cred = db.query(PasskeyCredential).filter(
        PasskeyCredential.id == passkey_id,
        PasskeyCredential.user_id == current_user.id,
    ).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Credencial Passkey no encontrada.")
    db.delete(cred)
    db.commit()
    return {"status": "ok", "message": "Passkey revocado exitosamente."}


# --- RUTAS DE NEGOCIO (ESTUDIANTES & RAG) ---

@app.get("/")
def read_root():
    return {"status": "Online", "system": "StudentBase Academic System", "message": "Sistema de Retención Estudiantil Operativo."}

@app.get("/students", response_model=List[StudentResponseSchema], dependencies=[Depends(require_auth)])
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
            name_filter_cond = rag_service.build_name_filter(db, clean_s)
            id_filter_cond = Student.student_id.ilike(f"%{clean_s}%")
            if name_filter_cond is not None:
                query = query.filter(name_filter_cond | id_filter_cond)
            else:
                query = query.filter(id_filter_cond)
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
                "risk_factors": calculate_risk_factors(s),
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

@app.get("/risk-map", dependencies=[Depends(require_auth)])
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

@app.get("/admin/dashboard-stats", response_model=DashboardStatsResponse, dependencies=[Depends(require_auth)])
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Genera métricas consolidadas y distribuciones para el dashboard analítico usando agregaciones SQL optimizadas."""
    try:
        total_students = db.query(func.count(Student.student_id)).scalar() or 0
        if total_students == 0:
            return {
                "total_students": 0,
                "risk_distribution": {"critical": 0, "high": 0, "medium": 0, "low": 0},
                "averages": {"risk": 0.0, "attendance": 0.0, "entry_score": 0.0},
                "subjects": {"math": 0.0, "prog": 0.0, "db": 0.0, "eng": 0.0},
                "attendance_by_risk": {"critical": 0.0, "high": 0.0, "medium": 0.0, "low": 0.0}
            }
        
        # Agregaciones eficientes a nivel de motor de base de datos
        stats = db.query(
            func.avg(Student.predicted_risk_score),
            func.avg(Student.attendance),
            func.avg(Student.entry_score),
            func.avg(Student.math_score),
            func.avg(Student.prog_score),
            func.avg(Student.db_score),
            func.avg(Student.eng_score),
            func.sum(case((Student.predicted_risk_score >= 0.70, 1), else_=0)),
            func.sum(case(((Student.predicted_risk_score >= 0.40) & (Student.predicted_risk_score < 0.70), 1), else_=0)),
            func.sum(case(((Student.predicted_risk_score >= 0.15) & (Student.predicted_risk_score < 0.40), 1), else_=0)),
            func.sum(case((Student.predicted_risk_score < 0.15, 1), else_=0)),
            func.avg(case((Student.predicted_risk_score >= 0.70, Student.attendance), else_=None)),
            func.avg(case(((Student.predicted_risk_score >= 0.40) & (Student.predicted_risk_score < 0.70), Student.attendance), else_=None)),
            func.avg(case(((Student.predicted_risk_score >= 0.15) & (Student.predicted_risk_score < 0.40), Student.attendance), else_=None)),
            func.avg(case((Student.predicted_risk_score < 0.15, Student.attendance), else_=None)),
        ).first()

        (
            avg_risk, avg_attendance, avg_entry,
            avg_math, avg_prog, avg_db, avg_eng,
            critical_count, high_count, medium_count, low_count,
            att_crit, att_high, att_med, att_low
        ) = stats

        return {
            "total_students": total_students,
            "risk_distribution": {
                "critical": int(critical_count or 0),
                "high": int(high_count or 0),
                "medium": int(medium_count or 0),
                "low": int(low_count or 0)
            },
            "averages": {
                "risk": round(float(avg_risk or 0.0), 2),
                "attendance": round(float(avg_attendance or 0.0), 2),
                "entry_score": round(float(avg_entry or 0.0), 1)
            },
            "subjects": {
                "math": round(float(avg_math or 0.0), 1),
                "prog": round(float(avg_prog or 0.0), 1),
                "db": round(float(avg_db or 0.0), 1),
                "eng": round(float(avg_eng or 0.0), 1)
            },
            "attendance_by_risk": {
                "critical": round(float(att_crit or 0.0), 1),
                "high": round(float(att_high or 0.0), 1),
                "medium": round(float(att_med or 0.0), 1),
                "low": round(float(att_low or 0.0), 1)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/students", dependencies=[Depends(verify_api_key)])
def create_student(
    student: StudentCreate, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db)
):
    """Registra un nuevo estudiante y encola la generación de embeddings en background."""
    # Verificar si ya existe
    existing = db.query(Student).filter(Student.student_id == student.student_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="El estudiante ya se encuentra matriculado en el sistema.")
    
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
            
        return {"message": "Estudiante matriculado exitosamente", "student": student}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/students/{student_id}", response_model=StudentResponseSchema, dependencies=[Depends(require_auth)])
def read_student(student_id: str, db: Session = Depends(get_db)):
    """Busca un estudiante específico por su ID."""
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Estudiante no encontrado en el sistema")
        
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
            "risk_factors": calculate_risk_factors(student),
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

@app.delete("/students/{student_id}", dependencies=[Depends(verify_api_key)])
def delete_student(student_id: str, db: Session = Depends(get_db)):
    """Elimina el registro de un estudiante de la base de datos."""
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Estudiante no encontrado")
        
    try:
        db.delete(student)
        db.commit()
        return {"message": f"Registro del estudiante {student_id} eliminado exitosamente."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/students/{student_id}", dependencies=[Depends(verify_api_key)])
def update_student(
    student_id: str, 
    student_update: StudentUpdate, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db)
):
    """Actualiza la información académica de un estudiante y encola la actualización del embedding."""
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Estudiante no encontrado")
        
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

        return {"message": "Datos actualizados exitosamente", "student_id": student_id}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/admin/recalculate-risks", dependencies=[Depends(verify_api_key)])
def recalculate_all_risks(db: Session = Depends(get_db)):
    """
    Recorre todos los estudiantes registrados y actualiza su predicción de riesgo
    mediante el modelo de Machine Learning.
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
        return {"message": f"Operación Exitosa: Se recalcularon los riesgos de {updated_count} estudiantes."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload-students", dependencies=[Depends(require_auth)])
async def upload_students(
    file: UploadFile = File(...), 
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db)
):
    """
    Recibe un Excel, valida extensión y tamaño, lo lee con Pandas y carga los alumnos masivamente.
    Sincroniza los embeddings en segundo plano si se insertan nuevos registros.
    """
    filename = (file.filename or "").lower()
    if not (filename.endswith(".xlsx") or filename.endswith(".xls")):
        raise HTTPException(status_code=400, detail="Formato no admitido. Solo se permiten archivos Excel (.xlsx o .xls).")

    MAX_FILE_SIZE = 15 * 1024 * 1024  # Máx 15 MB para mitigar ataques de denegación de servicio (DoS / OOM)
    contents = await file.read(MAX_FILE_SIZE + 1)
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="El archivo excede el tamaño máximo permitido (15 MB)."
        )

    try:
        df = pd.read_excel(io.BytesIO(contents))
        
        required_columns = ["student_id", "first_name", "last_name", "email", "socioeconomic_level", "entry_score"]
        if not all(col in df.columns for col in required_columns):
            raise HTTPException(status_code=400, detail="El Excel no tiene las columnas correctas.")

        # Optimización: Consultar los IDs existentes en una sola consulta
        input_ids = [str(x) for x in df['student_id'].dropna().unique()]
        existing_records = db.query(Student.student_id).filter(Student.student_id.in_(input_ids)).all()
        existing_ids = set(r[0] for r in existing_records)

        count_inserted = 0
        errors = []
        
        for index, row in df.iterrows():
            try:
                sid = str(row['student_id'])
                if sid in existing_ids:
                    continue

                new_student = Student(
                    student_id=sid,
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
                existing_ids.add(sid)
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

@app.get("/rag/status", dependencies=[Depends(require_auth)])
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

@app.post("/rag/sync", dependencies=[Depends(verify_api_key)])
async def sync_rag_embeddings(payload: Optional[RagSyncRequest] = None, force: Optional[bool] = None, db: Session = Depends(get_db)):
    """Syncs/generates local text embeddings in database for all students asynchronously."""
    try:
        should_force = (payload and payload.force_reembed) or (force is True)
        synced = await rag_service.sync_embeddings(db, force_reembed=should_force)
        return {"message": "Sincronización de embeddings completada", "synced_count": synced, "force_reembed": should_force}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/rag/query", dependencies=[Depends(check_rag_rate_limit), Depends(require_auth)])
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

@app.post("/rag/stream", dependencies=[Depends(check_rag_rate_limit), Depends(require_auth)])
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

@app.post("/rag/unload-model", dependencies=[Depends(verify_api_key)])
async def unload_rag_model(payload: UnloadModelRequest):
    """Unloads a model from Ollama memory (RAM/VRAM) asynchronously."""
    try:
        success = await rag_service.unload_ollama_model(payload.model)
        return {"message": f"Modelo {payload.model or 'anterior'} liberado de memoria.", "success": success}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))