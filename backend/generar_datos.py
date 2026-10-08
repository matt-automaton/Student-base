from datetime import date, timedelta
import os
import random

from faker import Faker
import joblib
import pandas as pd
from sqlalchemy import create_engine, text

fake = Faker('es_CL')
Faker.seed(0)
random.seed(0)

CANTIDAD_ESTUDIANTES = 1000

# Configuración de conexión de base de datos
DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5433/student_base_db"

def generar_rut():
    """Genera un RUT chileno simple con formato."""
    numero = random.randint(15000000, 22000000)
    dv = str(random.randint(0, 9))
    return f"{numero}-{dv}"

def generar_estudiantes():
    """Genera el dataset básico de estudiantes y lo guarda en CSV."""
    print(f"--- INICIANDO RECLUTAMIENTO DE {CANTIDAD_ESTUDIANTES} ESTUDIANTES ---")
    students_data = []

    for _ in range(CANTIDAD_ESTUDIANTES):
        rut = generar_rut()
        genero = random.choice(['M', 'F'])
        nombre = fake.first_name_male() if genero == 'M' else fake.first_name_female()
        apellido = fake.last_name()
        email = f"{nombre.lower()}.{apellido.lower()}@duocuc.cl"
        
        year_ingreso = random.choice([2021, 2022, 2023, 2024])
        fecha_ingreso = fake.date_between(start_date=f'-{2025-year_ingreso}y', end_date='today')
        nivel_socio = random.choices(['A', 'B', 'C', 'D', 'E'], weights=[10, 20, 40, 20, 10], k=1)[0]
        puntaje_entrada = random.randint(450, 850)
        
        if nivel_socio == 'E' and puntaje_entrada < 500:
            estado = random.choices(['Active', 'At Risk', 'Dropout'], weights=[30, 40, 30], k=1)[0]
        else:
            estado = random.choices(['Active', 'At Risk', 'Dropout', 'Graduated'], weights=[70, 15, 5, 10], k=1)[0]
        
        riesgo = round(random.uniform(0.0, 1.0), 2)

        students_data.append([
            rut, nombre, apellido, email, fecha_ingreso, 
            nivel_socio, puntaje_entrada, estado, riesgo
        ])

    df_students = pd.DataFrame(students_data, columns=[
        'student_id', 'first_name', 'last_name', 'email', 'enrollment_date', 
        'socioeconomic_level', 'entry_score', 'current_status', 'predicted_risk_score'
    ])
    
    nombre_archivo = 'students_batch_01.csv'
    df_students.to_csv(nombre_archivo, index=False, header=False, sep=';')
    print(f"  Archivo '{nombre_archivo}' generado con éxito.")
    return df_students

def generar_historial(df_students):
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

    for index, row in df_students.iterrows():
        rut = row['student_id']
        estado_actual = row['current_status']
        
        for asignatura in ASIGNATURAS_DATA:
            if estado_actual == 'Dropout':
                nota = round(random.triangular(1.0, 4.5, 3.0), 1)
                asistencia = random.randint(0, 75)
            elif estado_actual == 'At Risk':
                nota = round(random.triangular(3.0, 5.5, 3.9), 1)
                asistencia = random.randint(50, 90)
            else: 
                nota = round(random.triangular(4.0, 7.0, 5.5), 1)
                asistencia = random.randint(75, 100)
                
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
    
    nombre_archivo = 'history_batch_02.csv'
    df_history.to_csv(nombre_archivo, index=False, header=False, sep=';')
    print(f"  Archivo '{nombre_archivo}' generado con éxito.")

def generar_logs(df_students):
    """Genera el dataset de actividad diaria y lo guarda en CSV."""
    print("--- GENERANDO LOGS DE ACTIVIDAD DIARIA ---")
    INICIO_SEMESTRE = date(2024, 3, 4)
    FIN_SEMESTRE = date(2024, 7, 12)
    DIAS_TOTALES = (FIN_SEMESTRE - INICIO_SEMESTRE).days
    
    logs_data = []

    for index, row in df_students.iterrows():
        rut = row['student_id']
        status = row['current_status']
        dia_abandono = random.randint(30, 90) if status == 'Dropout' else 999
        
        current_date = INICIO_SEMESTRE
        for dia in range(DIAS_TOTALES):
            fecha_log = current_date + timedelta(days=dia)
            if fecha_log.weekday() >= 5:
                continue
                
            lms_logins = 0
            wifi_minutes = 0
            library = 0
            late_submission = 0
            
            if dia > dia_abandono:
                lms_logins = 0
                wifi_minutes = 0
            else:
                if status == 'Active' or status == 'Graduated':
                    lms_logins = random.randint(1, 5)
                    wifi_minutes = random.randint(60, 240)
                    library = 1 if random.random() > 0.8 else 0
                    late_submission = 1 if random.random() > 0.95 else 0
                elif status == 'At Risk':
                    lms_logins = random.randint(0, 2)
                    wifi_minutes = random.randint(0, 60)
                    late_submission = 1 if random.random() > 0.7 else 0
                elif status == 'Dropout':
                    lms_logins = random.randint(0, 1)
                    wifi_minutes = random.randint(0, 45)
                    late_submission = 1 if random.random() > 0.5 else 0

            logs_data.append([
                rut,
                fecha_log,
                lms_logins,
                library,
                wifi_minutes,
                late_submission
            ])

    df_logs = pd.DataFrame(logs_data, columns=['student_id', 'log_date', 'lms_logins', 'library_entrances', 'campus_wifi_minutes', 'late_submissions'])
    nombre_archivo = 'logs_batch_01.csv'
    df_logs.to_csv(nombre_archivo, index=False, header=False, sep=';')
    print(f"  Archivo '{nombre_archivo}' generado con éxito.")

def poblar_stats_db():
    """Puebla e inyecta las notas y estadísticas simuladas en la base de datos."""
    print("--- POBLANDO STATS DE ESTUDIANTES EN BASE DE DATOS ---")
    
    # Intentar cargar el modelo si existe
    model_path = os.path.join(os.path.dirname(__file__), 'student_risk_model.pkl')
    model = joblib.load(model_path) if os.path.exists(model_path) else None
    if model:
        print("  Cerebro de IA detectado. Calculando predicciones de riesgo...")
    else:
        print("  Cerebro de IA no detectado. Se usarán valores por defecto.")
        
    try:
        engine = create_engine(DATABASE_URL)
        with engine.begin() as connection:
            result = connection.execute(text("SELECT student_id, socioeconomic_level, entry_score FROM students"))
            students = result.mappings().all()
            
            count = 0
            socio_map = {'A': 5, 'B': 4, 'C': 3, 'D': 2, 'E': 1}

            for student in students:
                sid = student['student_id']
                math = random.randint(30, 70)
                prog = random.randint(35, 75)
                db = random.randint(40, 80)
                eng = random.randint(20, 100)
                att = random.randint(10, 95)

                risk_score = 0.0
                if model:
                    socio_num = socio_map.get(student['socioeconomic_level'], 3)
                    features = pd.DataFrame([[
                        socio_num, student['entry_score'], math, prog, db, eng, att
                    ]], columns=['socio_numeric', 'entry_score', 'math_score', 'prog_score', 'db_score', 'eng_score', 'attendance'])
                    
                    raw_risk = model.predict_proba(features)[0][1]
                    risk_score = float(raw_risk)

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
                
                connection.execute(query, {
                    "m": math, "p": prog, "d": db, "e": eng, "a": att, 
                    "r": round(risk_score, 2),
                    "sid": sid
                })
                count += 1
                
        print(f"  Misión cumplida: {count} soldados actualizados en Base de Datos.")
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
    
    # 2. Intentar poblar base de datos local
    poblar_stats_db()
    
    print("\n>>> PROTOCOLO COMPLETADO EXITOSAMENTE <<<")

if __name__ == "__main__":
    main()