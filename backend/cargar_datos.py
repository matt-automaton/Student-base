import os

import pandas as pd
from sqlalchemy import create_engine, text

from generar_datos import poblar_stats_db

# Conexión al contenedor en puerto 5433
DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5433/student_base_db"

def nuclear_reconstruction():
    print("====================================================")
    print(">>> INICIANDO PROTOCOLO DE RECONSTRUCCIÓN NUCLEAR <<<")
    print("====================================================")
    
    engine = create_engine(DATABASE_URL)
    
    sql_schema = """
    CREATE EXTENSION IF NOT EXISTS vector;
    CREATE EXTENSION IF NOT EXISTS unaccent;

    DROP TABLE IF EXISTS daily_activity_logs;
    DROP TABLE IF EXISTS academic_history;
    DROP TABLE IF EXISTS student_embeddings;
    DROP TABLE IF EXISTS students;

    CREATE TABLE students (
        student_id VARCHAR(20) PRIMARY KEY,
        first_name VARCHAR(100),
        last_name VARCHAR(100),
        email VARCHAR(150),
        enrollment_date DATE,
        socioeconomic_level CHAR(1),
        entry_score INTEGER,
        current_status VARCHAR(50),
        attendance NUMERIC(5,2),
        predicted_risk_score NUMERIC(3,2),
        math_score NUMERIC(4,1),
        prog_score NUMERIC(4,1),
        db_score NUMERIC(4,1),
        eng_score NUMERIC(4,1)
    );

    CREATE TABLE student_embeddings (
        student_id VARCHAR(20) PRIMARY KEY REFERENCES students(student_id) ON DELETE CASCADE,
        summary_text TEXT NOT NULL,
        embedding vector(768) NOT NULL
    );

    CREATE TABLE academic_history (
        id SERIAL PRIMARY KEY,
        student_id VARCHAR(20) REFERENCES students(student_id) ON DELETE CASCADE,
        subject_name VARCHAR(255),
        semester_period VARCHAR(10),
        final_grade NUMERIC(3,1),
        attendance_percentage INTEGER,
        status VARCHAR(50),
        credits INTEGER,
        semester_number INTEGER
    );

    CREATE TABLE daily_activity_logs (
        id SERIAL PRIMARY KEY,
        student_id VARCHAR(20) REFERENCES students(student_id) ON DELETE CASCADE,
        log_date DATE,
        lms_logins INTEGER,
        library_entrances INTEGER,
        campus_wifi_minutes INTEGER,
        late_submissions INTEGER
    );
    """
    
    try:
        with engine.connect() as conn:
            conn.execute(text(sql_schema))
            conn.commit()
            print("  Esquema relacional recreado con éxito.")

        print("\n>>> Inyectando suministros a las tablas...")

        # Directorio base del script para buscar los archivos CSV de forma robusta
        base_dir = os.path.dirname(os.path.abspath(__file__))

        # A. Estudiantes
        csv_st = os.path.join(base_dir, "students_batch_01.csv")
        if os.path.exists(csv_st):
            df_st = pd.read_csv(csv_st, sep=';', header=None, 
                                names=['student_id','first_name','last_name','email','enrollment_date',
                                       'socioeconomic_level','entry_score','current_status','predicted_risk_score'], 
                                encoding='utf-8-sig', parse_dates=['enrollment_date'])
            # Damos valores por defecto a los campos de notas y asistencia
            df_st['attendance'] = 0.0
            df_st['math_score'] = 0.0
            df_st['prog_score'] = 0.0
            df_st['db_score'] = 0.0
            df_st['eng_score'] = 0.0
            
            df_st.to_sql('students', engine, if_exists='append', index=False)
            print(f"  {len(df_st)} estudiantes cargados con éxito.")
        else:
            print(f"  Advertencia: No se encontró '{csv_st}'. Carga omitida.")

        # B. Historial Académico
        csv_hi = os.path.join(base_dir, "history_batch_02.csv")
        if os.path.exists(csv_hi):
            df_hi = pd.read_csv(csv_hi, sep=';', header=None,
                                names=['student_id','subject_name','semester_period','final_grade',
                                       'attendance_percentage','status','credits','semester_number'],
                                encoding='utf-8-sig')
            df_hi.to_sql('academic_history', engine, if_exists='append', index=False)
            print(f"  {len(df_hi)} notas académicas cargadas con éxito.")
        else:
            print(f"  Advertencia: No se encontró '{csv_hi}'. Carga omitida.")

        # C. Logs de Actividad
        csv_logs = os.path.join(base_dir, "logs_batch_01.csv")
        if os.path.exists(csv_logs):
            df_logs = pd.read_csv(csv_logs, sep=';', header=None,
                                  names=['student_id', 'log_date', 'lms_logins', 'library_entrances', 'campus_wifi_minutes', 'late_submissions'],
                                  encoding='utf-8-sig', parse_dates=['log_date'])
            df_logs.to_sql('daily_activity_logs', engine, if_exists='append', index=False)
            print(f"  {len(df_logs)} registros de actividad cargados con éxito.")
        else:
            print(f"  Advertencia: No se encontró '{csv_logs}'. Carga omitida.")

        print("\n>>> PROTOCOLO DE CARGA COMPLETADO EXITOSAMENTE <<<")
        
        # Poblar estadísticas académicas y calcular riesgos iniciales
        poblar_stats_db()

    except Exception as e:
        print(f"  FALLO EN LA OPERACIÓN DE RECONSTRUCCIÓN: {e}")

if __name__ == "__main__":
    nuclear_reconstruction()