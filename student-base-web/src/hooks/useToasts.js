import { useState, useCallback, useMemo } from 'react';

export function useToasts() {
  const [toasts, setToasts] = useState([]);

  const addToast = useCallback((message, type = 'info', duration = 4000) => {
    const id = Date.now() + Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, message, type }]);

    if (duration > 0) {
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, duration);
    }
  }, []);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const toastSuccess = useCallback((msg, dur) => addToast(msg, 'success', dur), [addToast]);
  const toastError = useCallback((msg, dur) => addToast(msg, 'error', dur), [addToast]);
  const toastWarning = useCallback((msg, dur) => addToast(msg, 'warning', dur), [addToast]);
  const toastInfo = useCallback((msg, dur) => addToast(msg, 'info', dur), [addToast]);

  return useMemo(() => ({
    toasts,
    addToast,
    removeToast,
    toastSuccess,
    toastError,
    toastWarning,
    toastInfo,
  }), [toasts, addToast, removeToast, toastSuccess, toastError, toastWarning, toastInfo]);
}

