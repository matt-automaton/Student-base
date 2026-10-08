import React from 'react';
import StatBar from './StatBar';
import { normalizeText } from '../utils/text';
import './StudentDetail.css';

const getFactorDetails = (factor) => {
  const norm = normalizeText(factor);
  if (norm.includes('critica') || norm.includes('reprobacion') || norm.includes('critico')) {
    return { className: 'xai-tag-risk', icon: '⚠️' };
  }
  if (
    norm.includes('deficiente') ||
    norm.includes('baja') ||
    norm.includes('bajo') ||
    norm.includes('vulnerabilidad')
  ) {
    return { className: 'xai-tag-warning', icon: '⚡' };
  }
  return { className: 'xai-tag-normal', icon: '✓' };
};

const StudentDetail = ({ student, onEdit, onDelete }) => {
  if (!student) return <div className="detail-placeholder">Seleccione un alumno de la lista</div>;

  const hasCriticalFactor = student.risk_factors?.some(f => {
    const norm = normalizeText(f);
    return norm.includes('critica') || norm.includes('reprobacion') || norm.includes('critico');
  });
  const hasWarningFactor = student.risk_factors?.some(f => {
    const norm = normalizeText(f);
    return norm.includes('deficiente') || norm.includes('baja') || norm.includes('bajo') || norm.includes('vulnerabilidad');
  });

  const isHighRisk = student.predicted_risk_score >= 0.5 || hasCriticalFactor;
  const isModerateRisk = !isHighRisk && (student.predicted_risk_score >= 0.25 || hasWarningFactor);

  // Color del semáforo para el encabezado
  const riskColor = isHighRisk ? '#dc3545' : (isModerateRisk ? '#ffc107' : '#28a745');
  const riskLabel = isHighRisk ? 'RIESGO CRÍTICO' : (isModerateRisk ? 'RIESGO MEDIO' : 'NORMAL');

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
                <p className={`observation-box ${isHighRisk ? 'observation-box-risk' : (isModerateRisk ? 'observation-box-warning' : 'observation-box-normal')}`}>
                    {isHighRisk 
                        ? "El estudiante presenta factores de riesgo prioritarios (asistencia crítica y/o asignaturas reprobadas). Se recomienda agendar sesión de consejería académica inmediata."
                        : (isModerateRisk 
                            ? "El estudiante mantiene un desempeño global aceptable, pero presenta asignaturas o indicadores en observación que ameritan seguimiento preventivo."
                            : "El estudiante mantiene un desempeño regular y estable. Su asistencia y calificaciones se encuentran dentro de los rangos esperados.")
                    }
                </p>
            </div>

            {/* Diagnóstico de Inteligencia Artificial (XAI - Explainable AI) */}
            <div className="xai-section">
                <h3>🔍 Factores Determinantes de Riesgo (XAI)</h3>
                <div className="xai-tags-container">
                    {(student.risk_factors && student.risk_factors.length > 0) ? (
                        student.risk_factors.map((factor, index) => {
                            const { className, icon } = getFactorDetails(factor);
                            return (
                                <span key={index} className={`xai-tag ${className}`}>
                                    <span className="xai-tag-bullet">{icon}</span>
                                    {factor}
                                </span>
                            );
                        })
                    ) : (
                        <span className="xai-tag xai-tag-normal">
                            <span className="xai-tag-bullet">✓</span>
                            Rendimiento académico y asistencia estables
                        </span>
                    )}
                </div>
            </div>
        </div>

      </div>
    </div>
  );
};

export default StudentDetail;