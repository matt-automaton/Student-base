import { useState, useEffect } from 'react';
import { getDashboardStats } from '../services/api';
import './Dashboard.css';

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    getDashboardStats()
      .then((data) => {
        setStats(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error(err);
        setError("No se pudieron cargar las estadísticas del dashboard.");
        setLoading(false);
      });
  }, []);

  if (loading) {
    return (
      <div className="dashboard-loading">
        <div className="spinner"></div>
        <p>Cargando analíticas consolidadas de la institución...</p>
      </div>
    );
  }

  if (error || !stats) {
    return (
      <div className="dashboard-error">
        <span className="error-icon">⚠️</span>
        <p>{error || "Error al inicializar las estadísticas."}</p>
      </div>
    );
  }

  // Destructure stats
  const { total_students, risk_distribution, averages, subjects, attendance_by_risk } = stats;

  // Donut Chart calculations
  const totalDistribution = risk_distribution.critical + risk_distribution.high + risk_distribution.medium + risk_distribution.low;
  
  const getPercentage = (value) => {
    return totalDistribution > 0 ? ((value / totalDistribution) * 100).toFixed(1) : 0;
  };

  const criticalPct = getPercentage(risk_distribution.critical);
  const highPct = getPercentage(risk_distribution.high);
  const mediumPct = getPercentage(risk_distribution.medium);
  const lowPct = getPercentage(risk_distribution.low);

  // SVG Donut Circle parameters
  const radius = 50;
  const circumference = 2 * Math.PI * radius; // ~314.159
  
  const strokeCritical = (circumference * parseFloat(criticalPct)) / 100;
  const strokeHigh = (circumference * parseFloat(highPct)) / 100;
  const strokeMedium = (circumference * parseFloat(mediumPct)) / 100;
  const strokeLow = (circumference * parseFloat(lowPct)) / 100;

  const offsetCritical = 0;
  const offsetHigh = strokeCritical;
  const offsetMedium = strokeCritical + strokeHigh;
  const offsetLow = strokeCritical + strokeHigh + strokeMedium;

  // Subjects configuration
  const subjectList = [
    { key: 'math', label: 'Matemáticas', score: subjects.math, color: 'var(--risk-critical)' },
    { key: 'prog', label: 'Programación', score: subjects.prog, color: 'var(--risk-high)' },
    { key: 'db', label: 'Bases de Datos', score: subjects.db, color: 'var(--risk-medium)' },
    { key: 'eng', label: 'Inglés', score: subjects.eng, color: 'var(--risk-low)' }
  ];

  return (
    <div className="dashboard-container">
      <div className="dashboard-header-premium">
        <div>
          <h1 className="dashboard-title-text">Dashboard General</h1>
          <p className="dashboard-subtitle-text">Análisis consolidado del riesgo de deserción y rendimiento de soldados</p>
        </div>
        <div className="dashboard-badge-online">
          <span className="pulse-dot"></span>
          Datos Consolidados
        </div>
      </div>

      {/* KPI Cards */}
      <div className="kpi-grid">
        <div className="kpi-card glass">
          <div className="kpi-icon">👥</div>
          <div className="kpi-info">
            <span className="kpi-label">Reclutas Totales</span>
            <strong className="kpi-value">{total_students}</strong>
          </div>
        </div>

        <div className="kpi-card glass">
          <div className="kpi-icon accent-red">🔥</div>
          <div className="kpi-info">
            <span className="kpi-label">Riesgo Promedio</span>
            <strong className="kpi-value">{(averages.risk * 100).toFixed(0)}%</strong>
          </div>
        </div>

        <div className="kpi-card glass">
          <div className="kpi-icon accent-blue">📅</div>
          <div className="kpi-info">
            <span className="kpi-label">Asistencia Promedio</span>
            <strong className="kpi-value">{averages.attendance.toFixed(1)}%</strong>
          </div>
        </div>

        <div className="kpi-card glass">
          <div className="kpi-icon accent-green">📝</div>
          <div className="kpi-info">
            <span className="kpi-label">Puntaje de Ingreso Promedio</span>
            <strong className="kpi-value">{averages.entry_score.toFixed(0)} pts</strong>
          </div>
        </div>
      </div>

      {/* Primary Analytics Section */}
      <div className="analytics-section-grid">
        {/* Risk Distribution Donut Chart */}
        <div className="analytics-card glass">
          <h3 className="card-title">Distribución del Riesgo de Deserción</h3>
          <div className="donut-chart-container">
            <div className="donut-svg-wrapper">
              <svg width="160" height="160" viewBox="0 0 140 140" className="donut-svg">
                <circle cx="70" cy="70" r={radius} fill="transparent" stroke="var(--border-color)" strokeWidth="18" />
                {/* Critical Segment */}
                {strokeCritical > 0 && (
                  <circle 
                    cx="70" cy="70" r={radius} 
                    fill="transparent" 
                    stroke="var(--risk-critical)" 
                    strokeWidth="18" 
                    strokeDasharray={`${strokeCritical} ${circumference}`} 
                    strokeDashoffset={-offsetCritical}
                    transform="rotate(-90 70 70)"
                    strokeLinecap="round"
                  />
                )}
                {/* High Segment */}
                {strokeHigh > 0 && (
                  <circle 
                    cx="70" cy="70" r={radius} 
                    fill="transparent" 
                    stroke="var(--risk-high)" 
                    strokeWidth="18" 
                    strokeDasharray={`${strokeHigh} ${circumference}`} 
                    strokeDashoffset={-offsetHigh}
                    transform="rotate(-90 70 70)"
                    strokeLinecap="round"
                  />
                )}
                {/* Medium Segment */}
                {strokeMedium > 0 && (
                  <circle 
                    cx="70" cy="70" r={radius} 
                    fill="transparent" 
                    stroke="var(--risk-medium)" 
                    strokeWidth="18" 
                    strokeDasharray={`${strokeMedium} ${circumference}`} 
                    strokeDashoffset={-offsetMedium}
                    transform="rotate(-90 70 70)"
                    strokeLinecap="round"
                  />
                )}
                {/* Low Segment */}
                {strokeLow > 0 && (
                  <circle 
                    cx="70" cy="70" r={radius} 
                    fill="transparent" 
                    stroke="var(--risk-low)" 
                    strokeWidth="18" 
                    strokeDasharray={`${strokeLow} ${circumference}`} 
                    strokeDashoffset={-offsetLow}
                    transform="rotate(-90 70 70)"
                    strokeLinecap="round"
                  />
                )}
              </svg>
              <div className="donut-inner-text">
                <span className="inner-title">Total</span>
                <span className="inner-number">{total_students}</span>
              </div>
            </div>

            <div className="donut-legend">
              <div className="legend-item">
                <span className="dot critical"></span>
                <div className="legend-info">
                  <span className="legend-label">Crítico (≥70%)</span>
                  <span className="legend-val">{risk_distribution.critical} alumnos ({criticalPct}%)</span>
                </div>
              </div>
              <div className="legend-item">
                <span className="dot high"></span>
                <div className="legend-info">
                  <span className="legend-label">Alto (40-69%)</span>
                  <span className="legend-val">{risk_distribution.high} alumnos ({highPct}%)</span>
                </div>
              </div>
              <div className="legend-item">
                <span className="dot medium"></span>
                <div className="legend-info">
                  <span className="legend-label">Medio (15-39%)</span>
                  <span className="legend-val">{risk_distribution.medium} alumnos ({mediumPct}%)</span>
                </div>
              </div>
              <div className="legend-item">
                <span className="dot low"></span>
                <div className="legend-info">
                  <span className="legend-label">Bajo (&lt;15%)</span>
                  <span className="legend-val">{risk_distribution.low} alumnos ({lowPct}%)</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Academic Performance by Subject */}
        <div className="analytics-card glass">
          <h3 className="card-title">Promedio Académico por Asignatura</h3>
          <div className="subject-bars-container">
            {subjectList.map((subject) => (
              <div className="subject-bar-row" key={subject.key}>
                <div className="subject-info">
                  <span className="subject-label">{subject.label}</span>
                  <span className="subject-value">{subject.score.toFixed(1)}%</span>
                </div>
                <div className="progress-bar-bg">
                  <div 
                    className="progress-bar-fill"
                    style={{ 
                      width: `${subject.score}%`, 
                      background: `linear-gradient(90deg, var(--hover-bg), ${subject.color})` 
                    }}
                  ></div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Secondary Analytics Section */}
      <div className="analytics-section-grid single-col">
        {/* Attendance Drop by Risk Level */}
        <div className="analytics-card glass">
          <h3 className="card-title">Correlación: Asistencia Promedio por Nivel de Riesgo</h3>
          <p className="card-description">Muestra visualmente cómo el ausentismo escolar correlaciona fuertemente con la probabilidad de deserción (estimada por el Random Forest del sistema).</p>
          
          <div className="bar-chart-vertical-container">
            <div className="bar-chart-y-axis">
              <span>100%</span>
              <span>75%</span>
              <span>50%</span>
              <span>25%</span>
              <span>0%</span>
            </div>
            
            <div className="bar-chart-bars">
              {/* Critical Bar */}
              <div className="bar-wrapper">
                <div className="bar-and-value">
                  <span className="bar-val-label">{attendance_by_risk.critical.toFixed(1)}%</span>
                  <div 
                    className="chart-bar critical" 
                    style={{ height: `${attendance_by_risk.critical}%` }}
                  ></div>
                </div>
                <span className="bar-x-axis-label">Riesgo Crítico</span>
              </div>

              {/* High Bar */}
              <div className="bar-wrapper">
                <div className="bar-and-value">
                  <span className="bar-val-label">{attendance_by_risk.high.toFixed(1)}%</span>
                  <div 
                    className="chart-bar high" 
                    style={{ height: `${attendance_by_risk.high}%` }}
                  ></div>
                </div>
                <span className="bar-x-axis-label">Riesgo Alto</span>
              </div>

              {/* Medium Bar */}
              <div className="bar-wrapper">
                <div className="bar-and-value">
                  <span className="bar-val-label">{attendance_by_risk.medium.toFixed(1)}%</span>
                  <div 
                    className="chart-bar medium" 
                    style={{ height: `${attendance_by_risk.medium}%` }}
                  ></div>
                </div>
                <span className="bar-x-axis-label">Riesgo Medio</span>
              </div>

              {/* Low Bar */}
              <div className="bar-wrapper">
                <div className="bar-and-value">
                  <span className="bar-val-label">{attendance_by_risk.low.toFixed(1)}%</span>
                  <div 
                    className="chart-bar low" 
                    style={{ height: `${attendance_by_risk.low}%` }}
                  ></div>
                </div>
                <span className="bar-x-axis-label">Riesgo Bajo</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Institutional Recommendations */}
      <div className="analytics-card glass recommendation-card">
        <h3 className="card-title">💡 Plan de Acción Institucional Recomendado</h3>
        <div className="recommendation-content">
          {risk_distribution.critical + risk_distribution.high > 0 ? (
            <p>
              Actualmente se registran <strong>{risk_distribution.critical + risk_distribution.high} alumnos</strong> en niveles de riesgo
              crítico y alto. La asistencia promedio en este segmento crítico se sitúa en <strong>{attendance_by_risk.critical}%</strong>, 
              lo cual requiere intervención psicosocial prioritaria. Se aconseja programar tutorías inmediatas en la asignatura de 
              menor rendimiento histórico institucional (<strong>{subjectList.reduce((min, s) => s.score < min.score ? s : min, subjectList[0]).label}</strong>, 
              con <strong>{Math.min(subjects.math, subjects.prog, subjects.db, subjects.eng).toFixed(1)}%</strong> promedio).
            </p>
          ) : (
            <p>
              ¡Excelente estado sanitario institucional! No se registran alumnos en estado de alerta crítico o alto. Se recomienda 
              mantener el monitoreo de asistencia semanal y continuar fortaleciendo las actividades académicas actuales.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
