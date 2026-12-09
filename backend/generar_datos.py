from datetime import date, timedelta
import os
import random
import unicodedata

from faker import Faker
import joblib
import pandas as pd
from sqlalchemy import create_engine, text

fake = Faker('es_CL')
Faker.seed(0)
random.seed(0)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CANTIDAD_ESTUDIANTES = 1000

# Configuración de conexión de base de datos
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5433/student_base_db",
)


def _normalizar_texto(texto: str) -> str:
    """Elimina tildes, diacríticos y caracteres no alfanuméricos para emails válidos."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    limpio = "".join(c for c in sin_tildes.lower() if c.isalnum())
    return limpio or "user"


def _calcular_dv_rut(numero: int) -> str:
    """Calcula el dígito verificador real (módulo 11) de un RUT chileno."""
    suma = 0
    multiplicador = 2
    for digito in reversed(str(numero)):
        suma += int(digito) * multiplicador
        multiplicador = 2 if multiplicador == 7 else multiplicador + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return "0"
    if resto == 10:
        return "K"
    return str(resto)


def generar_rut(ruts_usados: set[str]) -> str:
    """Genera un RUT chileno único con dígito verificador módulo 11."""
    while True:
        numero = random.randint(15000000, 24000000)
        dv = _calcular_dv_rut(numero)
        rut = f"{numero}-{dv}"
        if rut not in ruts_usados:
            ruts_usados.add(rut)
            return rut


def _riesgo_inicial_por_perfil(estado: str, nivel_socio: str, puntaje_entrada: int) -> float:
    """Calcula un score de riesgo inicial coherente con el perfil del estudiante."""
    if estado == 'Dropout':
        base = random.uniform(0.75, 0.98)
    elif estado == 'At Risk':
        base = random.uniform(0.45, 0.78)
    elif estado == 'Graduated':
        base = random.uniform(0.02, 0.15)
    else:  # Active
        base = random.uniform(0.05, 0.35)

    if nivel_socio in ('D', 'E'):
        base += 0.05
    if puntaje_entrada < 500:
        base += 0.05
    return round(min(max(base, 0.0), 1.0), 2)


def generar_estudiantes() -> pd.DataFrame:
    """Genera el dataset básico de estudiantes y lo guarda en CSV."""
    print(f"--- INICIANDO RECLUTAMIENTO DE {CANTIDAD_ESTUDIANTES} ESTUDIANTES ---")
    students_data = []
    ruts_usados: set[str] = set()
    emails_usados: set[str] = set()

    for _ in range(CANTIDAD_ESTUDIANTES):
        rut = generar_rut(ruts_usados)
        genero = random.choice(['M', 'F'])
        nombre = fake.first_name_male() if genero == 'M' else fake.first_name_female()
        apellido = fake.last_name()

        base_email = f"{_normalizar_texto(nombre)}.{_normalizar_texto(apellido)}"
        email = f"{base_email}@duocuc.cl"
        sufijo = 2
        while email in emails_usados:
            email = f"{base_email}{sufijo}@duocuc.cl"
            sufijo += 1
        emails_usados.add(email)

        year_ingreso = random.choice([2021, 2022, 2023, 2024])
        # Matrícula dentro del año elegido y antes del inicio del semestre 2024-1 (2024-03-04)
        inicio_rango = date(year_ingreso, 1, 10)
        fin_rango = date(year_ingreso, 3, 1) if year_ingreso == 2024 else date(year_ingreso, 12, 15)
        fecha_ingreso = fake.date_between(start_date=inicio_rango, end_date=fin_rango)

        nivel_socio = random.choices(['A', 'B', 'C', 'D', 'E'], weights=[10, 20, 40, 20, 10], k=1)[0]
        puntaje_entrada = random.randint(450, 850)

        if nivel_socio in ('D', 'E') and puntaje_entrada < 500:
            estado = random.choices(['Active', 'At Risk', 'Dropout'], weights=[30, 40, 30], k=1)[0]
        else:
            estado = random.choices(['Active', 'At Risk', 'Dropout', 'Graduated'], weights=[70, 15, 5, 10], k=1)[0]

        riesgo = _riesgo_inicial_por_perfil(estado, nivel_socio, puntaje_entrada)

        students_data.append([
            rut, nombre, apellido, email, fecha_ingreso,
            nivel_socio, puntaje_entrada, estado, riesgo
        ])

    df_students = pd.DataFrame(students_data, columns=[
        'student_id', 'first_name', 'last_name', 'email', 'enrollment_date',
        'socioeconomic_level', 'entry_score', 'current_status', 'predicted_risk_score'
    ])

    nombre_archivo = os.path.join(BASE_DIR, 'students_batch_01.csv')
    df_students.to_csv(nombre_archivo, index=False, header=False, sep=';', encoding='utf-8-sig')
    print(f"  Archivo '{nombre_archivo}' generado con éxito.")
    return df_students


def generar_historial(df_students: pd.DataFrame) -> None:
    """Genera el dataset de historial académico y lo guarda en CSV."""
    print("--- GENERANDO HISTORIAL ACADÉMICO ---")

    ASIGNATURAS_DATA = [
        {"nombre": "Programación de Algoritmos", "creditos": 10, "sem": 1},
        {"nombre": "Diseño y Gestión de Requisitos", "creditos": 8, "sem": 1},
        {"nombre": "Modelamiento Base de Datos", "creditos": 8, "sem": 1},
        {"nombre": "Nivelación Matemática", "creditos": 6, "sem": 1},
        {"nombre": "Habilidades Básicas de Comunicación", "creditos": 4, "sem": 1},
        {"nombre": "Inglés Básico I", "creditos": 4, "sem": 1}
    ]

    history_data = []

    for _, row in df_students.iterrows():
        rut = row['student_id']
        estado_actual = row['current_status']

        for asignatura in ASIGNATURAS_DATA:
            if estado_actual == 'Dropout':
                nota = round(random.triangular(1.0, 4.5, 2.8), 1)
                asistencia = random.randint(10, 65)
            elif estado_actual == 'At Risk':
                nota = round(random.triangular(2.8, 5.2, 3.8), 1)
                asistencia = random.randint(45, 82)
            elif estado_actual == 'Graduated':
                nota = round(random.triangular(4.5, 7.0, 5.8), 1)
                asistencia = random.randint(80, 100)
            else:  # Active
                nota = round(random.triangular(3.8, 7.0, 5.3), 1)
                asistencia = random.randint(70, 100)

            status_ramo = 'Approved' if (nota >= 4.0 and asistencia >= 70) else 'Failed'

            history_data.append([
                rut,
                asignatura["nombre"],
                "2024-1",
                nota,
                asistencia,
                status_ramo,
                asignatura["creditos"],
                asignatura["sem"]
            ])

    df_history = pd.DataFrame(history_data, columns=[
        'student_id', 'subject_name', 'semester_period', 'final_grade',
        'attendance_percentage', 'status', 'credits', 'semester_number'
    ])

    nombre_archivo = os.path.join(BASE_DIR, 'history_batch_02.csv')
    df_history.to_csv(nombre_archivo, index=False, header=False, sep=';', encoding='utf-8-sig')
    print(f"  Archivo '{nombre_archivo}' generado con éxito.")


def generar_logs(df_students: pd.DataFrame) -> None:
    """Genera el dataset de actividad diaria y lo guarda en CSV."""
    print("--- GENERANDO LOGS DE ACTIVIDAD DIARIA ---")
    INICIO_SEMESTRE = date(2024, 3, 4)
    FIN_SEMESTRE = date(2024, 7, 12)
    DIAS_TOTALES = (FIN_SEMESTRE - INICIO_SEMESTRE).days

    logs_data = []

    for _, row in df_students.iterrows():
        rut = row['student_id']
        status = row['current_status']
        dia_abandono = random.randint(25, 85) if status == 'Dropout' else 999

        for dia in range(DIAS_TOTALES):
            fecha_log = INICIO_SEMESTRE + timedelta(days=dia)
            if fecha_log.weekday() >= 5:
                continue

            lms_logins = 0
            wifi_minutes = 0
            library = 0
            late_submission = 0

            if dia <= dia_abandono:
                if status in ('Active', 'Graduated'):
                    lms_logins = random.randint(1, 5)
                    wifi_minutes = random.randint(60, 240)
                    library = 1 if random.random() > 0.8 else 0
                    late_submission = 1 if random.random() > 0.95 else 0
                elif status == 'At Risk':
                    lms_logins = random.randint(0, 2)
                    wifi_minutes = random.randint(0, 60)
                    library = 1 if random.random() > 0.93 else 0
                    late_submission = 1 if random.random() > 0.7 else 0
                elif status == 'Dropout':
                    lms_logins = random.randint(0, 1)
                    wifi_minutes = random.randint(0, 45)
                    library = 1 if random.random() > 0.97 else 0
                    late_submission = 1 if random.random() > 0.5 else 0

            logs_data.append([
                rut,
                fecha_log,
                lms_logins,
                library,
                wifi_minutes,
                late_submission
            ])

    df_logs = pd.DataFrame(
        logs_data,
        columns=['student_id', 'log_date', 'lms_logins', 'library_entrances', 'campus_wifi_minutes', 'late_submissions'],
    )
    nombre_archivo = os.path.join(BASE_DIR, 'logs_batch_01.csv')
    df_logs.to_csv(nombre_archivo, index=False, header=False, sep=';', encoding='utf-8-sig')
    print(f"  Archivo '{nombre_archivo}' generado con éxito.")


def _generar_stats_por_estado(estado: str) -> tuple[int, int, int, int, int]:
    """Genera (math, prog, db, eng, attendance) en escala 0-100 con solapamiento realista."""
    if estado == 'Dropout':
        return (
            random.randint(15, 52),
            random.randint(15, 52),
            random.randint(20, 55),
            random.randint(20, 58),
            random.randint(15, 60),
        )
    if estado == 'At Risk':
        return (
            random.randint(32, 72),
            random.randint(34, 74),
            random.randint(36, 75),
            random.randint(35, 78),
            random.randint(50, 82),
        )
    if estado == 'Graduated':
        return (
            random.randint(58, 98),
            random.randint(60, 98),
            random.randint(58, 98),
            random.randint(55, 100),
            random.randint(78, 100),
        )
    # Active: incluye casos límite (asistencia 60-74 o algún ramo bajo 40) para poblar riesgo medio/alto
    return (
        random.randint(35, 92),
        random.randint(36, 95),
        random.randint(38, 95),
        random.randint(35, 98),
        random.randint(60, 98),
    )


def _riesgo_heuristico(socio_level: str, entry_score: int, math: int, prog: int, db: int, eng: int, att: int) -> float:
    """Fallback heurístico cuando no existe student_risk_model.pkl."""
    risk = 0.08
    if att < 60:
        risk += 0.35
    elif att < 75:
        risk += 0.15
    reprobados = sum(1 for s in (math, prog, db, eng) if s < 40)
    risk += reprobados * 0.15
    if (entry_score or 550) < 500:
        risk += 0.12
    if str(socio_level or "").upper() in ('D', 'E'):
        risk += 0.10
    return round(min(risk, 1.0), 2)


def poblar_stats_db():
    """Puebla e inyecta las notas y estadísticas simuladas en la base de datos."""
    print("--- POBLANDO STATS DE ESTUDIANTES EN BASE DE DATOS ---")

    model_path = os.path.join(BASE_DIR, 'student_risk_model.pkl')
    model = joblib.load(model_path) if os.path.exists(model_path) else None
    if model:
        print("  Cerebro de IA detectado. Calculando predicciones de riesgo...")
    else:
        print("  Cerebro de IA no detectado. Se usará cálculo heurístico de riesgo.")

    try:
        engine = create_engine(DATABASE_URL)
        with engine.begin() as connection:
            result = connection.execute(
                text("SELECT student_id, socioeconomic_level, entry_score, current_status FROM students")
            )
            students = result.mappings().all()

            if not students:
                print("  Advertencia: La tabla 'students' está vacía. Ejecuta 'cargar_datos.py' primero.")
                return

            socio_map = {'A': 5, 'B': 4, 'C': 3, 'D': 2, 'E': 1}
            records = []
            features_rows = []

            for student in students:
                estado = student['current_status'] or 'Active'
                math, prog, db, eng, att = _generar_stats_por_estado(estado)
                socio_num = socio_map.get(student['socioeconomic_level'], 3)
                entry_score = student['entry_score'] or 550

                records.append({
                    "sid": student['student_id'],
                    "m": math,
                    "p": prog,
                    "d": db,
                    "e": eng,
                    "a": att,
                    "socio_level": student['socioeconomic_level'],
                    "entry_score": entry_score,
                })
                features_rows.append([socio_num, entry_score, math, prog, db, eng, att])

            if model:
                features_df = pd.DataFrame(
                    features_rows,
                    columns=['socio_numeric', 'entry_score', 'math_score', 'prog_score', 'db_score', 'eng_score', 'attendance'],
                )
                probas = model.predict_proba(features_df)[:, 1]
                for rec, proba in zip(records, probas):
                    rec["r"] = round(float(proba), 2)
            else:
                for rec in records:
                    rec["r"] = _riesgo_heuristico(
                        rec["socio_level"], rec["entry_score"],
                        rec["m"], rec["p"], rec["d"], rec["e"], rec["a"]
                    )

            update_payload = [
                {"m": r["m"], "p": r["p"], "d": r["d"], "e": r["e"], "a": r["a"], "r": r["r"], "sid": r["sid"]}
                for r in records
            ]

            query = text("""
                UPDATE students
                SET math_score = :m,
                    prog_score = :p,
                    db_score = :d,
                    eng_score = :e,
                    attendance = :a,
                    predicted_risk_score = :r
                WHERE student_id = :sid
            """)
            connection.execute(query, update_payload)

        print(f"  Misión cumplida: {len(update_payload)} estudiantes actualizados en Base de Datos.")
    except Exception as e:
        print(f"  Error al poblar stats de Base de Datos: {e}")


def main():
    print("====================================================")
    print(">>> INICIANDO PROTOCOLO DE GENERACIÓN DE INTELIGENCIA <<<")
    print("====================================================")

    # 1. Generar datasets en formato CSV
    df_st = generar_estudiantes()
    generar_historial(df_st)
    generar_logs(df_st)

    # 2. Intentar poblar base de datos local (si las tablas ya tienen los estudiantes cargados)
    poblar_stats_db()

    print("\n>>> PROTOCOLO COMPLETADO EXITOSAMENTE <<<")


if __name__ == "__main__":
    main()
