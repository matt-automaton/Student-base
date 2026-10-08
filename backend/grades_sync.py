from sqlalchemy import create_engine, text

# Configuración de tu base de datos local
DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost/student_base_db"
engine = create_engine(DATABASE_URL)

def sincronizar_inteligencia_completa():
    print(">>> Sincronizando promedios (Math, Prog, DB, Eng, Att) desde Historial...")
    
    with engine.begin() as conn:
        query_total = text("""
            UPDATE students s
            SET 
                math_score = (SELECT COALESCE(AVG(final_grade)*10, 0) FROM academic_history WHERE student_id = s.student_id AND subject_name ILIKE '%Matemática%'),
                prog_score = (SELECT COALESCE(AVG(final_grade)*10, 0) FROM academic_history WHERE student_id = s.student_id AND subject_name ILIKE '%Programación%'),
                db_score   = (SELECT COALESCE(AVG(final_grade)*10, 0) FROM academic_history WHERE student_id = s.student_id AND subject_name ILIKE '%Base de Datos%'),
                eng_score  = (SELECT COALESCE(AVG(final_grade)*10, 0) FROM academic_history WHERE student_id = s.student_id AND subject_name ILIKE '%Inglés%'),
                attendance = (SELECT COALESCE(AVG(attendance_percentage), 0) FROM academic_history WHERE student_id = s.student_id)
        """)
        conn.execute(query_total)
        
    print("Tabla 'students' actualizada con éxito. Todos los parámetros de combate están en verde.")

if __name__ == "__main__":
    sincronizar_inteligencia_completa()