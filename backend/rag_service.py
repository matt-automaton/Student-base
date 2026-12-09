import json
import os
import re
import subprocess
from typing import AsyncGenerator

import httpx
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from models import Student, StudentEmbedding

_CACHED_OLLAMA_URL = None

def get_ollama_url() -> str:
    global _CACHED_OLLAMA_URL
    if _CACHED_OLLAMA_URL:
        return _CACHED_OLLAMA_URL

    env_url = os.getenv("OLLAMA_URL")
    if env_url:
        _CACHED_OLLAMA_URL = env_url.rstrip("/")
        return _CACHED_OLLAMA_URL

    # 1. Try localhost / 127.0.0.1
    for candidate in ["http://localhost:11434", "http://127.0.0.1:11434"]:
        try:
            response = httpx.get(f"{candidate}/api/tags", timeout=1.0)
            if response.status_code == 200:
                _CACHED_OLLAMA_URL = candidate
                return candidate
        except Exception:
            pass

    # 2. Try WSL default gateway IP (for WSL2 connecting to host Ollama)
    try:
        res = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True, timeout=1)
        if res.returncode == 0 and res.stdout:
            parts = res.stdout.split()
            if len(parts) >= 3:
                gw_ip = parts[2]
                wsl_candidate = f"http://{gw_ip}:11434"
                response = httpx.get(f"{wsl_candidate}/api/tags", timeout=1.0)
                if response.status_code == 200:
                    _CACHED_OLLAMA_URL = wsl_candidate
                    return wsl_candidate
    except Exception:
        pass

    _CACHED_OLLAMA_URL = "http://localhost:11434"
    return _CACHED_OLLAMA_URL

DEFAULT_EMBEDDING_MODEL = "nomic-embed-text-v2-moe"

async def get_ollama_models() -> list:
    """Retrieves list of downloaded models in local Ollama asynchronously."""
    ollama_url = get_ollama_url()
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ollama_url}/api/tags", timeout=3.0)
            if response.status_code == 200:
                data = response.json()
                return [m['name'] for m in data.get('models', [])]
    except Exception:
        pass
    return []

async def pull_ollama_model(model_name: str):
    """Triggers model download in Ollama asynchronously."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{get_ollama_url()}/api/pull",
                json={"name": model_name, "stream": False},
                timeout=120.0
            )
            if response.status_code == 200:
                return response.json()
    except Exception as e:
        print(f"Error pulling model {model_name}: {e}")
        return None

_LAST_LOADED_LLM_MODEL = None

async def unload_ollama_model(model_name: str = None) -> bool:
    """Unloads a model from memory in local Ollama asynchronously."""
    global _LAST_LOADED_LLM_MODEL
    target = model_name or _LAST_LOADED_LLM_MODEL
    if not target:
        return False
    try:
        ollama_url = get_ollama_url()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ollama_url}/api/generate",
                json={"model": target, "keep_alive": 0},
                timeout=5.0
            )
            if response.status_code == 200:
                print(f"Successfully unloaded Ollama model '{target}' from memory.")
                if target == _LAST_LOADED_LLM_MODEL:
                    _LAST_LOADED_LLM_MODEL = None
                return True
    except Exception as e:
        print(f"Error unloading model {target}: {e}")
        return False

async def check_rag_status():
    """Checks connection to Ollama and ensures the embedding model is present asynchronously."""
    models = await get_ollama_models()
    if not models:
        return {
            "status": "Ollama Offline",
            "message": f"No se pudo conectar a Ollama en {get_ollama_url()}. Asegúrate de que esté iniciado.",
            "embedding_model": DEFAULT_EMBEDDING_MODEL,
            "embedding_model_installed": False,
            "llm_model": None
        }
    
    # Check for embedding model
    embed_installed = any(DEFAULT_EMBEDDING_MODEL in m for m in models)
    if not embed_installed:
        print(f"Embedding model '{DEFAULT_EMBEDDING_MODEL}' not found. Attempting auto-pull...")
        await pull_ollama_model(DEFAULT_EMBEDDING_MODEL)
        models = await get_ollama_models()
        embed_installed = any(DEFAULT_EMBEDDING_MODEL in m for m in models)

    # Select LLM model
    # Priority: 1. mistral-nemo (Q4/standard), 2. mistral-nemo (Q8), 3. llama3.1, 4. llama3, 5. mistral, 6. anything else available
    selected_llm = None
    for name in models:
        if "mistral-nemo-rag" in name:
            selected_llm = name
            break

    if not selected_llm:
        for name in models:
            if "nomic" in name or "embed" in name:
                continue
            if "mistral-nemo" in name:
                selected_llm = name
                break
    
    if not selected_llm:
        for name in models:
            if "nomic" in name or "embed" in name:
                continue
            if "llama3.1" in name:
                selected_llm = name
                break
                
    if not selected_llm:
        for name in models:
            if "nomic" in name or "embed" in name:
                continue
            if "llama3" in name or "mistral" in name:
                selected_llm = name
                break
                
    if not selected_llm:
        # Fallback to the first non-embedding model
        for name in models:
            if "nomic" not in name and "embed" not in name:
                selected_llm = name
                break

    return {
        "status": "Ollama Online",
        "embedding_model": DEFAULT_EMBEDDING_MODEL,
        "embedding_model_installed": embed_installed,
        "llm_model": selected_llm,
        "all_models": models
    }

async def generate_embedding(text_to_embed: str, is_query: bool = False) -> list:
    """Queries local Ollama asynchronously to embed the text summary or search query."""
    prefix = "search_query: " if is_query else "search_document: "
    formatted_input = f"{prefix}{text_to_embed}"

    ollama_url = get_ollama_url()
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ollama_url}/api/embeddings",
                json={"model": DEFAULT_EMBEDDING_MODEL, "prompt": formatted_input},
                timeout=10.0
            )
            if response.status_code == 200:
                result = response.json()
                return result.get("embedding")
    except Exception as e:
        # Fallback to /api/embed
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{ollama_url}/api/embed",
                    json={"model": DEFAULT_EMBEDDING_MODEL, "input": formatted_input},
                    timeout=10.0
                )
                if response.status_code == 200:
                    result = response.json()
                    embeddings = result.get("embeddings")
                    if embeddings and len(embeddings) > 0:
                        return embeddings[0]
        except Exception as inner_e:
            print(f"Fallback embedding generation failed: {inner_e}")
            raise inner_e
        print(f"Embedding generation failed: {e}")
        raise e

def create_student_summary(db: Session, student: Student) -> str:
    """Generates a rich textual summary describing a student's full state."""
    failed_subjects = []
    passed_count = 0
    total_subjects = 0
    total_lms = 0
    total_wifi = 0
    total_late = 0

    # Fetch academic history stats using raw SQL safely
    try:
        history_query = text("SELECT subject_name, status FROM academic_history WHERE student_id = :sid")
        history = db.execute(history_query, {"sid": student.student_id}).all()
        failed_subjects = [h[0] for h in history if h[1] == "Reprobado"]
        passed_count = len([h for h in history if h[1] == "Aprobado"])
        total_subjects = len(history)
    except Exception:
        db.rollback()

    # Fetch daily log aggregates using raw SQL safely
    try:
        logs_query = text("""
            SELECT COALESCE(SUM(lms_logins), 0), COALESCE(SUM(campus_wifi_minutes), 0), COALESCE(SUM(late_submissions), 0)
            FROM daily_activity_logs WHERE student_id = :sid
        """)
        log_stats = db.execute(logs_query, {"sid": student.student_id}).first()
        if log_stats:
            total_lms = log_stats[0] or 0
            total_wifi = log_stats[1] or 0
            total_late = log_stats[2] or 0
    except Exception:
        db.rollback()

    summary = (
        f"Perfil Académico del Alumno: {student.first_name} {student.last_name}.\n"
        f"ID / RUN: {student.student_id}.\n"
        f"Email de contacto: {student.email}.\n"
        f"Nivel socioeconómico: Nivel {student.socioeconomic_level}.\n"
        f"Puntaje de ingreso universitario: {student.entry_score} puntos.\n"
        f"Estado administrativo: {student.current_status}.\n"
        f"Rendimiento Promedio Actual por Asignatura:\n"
        f" - Matemáticas: {student.math_score}%\n"
        f" - Programación: {student.prog_score}%\n"
        f" - Base de Datos (BBDD): {student.db_score}%\n"
        f" - Inglés: {student.eng_score}%\n"
        f" - Asistencia general registrada: {student.attendance}%\n"
        f"Probabilidad de deserción estimada por el cerebro IA: {int(student.predicted_risk_score * 100)}%.\n"
        f"Historial académico detallado: Tiene {total_subjects} asignaturas inscritas. "
        f"Ha aprobado {passed_count} cursos y reprobado {len(failed_subjects)} cursos."
    )
    
    if failed_subjects:
        summary += f" Ramos reprobados actualmente: {', '.join(failed_subjects)}."
        
    summary += (
        f"\nComportamiento y registros de actividad del campus:\n"
        f" - Logins totales en la plataforma LMS: {total_lms} accesos.\n"
        f" - Tiempo total conectado al WiFi institucional: {total_wifi} minutos.\n"
        f" - Entregas de evaluaciones fuera de plazo / atrasadas: {total_late} entregas."
    )
    
    # Dynamic low subjects for observation
    low_subjects = []
    if student.math_score is not None and student.math_score < 50:
        low_subjects.append("Matemáticas")
    if student.prog_score is not None and student.prog_score < 50:
        low_subjects.append("Programación")
    if student.db_score is not None and student.db_score < 50:
        low_subjects.append("Base de Datos (BBDD)")
    if student.eng_score is not None and student.eng_score < 50:
        low_subjects.append("Inglés")
        
    # Recommendation flavor
    has_critical_factor = (
        (student.predicted_risk_score is not None and student.predicted_risk_score >= 0.40) or
        (student.attendance is not None and student.attendance < 60) or
        bool(failed_subjects)
    )
    if has_critical_factor:
        subjects_str = ", ".join(low_subjects) if low_subjects else "las asignaturas descendidas"
        risk_pct = int(student.predicted_risk_score * 100) if student.predicted_risk_score is not None else 0
        summary += (
            f"\nObservación del Sistema: El estudiante presenta un factor de RIESGO PRIORITARIO / CRÍTICO de deserción del {risk_pct}%. "
            f"Se aconseja encarecidamente agendar tutorías académicas prioritarias en {subjects_str}, "
            f"y realizar seguimiento psicológico/social dado su perfil de asistencia del {student.attendance}%."
        )
    else:
        summary += "\nObservación del Sistema: El estudiante se mantiene estable con bajo riesgo de deserción escolar."

    return summary

async def upsert_student_embedding(db: Session, student: Student) -> StudentEmbedding:
    """Creates or updates the vector embedding for a single student asynchronously."""
    summary = create_student_summary(db, student)
    vector = await generate_embedding(summary, is_query=False)
    
    existing = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == student.student_id).first()
    if existing:
        existing.summary_text = summary
        existing.embedding = vector
        db_embedding = existing
    else:
        db_embedding = StudentEmbedding(
            student_id=student.student_id,
            summary_text=summary,
            embedding=vector
        )
        db.add(db_embedding)
        
    db.commit()
    return db_embedding

async def sync_embeddings(db: Session, force_reembed: bool = False):
    """Generates embeddings for students asynchronously (optionally re-embeddings existing ones if force_reembed is True)."""
    status = await check_rag_status()
    if not status["embedding_model_installed"]:
        raise Exception("Ollama embedding model not installed/available. Connect Ollama first.")

    students = db.query(Student).all()
    count_synced = 0
    
    for s in students:
        exists = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == s.student_id).first()
        if exists and not force_reembed:
            continue
            
        summary = create_student_summary(db, s)
        vector = await generate_embedding(summary, is_query=False)
        
        if exists:
            exists.summary_text = summary
            exists.embedding = vector
        else:
            db_embedding = StudentEmbedding(
                student_id=s.student_id,
                summary_text=summary,
                embedding=vector
            )
            db.add(db_embedding)
            
        count_synced += 1
        
        if count_synced % 20 == 0:
            db.commit()
            
    db.commit()
    return count_synced

def remove_accents(input_str: str) -> str:
    if not input_str:
        return ""
    import unicodedata
    nfkd_form = unicodedata.normalize('NFKD', str(input_str))
    return "".join([c for c in nfkd_form if not unicodedata.combining(c)])

def build_accent_insensitive_regex(term: str) -> str:
    """Creates a regex pattern matching Spanish vowels and ñ regardless of accents/tildes."""
    vowel_map = {
        'a': '[aáàäâAÁÀÄÂ]',
        'e': '[eéèëêEÉÈËÊ]',
        'i': '[iíìïîIÍÌÏÎ]',
        'o': '[oóòöôOÓÒÖÔ]',
        'u': '[uúùüûUÚÙÜÛ]',
        'n': '[nñNÑ]',
    }
    unaccented = remove_accents(term.strip()).lower()
    parts = []
    for ch in unaccented:
        if ch in vowel_map:
            parts.append(vowel_map[ch])
        elif ch in r'\.^$*+?{}[]|()':
            parts.append('\\' + ch)
        else:
            parts.append(ch)
    return "".join(parts)

_UNACCENT_SUPPORTED = None

def is_unaccent_supported(db: Session) -> bool:
    global _UNACCENT_SUPPORTED
    if _UNACCENT_SUPPORTED is not None:
        return _UNACCENT_SUPPORTED
    try:
        db.execute(text("SELECT unaccent('test')"))
        _UNACCENT_SUPPORTED = True
    except Exception:
        db.rollback()
        _UNACCENT_SUPPORTED = False
    return _UNACCENT_SUPPORTED

def _build_single_term_name_filter(db: Session, term: str):
    clean = (term or "").strip()
    if not clean:
        return None
    unaccented = remove_accents(clean).lower()
    if is_unaccent_supported(db):
        return (
            (func.unaccent(Student.first_name).ilike(f"%{unaccented}%")) |
            (func.unaccent(Student.last_name).ilike(f"%{unaccented}%"))
        )
    try:
        bind = db.get_bind()
        dialect_name = bind.dialect.name if bind else "postgresql"
    except Exception:
        dialect_name = "postgresql"
    if dialect_name == "postgresql":
        pattern = build_accent_insensitive_regex(clean)
        return (
            (Student.first_name.op("~*")(pattern)) |
            (Student.last_name.op("~*")(pattern))
        )
    return (
        (Student.first_name.ilike(f"%{clean}%")) |
        (Student.first_name.ilike(f"%{unaccented}%")) |
        (Student.last_name.ilike(f"%{clean}%")) |
        (Student.last_name.ilike(f"%{unaccented}%"))
    )

def build_name_filter(db: Session, name_str: str):
    """
    Builds a SQLAlchemy filter condition for Student.first_name and Student.last_name
    that matches regardless of accents/tildes and case, supporting single and full names.
    Uses PostgreSQL unaccent if available, otherwise falls back to regex (~*) or term variants.
    """
    clean = (name_str or "").strip()
    if not clean:
        return None

    # Handle multi-word queries (e.g. "Matías González" or "González, Matías")
    words = [w for w in re.sub(r'[^\w\s]', ' ', clean).split() if w]
    if len(words) > 1:
        word_conds = []
        for w in words:
            cond = _build_single_term_name_filter(db, w)
            if cond is not None:
                word_conds.append(cond)
        if word_conds:
            from sqlalchemy import and_
            return and_(*word_conds)

    return _build_single_term_name_filter(db, clean)


def _find_students_by_name_or_history(db: Session, question: str, history: list = None, limit: int = 4):
    """
    Detects if the query or previous conversation history refers to a specific student
    by RUT/ID, Full Name, First/Last name, or conversational coreference (e.g. 'y sus registros diarios?').
    """
    q_norm = remove_accents(question.lower())

    # Helper for unaccented name filter
    def name_filter(name_str):
        return build_name_filter(db, name_str)

    # 1. Direct RUT / Student ID search
    rut_matches = re.findall(r'\b\d{7,9}-[\dkK\d]\b|\b\d{7,9}\b', question)
    if rut_matches:
        for rut in rut_matches:
            found = db.query(Student).filter(Student.student_id.ilike(f"%{rut}%")).all()
            if found:
                return found[:limit]

    # 2. Check for two-word pairs (e.g. "fernando navarro")
    words = [re.sub(r'[^\w]', '', w) for w in q_norm.split()]
    words = [w for w in words if len(w) >= 3]

    for i in range(len(words) - 1):
        w1, w2 = words[i], words[i+1]
        try:
            matched = db.query(Student).filter(
                ((name_filter(w1)) & (name_filter(w2)))
            ).all()
            if matched:
                return matched[:limit]
        except Exception:
            pass

    stop_words = {
        "como", "van", "los", "las", "del", "por", "para", "con", "sin", "sobre", "entre",
        "registros", "diarios", "registro", "diario", "asistencia", "notas", "nota", "promedio",
        "rendimiento", "riesgo", "alumno", "alumnos", "estudiante", "estudiantes", "soldado",
        "soldados", "hablame", "cuentame", "dime", "info", "informacion", "perfil", "estado",
        "cuanto", "cuantos", "cuantas", "tiene", "estan", "esta", "sera", "seria", "todos",
        "saber", "quiero", "puedes", "decir", "cual", "cuales", "quien", "quienes", "mas", "menos",
        "sus", "su", "el", "ella", "ellos", "ellas", "este", "esta", "estos", "estas",
        "ese", "esa", "esos", "esas", "aquel", "aquella", "aquellos", "aquellas", "mismo",
        "misma", "mismos", "mismas", "dicho", "dicha", "dichos", "dichas", "que", "hace",
        "hacen", "cada", "uno", "una", "unos", "unas", "otro", "otra", "otros", "otras",
        "tenemos", "son", "existe", "existen", "ves", "veo", "complicado", "complicada",
        "complicados", "complicadas", "grave", "graves", "mal", "bien", "preocupante",
        "vulnerable", "vulnerables"
    }
    name_candidates = [w for w in words if w not in stop_words and len(w) >= 4]

    # Check if the current question explicitly names a student/group before falling back to history
    has_explicit_name_in_question = False
    for cand in name_candidates:
        try:
            if db.query(Student).filter(name_filter(cand)).first() is not None:
                has_explicit_name_in_question = True
                break
        except Exception:
            pass

    # 3. Follow-up query / conversational coreference with history (e.g. "y sus registros diarios?", "cómo le va?")
    is_followup = any(p in q_norm for p in ["sus", "su", "el", "ella", "este", "esta", "le va", "del mismo", "dicho"]) or len(words) <= 4
    if is_followup and history and not has_explicit_name_in_question:
        for msg in reversed(history):
            content = msg.get("content", "")
            if not content:
                continue
            hist_ruts = re.findall(r'\b\d{7,9}-[\dkK\d]\b', content)
            if hist_ruts:
                for hrut in hist_ruts:
                    hist_matched = db.query(Student).filter(Student.student_id == hrut).all()
                    if hist_matched:
                        return hist_matched[:limit]

            h_words = [re.sub(r'[^\w]', '', hw.lower()) for hw in content.split() if len(hw) >= 3]
            for i in range(len(h_words) - 1):
                hw1, hw2 = h_words[i], h_words[i+1]
                try:
                    matched = db.query(Student).filter(
                        ((name_filter(hw1)) & (name_filter(hw2)))
                    ).all()
                    if matched:
                        return matched[:limit]
                except Exception:
                    pass

    # 4. Check for single word name matches (only for unique single-student matches;
    # multi-student groups like 8 "Matias" are handled by Section B with full count & sorting)
    is_count_query = any(kw in q_norm for kw in [
        "cuanto", "cuantos", "cuanta", "cuantas", "cantidad", "numero", "total", "how many", "count", "number"
    ])
    has_name_filter_kw = any(kw in q_norm for kw in [
        "llamado", "llamados", "llamada", "llamadas", "se llama", "se llaman", "apellidado", "apellidados"
    ])

    if not is_count_query and not has_name_filter_kw:
        for cand in name_candidates:
            try:
                matched = db.query(Student).filter(name_filter(cand)).all()
                if len(matched) == 1:
                    return matched
                if len(matched) > 1:
                    return None
            except Exception:
                pass

    return None

def _try_structured_intent_routing(db: Session, question: str, query_limit: int, history: list = None):
    """
    Attempts to route structured / analytical queries to SQL aggregations or DB queries directly.
    Returns a tuple: (matches, is_aggregate_query, agg_context)
    If no structured intent is detected, matches will be None.
    """
    q_normalized = remove_accents(question.lower())
    q_clean = re.sub(r'[¿?]', '', q_normalized).strip()

    is_count_query = any(kw in q_clean for kw in [
        "cuanto", "cuantos", "cuanta", "cuantas", "cantidad", "numero",
        "total", "how many", "count", "number"
    ])
    has_name_filter_kw = any(kw in q_clean for kw in [
        "llamado", "llamados", "llamada", "llamadas", "se llama", "se llaman",
        "apellidado", "apellidados"
    ])

    # 0. Check direct entity / student name match or follow-up history coreference first
    # If the user is asking to count (e.g. "cuantos alumnos...") or filter by name group ("llamados..."),
    # do not treat it as a single-entity lookup; let SQL aggregation / Section B handle it.
    if not (is_count_query and not re.findall(r'\b\d{7,9}-[\dkK\d]\b|\b\d{7,9}\b', question)) and not has_name_filter_kw:
        specific_students = _find_students_by_name_or_history(db, question, history, query_limit)
        if specific_students:
            matches = []
            for s in specific_students:
                summary = create_student_summary(db, s)
                emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == s.student_id).first()
                if not emb:
                    emb = StudentEmbedding(student_id=s.student_id, summary_text=summary)
                else:
                    emb.summary_text = summary
                matches.append((emb, s))
            return matches, False, ""

    high_risk_keywords = [
        "mas riesgo", "mayor riesgo", "highest risk", "most risk", 
        "alto riesgo", "riesgo critico", "peores alumnos", 
        "mayor probabilidad", "mas propensos",
        "mas complicado", "mas complicados", "mas complicada", "mas complicadas",
        "mas grave", "mas graves", "mas critico", "mas criticos",
        "mas preocupante", "en peligro", "mas vulnerable", "mas vulnerables",
        "peor", "peores"
    ]
    low_risk_keywords = [
        "menos riesgo", "menor riesgo", "lowest risk", "least risk", "bajo riesgo", 
        "estables", "mejores alumnos", "menor probabilidad", "mas seguros"
    ]
    low_attendance_keywords = [
        "baja asistencia", "menor asistencia", "peor asistencia", "lowest attendance", 
        "low attendance", "faltan mas", "menos asisten", "menor porcentaje de asistencia"
    ]
    high_attendance_keywords = [
        "alta asistencia", "mayor asistencia", "mejor asistencia", "highest attendance", 
        "high attendance", "mas asisten", "asisten mas", "mayor porcentaje de asistencia"
    ]
    worst_grades_keywords = [
        "peores notas", "peor rendimiento", "bajas notas", "bajos promedios", 
        "peores promedios", "lowest grades", "worst grades", "worst performance", 
        "reprobados", "reprobando", "rojos", "promedios rojos"
    ]
    best_grades_keywords = [
        "mejores notas", "mejor rendimiento", "altas notas", "altos promedios", 
        "mejores promedios", "highest grades", "best grades", "best performance", 
        "aprobados", "excelentes notas"
    ]

    is_aggregate_query = False
    agg_context = ""
    samples = []
    matches = None

    # Safe name filter helper to avoid exceptions if PostgreSQL unaccent extension is missing
    def safe_name_filter(name_str):
        return build_name_filter(db, name_str)

    name_keywords_list = [
        "apellido", "apellidos", "apellida", "apellidan", "apellidado", "apellidados", 
        "nombre", "nombres", "llamado", "llamada", "llamados", "llamadas", 
        "se llama", "se llaman", "se apellida", "se apellidan", "name", "surname"
    ]
    name_stop_words = {
        "cuantos", "cuantas", "cuanto", "cuanta", "cantidad", "numero", "alumnos", "alumnas",
        "estudiantes", "estudiante", "alumno", "alumna", "persona", "personas", "de", "del",
        "hay", "en", "la", "las", "el", "los", "un", "una", "unos", "unas", "con", "sobre",
        "por", "al", "que", "se", "apellido", "apellidos", "apellida", "apellidan",
        "apellidado", "apellidados", "nombre", "nombres", "llamado", "llamada", "llamados",
        "llamadas", "name", "surname", "tenemos", "tiene", "tienen", "tenia", "son", "es",
        "existe", "existen", "registrados", "registrado", "registradas", "registrada",
        "inscritos", "inscritas", "inscrito", "inscrita", "todos", "todas", "entre",
        "outer", "heaven", "studentbase", "base", "datos",
        "cual", "cuales", "quien", "quienes", "como", "cuando", "donde", "mas", "menos",
        "mayor", "menor", "mejor", "peor", "mejores", "peores", "altas", "bajas", "alto", "bajo",
        "riesgo", "critico", "asistencia", "nota", "notas", "promedio", "promedios",
        "rendimiento", "desercion", "ramo", "ramos", "materia", "materias", "asignatura", "asignaturas",
        "curso", "cursos", "apoyo", "tutoria", "tutorias", "ayuda", "urgente",
        "primer", "primero", "primera", "segundo", "segunda", "ultimo", "ultima", "ultimos", "ultimas",
        "dime", "hablame", "cuentame", "mostrar", "muestrame", "saber", "lista",
        "ves", "veo", "complicado", "complicada", "complicados", "complicadas",
        "grave", "graves", "mal", "bien", "preocupante", "vulnerable", "vulnerables"
    }

    clean_words = [re.sub(r'[^\w]', '', w) for w in q_clean.split()]
    _name_candidates = [w for w in clean_words if w not in name_stop_words and len(w) > 2]
    _has_name_kw = any(kw in q_clean for kw in name_keywords_list)
    _matching_word_exists = False
    _matched_name_term = ""

    if not _has_name_kw and len(_name_candidates) > 0:
        for cand in _name_candidates:
            # Check candidate directly
            try:
                if db.query(Student).filter(safe_name_filter(cand)).first() is not None:
                    _matching_word_exists = True
                    _matched_name_term = cand
                    break
            except Exception:
                pass
            # If plural (e.g. 'marias'), check singular 'maria'
            if cand.endswith('s') and len(cand) > 3:
                singular_cand = cand[:-1]
                try:
                    if db.query(Student).filter(safe_name_filter(singular_cand)).first() is not None:
                        _matching_word_exists = True
                        _matched_name_term = singular_cand
                        break
                except Exception:
                    pass

    # A. Count by risk range / condition (skip if query filters by a specific student name/surname)
    if not (_has_name_kw or _matching_word_exists) and any(r in q_clean for r in ["riesgo", "desercion", "risk", "desertion", "dropout"]) and any(p in q_clean for p in ["cuantos", "cuantas", "cantidad", "numero", "porcentaje", "how many", "count", "number", "percentage"]):
        range_match = re.search(r'(?:entre|rango|de|del|between|range|from)\s+(?:un\s+|el\s+)?(\d+)\s*(?:%|porciento|por\s+ciento|percent)?\s+(?:y|a|al|to|-)\s+(?:un\s+|el\s+)?(\d+)\s*(?:%|porciento|por\s+ciento|percent)?', q_clean)
        less_match = re.search(r'(?:menos\s+(?:de|del)|bajo\s*(?:el)?|menor\s+(?:a|al)|por\s+debajo\s+(?:de|del)|less\s+than|under|below)\s+(\d+)\s*(?:%|porciento|por\s+ciento|percent)?', q_clean)
        more_match = re.search(r'(?:mas\s+(?:de|del)|sobre\s*(?:el)?|mayor\s+(?:a|al)|por\s+encima\s+(?:de|del)|more\s+than|over|above)\s+(\d+)\s*(?:%|porciento|por\s+ciento|percent)?', q_clean)
        
        if range_match:
            low_val = float(range_match.group(1)) / 100.0
            high_val = float(range_match.group(2)) / 100.0
            cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score >= :l AND predicted_risk_score <= :h"), {"l": low_val, "h": high_val}).scalar()
            agg_context = f"Información del Sistema: El número de estudiantes con un riesgo de deserción entre {int(low_val*100)}% y {int(high_val*100)}% es de {cnt}."
            is_aggregate_query = True
        elif less_match:
            val = float(less_match.group(1)) / 100.0
            cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score < :v"), {"v": val}).scalar()
            agg_context = f"Información del Sistema: El número de estudiantes con un riesgo de deserción menor a {int(val*100)}% es de {cnt}."
            is_aggregate_query = True
        elif more_match:
            val = float(more_match.group(1)) / 100.0
            cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score > :v"), {"v": val}).scalar()
            agg_context = f"Información del Sistema: El número de estudiantes con un riesgo de deserción mayor a {int(val*100)}% es de {cnt}."
            is_aggregate_query = True
        else:
            crit_match = any(w in q_clean for w in ["critico", "alto", "elevado", "desercion", "at risk", "critical", "high risk", "dropout"])
            low_match = any(w in q_clean for w in ["bajo", "estable", "seguro", "low risk", "stable", "safe"])
            if crit_match:
                val = 0.50
                cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score >= :v"), {"v": val}).scalar()
                agg_context = f"Información del Sistema: El número de estudiantes con riesgo de deserción crítico o alto (mayor o igual a 50%) es de {cnt}."
                is_aggregate_query = True
            elif low_match:
                val = 0.50
                cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score < :v"), {"v": val}).scalar()
                agg_context = f"Información del Sistema: El número de estudiantes estables o con riesgo bajo (menor al 50%) es de {cnt}."
                is_aggregate_query = True

    # B. Search / Count by name or last name
    elif _has_name_kw or _matching_word_exists:
        name_match = re.search(r'(?:apellido|apellidos|apellida|apellidan|apellidado|apellidados|nombre|nombres|llamado|llamada|llamados|llamadas|se llama|se llaman|se apellida|se apellidan|name|surname)\s+(?:de\s+)?([a-zA-ZáéíóúÁÉÍÓÚñÑ]+)', q_clean)
        name = name_match.group(1).strip() if name_match else (_matched_name_term or (_name_candidates[0] if len(_name_candidates) > 0 else ""))
        
        # Only strip plural 's' or 'es' if original name does NOT match in database
        if name:
            try:
                if db.query(Student).filter(safe_name_filter(name)).first() is None:
                    if name.endswith('s') and len(name) > 3 and db.query(Student).filter(safe_name_filter(name[:-1])).first() is not None:
                        name = name[:-1]
                    elif name.endswith('es') and len(name) > 4 and db.query(Student).filter(safe_name_filter(name[:-2])).first() is not None:
                        name = name[:-2]
            except Exception:
                pass
        
        if name:
            matching_students = db.query(Student).filter(safe_name_filter(name)).all()
            is_high_risk = any(kw in q_clean for kw in high_risk_keywords)
            is_low_risk = any(kw in q_clean for kw in low_risk_keywords)
            is_low_attendance = any(kw in q_clean for kw in low_attendance_keywords)
            is_high_attendance = any(kw in q_clean for kw in high_attendance_keywords)
            is_worst_grades = any(kw in q_clean for kw in worst_grades_keywords)
            is_best_grades = any(kw in q_clean for kw in best_grades_keywords)

            if is_high_risk:
                matching_students.sort(key=lambda s: s.predicted_risk_score if s.predicted_risk_score is not None else 0.0, reverse=True)
            elif is_low_risk:
                matching_students.sort(key=lambda s: s.predicted_risk_score if s.predicted_risk_score is not None else 0.0)
            elif is_low_attendance:
                matching_students.sort(key=lambda s: s.attendance if s.attendance is not None else 0.0)
            elif is_high_attendance:
                matching_students.sort(key=lambda s: s.attendance if s.attendance is not None else 0.0, reverse=True)
            elif is_worst_grades:
                matching_students.sort(key=lambda s: (s.math_score or 0) + (s.prog_score or 0) + (s.db_score or 0) + (s.eng_score or 0))
            elif is_best_grades:
                matching_students.sort(key=lambda s: (s.math_score or 0) + (s.prog_score or 0) + (s.db_score or 0) + (s.eng_score or 0), reverse=True)

            student_names_str = ", ".join([f"{s.first_name} {s.last_name}" for s in matching_students])
            is_count_query = any(kw in q_clean for kw in ["cuantos", "cuantas", "cantidad", "numero", "total", "how many", "count", "number"])
            if is_count_query:
                agg_context = f"Información del Sistema: Se encontraron {len(matching_students)} estudiantes con el nombre o apellido '{name}' en la base de datos: {student_names_str}."
                samples = matching_students[:20]
                is_aggregate_query = True
            else:
                effective_limit = max(query_limit, len(matching_students)) if len(matching_students) <= 20 else max(query_limit, 20)

                agg_context = f"Información del Sistema: Se encontraron {len(matching_students)} estudiantes con el nombre o apellido '{name}' en la base de datos: {student_names_str}."
                samples = matching_students[:effective_limit]
                is_aggregate_query = True
        else:
            matches = []

    # C. Total count / general student population queries
    elif any(s in q_clean for s in ["estudiante", "alumno", "soldado", "student", "recruit", "sample"]) and any(p in q_clean for p in ["total", "cantidad de", "cuantos hay", "cuantos son", "cuantos tenemos", "numero de", "entre todos", "de todos", "todos los", "all", "how many", "count", "number of"]):
        total_count = db.execute(text("SELECT COUNT(*) FROM students")).scalar()
        avg_res = db.execute(text("SELECT AVG(predicted_risk_score), AVG(attendance) FROM students")).first()
        avg_risk = float(avg_res[0]) if avg_res and avg_res[0] is not None else 0.0
        avg_att = float(avg_res[1]) if avg_res and avg_res[1] is not None else 0.0
        
        agg_context = (
            f"Información del Sistema (Resumen de la Población Estudiantil):\n"
            f" - Número total de estudiantes (soldados) en la base de datos: {total_count}.\n"
            f" - Promedio de riesgo de deserción institucional: {round(avg_risk * 100, 1)}%.\n"
            f" - Porcentaje de asistencia promedio general: {round(avg_att, 1)}%.\n"
        )
        is_aggregate_query = True

    # D. Average attendance query
    elif any(a in q_clean for a in ["asistencia", "attendance"]) and any(p in q_clean for p in ["promedio", "media", "average", "general"]):
        avg_att = db.execute(text("SELECT AVG(attendance) FROM students")).scalar()
        agg_context = f"Información del Sistema: El porcentaje de asistencia promedio general en toda la institución es de {round(float(avg_att or 0), 2)}%."
        is_aggregate_query = True

    # E. Average grades query
    elif any(g in q_clean for g in ["promedio", "average"]) and any(w in q_clean for w in ["nota", "rendimiento", "ramo", "asignatura", "materia", "curso", "general", "calificacion", "matematica", "programacion", "base de datos", "bbdd", "ingles", "grade", "performance", "subject", "class", "math", "programming", "database", "english"]):
        avg_scores = db.execute(text("SELECT AVG(math_score), AVG(prog_score), AVG(db_score), AVG(eng_score) FROM students")).first()
        if avg_scores:
            m_avg, p_avg, d_avg, e_avg = avg_scores
            agg_context = (
                f"Información del Sistema: El rendimiento promedio general por asignatura en la institución es:\n"
                f" - Matemáticas: {round(float(m_avg or 0), 1)}%\n"
                f" - Programación: {round(float(p_avg or 0), 1)}%\n"
                f" - Base de Datos (BBDD): {round(float(d_avg or 0), 1)}%\n"
                f" - Inglés: {round(float(e_avg or 0), 1)}%\n"
            )
            is_aggregate_query = True

    # F. Most common / distribution of risk
    elif any(r in q_clean for r in ["riesgo", "desercion", "risk", "desertion", "dropout"]) and any(kw in q_clean for kw in ["mas comun", "mas frecuente", "moda", "distribucion", "tasa de", "promedio", "general", "most common", "frequency", "mode", "distribution", "rate", "average"]):
        mode_res = db.execute(text("""
            SELECT predicted_risk_score, COUNT(*) 
            FROM students 
            GROUP BY predicted_risk_score 
            ORDER BY COUNT(*) DESC, predicted_risk_score 
            LIMIT 1
        """)).first()
        mode_val = float(mode_res[0]) if mode_res else 0.0
        mode_cnt = mode_res[1] if mode_res else 0
        
        agg_res = db.execute(text("SELECT AVG(predicted_risk_score), MIN(predicted_risk_score), MAX(predicted_risk_score), COUNT(*) FROM students")).first()
        avg_val = float(agg_res[0]) if agg_res and agg_res[0] is not None else 0.0
        min_val = float(agg_res[1]) if agg_res and agg_res[1] is not None else 0.0
        max_val = float(agg_res[2]) if agg_res and agg_res[2] is not None else 0.0
        total_cnt = agg_res[3] if agg_res else 0
        
        crit_cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score >= 0.5")).scalar() or 0
        stable_cnt = total_cnt - crit_cnt
        
        agg_context = (
            f"Información del Sistema (Estadísticas Generales de Riesgo de Deserción):\n"
            f" - Total de estudiantes analizados: {total_cnt}\n"
            f" - Probabilidad de deserción promedio: {round(avg_val * 100, 1)}%\n"
            f" - Probabilidad de deserción más común (moda): {int(mode_val * 100)}% (afecta a {mode_cnt} estudiantes, "
            f"es decir, el {round((mode_cnt / total_cnt) * 100, 1) if total_cnt else 0}% del total)\n"
            f" - Rango de riesgo: desde un mínimo de {int(min_val * 100)}% hasta un máximo de {int(max_val * 100)}%\n"
            f" - Estudiantes con riesgo CRÍTICO (>= 50%): {crit_cnt} (el {round((crit_cnt / total_cnt) * 100, 1) if total_cnt else 0}%)\n"
            f" - Estudiantes estables o de bajo riesgo (< 50%): {stable_cnt} (el {round((stable_cnt / total_cnt) * 100, 1) if total_cnt else 0}%)\n"
        )
        is_aggregate_query = True

    # G. Filter intent queries without aggregate
    if not is_aggregate_query and matches is None:
        is_high_risk = any(kw in q_clean for kw in high_risk_keywords)
        is_low_risk = any(kw in q_clean for kw in low_risk_keywords)
        is_low_attendance = any(kw in q_clean for kw in low_attendance_keywords)
        is_high_attendance = any(kw in q_clean for kw in high_attendance_keywords)
        is_worst_grades = any(kw in q_clean for kw in worst_grades_keywords)
        is_best_grades = any(kw in q_clean for kw in best_grades_keywords)

        matches_db = None
        if is_high_risk:
            matches_db = db.query(Student).order_by(Student.predicted_risk_score.desc()).limit(query_limit).all()
        elif is_low_risk:
            matches_db = db.query(Student).order_by(Student.predicted_risk_score.asc()).limit(query_limit).all()
        elif is_low_attendance:
            matches_db = db.query(Student).order_by(Student.attendance.asc()).limit(query_limit).all()
        elif is_high_attendance:
            matches_db = db.query(Student).order_by(Student.attendance.desc()).limit(query_limit).all()
        elif is_worst_grades:
            matches_db = db.query(Student).order_by((Student.math_score + Student.prog_score + Student.db_score + Student.eng_score).asc()).limit(query_limit).all()
        elif is_best_grades:
            matches_db = db.query(Student).order_by((Student.math_score + Student.prog_score + Student.db_score + Student.eng_score).desc()).limit(query_limit).all()

        if matches_db is not None:
            matches = []
            for student in matches_db:
                emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == student.student_id).first()
                if not emb:
                    summary = create_student_summary(db, student)
                    emb = StudentEmbedding(student_id=student.student_id, summary_text=summary)
                matches.append((emb, student))

    # H. Subject-specific support intent (e.g. "necesitan apoyo urgente en Matemáticas")
    if not is_aggregate_query and matches is None:
        is_support = any(kw in q_clean for kw in ["apoyo", "tutoria", "tutorias", "ayuda", "urgente", "necesita", "necesitan", "reprobado", "reprobados", "reprobando", "bajo", "bajos", "peor", "peores", "critico", "riesgo"])
        if is_support:
            matches_db = None
            if any(w in q_clean for w in ["matematica", "matematicas", "math"]):
                matches_db = db.query(Student).filter(Student.predicted_risk_score >= 0.40).order_by(Student.math_score.asc(), Student.predicted_risk_score.desc()).limit(query_limit).all()
                if not matches_db:
                    matches_db = db.query(Student).order_by(Student.math_score.asc()).limit(query_limit).all()
            elif any(w in q_clean for w in ["programacion", "prog"]):
                matches_db = db.query(Student).filter(Student.predicted_risk_score >= 0.40).order_by(Student.prog_score.asc(), Student.predicted_risk_score.desc()).limit(query_limit).all()
                if not matches_db:
                    matches_db = db.query(Student).order_by(Student.prog_score.asc()).limit(query_limit).all()
            elif any(w in q_clean for w in ["base de datos", "bbdd", "database"]):
                matches_db = db.query(Student).filter(Student.predicted_risk_score >= 0.40).order_by(Student.db_score.asc(), Student.predicted_risk_score.desc()).limit(query_limit).all()
                if not matches_db:
                    matches_db = db.query(Student).order_by(Student.db_score.asc()).limit(query_limit).all()
            elif any(w in q_clean for w in ["ingles", "english"]):
                matches_db = db.query(Student).filter(Student.predicted_risk_score >= 0.40).order_by(Student.eng_score.asc(), Student.predicted_risk_score.desc()).limit(query_limit).all()
                if not matches_db:
                    matches_db = db.query(Student).order_by(Student.eng_score.asc()).limit(query_limit).all()

            if matches_db:
                matches = []
                for student in matches_db:
                    emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == student.student_id).first()
                    if not emb:
                        summary = create_student_summary(db, student)
                        emb = StudentEmbedding(student_id=student.student_id, summary_text=summary)
                    matches.append((emb, student))

    if is_aggregate_query:
        matches = []
        for student in samples:
            emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == student.student_id).first()
            if not emb:
                summary = create_student_summary(db, student)
                emb = StudentEmbedding(student_id=student.student_id, summary_text=summary)
            matches.append((emb, student))

    return matches, is_aggregate_query, agg_context

async def query_rag_copilot(db: Session, question: str, limit: int = 4, history: list = None, selected_model: str = None):
    """Retrieves matching students and queries the LLM for a context-aware answer asynchronously."""
    global _LAST_LOADED_LLM_MODEL
    status = await check_rag_status()
    target_model = selected_model if (selected_model and selected_model.strip()) else status.get("llm_model")
    
    if not target_model:
        return {
            "answer": "Error: No se encontró ningún LLM disponible en tu servidor Ollama local (se necesita Mistral Nemo, Llama3.1 o similar).",
            "sources": []
        }

    # Unload previous model if user switched to a different model
    if _LAST_LOADED_LLM_MODEL and _LAST_LOADED_LLM_MODEL != target_model:
        print(f"Descargando modelo anterior '{_LAST_LOADED_LLM_MODEL}' de la memoria para cargar '{target_model}'...")
        await unload_ollama_model(_LAST_LOADED_LLM_MODEL)

    _LAST_LOADED_LLM_MODEL = target_model
    
    # Extract number if present in query, default to limit
    extracted_nums = [int(n) for n in re.findall(r'\b\d+\b', question)]
    query_limit = extracted_nums[0] if extracted_nums else limit
    query_limit = max(1, min(query_limit, 50))

    # Try structured intent routing first (including student entity extraction and conversational history)
    matches, is_aggregate_query, agg_context = _try_structured_intent_routing(db, question, query_limit, history=history)

    # If no structured intent matched, perform vector search using query embedding
    if matches is None:
        query_vector = await generate_embedding(question, is_query=True)
        matches = db.query(StudentEmbedding, Student).join(
            Student, Student.student_id == StudentEmbedding.student_id
        ).order_by(
            StudentEmbedding.embedding.cosine_distance(query_vector)
        ).limit(query_limit).all()
            
    if not matches and not is_aggregate_query:
        # Verificar si la base de datos de embeddings realmente está vacía
        try:
            is_empty = db.query(StudentEmbedding).count() == 0
        except Exception:
            is_empty = True
            
        if is_empty:
            return {
                "answer": "La base de datos de embeddings está vacía. Por favor, sincroniza los datos del RAG primero.",
                "sources": []
            }
        else:
            return {
                "answer": "No se encontraron estudiantes en la base de datos que coincidan con la búsqueda.",
                "sources": []
            }
        
    # 3. Construct prompt context
    context_chunks = []
    if is_aggregate_query and agg_context:
        context_chunks.append(agg_context)
        
    sources = []
    
    for emb, student in matches:
        summary = create_student_summary(db, student)
        context_chunks.append(summary)
        sources.append({
            "student_id": student.student_id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "predicted_risk_score": float(student.predicted_risk_score),
            "attendance": int(student.attendance)
        })
        
    context_str = "\n\n---\n\n".join(context_chunks)
    
    system_prompt = (
        "Eres el Asistente IA de Outer Heaven StudentBase, un asesor académico y estratega de retención estudiantil inteligente, elocuente y analítico.\n"
        "Tu misión es responder preguntas sobre el rendimiento académico, asistencia, registros diarios y riesgo de deserción de los estudiantes basándote en la información provista en el contexto.\n\n"
        "DIRECTRICES DE PERSONALIDAD Y ESTILO:\n"
        "1. TONO FLUIDO, ELOCUENTE Y CONVERSACIONAL: No te limites a entregar solo una lista rígida de viñetas. Habla de forma natural, ejecutiva y cercana. Explica detalladamente qué significan los datos y cómo influyen en el riesgo del estudiante.\n"
        "2. ANÁLISIS CUALITATIVO Y CUANTITATIVO: Analiza las asignaturas con buen rendimiento y aquellas en estado crítico, el comportamiento en campus (asistencia, actividad LMS, conexiones WiFi, entregas a tiempo o atrasadas) y el nivel socioeconómico.\n"
        "3. RECOMENDACIONES Y PLANES DE INTERVENCIÓN: Siempre que un estudiante presente riesgo o ramos descendidos, propón recomendaciones pedagógicas concretas (ej. tutorías focalizadas, alertas tempranas, acompañamiento psicopedagógico o entrevistas con dirección de carrera).\n"
        "4. EXHAUSTIVIDAD EN CONSULTAS GRUPALES: Si te piden listas de estudiantes, resume a todos los que cumplan la condición en el contexto y concluye con una síntesis comparativa global.\n"
        "5. FORMATO MARKDOWN IMPECABLE: Emplea títulos claros, viñetas elegantes para cifras clave y párrafos fluidos y bien articulados.\n"
        "6. GESTIÓN MULTITURNO E INDEPENDENCIA DE CONSULTAS: Cada pregunta del usuario en el chat puede consultar por un estudiante, género o grupo completamente distinto (por ejemplo, preguntar primero por 'Fernando' y luego por 'Fernanda', o por diferentes asignaturas o riesgos). Trata cada consulta con los datos vigentes provistos sin mezclar con los nombres anteriores. NUNCA asumas que una nueva pregunta sobre un nombre distinto es una corrección ni que hubo un error previo; jamás te disculpes ni digas 'Tienes razón, hay un error' o 'hay errores en la tabla anterior' a menos que el usuario explícitamente afirme que cometiste una equivocación. Responde de forma directa, certera y concisa a la pregunta actual utilizando el contexto provisto para dicha pregunta."
    )
    
    user_prompt = (
        f"[Información del Sistema para esta consulta]:\n{context_str}\n\n"
        f"Pregunta actual del Usuario: {question}\n\n"
        f"Respuesta directa a la pregunta actual:"
    )
    
    # 4. Generate answer from LLM
    try:
        messages_for_llm = [{"role": "system", "content": system_prompt}]
        if history:
            for msg in history:
                messages_for_llm.append({"role": msg["role"], "content": msg["content"]})
        messages_for_llm.append({"role": "user", "content": user_prompt})
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{get_ollama_url()}/api/chat",
                json={
                    "model": target_model,
                    "messages": messages_for_llm,
                    "stream": False,
                    "options": {
                        "num_ctx": 16384
                    }
                },
                timeout=60.0
            )
            if response.status_code == 200:
                result = response.json()
                answer = result.get("message", {}).get("content", "No se generó respuesta.")
                
                return {
                    "answer": answer,
                    "sources": sources,
                    "show_sources": bool(sources),
                    "model_used": target_model
                }
            
    except Exception as e:
        print(f"Error querying LLM: {e}")
        # Fallback to /api/generate
        try:
            history_text = ""
            if history:
                for msg in history:
                    role_name = "Usuario" if msg["role"] == "user" else "Asistente"
                    history_text += f"{role_name}: {msg['content']}\n\n"
            
            full_prompt = history_text + user_prompt
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{get_ollama_url()}/api/generate",
                    json={
                        "model": target_model,
                        "system": system_prompt,
                        "prompt": full_prompt,
                        "stream": False,
                        "options": {
                            "num_ctx": 16384
                        }
                    },
                    timeout=60.0
                )
                if response.status_code == 200:
                    result = response.json()
                    answer = result.get("response", "No se generó respuesta.")
                    return {
                        "answer": answer,
                        "sources": sources,
                        "show_sources": bool(sources),
                        "model_used": target_model
                    }
        except Exception as inner_e:
            return {
                "answer": f"Error al generar respuesta desde Ollama: {inner_e}",
                "sources": sources,
                "show_sources": True
            }

async def stream_rag_copilot(
    db: Session,
    question: str,
    limit: int = 4,
    history: list = None,
    selected_model: str = None
) -> AsyncGenerator[str, None]:
    """
    Streams the LLM response in real-time token by token using Server-Sent Events (SSE).
    Yields:
      - event: sources with JSON containing matched students and model info
      - event: token with JSON containing individual generated text chunks
      - event: done with final status
    """
    global _LAST_LOADED_LLM_MODEL
    status = await check_rag_status()
    target_model = selected_model if (selected_model and selected_model.strip()) else status.get("llm_model")

    if not target_model:
        yield f"event: error\ndata: {json.dumps({'error': 'No se encontró ningún LLM disponible en Ollama.'})}\n\n"
        return

    # Model switching management
    if _LAST_LOADED_LLM_MODEL and _LAST_LOADED_LLM_MODEL != target_model:
        await unload_ollama_model(_LAST_LOADED_LLM_MODEL)

    _LAST_LOADED_LLM_MODEL = target_model

    # Extract query limit
    extracted_nums = [int(n) for n in re.findall(r'\b\d+\b', question)]
    query_limit = extracted_nums[0] if extracted_nums else limit
    query_limit = max(1, min(query_limit, 50))

    # Structured intent routing or vector search (including student entity extraction and conversational history)
    matches, is_aggregate_query, agg_context = _try_structured_intent_routing(db, question, query_limit, history=history)

    if matches is None:
        try:
            query_vector = await generate_embedding(question, is_query=True)
            matches = db.query(StudentEmbedding, Student).join(
                Student, Student.student_id == StudentEmbedding.student_id
            ).order_by(
                StudentEmbedding.embedding.cosine_distance(query_vector)
            ).limit(query_limit).all()
        except Exception as emb_err:
            print(f"Error in vector similarity search: {emb_err}")
            matches = []

    # Format sources and context
    sources = []
    context_chunks = []
    if is_aggregate_query and agg_context:
        context_chunks.append(agg_context)

    if matches:
        for emb, student in matches:
            summary = create_student_summary(db, student)
            context_chunks.append(summary)
            sources.append({
                "student_id": student.student_id,
                "first_name": student.first_name,
                "last_name": student.last_name,
                "predicted_risk_score": float(student.predicted_risk_score),
                "attendance": int(student.attendance)
            })

    # Emit sources event first
    yield f"event: sources\ndata: {json.dumps({'sources': sources, 'model_used': target_model})}\n\n"

    if not matches and not is_aggregate_query:
        try:
            is_empty = db.query(StudentEmbedding).count() == 0
        except Exception:
            is_empty = True
        msg = "La base de datos de embeddings está vacía. Por favor, sincroniza los datos del RAG primero." if is_empty else "No se encontraron estudiantes que coincidan con la búsqueda."
        yield f"event: token\ndata: {json.dumps({'token': msg})}\n\n"
        yield f"event: done\ndata: {json.dumps({'done': True})}\n\n"
        return

    context_str = "\n\n---\n\n".join(context_chunks)

    system_prompt = (
        "Eres el Asistente IA de Outer Heaven StudentBase, un asesor académico y estratega de retención estudiantil inteligente, elocuente y analítico.\n"
        "Tu misión es responder preguntas sobre el rendimiento académico, asistencia, registros diarios y riesgo de deserción de los estudiantes basándote en la información provista en el contexto.\n\n"
        "DIRECTRICES DE PERSONALIDAD Y ESTILO:\n"
        "1. TONO FLUIDO, ELOCUENTE Y CONVERSACIONAL: No te limites a entregar solo una lista rígida de viñetas. Habla de forma natural, ejecutiva y cercana. Explica detalladamente qué significan los datos y cómo influyen en el riesgo del estudiante.\n"
        "2. ANÁLISIS CUALITATIVO Y CUANTITATIVO: Analiza las asignaturas con buen rendimiento y aquellas en estado crítico, el comportamiento en campus (asistencia, actividad LMS, conexiones WiFi, entregas a tiempo o atrasadas) y el nivel socioeconómico.\n"
        "3. RECOMENDACIONES Y PLANES DE INTERVENCIÓN: Siempre que un estudiante presente riesgo o ramos descendidos, propón recomendaciones pedagógicas concretas (ej. tutorías focalizadas, alertas tempranas, acompañamiento psicopedagógico o entrevistas con dirección de carrera).\n"
        "4. EXHAUSTIVIDAD EN CONSULTAS GRUPALES: Si te piden listas de estudiantes, resume a todos los que cumplan la condición en el contexto y concluye con una síntesis comparativa global.\n"
        "5. FORMATO MARKDOWN IMPECABLE: Emplea títulos claros, viñetas elegantes para cifras clave y párrafos fluidos y bien articulados.\n"
        "6. GESTIÓN MULTITURNO E INDEPENDENCIA DE CONSULTAS: Cada pregunta del usuario en el chat puede consultar por un estudiante, género o grupo completamente distinto (por ejemplo, preguntar primero por 'Fernando' y luego por 'Fernanda', o por diferentes asignaturas o riesgos). Trata cada consulta con los datos vigentes provistos sin mezclar con los nombres anteriores. NUNCA asumas que una nueva pregunta sobre un nombre distinto es una corrección ni que hubo un error previo; jamás te disculpes ni digas 'Tienes razón, hay un error' o 'hay errores en la tabla anterior' a menos que el usuario explícitamente afirme que cometiste una equivocación. Responde de forma directa, certera y concisa a la pregunta actual utilizando el contexto provisto para dicha pregunta."
    )

    user_prompt = (
        f"[Información del Sistema para esta consulta]:\n{context_str}\n\n"
        f"Pregunta actual del Usuario: {question}\n\n"
        f"Respuesta directa a la pregunta actual:"
    )

    messages_for_llm = [{"role": "system", "content": system_prompt}]
    if history:
        for msg in history:
            messages_for_llm.append({"role": msg["role"], "content": msg["content"]})
    messages_for_llm.append({"role": "user", "content": user_prompt})

    ollama_url = get_ollama_url()
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{ollama_url}/api/chat",
                json={
                    "model": target_model,
                    "messages": messages_for_llm,
                    "stream": True,
                    "options": {"num_ctx": 16384}
                }
            ) as response:
                if response.status_code == 200:
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                            token = chunk.get("message", {}).get("content", "")
                            if token:
                                yield f"event: token\ndata: {json.dumps({'token': token})}\n\n"
                            if chunk.get("done", False):
                                break
                        except Exception:
                            pass
                else:
                    # Fallback to non-streaming chat if streaming endpoint had error
                    yield f"event: error\ndata: {json.dumps({'error': f'Error en Ollama HTTP {response.status_code}'})}\n\n"
    except Exception as e:
        print(f"Error streaming from Ollama: {e}")
        yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    yield f"event: done\ndata: {json.dumps({'done': True})}\n\n"
