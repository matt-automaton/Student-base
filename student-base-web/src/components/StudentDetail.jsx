import React from 'react';
import StatBar from './StatBar';
import './StudentDetail.css';

const StudentDetail = ({ student, onEdit, onDelete }) => {
  if (!student) return <div className="detail-placeholder">Seleccione un alumno de la lista</div>;

  // Color del semáforo para el encabezado
  const riskColor = student.predicted_risk_score > 0.6 ? '#dc3545' : (student.predicted_risk_score > 0.3 ? '#ffc107' : '#28a745');
  const riskLabel = student.predicted_risk_score > 0.6 ? 'RIESGO CRÍTICO' : (student.predicted_risk_score > 0.3 ? 'RIESGO MEDIO' : 'NORMAL');
  const isHighRisk = student.predicted_risk_score > 0.5;

  return (
    <div className="detail-card">
      
      {/* Encabezado: Nombre y Estado */}
      <div className="detail-header">
        <div className="detail-header-info">
          <h1>{student.first_name} {student.last_name}</h1>
          <p>{student.email || 'correo@duocuc.cl'} • ID: {student.student_id}</p>
        </div>
        
        {/* Badge de Riesgo */}
        <div className="detail-header-risk">
            <span className="risk-badge" style={{ backgroundColor: riskColor }}>
                {riskLabel}
            </span>
            <div className="risk-percentage-label">
                Probabilidad de Deserción: <strong>{Math.round(student.predicted_risk_score * 100)}%</strong>
            </div>
            
            <div className="detail-actions">
                <button className="btn-detail-edit" onClick={() => onEdit(student)}>
                    ✏️ Editar Perfil
                </button>
                <button className="btn-detail-delete" onClick={() => onDelete(student.student_id)}>
                    🗑️ Dar de Baja
                </button>
            </div>
        </div>
      </div>

      <div className="detail-body">
        
        {/* Columna 1: Información Personal */}
        <div className="detail-col-personal">
            <div className="student-avatar-container">
                <span className="student-avatar-emoji">🎓</span>
            </div>
            
            <div className="profile-card">
                <h3 className="profile-card-title">PERFIL SOCIOECONÓMICO</h3>
                <div className="profile-card-level">Nivel {student.socioeconomic_level}</div>
                <div className="profile-card-score">Puntaje Ingreso: {student.entry_score}</div>
            </div>
        </div>

        {/* Columna 2: Rendimiento Académico */}
        <div className="detail-col-academic">
            <h3>Rendimiento por Asignatura</h3>
            
            <div className="grades-card">
                {/* Traducimos los stats a nombres académicos */}
                <StatBar vertical label="Matemáticas" value={student.stats?.math || 0} color="#4e73df" />
                <StatBar vertical label="Programación" value={student.stats?.prog || 0} color="#1cc88a" />
                <StatBar vertical label="BBDD" value={student.stats?.db || 0} color="#36b9cc" />
                <StatBar vertical label="Inglés" value={student.stats?.eng || 0} color="#f6c23e" />
                <StatBar vertical label="Asistencia" value={student.stats?.attendance || 0} color="#e74a3b" />
            </div>

            <div className="observations-section">
                <h3>Observaciones del Sistema</h3>
                <p className={`observation-box ${isHighRisk ? 'observation-box-risk' : 'observation-box-normal'}`}>
                    {isHighRisk 
                        ? "El alumno presenta indicadores de riesgo elevados. Se recomienda agendar una reunión de consejería académica urgente debido a la baja asistencia y rendimiento en asignaturas críticas."
                        : "El alumno mantiene un desempeño estable. Su asistencia y notas se encuentran dentro de los rangos esperados para la aprobación del semestre."
                    }
                </p>
            </div>
        </div>

      </div>
    </div>
  );
};

export default StudentDetail;