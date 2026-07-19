import json
import re
import urllib.request
import urllib.error
from sqlalchemy import text
from sqlalchemy.orm import Session
from models import Student, StudentEmbedding

OLLAMA_URL = "http://localhost:11434"
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"

def get_ollama_models():
    """Retrieves list of downloaded models in local Ollama."""
    try:
        req = urllib.request.Request(f"{OLLAMA_URL}/api/tags")
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode('utf-8'))
            return [m['name'] for m in data.get('models', [])]
    except Exception:
        return []

def pull_ollama_model(model_name: str):
    """Triggers model download in Ollama."""
    try:
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/pull",
            data=json.dumps({"name": model_name, "stream": False}).encode('utf-8'),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=120) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as e:
        print(f"Error pulling model {model_name}: {e}")
        return None

def check_rag_status():
    """Checks connection to Ollama and ensures the embedding model is present."""
    models = get_ollama_models()
    if not models:
        return {
            "status": "Ollama Offline",
            "message": "No se pudo conectar a Ollama en http://localhost:11434. Asegúrate de que esté iniciado.",
            "embedding_model": DEFAULT_EMBEDDING_MODEL,
            "embedding_model_installed": False,
            "llm_model": None
        }
    
    # Check for embedding model
    embed_installed = any(DEFAULT_EMBEDDING_MODEL in m for m in models)
    if not embed_installed:
        # Attempt to auto-pull the embedding model (as it's small)
        print(f"Embedding model '{DEFAULT_EMBEDDING_MODEL}' not found. Attempting auto-pull...")
        pull_ollama_model(DEFAULT_EMBEDDING_MODEL)
        models = get_ollama_models()
        embed_installed = any(DEFAULT_EMBEDDING_MODEL in m for m in models)

    # Select LLM model
    # Priority: 1. mistral-nemo (Q8), 2. mistral-nemo (any), 3. llama3.1, 4. llama3, 5. mistral, 6. anything else available
    selected_llm = None
    # 1. First priority: Mistral Nemo with Q8 quantization
    for name in models:
        if "nomic" in name or "embed" in name:
            continue
        if "mistral-nemo" in name and "q8" in name:
            selected_llm = name
            break

    # 2. Second priority: Standard Mistral Nemo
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

def generate_embedding(text_to_embed: str) -> list:
    """Queries local Ollama to embed the text summary."""
    try:
        # We try the legacy /api/embeddings first, then fallback to /api/embed
        req_data = json.dumps({
            "model": DEFAULT_EMBEDDING_MODEL,
            "prompt": text_to_embed
        }).encode('utf-8')
        
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/embeddings",
            data=req_data,
            headers={"Content-Type": "application/json"}
        )
        
        with urllib.request.urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result.get("embedding")
    except urllib.error.HTTPError:
        # Fallback to /api/embed if 404 or other HTTP error
        try:
            req_data = json.dumps({
                "model": DEFAULT_EMBEDDING_MODEL,
                "input": text_to_embed
            }).encode('utf-8')
            
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/embed",
                data=req_data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode('utf-8'))
                embeddings = result.get("embeddings")
                if embeddings and len(embeddings) > 0:
                    return embeddings[0]
        except Exception as inner_e:
            print(f"Fallback embedding generation failed: {inner_e}")
            raise inner_e
    except Exception as e:
        print(f"Embedding generation failed: {e}")
        raise e

def create_student_summary(db: Session, student: Student) -> str:
    """Generates a rich textual summary describing a student's full state."""
    # Fetch academic history stats using raw SQL
    history_query = text("SELECT subject_name, status FROM academic_history WHERE student_id = :sid")
    history = db.execute(history_query, {"sid": student.student_id}).all()
    failed_subjects = [h[0] for h in history if h[1] == "Reprobado"]
    passed_count = len([h for h in history if h[1] == "Aprobado"])
    total_subjects = len(history)

    # Fetch daily log aggregates using raw SQL
    logs_query = text("""
        SELECT COALESCE(SUM(lms_logins), 0), COALESCE(SUM(campus_wifi_minutes), 0), COALESCE(SUM(late_submissions), 0)
        FROM daily_activity_logs WHERE student_id = :sid
    """)
    log_stats = db.execute(logs_query, {"sid": student.student_id}).first()
    total_lms = log_stats[0] if log_stats else 0
    total_wifi = log_stats[1] if log_stats else 0
    total_late = log_stats[2] if log_stats else 0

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
    
    # Recommendation flavor
    if student.predicted_risk_score > 0.50:
        summary += (
            f"\nObservación del Sistema: El estudiante presenta un RIESGO CRÍTICO de deserción del {int(student.predicted_risk_score * 100)}%. "
            f"Se aconseja encarecidamente agendar tutorías académicas prioritarias en Matemáticas y Base de Datos, "
            f"y realizar seguimiento psicológico/social dado su perfil de asistencia del {student.attendance}%."
        )
    else:
        summary += "\nObservación del Sistema: El estudiante se mantiene estable con bajo riesgo de deserción escolar."

    return summary

def sync_embeddings(db: Session):
    """Generates embeddings for any students who do not have one cached."""
    status = check_rag_status()
    if not status["embedding_model_installed"]:
        raise Exception("Ollama embedding model not installed/available. Connect Ollama first.")

    students = db.query(Student).all()
    count_synced = 0
    
    for s in students:
        # Check if already exists
        exists = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == s.student_id).first()
        if exists:
            continue
            
        summary = create_student_summary(db, s)
        vector = generate_embedding(summary)
        
        db_embedding = StudentEmbedding(
            student_id=s.student_id,
            summary_text=summary,
            embedding=vector
        )
        db.add(db_embedding)
        count_synced += 1
        
        # Commit periodically
        if count_synced % 20 == 0:
            db.commit()
            
    db.commit()
    return count_synced

def remove_accents(input_str: str) -> str:
    import unicodedata
    nfkd_form = unicodedata.normalize('NFKD', input_str)
    return "".join([c for c in nfkd_form if not unicodedata.combining(c)])

def query_rag_copilot(db: Session, question: str, limit: int = 4):
    """Retrieves matching students and queries the LLM for a context-aware answer."""
    status = check_rag_status()
    if not status["llm_model"]:
        return {
            "answer": "Error: No se encontró ningún LLM disponible en tu servidor Ollama local (se necesita Mistral Nemo, Llama3.1 o similar).",
            "sources": []
        }
    
    # Extract number if present in query, default to limit
    extracted_nums = [int(n) for n in re.findall(r'\b\d+\b', question)]
    query_limit = extracted_nums[0] if extracted_nums else limit
    # Cap between 1 and 20 to prevent overload
    query_limit = max(1, min(query_limit, 20))

    # Detect structured / analytical query intents (normalize to remove accents/tildes)
    q_normalized = remove_accents(question.lower())
    q_clean = re.sub(r'[¿?]', '', q_normalized).strip()
    
    # 1. Highest Risk
    high_risk_keywords = [
        "mas riesgo", "mayor riesgo", "highest risk", "most risk", 
        "alto riesgo", "riesgo critico", "peores alumnos", 
        "mayor probabilidad", "mas propensos"
    ]
    # 2. Lowest Risk
    low_risk_keywords = [
        "menos riesgo", "menor riesgo", "lowest risk", "least risk", "bajo riesgo", 
        "estables", "mejores alumnos", "menor probabilidad", "mas seguros"
    ]
    # 3. Lowest Attendance
    low_attendance_keywords = [
        "baja asistencia", "menor asistencia", "peor asistencia", "lowest attendance", 
        "low attendance", "faltan mas", "menos asisten", "menor porcentaje de asistencia"
    ]
    # 4. Highest Attendance
    high_attendance_keywords = [
        "alta asistencia", "mayor asistencia", "mejor asistencia", "highest attendance", 
        "high attendance", "mas asisten", "asisten mas", "mayor porcentaje de asistencia"
    ]
    # 5. Worst Grades / Performance
    worst_grades_keywords = [
        "peores notas", "peor rendimiento", "bajas notas", "bajos promedios", 
        "peores promedios", "lowest grades", "worst grades", "worst performance", 
        "reprobados", "reprobando", "rojos", "promedios rojos"
    ]
    # 6. Best Grades / Performance
    best_grades_keywords = [
        "mejores notas", "mejor rendimiento", "altas notas", "altos promedios", 
        "mejores promedios", "highest grades", "best grades", "best performance", 
        "aprobados", "excelentes notas"
    ]

    is_aggregate_query = False
    agg_context = ""
    samples = []
    
    # Pre-calculate variables for name/last name query routing
    _name_candidates = [w for w in q_clean.split() if w not in ["cuantos", "cuantas", "cantidad", "numero", "alumnos", "estudiantes", "de", "hay", "en", "la", "base", "datos", "del", "el", "los", "un", "con", "sobre", "por", "al"] and len(w) > 2]
    _has_name_kw = any(kw in q_clean for kw in ["apellido", "nombre", "llamado", "se llama", "name", "last name", "surname"])
    _matching_word_exists = False
    if not _has_name_kw and len(_name_candidates) > 0:
        _test_word = _name_candidates[0]
        _matching_word_exists = db.query(Student).filter(
            (Student.first_name.ilike(f"%{_test_word}%")) |
            (Student.last_name.ilike(f"%{_test_word}%"))
        ).first() is not None
    
    # A. Count by risk range / condition (e.g. "cuantos estudiantes tienen entre 0 y 30 porciento de riesgo?")
    if any(r in q_clean for r in ["riesgo", "desercion", "risk", "desertion", "dropout"]) and any(p in q_clean for p in ["cuantos", "cuantas", "cantidad", "numero", "porcentaje", "how many", "count", "number", "percentage"]):
        # Robust regexes for ranges, less than, and more than, supporting optional percentages and articles (el, un, del, al)
        range_match = re.search(r'(?:entre|rango|de|del|between|range|from)\s+(?:un\s+|el\s+)?(\d+)\s*(?:%|porciento|por\s+ciento|percent)?\s+(?:y|a|al|to|-)\s+(?:un\s+|el\s+)?(\d+)\s*(?:%|porciento|por\s+ciento|percent)?', q_clean)
        less_match = re.search(r'(?:menos\s+(?:de|del)|bajo\s*(?:el)?|menor\s+(?:a|al)|por\s+debajo\s+(?:de|del)|less\s+than|under|below)\s+(\d+)\s*(?:%|porciento|por\s+ciento|percent)?', q_clean)
        more_match = re.search(r'(?:mas\s+(?:de|del)|sobre\s*(?:el)?|mayor\s+(?:a|al)|por\s+encima\s+(?:de|del)|more\s+than|over|above)\s+(\d+)\s*(?:%|porciento|por\s+ciento|percent)?', q_clean)
        
        if range_match:
            low_val = float(range_match.group(1)) / 100.0
            high_val = float(range_match.group(2)) / 100.0
            cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score >= :l AND predicted_risk_score <= :h"), {"l": low_val, "h": high_val}).scalar()
            agg_context = f"Información del Sistema: El número de estudiantes con un riesgo de deserción entre {int(low_val*100)}% y {int(high_val*100)}% es de {cnt}."
            samples = db.query(Student).filter(Student.predicted_risk_score >= low_val, Student.predicted_risk_score <= high_val).limit(3).all()
            is_aggregate_query = True
        elif less_match:
            val = float(less_match.group(1)) / 100.0
            cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score < :v"), {"v": val}).scalar()
            agg_context = f"Información del Sistema: El número de estudiantes con un riesgo de deserción menor a {int(val*100)}% es de {cnt}."
            samples = db.query(Student).filter(Student.predicted_risk_score < val).limit(3).all()
            is_aggregate_query = True
        elif more_match:
            val = float(more_match.group(1)) / 100.0
            cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score > :v"), {"v": val}).scalar()
            agg_context = f"Información del Sistema: El número de estudiantes con un riesgo de deserción mayor a {int(val*100)}% es de {cnt}."
            samples = db.query(Student).filter(Student.predicted_risk_score > val).limit(3).all()
            is_aggregate_query = True
        else:
            # Fallback counts for high risk / low risk status queries without explicit numbers
            crit_match = any(w in q_clean for w in ["critico", "alto", "elevado", "desercion", "at risk", "critical", "high risk", "dropout"])
            low_match = any(w in q_clean for w in ["bajo", "estable", "seguro", "low risk", "stable", "safe"])
            if crit_match:
                val = 0.50
                cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score >= :v"), {"v": val}).scalar()
                agg_context = f"Información del Sistema: El número de estudiantes con riesgo de deserción crítico o alto (mayor o igual a 50%) es de {cnt}."
                samples = db.query(Student).filter(Student.predicted_risk_score >= val).limit(3).all()
                is_aggregate_query = True
            elif low_match:
                val = 0.50
                cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score < :v"), {"v": val}).scalar()
                agg_context = f"Información del Sistema: El número de estudiantes estables o con riesgo bajo (menor al 50%) es de {cnt}."
                samples = db.query(Student).filter(Student.predicted_risk_score < val).limit(3).all()
                is_aggregate_query = True
    # B. Search / Count by name or last name (e.g. "cuantos alumnos de apellido sepulveda hay?")
    elif _has_name_kw or _matching_word_exists:
        name_match = re.search(r'(?:apellido|nombre|llamado|se llama|name|last name|surname)\s+([a-zA-ZáéíóúÁÉÍÓÚñÑ]+)', q_clean)
        if name_match:
            name = name_match.group(1).strip()
        else:
            name = _name_candidates[0] if len(_name_candidates) > 0 else ""
        
        if name:
            matching_students = db.query(Student).filter(
                (Student.first_name.ilike(f"%{name}%")) | 
                (Student.last_name.ilike(f"%{name}%"))
            ).all()
            
            is_count_query = any(kw in q_clean for kw in ["cuantos", "cuantas", "cantidad", "numero", "how many", "count", "number"])
            if is_count_query:
                agg_context = f"Información del Sistema: Se encontraron {len(matching_students)} estudiantes con el nombre o apellido '{name}' en la base de datos."
                samples = matching_students[:10]
                is_aggregate_query = True
            else:
                matches = []
                for student in matching_students[:query_limit]:
                    emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == student.student_id).first()
                    if not emb:
                        summary = create_student_summary(db, student)
                        emb = StudentEmbedding(student_id=student.student_id, summary_text=summary)
                    matches.append((emb, student))
        else:
            matches = []

    # C. Total count / general student population queries
    elif any(s in q_clean for s in ["estudiante", "alumno", "soldado", "student", "recruit", "sample"]) and any(p in q_clean for p in ["total", "cantidad de", "cuantos hay", "cuantos son", "cuantos tenemos", "numero de", "entre todos", "de todos", "todos los", "all", "how many", "count", "number of"]):
        total_count = db.execute(text("SELECT COUNT(*) FROM students")).scalar()
        
        # Calculate overview stats for general context
        avg_res = db.execute(text("SELECT AVG(predicted_risk_score), AVG(attendance) FROM students")).first()
        avg_risk = float(avg_res[0]) if avg_res and avg_res[0] is not None else 0.0
        avg_att = float(avg_res[1]) if avg_res and avg_res[1] is not None else 0.0
        
        agg_context = (
            f"Información del Sistema (Resumen de la Población Estudiantil):\n"
            f" - Número total de estudiantes (soldados) en la base de datos: {total_count}.\n"
            f" - Promedio de riesgo de deserción institucional: {round(avg_risk * 100, 1)}%.\n"
            f" - Porcentaje de asistencia promedio general: {round(avg_att, 1)}%.\n"
        )
        samples = db.query(Student).limit(3).all()
        is_aggregate_query = True

    # C. Average attendance query
    elif any(a in q_clean for a in ["asistencia", "attendance"]) and any(p in q_clean for p in ["promedio", "media", "average", "general"]):
        avg_att = db.execute(text("SELECT AVG(attendance) FROM students")).scalar()
        agg_context = f"Información del Sistema: El porcentaje de asistencia promedio general en toda la institución es de {round(float(avg_att), 2)}%."
        samples = db.query(Student).order_by(Student.attendance.asc()).limit(3).all()
        is_aggregate_query = True

    # D. Average grades query
    elif any(g in q_clean for g in ["promedio", "average"]) and any(w in q_clean for w in ["nota", "rendimiento", "ramo", "asignatura", "materia", "curso", "general", "calificacion", "matematica", "programacion", "base de datos", "bbdd", "ingles", "grade", "performance", "subject", "class", "math", "programming", "database", "english"]):
        avg_scores = db.execute(text("SELECT AVG(math_score), AVG(prog_score), AVG(db_score), AVG(eng_score) FROM students")).first()
        if avg_scores:
            m_avg, p_avg, d_avg, e_avg = avg_scores
            agg_context = (
                f"Información del Sistema: El rendimiento promedio general por asignatura en la institución es:\n"
                f" - Matemáticas: {round(float(m_avg), 1)}%\n"
                f" - Programación: {round(float(p_avg), 1)}%\n"
                f" - Base de Datos (BBDD): {round(float(d_avg), 1)}%\n"
                f" - Inglés: {round(float(e_avg), 1)}%\n"
            )
            samples = db.query(Student).limit(3).all()
            is_aggregate_query = True

    # E. Most common / distribution of risk
    elif any(r in q_clean for r in ["riesgo", "desercion", "risk", "desertion", "dropout"]) and any(kw in q_clean for kw in ["mas comun", "mas frecuente", "moda", "distribucion", "tasa de", "promedio", "general", "most common", "frequency", "mode", "distribution", "rate", "average"]):
        # 1. Mode risk score
        mode_res = db.execute(text("""
            SELECT predicted_risk_score, COUNT(*) 
            FROM students 
            GROUP BY predicted_risk_score 
            ORDER BY COUNT(*) DESC, predicted_risk_score 
            LIMIT 1
        """)).first()
        mode_val = float(mode_res[0]) if mode_res else 0.0
        mode_cnt = mode_res[1] if mode_res else 0
        
        # 2. Avg, min, max risk
        agg_res = db.execute(text("SELECT AVG(predicted_risk_score), MIN(predicted_risk_score), MAX(predicted_risk_score), COUNT(*) FROM students")).first()
        avg_val = float(agg_res[0]) if agg_res and agg_res[0] is not None else 0.0
        min_val = float(agg_res[1]) if agg_res and agg_res[1] is not None else 0.0
        max_val = float(agg_res[2]) if agg_res and agg_res[2] is not None else 0.0
        total_cnt = agg_res[3] if agg_res else 0
        
        # 3. Counts by level
        crit_cnt = db.execute(text("SELECT COUNT(*) FROM students WHERE predicted_risk_score >= 0.5")).scalar()
        stable_cnt = total_cnt - crit_cnt
        
        agg_context = (
            f"Información del Sistema (Estadísticas Generales de Riesgo de Deserción):\n"
            f" - Total de estudiantes analizados: {total_cnt}\n"
            f" - Probabilidad de deserción promedio: {round(avg_val * 100, 1)}%\n"
            f" - Probabilidad de deserción más común (moda): {int(mode_val * 100)}% (afecta a {mode_cnt} estudiantes, "
            f"es decir, el {round((mode_cnt / total_cnt) * 100, 1)}% del total)\n"
            f" - Rango de riesgo: desde un mínimo de {int(min_val * 100)}% hasta un máximo de {int(max_val * 100)}%\n"
            f" - Estudiantes con riesgo CRÍTICO (>= 50%): {crit_cnt} (el {round((crit_cnt / total_cnt) * 100, 1)}%)\n"
            f" - Estudiantes estables o de bajo riesgo (< 50%): {stable_cnt} (el {round((stable_cnt / total_cnt) * 100, 1)}%)\n"
        )
        samples = db.query(Student).order_by(Student.predicted_risk_score.desc()).limit(3).all()
        is_aggregate_query = True

    if is_aggregate_query:
        matches = []
        for student in samples:
            emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == student.student_id).first()
            if not emb:
                summary = create_student_summary(db, student)
                emb = StudentEmbedding(student_id=student.student_id, summary_text=summary)
            matches.append((emb, student))
    else:
        # Check structured / analytical query intents
        is_high_risk = any(kw in q_clean for kw in high_risk_keywords)
        is_low_risk = any(kw in q_clean for kw in low_risk_keywords)
        is_low_attendance = any(kw in q_clean for kw in low_attendance_keywords)
        is_high_attendance = any(kw in q_clean for kw in high_attendance_keywords)
        is_worst_grades = any(kw in q_clean for kw in worst_grades_keywords)
        is_best_grades = any(kw in q_clean for kw in best_grades_keywords)

        if is_high_risk:
            matches_db = db.query(Student).order_by(Student.predicted_risk_score.desc()).limit(query_limit).all()
        elif is_low_risk:
            matches_db = db.query(Student).order_by(Student.predicted_risk_score.asc()).limit(query_limit).all()
        elif is_low_attendance:
            matches_db = db.query(Student).order_by(Student.attendance.asc()).limit(query_limit).all()
        elif is_high_attendance:
            matches_db = db.query(Student).order_by(Student.attendance.desc()).limit(query_limit).all()
        elif is_worst_grades:
            # Sort by average score ascending (lowest first)
            matches_db = db.query(Student).order_by((Student.math_score + Student.prog_score + Student.db_score + Student.eng_score).asc()).limit(query_limit).all()
        elif is_best_grades:
            # Sort by average score descending (highest first)
            matches_db = db.query(Student).order_by((Student.math_score + Student.prog_score + Student.db_score + Student.eng_score).desc()).limit(query_limit).all()
        
        # If structured intent matched, look up or fallback to embedding summary
        if is_high_risk or is_low_risk or is_low_attendance or is_high_attendance or is_worst_grades or is_best_grades:
            matches = []
            for student in matches_db:
                emb = db.query(StudentEmbedding).filter(StudentEmbedding.student_id == student.student_id).first()
                if not emb:
                    summary = create_student_summary(db, student)
                    emb = StudentEmbedding(student_id=student.student_id, summary_text=summary)
                matches.append((emb, student))
        else:
            # 1. Embed query
            query_vector = generate_embedding(question)
            
            # 2. Retrieve top matching student records using pgvector cosine similarity
            matches = db.query(StudentEmbedding, Student).join(
                Student, Student.student_id == StudentEmbedding.student_id
            ).order_by(
                StudentEmbedding.embedding.cosine_distance(query_vector)
            ).limit(query_limit).all()
            
    if not matches and not is_aggregate_query:
        return {
            "answer": "La base de datos de embeddings está vacía. Por favor, sincroniza los datos del RAG primero.",
            "sources": []
        }
        
    # 3. Construct prompt context
    context_chunks = []
    if is_aggregate_query and agg_context:
        context_chunks.append(agg_context)
        
    sources = []
    
    for emb, student in matches:
        context_chunks.append(emb.summary_text)
        sources.append({
            "student_id": student.student_id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "predicted_risk_score": float(student.predicted_risk_score),
            "attendance": int(student.attendance)
        })
        
    context_str = "\n\n---\n\n".join(context_chunks)
    
    system_prompt = (
        "Eres el Asistente IA de Outer Heaven StudentBase, un sistema avanzado de retención estudiantil.\n"
        "Tu misión es responder preguntas sobre el rendimiento, asistencia y riesgo de deserción de los estudiantes "
        "basándote ÚNICAMENTE en la información provista en el contexto.\n"
        "Sé preciso, objetivo, analítico y estructura tus respuestas de manera profesional.\n"
        "Si no tienes información suficiente para responder, dilo honestamente."
    )
    
    user_prompt = (
        f"Contexto de Estudiantes:\n{context_str}\n\n"
        f"Pregunta del Usuario: {question}\n\n"
        f"Respuesta analítica:"
    )
    
    # 4. Generate answer from LLM
    try:
        req_data = json.dumps({
            "model": status["llm_model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "stream": False
        }).encode('utf-8')
        
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/chat",
            data=req_data,
            headers={"Content-Type": "application/json"}
        )
        
        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode('utf-8'))
            answer = result.get("message", {}).get("content", "No se generó respuesta.")
            
            return {
                "answer": answer,
                "sources": sources,
                "show_sources": not is_aggregate_query,
                "model_used": status["llm_model"]
            }
            
    except Exception as e:
        print(f"Error querying LLM: {e}")
        # Fallback to /api/generate
        try:
            req_data = json.dumps({
                "model": status["llm_model"],
                "system": system_prompt,
                "prompt": user_prompt,
                "stream": False
            }).encode('utf-8')
            
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/generate",
                data=req_data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=60) as response:
                result = json.loads(response.read().decode('utf-8'))
                answer = result.get("response", "No se generó respuesta.")
                return {
                    "answer": answer,
                    "sources": sources,
                    "show_sources": not is_aggregate_query,
                    "model_used": status["llm_model"]
                }
        except Exception as inner_e:
            return {
                "answer": f"Error al generar respuesta desde Ollama: {inner_e}",
                "sources": sources,
                "show_sources": not is_aggregate_query
            }
