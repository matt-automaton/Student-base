// src/components/LoginScreen.jsx
import { useState } from 'react';
import './LoginScreen.css';

export default function LoginScreen({
  onLogin,
  onRegister,
  authenticating,
  authLoading,
  isWebAuthnSupported,
  darkMode,
  onToggleDarkMode,
}) {
  const [mode, setMode] = useState('login'); // 'login' | 'register'
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [deviceName, setDeviceName] = useState('Mi Teléfono Móvil');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (mode === 'login') {
      onLogin(email.trim());
    } else {
      onRegister(email.trim(), displayName.trim(), deviceName.trim());
    }
  };

  if (authLoading) {
    return (
      <div className="login-screen-wrapper">
        <div className="login-splash">
          <div className="login-splash-spinner" />
          <p>Verificando credenciales criptográficas...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="login-screen-wrapper">
      {/* Floating Theme Toggle */}
      <div className="login-top-bar">
        <button
          className="theme-toggle-btn"
          onClick={onToggleDarkMode}
          title={darkMode ? 'Cambiar a Modo Claro' : 'Cambiar a Modo Oscuro'}
          type="button"
        >
          {darkMode ? '☀️' : '🌙'}
        </button>
      </div>

      <div className="login-card">
        {/* Header Branding */}
        <div className="login-header">
          <div className="login-logo-icon">🛡️</div>
          <div className="login-badge-pill">
            <span className="login-badge-dot" />
            Acceso Criptográfico Seguro FIDO2
          </div>
          <h1 className="login-title">StudentBase</h1>
          <p className="login-subtitle">
            {mode === 'login'
              ? 'Inicia sesión con tu smartphone mediante código QR o biometría local.'
              : 'Registra y vincula tu teléfono como llave de acceso passwordless.'}
          </p>
        </div>

        {/* Navigation Tabs */}
        <div className="login-tabs">
          <button
            type="button"
            className={`login-tab ${mode === 'login' ? 'active' : ''}`}
            onClick={() => setMode('login')}
          >
            <span>📱</span> Iniciar Sesión
          </button>
          <button
            type="button"
            className={`login-tab ${mode === 'register' ? 'active' : ''}`}
            onClick={() => setMode('register')}
          >
            <span>✨</span> Registrar Teléfono
          </button>
        </div>

        {/* Hint banner for first-time users */}
        {mode === 'login' && (
          <div className="login-hint-banner">
            <span>💡</span>
            <p>
              ¿Tu teléfono dice <i>"no hay llaves de acceso"</i>? Eso ocurre porque aún no has creado tu llave. Haz clic en la pestaña <b>"Registrar Teléfono"</b> de arriba para guardarla por primera vez.
            </p>
          </div>
        )}

        {/* Informative Mobile Card */}
        <div className="login-phone-notice">
          <span className="login-phone-icon">{mode === 'login' ? '📱' : '📲'}</span>
          <div className="login-phone-text">
            <strong>
              {mode === 'login' ? 'Autenticación con Teléfono Móvil' : 'Registro de Llave en tu Teléfono'}
            </strong>
            <span>
              {mode === 'login'
                ? 'Al pulsar el botón, tu navegador desplegará un código QR. Escanéalo con tu cámara para ingresar al instante.'
                : 'Al pulsar Registrar, escanea el código QR con tu cámara. Tu teléfono te preguntará "¿Guardar llave de acceso?". Confirma con tu Face ID/huella.'}
            </span>
          </div>
        </div>

        {!isWebAuthnSupported && (
          <div style={{ color: '#ef4444', fontSize: '0.85rem', textAlign: 'center' }}>
            ⚠️ Tu navegador actual no reporta soporte nativo para WebAuthn / Passkeys.
          </div>
        )}

        {/* Login / Register Form */}
        <form className="login-form" onSubmit={handleSubmit}>
          <div className="login-input-group">
            <label className="login-label" htmlFor="login-email">
              Correo Electrónico {mode === 'login' && '(opcional para autocompletar)'}
            </label>
            <input
              id="login-email"
              type="email"
              className="login-input"
              placeholder="ej: usuario@duocuc.cl"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required={mode === 'register'}
              autoFocus
            />
          </div>

          {mode === 'register' && (
            <>
              <div className="login-input-group">
                <label className="login-label" htmlFor="register-name">
                  Nombre Completo
                </label>
                <input
                  id="register-name"
                  type="text"
                  className="login-input"
                  placeholder="ej: Administrador / Docente"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                />
              </div>

              <div className="login-input-group">
                <label className="login-label" htmlFor="register-device">
                  Nombre del Dispositivo
                </label>
                <input
                  id="register-device"
                  type="text"
                  className="login-input"
                  placeholder="ej: iPhone 15, Galaxy S24, Windows Hello"
                  value={deviceName}
                  onChange={(e) => setDeviceName(e.target.value)}
                />
              </div>
            </>
          )}

          <button
            type="submit"
            className="login-primary-btn"
            disabled={authenticating || !isWebAuthnSupported}
          >
            {authenticating ? (
              <>
                <div className="login-spinner" />
                <span>Esperando validación en tu teléfono...</span>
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
        </form>

        {/* Mode Switcher */}
        <div className="login-switch-row">
          {mode === 'login' ? (
            <>
              ¿Primera vez en el sistema?{' '}
              <button
                type="button"
                className="login-switch-btn"
                onClick={() => setMode('register')}
              >
                Registrar nuevo Passkey
              </button>
            </>
          ) : (
            <>
              ¿Ya registraste tu dispositivo?{' '}
              <button
                type="button"
                className="login-switch-btn"
                onClick={() => setMode('login')}
              >
                Iniciar Sesión
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
