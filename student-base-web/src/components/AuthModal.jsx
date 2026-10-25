// src/components/AuthModal.jsx
import { useState } from 'react';
import './AuthModal.css';

export default function AuthModal({
  isOpen,
  onClose,
  mode = 'login', // 'login' | 'register' | 'manage'
  onModeChange,
  user,
  authenticating,
  onLogin,
  onRegister,
  onLogout,
  onRevokePasskey,
  isWebAuthnSupported,
}) {
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [deviceName, setDeviceName] = useState('Mi Teléfono Móvil');

  if (!isOpen) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (mode === 'login') {
      onLogin(email.trim());
    } else if (mode === 'register') {
      onRegister(email.trim(), displayName.trim(), deviceName.trim());
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card auth-modal-card" onClick={(e) => e.stopPropagation()}>
        {/* Modal Header */}
        <div className="auth-modal-header">
          <div className="auth-modal-header-info">
            <h2>
              {mode === 'login' && '📱 Iniciar Sesión con Passkey'}
              {mode === 'register' && '✨ Registrar Teléfono / Passkey'}
              {mode === 'manage' && '🛡️ Mis Dispositivos Passkey'}
            </h2>
            <p>
              {mode === 'login' && 'Autenticación instantánea sin contraseñas con tu teléfono'}
              {mode === 'register' && 'Vincula tu smartphone o llave biométrica a tu cuenta'}
              {mode === 'manage' && `Sesión iniciada como ${user?.display_name || user?.email}`}
            </p>
          </div>
          <button className="close-btn" onClick={onClose} title="Cerrar">
            ✕
          </button>
        </div>

        {/* Modal Content */}
        {mode === 'manage' ? (
          <div className="auth-modal-body">
            <div className="auth-feature-pill">
              <span className="auth-feature-icon">🛡️</span>
              <div className="auth-feature-text">
                <strong>Cuenta Protegida con Criptografía</strong>
                <span>Tus sesiones están blindadas mediante el estándar FIDO2 / WebAuthn.</span>
              </div>
            </div>

            <div className="passkeys-section">
              <label className="auth-form-label">
                Dispositivos y llaves vinculadas ({user?.credentials?.length || 0}):
              </label>
              <div className="passkeys-list">
                {user?.credentials && user.credentials.length > 0 ? (
                  user.credentials.map((cred) => (
                    <div key={cred.id} className="passkey-item">
                      <div className="passkey-info">
                        <span className="passkey-icon">📱</span>
                        <div className="passkey-details">
                          <span className="passkey-name">{cred.device_name}</span>
                          <span className="passkey-date">
                            Registrado: {cred.created_at ? new Date(cred.created_at).toLocaleDateString() : 'Reciente'}
                          </span>
                        </div>
                      </div>
                      <button
                        className="passkey-delete-btn"
                        onClick={() => onRevokePasskey(cred.id)}
                        title="Revocar este Passkey"
                      >
                        🗑️ Revocar
                      </button>
                    </div>
                  ))
                ) : (
                  <p style={{ fontSize: '0.88rem', color: 'var(--text-muted)' }}>
                    No tienes dispositivos vinculados.
                  </p>
                )}
              </div>
            </div>

            <button
              className="auth-submit-btn"
              onClick={() => onModeChange('register')}
              type="button"
            >
              <span>+</span> Vincular Otro Teléfono / Dispositivo
            </button>
          </div>
        ) : (
          <form className="auth-modal-body" onSubmit={handleSubmit}>
            {/* Visual Callout for Phone QR scan */}
            <div className="auth-feature-pill">
              <span className="auth-feature-icon">📱</span>
              <div className="auth-feature-text">
                <strong>¿Cómo funciona con tu teléfono?</strong>
                <span>
                  Al pulsar el botón, tu navegador te mostrará un <b>código QR</b>. Escanéalo con la cámara de tu smartphone para validar con tu Face ID o huella.
                </span>
              </div>
            </div>

            {!isWebAuthnSupported && (
              <div style={{ color: '#ef4444', fontSize: '0.85rem' }}>
                ⚠️ Tu navegador actual no reporta soporte completo para WebAuthn.
              </div>
            )}

            {/* Email Field */}
            <div className="auth-form-group">
              <label className="auth-form-label" htmlFor="passkey-email">
                Correo Electrónico {mode === 'login' && '(opcional para autocompletar)'}
              </label>
              <input
                id="passkey-email"
                type="email"
                className="auth-form-input"
                placeholder="ej: usuario@duocuc.cl"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required={mode === 'register'}
                autoFocus
              />
            </div>

            {/* Registration-specific fields */}
            {mode === 'register' && (
              <>
                <div className="auth-form-group">
                  <label className="auth-form-label" htmlFor="passkey-display-name">
                    Nombre Completo
                  </label>
                  <input
                    id="passkey-display-name"
                    type="text"
                    className="auth-form-input"
                    placeholder="ej: Administrador / Docente"
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                  />
                </div>

                <div className="auth-form-group">
                  <label className="auth-form-label" htmlFor="passkey-device-name">
                    Nombre de este Dispositivo
                  </label>
                  <input
                    id="passkey-device-name"
                    type="text"
                    className="auth-form-input"
                    placeholder="ej: iPhone 15, Galaxy S24, Windows Hello"
                    value={deviceName}
                    onChange={(e) => setDeviceName(e.target.value)}
                  />
                </div>
              </>
            )}

            {/* Action Submit Button */}
            <button
              type="submit"
              className="auth-submit-btn"
              disabled={authenticating || !isWebAuthnSupported}
            >
              {authenticating ? (
                <>
                  <div className="auth-spinner" />
                  <span>Esperando confirmación en tu teléfono...</span>
                </>
              ) : (
                <>
                  <span>{mode === 'login' ? '📱' : '🔐'}</span>
                  <span>
                    {mode === 'login'
                      ? 'Acceder con mi Teléfono / Passkey'
                      : 'Registrar y Vincular Passkey'}
                  </span>
                </>
              )}
            </button>

            {/* Mode Switcher */}
            <div className="auth-switch-link">
              {mode === 'login' ? (
                <>
                  ¿Primera vez aquí?{' '}
                  <button
                    type="button"
                    className="auth-switch-btn"
                    onClick={() => onModeChange('register')}
                  >
                    Registrar nuevo Passkey
                  </button>
                </>
              ) : (
                <>
                  ¿Ya registraste tu dispositivo?{' '}
                  <button
                    type="button"
                    className="auth-switch-btn"
                    onClick={() => onModeChange('login')}
                  >
                    Iniciar Sesión
                  </button>
                </>
              )}
            </div>
          </form>
        )}

        {/* Modal Footer (for manage mode) */}
        {mode === 'manage' && (
          <div className="auth-modal-footer">
            <button className="auth-logout-btn" onClick={onLogout} type="button">
              🚪 Cerrar Sesión
            </button>
            <button className="btn-secondary" onClick={onClose} type="button">
              Cerrar
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
