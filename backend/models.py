import datetime
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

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


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    display_name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    is_active = Column(Boolean, default=True)

    credentials = relationship("PasskeyCredential", back_populates="user", cascade="all, delete-orphan")


class PasskeyCredential(Base):
    __tablename__ = "passkey_credentials"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    credential_id = Column(String, unique=True, index=True, nullable=False)
    public_key = Column(String, nullable=False)
    sign_count = Column(Integer, default=0, nullable=False)
    device_name = Column(String, default="Teléfono / Dispositivo")
    transports = Column(String, nullable=True)
    aaguid = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="credentials")


class AuthChallenge(Base):
    __tablename__ = "auth_challenges"

    id = Column(Integer, primary_key=True, index=True)
    challenge = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, nullable=True, index=True)
    user_id = Column(String, nullable=True)
    challenge_type = Column(String, nullable=False)  # 'registration' | 'authentication'
    expires_at = Column(DateTime, nullable=False)

