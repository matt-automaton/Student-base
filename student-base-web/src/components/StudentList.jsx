import { memo } from 'react';
import StatBar from './StatBar';

export const StudentListItem = memo(({ s, isSelected, onClick }) => {
  const isHighRisk = (s.predicted_risk_score || 0) > 0.5;

  return (
    <div
      className={`list-item ${isSelected ? 'selected' : ''}`}
      onClick={onClick}
    >
      <div className="list-item-header">
        <strong className="list-item-name">
          {s.last_name}, {s.first_name}
        </strong>
        {isHighRisk && <span className="list-item-risk-badge">⚠ RIESGO</span>}
      </div>

      <div className="list-item-stat-container">
        <StatBar label="Asist." value={s.stats?.attendance || 0} color="#6c757d" />
      </div>
    </div>
  );
});

export const StudentList = memo(({
  visibleStudents,
  selectedId,
  onSelect,
  onScroll,
  loading,
}) => {
  if (loading && (!visibleStudents || visibleStudents.length === 0)) {
    return (
      <div className="student-list student-list-loading">
        <div className="loading-placeholder">Cargando base de reclutas...</div>
      </div>
    );
  }

  if (!visibleStudents || visibleStudents.length === 0) {
    return (
      <div className="student-list student-list-empty">
        <div className="empty-placeholder">No se encontraron soldados que coincidan.</div>
      </div>
    );
  }

  return (
    <div className="student-list" onScroll={onScroll}>
      {visibleStudents.map((s) => (
        <StudentListItem
          key={s.student_id}
          s={s}
          isSelected={selectedId === s.student_id}
          onClick={() => onSelect(s.student_id)}
        />
      ))}
    </div>
  );
});

export default StudentList;
