import os
import sys

from fastapi.testclient import TestClient

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Configuración de credenciales de prueba para el test client
TEST_API_KEY = "test_internal_ci_key_2026"
os.environ["API_KEY"] = TEST_API_KEY

from main import app, calculate_onboarding_risk, calculate_risk_factors, predict_student_risk
from models import Student

client = TestClient(app)
client.headers.update({"X-API-Key": TEST_API_KEY})

def test_unauthenticated_access_is_blocked():
    """Verify that requests without Passkey JWT or API Key are rejected with 401 Unauthorized."""
    unauth_client = TestClient(app)
    # /students should require authentication
    response = unauth_client.get("/students")
    assert response.status_code == 401
    assert "Acceso no autorizado" in response.json().get("detail", "")

    # /admin/dashboard-stats should require authentication
    dash_response = unauth_client.get("/admin/dashboard-stats")
    assert dash_response.status_code == 401

def test_app_initialization():
    """Verify that the FastAPI app initializes successfully and has the correct title and version."""
    assert app.title == "Student Base API"
    assert app.version == "1.0.0"

def test_health_check_response():
    """Verify the API behaves correctly on root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "Online"

def test_calculate_risk_factors_xai():
    """Verify Explainable AI (XAI) factors are properly extracted."""
    at_risk_student = Student(
        student_id="test-xai-01",
        first_name="Lucas",
        last_name="Prado",
        socioeconomic_level="E",
        entry_score=460,
        math_score=35,
        prog_score=75,
        db_score=30,
        eng_score=60,
        attendance=45
    )
    factors = calculate_risk_factors(at_risk_student)
    assert any("Asistencia crítica" in f for f in factors)
    assert any("Reprobación en Matemáticas" in f for f in factors)
    assert any("Reprobación en Base de Datos" in f for f in factors)
    assert any("Puntaje de admisión bajo" in f for f in factors)
    assert any("Vulnerabilidad socioeconómica" in f for f in factors)

def test_calculate_onboarding_risk_demographics():
    """Verify business logic rules for onboarding demographic risk."""
    # High risk: low score (<500) + vulnerable socioeconomic level (E)
    high_risk = calculate_onboarding_risk(entry_score=450, socioeconomic_level="E")
    assert high_risk >= 0.50

    # Low risk: high score (>=600) + high socioeconomic level (A)
    low_risk = calculate_onboarding_risk(entry_score=700, socioeconomic_level="A")
    assert low_risk <= 0.20

def test_predict_student_risk_bounds():
    """Verify predict_student_risk returns a valid probability between 0.0 and 1.0."""
    dummy_student = Student(
        student_id="test-risk-01",
        first_name="Test",
        last_name="Risk",
        socioeconomic_level="C",
        entry_score=550,
        math_score=60,
        prog_score=70,
        db_score=65,
        eng_score=80,
        attendance=85,
    )
    risk = predict_student_risk(dummy_student)
    assert isinstance(risk, float)
    assert 0.0 <= risk <= 1.0

def test_student_crud_lifecycle():
    """Verify complete CRUD lifecycle: create, read, update, delete student."""
    test_id = "test-student-999"

    # 1. Clean up in case it remained from previous run
    client.delete(f"/students/{test_id}")

    # 2. Create student
    payload = {
        "student_id": test_id,
        "first_name": "Marcus",
        "last_name": "Fenix",
        "email": "marcus.fenix@outerheaven.cl",
        "socioeconomic_level": "D",
        "entry_score": 520,
        "math_score": 45,
        "prog_score": 80,
        "db_score": 60,
        "eng_score": 75,
        "attendance": 70
    }
    create_res = client.post("/students", json=payload)
    assert create_res.status_code == 200

    # 3. Duplicate creation should fail with 400
    dup_res = client.post("/students", json=payload)
    assert dup_res.status_code == 400

    # 4. Read student
    read_res = client.get(f"/students/{test_id}")
    assert read_res.status_code == 200
    read_data = read_res.json()
    assert read_data["student_id"] == test_id
    assert read_data["first_name"] == "Marcus"
    assert read_data["stats"]["math"] == 45

    # 5. Update student
    update_payload = {
        "math_score": 85,
        "attendance": 95
    }
    update_res = client.put(f"/students/{test_id}", json=update_payload)
    assert update_res.status_code == 200

    # Verify update reflected
    read_updated = client.get(f"/students/{test_id}").json()
    assert read_updated["stats"]["math"] == 85
    assert read_updated["stats"]["attendance"] == 95

    # 6. Delete student
    del_res = client.delete(f"/students/{test_id}")
    assert del_res.status_code == 200

    # Verify deleted
    read_deleted = client.get(f"/students/{test_id}")
    assert read_deleted.status_code == 404

def test_dashboard_stats_endpoint():
    """Verify that /admin/dashboard-stats returns the expected schema keys."""
    response = client.get("/admin/dashboard-stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_students" in data
    assert "risk_distribution" in data
    assert "averages" in data
    assert "subjects" in data
    assert "attendance_by_risk" in data

def test_risk_map_endpoint():
    """Verify that /risk-map returns a valid list of student data."""
    response = client.get("/risk-map")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)

def test_rag_status_endpoint():
    """Verify that /rag/status responds with connection or offline information."""
    response = client.get("/rag/status")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data

def test_rag_name_and_history_entity_resolution():
    """Verify that _find_students_by_name_or_history resolves full names and conversational follow-ups."""
    from database import SessionLocal
    from rag_service import _find_students_by_name_or_history
    
    db = SessionLocal()
    try:
        # Create a test student
        test_student = Student(
            student_id="test-entity-01",
            first_name="Fernando",
            last_name="Navarro",
            email="fernando.navarro@duocuc.cl",
            socioeconomic_level="C",
            entry_score=510,
            math_score=43,
            prog_score=65,
            db_score=71,
            eng_score=84,
            attendance=50,
            predicted_risk_score=0.99
        )
        existing = db.query(Student).filter(Student.student_id == "test-entity-01").first()
        if not existing:
            db.add(test_student)
            db.commit()

        # 1. Direct search by full name in complex question
        found = _find_students_by_name_or_history(db, "como van los registros diarios de fernando navarro")
        assert found is not None
        assert any(s.student_id == "test-entity-01" for s in found)

        # 2. Conversational follow-up using history
        history = [
            {"role": "user", "content": "Hablame de fernando navarro"},
            {"role": "assistant", "content": "1. Fernando Navarro (RUT: test-entity-01). Riesgo: 99%."}
        ]
        followup_found = _find_students_by_name_or_history(db, "Y sus registros diarios como van?", history=history)
        assert followup_found is not None
        assert any(s.student_id == "test-entity-01" for s in followup_found)

        # Clean up
        to_del = db.query(Student).filter(Student.student_id == "test-entity-01").first()
        if to_del:
            db.delete(to_del)
            db.commit()
    finally:
        db.close()


def test_rag_name_counting_aggregation():
    """Verify that _try_structured_intent_routing properly counts students by name instead of limiting to 4."""
    from database import SessionLocal
    from models import Student
    from rag_service import _try_structured_intent_routing

    db = SessionLocal()
    test_ids = ["test-matias-01", "test-matias-02"]
    try:
        # Create isolated test students to guarantee independence from database seeding in CI
        for idx, sid in enumerate(test_ids):
            existing = db.query(Student).filter(Student.student_id == sid).first()
            if not existing:
                db.add(Student(
                    student_id=sid,
                    first_name="Matias",
                    last_name=f"Tester{idx}",
                    email=f"matias.tester{idx}@duocuc.cl",
                    socioeconomic_level="B",
                    entry_score=600,
                    math_score=70,
                    prog_score=70,
                    db_score=70,
                    eng_score=70,
                    attendance=80,
                    predicted_risk_score=0.15
                ))
        db.commit()

        matches, is_aggregate, agg_context = _try_structured_intent_routing(
            db, "Cuantos alumnos llamados matias tenemos?", query_limit=4
        )
        assert is_aggregate is True
        assert "matias" in agg_context.lower()
        assert len(matches) >= len(test_ids)
        assert str(len(matches)) in agg_context
    except Exception:
        db.rollback()
        raise
    finally:
        for sid in test_ids:
            try:
                item = db.query(Student).filter(Student.student_id == sid).first()
                if item:
                    db.delete(item)
                db.commit()
            except Exception:
                db.rollback()
        db.close()


def test_accent_insensitive_search():
    """Verify that search finds students regardless of accents and tildes in both search query and DB."""
    from database import SessionLocal
    from models import Student

    db = SessionLocal()
    accent_student_id = "test-accent-01"
    try:
        existing = db.query(Student).filter(Student.student_id == accent_student_id).first()
        if not existing:
            db.add(Student(
                student_id=accent_student_id,
                first_name="Matías",
                last_name="González",
                email="matias.gonzalez@test.cl",
                socioeconomic_level="A",
                entry_score=650,
                math_score=80,
                prog_score=85,
                db_score=75,
                eng_score=90,
                attendance=92,
                predicted_risk_score=0.10
            ))
            db.commit()

        # 1. Search without accents against accented record in DB
        res1 = client.get("/students?search=matias")
        assert res1.status_code == 200
        data1 = res1.json()
        assert any(s["student_id"] == accent_student_id for s in data1)

        res2 = client.get("/students?search=gonzalez")
        assert res2.status_code == 200
        data2 = res2.json()
        assert any(s["student_id"] == accent_student_id for s in data2)

        # 2. Search with accents against accented record
        res3 = client.get("/students?search=Matías")
        assert res3.status_code == 200
        data3 = res3.json()
        assert any(s["student_id"] == accent_student_id for s in data3)

        # 3. Full name search without accents
        res4 = client.get("/students?search=matias gonzalez")
        assert res4.status_code == 200
        data4 = res4.json()
        assert any(s["student_id"] == accent_student_id for s in data4)

        # 4. Inverted full name with comma and accents
        res5 = client.get("/students?search=González, Matías")
        assert res5.status_code == 200
        data5 = res5.json()
        assert any(s["student_id"] == accent_student_id for s in data5)
    finally:
        try:
            item = db.query(Student).filter(Student.student_id == accent_student_id).first()
            if item:
                db.delete(item)
            db.commit()
        except Exception:
            db.rollback()
        db.close()


def test_rag_name_followup_risk_ranking_not_truncated():
    """Verify that follow-up questions about a shared name return all matches (not truncated to 4) and sort by risk."""
    from database import SessionLocal
    from models import Student
    from rag_service import _try_structured_intent_routing

    db = SessionLocal()
    test_students_data = [
        ("test-matias-r1", "Matías", "Donoso", 0.15),
        ("test-matias-r2", "Matías", "Rivera", 0.01),
        ("test-matias-r3", "Matías", "Parra", 0.02),
        ("test-matias-r4", "Matías", "Salazar", 0.02),
        ("test-matias-r5", "Matías", "Figueroa", 0.92),
        ("test-matias-r6", "Matías", "Mellado", 0.86),
        ("test-matias-r7", "Matías", "Zamorano", 0.04),
        ("test-matias-r8", "Matías", "Pinilla", 0.97),
    ]
    test_ids = [item[0] for item in test_students_data]
    try:
        for sid, fname, lname, risk in test_students_data:
            existing = db.query(Student).filter(Student.student_id == sid).first()
            if not existing:
                db.add(Student(
                    student_id=sid,
                    first_name=fname,
                    last_name=lname,
                    email=f"{sid}@duocuc.cl",
                    socioeconomic_level="C",
                    entry_score=550,
                    math_score=60,
                    prog_score=60,
                    db_score=60,
                    eng_score=60,
                    attendance=75,
                    predicted_risk_score=risk
                ))
        db.commit()

        history = [
            {"role": "user", "content": "cuantos matias tenemos?"},
            {"role": "assistant", "content": "Tenemos un total de 8 estudiantes con el nombre o apellido 'Matias' en la base de datos."}
        ]
        matches, is_aggregate, agg_context = _try_structured_intent_routing(
            db, "a cual matias ves mas complicado?", query_limit=4, history=history
        )
        assert is_aggregate is True
        returned_ids = {s.student_id for _, s in matches}
        for sid in test_ids:
            assert sid in returned_ids
        assert str(len(matches)) in agg_context
        # Highest-risk Matias must appear first
        assert matches[0][1].predicted_risk_score >= matches[-1][1].predicted_risk_score
    except Exception:
        db.rollback()
        raise
    finally:
        for sid in test_ids:
            try:
                item = db.query(Student).filter(Student.student_id == sid).first()
                if item:
                    db.delete(item)
                db.commit()
            except Exception:
                db.rollback()
        db.close()
