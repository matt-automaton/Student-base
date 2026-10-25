// src/hooks/usePasskeyAuth.js
import { useState, useEffect, useCallback } from 'react';
import {
  startRegistration,
  startAuthentication,
  browserSupportsWebAuthn,
} from '@simplewebauthn/browser';
import {
  getPasskeyRegisterOptions,
  verifyPasskeyRegister,
  getPasskeyLoginOptions,
  verifyPasskeyLogin,
  getCurrentUser,
  setAuthToken,
  getAuthToken,
  deletePasskey,
} from '../services/api';

export function usePasskeyAuth(toastsHook) {
  const { addToast } = toastsHook;

  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authenticating, setAuthenticating] = useState(false);
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [authMode, setAuthMode] = useState('login'); // 'login' | 'register'
  const [isWebAuthnSupported, setIsWebAuthnSupported] = useState(true);

  // Check WebAuthn support and verify existing session on mount
  useEffect(() => {
    const supported = browserSupportsWebAuthn();
    setIsWebAuthnSupported(supported);

    const token = getAuthToken();
    if (!token) {
      setAuthLoading(false);
      return;
    }

    getCurrentUser()
      .then((userData) => {
        if (userData) {
          setUser(userData);
        } else {
          setAuthToken(null);
        }
      })
      .catch((err) => {
        console.error('Error al restaurar sesión:', err);
        setAuthToken(null);
      })
      .finally(() => {
        setAuthLoading(false);
      });
  }, []);

  // Passkey Login Ceremony
  const loginWithPasskey = useCallback(
    async (email) => {
      if (!browserSupportsWebAuthn()) {
        addToast(
          'Tu navegador no soporta Passkeys / WebAuthn. Por favor usa un navegador moderno.',
          'error'
        );
        return false;
      }

      setAuthenticating(true);
      try {
        // 1. Obtener opciones de autenticación y challenge del servidor
        const optionsJSON = await getPasskeyLoginOptions(email);

        // 2. Invocar el diálogo nativo del navegador / teléfono
        const assertion = await startAuthentication({ optionsJSON });

        // 3. Enviar la aserción firmada al servidor para validación
        const result = await verifyPasskeyLogin(assertion, email);

        if (result?.token && result?.user) {
          setAuthToken(result.token);
          setUser(result.user);
          setShowAuthModal(false);
          addToast(`¡Bienvenido de vuelta, ${result.user.display_name}!`, 'success');
          return true;
        }
        throw new Error('Respuesta de autenticación incompleta');
      } catch (error) {
        console.error('Error en login con Passkey:', error);
        if (error.name === 'NotAllowedError') {
          addToast('La autenticación biométrica fue cancelada o expiró.', 'warning');
        } else {
          addToast(error.message || 'Error al iniciar sesión con Passkey.', 'error');
        }
        return false;
      } finally {
        setAuthenticating(false);
      }
    },
    [addToast]
  );

  // Passkey Registration Ceremony
  const registerWithPasskey = useCallback(
    async (email, displayName, deviceName) => {
      if (!browserSupportsWebAuthn()) {
        addToast(
          'Tu navegador no soporta Passkeys / WebAuthn. Por favor usa un navegador moderno.',
          'error'
        );
        return false;
      }

      if (!email || !email.includes('@')) {
        addToast('Ingresa un correo institucional o personal válido.', 'warning');
        return false;
      }

      setAuthenticating(true);
      try {
        // 1. Obtener opciones de registro y challenge del servidor
        const optionsJSON = await getPasskeyRegisterOptions(email, displayName);

        // 2. Crear credencial en el dispositivo / teléfono
        const credential = await startRegistration({ optionsJSON });

        // 3. Validar y almacenar la clave pública en el servidor
        const result = await verifyPasskeyRegister(
          email,
          credential,
          deviceName || 'Teléfono / Dispositivo',
          displayName
        );

        if (result?.token && result?.user) {
          setAuthToken(result.token);
          setUser(result.user);
          setShowAuthModal(false);
          addToast(
            `¡Passkey registrado exitosamente para ${result.user.display_name}!`,
            'success'
          );
          return true;
        }
        throw new Error('Respuesta de registro incompleta');
      } catch (error) {
        console.error('Error en registro con Passkey:', error);
        if (error.name === 'NotAllowedError') {
          addToast('El registro biométrico fue cancelado en el dispositivo.', 'warning');
        } else {
          addToast(error.message || 'Error al registrar el Passkey.', 'error');
        }
        return false;
      } finally {
        setAuthenticating(false);
      }
    },
    [addToast]
  );

  // Logout
  const logout = useCallback(() => {
    setAuthToken(null);
    setUser(null);
    addToast('Sesión cerrada correctamente.', 'info');
  }, [addToast]);

  // Revoke a Passkey
  const revokePasskey = useCallback(
    async (passkeyId) => {
      try {
        await deletePasskey(passkeyId);
        addToast('Passkey revocado con éxito.', 'success');
        // Refrescar usuario
        const updatedUser = await getCurrentUser();
        if (updatedUser) {
          setUser(updatedUser);
        }
      } catch (error) {
        addToast(error.message || 'Error al revocar el Passkey.', 'error');
      }
    },
    [addToast]
  );

  return {
    user,
    isAuthenticated: Boolean(user),
    authLoading,
    authenticating,
    showAuthModal,
    setShowAuthModal,
    authMode,
    setAuthMode,
    isWebAuthnSupported,
    loginWithPasskey,
    registerWithPasskey,
    logout,
    revokePasskey,
  };
}
