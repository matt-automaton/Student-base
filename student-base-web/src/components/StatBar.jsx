import React from 'react';

const StatBar = ({ label, value, max = 100, color = "#007bff", vertical = false }) => {
  const percentage = Math.min(100, Math.max(0, (value / max) * 100));

  // Diseño Vertical (Columna derecha)
  if (vertical) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', height: '150px', width: '60px' }}>
        <div style={{ 
          flex: 1, 
          width: '12px', 
          background: '#e9ecef', 
          borderRadius: '10px', 
          position: 'relative',
          overflow: 'hidden'
        }}>
          <div style={{ 
            position: 'absolute', 
            bottom: 0, 
            width: '100%', 
            height: `${percentage}%`, 
            background: color,
            transition: 'height 0.5s ease'
          }} />
        </div>
        <div style={{ marginTop: '10px', textAlign: 'center' }}>
          <div style={{ fontWeight: 'bold', fontSize: '0.9rem' }}>{Math.round(percentage)}%</div>
          <div style={{ fontSize: '0.75rem', color: '#6c757d' }}>{label}</div>
        </div>
      </div>
    );
  }

  // Diseño Horizontal (Lista izquierda)
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', width: '100%' }}>
      <span style={{ fontSize: '0.75rem', color: '#6c757d', width: '35px' }}>{label}</span>
      <div style={{ flex: 1, height: '6px', background: '#e9ecef', borderRadius: '3px', overflow: 'hidden' }}>
        <div style={{ 
          width: `${percentage}%`, 
          height: '100%', 
          background: color,
          borderRadius: '3px'
        }} />
      </div>
    </div>
  );
};

export default StatBar;