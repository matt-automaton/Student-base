from pydantic import BaseModel
from typing import Optional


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

