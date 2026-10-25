import datetime
from typing import List, Optional, Union

from pydantic import BaseModel


class StudentCreate(BaseModel):
    student_id: str
    first_name: str
    last_name: str
    email: str
    socioeconomic_level: str
    entry_score: int
    math_score: Optional[int] = 0
    prog_score: Optional[int] = 0
    db_score: Optional[int] = 0
    eng_score: Optional[int] = 0
    attendance: Optional[int] = 0


class StudentUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    socioeconomic_level: Optional[str] = None
    entry_score: Optional[int] = None
    math_score: Optional[int] = None
    prog_score: Optional[int] = None
    db_score: Optional[int] = None
    eng_score: Optional[int] = None
    attendance: Optional[int] = None


class StudentStatsSchema(BaseModel):
    math: float = 0.0
    prog: float = 0.0
    db: float = 0.0
    eng: float = 0.0
    attendance: float = 0.0


class StudentResponseSchema(BaseModel):
    student_id: str
    first_name: str
    last_name: str
    email: str
    socioeconomic_level: str
    entry_score: int
    predicted_risk_score: float = 0.0
    risk_factors: Optional[List[str]] = []
    stats: StudentStatsSchema

    class Config:
        from_attributes = True


class RiskDistributionSchema(BaseModel):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0


class DashboardAveragesSchema(BaseModel):
    risk: float = 0.0
    attendance: float = 0.0
    entry_score: float = 0.0


class DashboardSubjectsSchema(BaseModel):
    math: float = 0.0
    prog: float = 0.0
    db: float = 0.0
    eng: float = 0.0


class DashboardAttendanceByRiskSchema(BaseModel):
    critical: float = 0.0
    high: float = 0.0
    medium: float = 0.0
    low: float = 0.0


class DashboardStatsResponse(BaseModel):
    total_students: int
    risk_distribution: RiskDistributionSchema
    averages: DashboardAveragesSchema
    subjects: DashboardSubjectsSchema
    attendance_by_risk: DashboardAttendanceByRiskSchema


class Message(BaseModel):
    role: str
    content: str


class RagQueryRequest(BaseModel):
    question: str
    limit: int = 4
    history: Optional[List[Message]] = None
    model: Optional[str] = None


class RagSyncRequest(BaseModel):
    force_reembed: Optional[bool] = False


class UnloadModelRequest(BaseModel):
    model: Optional[str] = None


# Passkey / WebAuthn Schemas
class PasskeyRegisterOptionsRequest(BaseModel):
    email: str
    display_name: Optional[str] = None


class PasskeyRegisterVerifyRequest(BaseModel):
    email: str
    display_name: Optional[str] = None
    credential: dict
    device_name: Optional[str] = "Teléfono / Dispositivo"


class PasskeyLoginOptionsRequest(BaseModel):
    email: Optional[str] = None


class PasskeyLoginVerifyRequest(BaseModel):
    credential: dict
    email: Optional[str] = None


class PasskeyCredentialSchema(BaseModel):
    id: int
    device_name: str
    created_at: Optional[Union[datetime.datetime, str]] = None
    last_used_at: Optional[Union[datetime.datetime, str]] = None

    class Config:
        from_attributes = True


class UserResponseSchema(BaseModel):
    id: str
    email: str
    display_name: str
    created_at: Optional[Union[datetime.datetime, str]] = None
    credentials: Optional[List[PasskeyCredentialSchema]] = []

    class Config:
        from_attributes = True


class AuthResponseSchema(BaseModel):
    user: UserResponseSchema
    token: str
    message: str = "Autenticación exitosa"
