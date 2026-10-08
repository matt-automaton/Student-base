import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, Date, Float, ForeignKey, Integer, String

from database import Base


class Student(Base):
    __tablename__ = "students"

    student_id = Column(String, primary_key=True, index=True)
    first_name = Column(String)
    last_name = Column(String)
    email = Column(String)
    enrollment_date = Column(Date, default=datetime.date.today)
    socioeconomic_level = Column(String)
    entry_score = Column(Integer)
    current_status = Column(String, default="Active")
    predicted_risk_score = Column(Float)

    # Stats
    math_score = Column(Integer, default=0)
    prog_score = Column(Integer, default=0)
    db_score = Column(Integer, default=0)
    eng_score = Column(Integer, default=0)
    attendance = Column(Integer, default=0)


class StudentEmbedding(Base):
    __tablename__ = "student_embeddings"

    student_id = Column(String, ForeignKey("students.student_id", ondelete="CASCADE"), primary_key=True)
    summary_text = Column(String, nullable=False)
    embedding = Column(Vector(768), nullable=False)


class AcademicHistory(Base):
    __tablename__ = "academic_history"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, ForeignKey("students.student_id", ondelete="CASCADE"), index=True)
    subject_name = Column(String)
    semester_period = Column(String)
    final_grade = Column(Float)
    attendance_percentage = Column(Integer)
    status = Column(String)
    credits = Column(Integer)
    semester_number = Column(Integer)


class DailyActivityLog(Base):
    __tablename__ = "daily_activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, ForeignKey("students.student_id", ondelete="CASCADE"), index=True)
    log_date = Column(Date)
    lms_logins = Column(Integer)
    campus_wifi_minutes = Column(Integer)
    late_submissions = Column(Integer)

