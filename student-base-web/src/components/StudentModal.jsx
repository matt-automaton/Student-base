import React, { useState } from 'react';
import './StudentModal.css';

const DEFAULT_FORM = {
  student_id: '',
  first_name: '',
  last_name: '',
  email: '',
  socioeconomic_level: 'C',
  entry_score: 500,
  math_score: 0,
  prog_score: 0,
  db_score: 0,
  eng_score: 0,
  attendance: 0
};

const getInitialFormData = (mode, studentData) => {
  if (mode === 'edit' && studentData) {
    return {
      student_id: studentData.student_id || '',
      first_name: studentData.first_name || '',
      last_name: studentData.last_name || '',
      email: studentData.email || '',
      socioeconomic_level: studentData.socioeconomic_level || 'C',
      entry_score: studentData.entry_score || 500,
      math_score: studentData.stats?.math ?? studentData.math_score ?? 0,
      prog_score: studentData.stats?.prog ?? studentData.prog_score ?? 0,
      db_score: studentData.stats?.db ?? studentData.db_score ?? 0,
      eng_score: studentData.stats?.eng ?? studentData.eng_score ?? 0,
      attendance: studentData.stats?.attendance ?? studentData.attendance ?? 0
    };
  }
  return DEFAULT_FORM;
};

const StudentModalDialog = ({ mode, studentData, onClose, onSave }) => {
  const [formData, setFormData] = useState(() => getInitialFormData(mode, studentData));
  const [errors, setErrors] = useState({});

  const handleChange = (e) => {
    const { name, value } = e.target;
    const isNumberField = ['entry_score', 'math_score', 'prog_score', 'db_score', 'eng_score', 'attendance'].includes(name);
    
    setFormData(prev => ({
      ...prev,
      [name]: isNumberField ? (value === '' ? '' : Number(value)) : value
    }));

    // Clear validation error when typing
    if (errors[name]) {
      setErrors(prev => ({ ...prev, [name]: null }));
    }
  };

  const validate = () => {
    const tempErrors = {};
    if (!formData.student_id.trim()) {
      tempErrors.student_id = "El RUN/RUT es obligatorio";
    } else if (mode === 'create' && !/^[0-9]+-[0-9kK]$/.test(formData.student_id.replace(/\./g, '').trim())) {
      tempErrors.student_id = "Formato de RUT inválido (ej: 12345678-9)";
    }

    if (!formData.first_name.trim()) tempErrors.first_name = "El nombre es obligatorio";
    if (!formData.last_name.trim()) tempErrors.last_name = "El apellido es obligatorio";
    
    if (!formData.email.trim()) {
      tempErrors.email = "El correo es obligatorio";
    } else if (!/\S+@\S+\.\S+/.test(formData.email)) {
      tempErrors.email = "Formato de correo inválido";
    }

    // Number score validations (0 - 100)
    const scoreFields = ['math_score', 'prog_score', 'db_score', 'eng_score', 'attendance'];
    scoreFields.forEach(field => {
      const val = formData[field];
      if (val === '' || isNaN(val)) {
        tempErrors[field] = "Debe ser un número";
      } else if (val < 0 || val > 100) {
        tempErrors[field] = "Debe estar entre 0 y 100";
      }
    });

    if (formData.entry_score === '' || isNaN(formData.entry_score) || formData.entry_score < 0 || formData.entry_score > 1000) {
      tempErrors.entry_score = "Debe estar entre 0 y 1000";
    }

    setErrors(tempErrors);
    return Object.keys(tempErrors).length === 0;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!validate()) return;
    onSave(formData);
  };

  return (
    <div className="modal-backdrop">
      <div className="modal-card scale-up">
        <div className="modal-header">
          <h2>{mode === 'create' ? 'Inscribir Nuevo Alumno' : 'Editar Perfil de Alumno'}</h2>
          <button className="modal-close-btn" onClick={onClose}>✕</button>
        </div>
        
        <form onSubmit={handleSubmit} className="modal-form">
          <div className="form-scrollable">
            <h3 className="section-title">Información Personal</h3>
            <div className="form-grid">
              <div className="form-group">
                <label>RUN / RUT <span className="required">*</span></label>
                <input
                  type="text"
                  name="student_id"
                  value={formData.student_id}
                  onChange={handleChange}
                  placeholder="12345678-9"
                  disabled={mode === 'edit'}
                  className={errors.student_id ? 'input-error' : ''}
                />
                {errors.student_id && <span className="error-text">{errors.student_id}</span>}
              </div>

              <div className="form-group">
                <label>Nivel Socioeconómico</label>
                <select
                  name="socioeconomic_level"
                  value={formData.socioeconomic_level}
                  onChange={handleChange}
                >
                  <option value="A">Nivel A (Alto)</option>
                  <option value="B">Nivel B (Medio-Alto)</option>
                  <option value="C">Nivel C (Medio)</option>
                  <option value="D">Nivel D (Medio-Bajo)</option>
                  <option value="E">Nivel E (Bajo)</option>
                </select>
              </div>

              <div className="form-group">
                <label>Nombres <span className="required">*</span></label>
                <input
                  type="text"
                  name="first_name"
                  value={formData.first_name}
                  onChange={handleChange}
                  placeholder="Juan Carlos"
                  className={errors.first_name ? 'input-error' : ''}
                />
                {errors.first_name && <span className="error-text">{errors.first_name}</span>}
              </div>

              <div className="form-group">
                <label>Apellidos <span className="required">*</span></label>
                <input
                  type="text"
                  name="last_name"
                  value={formData.last_name}
                  onChange={handleChange}
                  placeholder="Pérez González"
                  className={errors.last_name ? 'input-error' : ''}
                />
                {errors.last_name && <span className="error-text">{errors.last_name}</span>}
              </div>

              <div className="form-group">
                <label>Correo de Contacto <span className="required">*</span></label>
                <input
                  type="email"
                  name="email"
                  value={formData.email}
                  onChange={handleChange}
                  placeholder="juan.perez@duocuc.cl"
                  className={errors.email ? 'input-error' : ''}
                />
                {errors.email && <span className="error-text">{errors.email}</span>}
              </div>

              <div className="form-group">
                <label>Puntaje de Ingreso (PAES)</label>
                <input
                  type="number"
                  name="entry_score"
                  value={formData.entry_score}
                  onChange={handleChange}
                  min="0"
                  max="1000"
                  className={errors.entry_score ? 'input-error' : ''}
                />
                {errors.entry_score && <span className="error-text">{errors.entry_score}</span>}
              </div>
            </div>

            <h3 className="section-title" style={{ marginTop: '25px' }}>Desempeño y Calificaciones Iniciales</h3>
            <div className="form-grid">
              <div className="form-group">
                <label>Matemáticas (%)</label>
                <input
                  type="number"
                  name="math_score"
                  value={formData.math_score}
                  onChange={handleChange}
                  min="0"
                  max="100"
                  className={errors.math_score ? 'input-error' : ''}
                />
                {errors.math_score && <span className="error-text">{errors.math_score}</span>}
              </div>

              <div className="form-group">
                <label>Programación (%)</label>
                <input
                  type="number"
                  name="prog_score"
                  value={formData.prog_score}
                  onChange={handleChange}
                  min="0"
                  max="100"
                  className={errors.prog_score ? 'input-error' : ''}
                />
                {errors.prog_score && <span className="error-text">{errors.prog_score}</span>}
              </div>

              <div className="form-group">
                <label>Base de Datos (%)</label>
                <input
                  type="number"
                  name="db_score"
                  value={formData.db_score}
                  onChange={handleChange}
                  min="0"
                  max="100"
                  className={errors.db_score ? 'input-error' : ''}
                />
                {errors.db_score && <span className="error-text">{errors.db_score}</span>}
              </div>

              <div className="form-group">
                <label>Inglés (%)</label>
                <input
                  type="number"
                  name="eng_score"
                  value={formData.eng_score}
                  onChange={handleChange}
                  min="0"
                  max="100"
                  className={errors.eng_score ? 'input-error' : ''}
                />
                {errors.eng_score && <span className="error-text">{errors.eng_score}</span>}
              </div>

              <div className="form-group">
                <label>Asistencia General (%)</label>
                <input
                  type="number"
                  name="attendance"
                  value={formData.attendance}
                  onChange={handleChange}
                  min="0"
                  max="100"
                  className={errors.attendance ? 'input-error' : ''}
                />
                {errors.attendance && <span className="error-text">{errors.attendance}</span>}
              </div>
            </div>
          </div>

          <div className="modal-footer">
            <button type="button" className="btn-cancel" onClick={onClose}>Cancelar</button>
            <button type="submit" className="btn-save">
              {mode === 'create' ? 'Inscribir Alumno' : 'Guardar Cambios'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

const StudentModal = ({ isOpen, mode, studentData, onClose, onSave }) => {
  if (!isOpen) return null;
  return (
    <StudentModalDialog
      key={`${mode}-${studentData?.student_id || 'new'}`}
      mode={mode}
      studentData={studentData}
      onClose={onClose}
      onSave={onSave}
    />
  );
};

export default StudentModal;
