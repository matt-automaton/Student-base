import { memo } from 'react';
import './Toast.css';

export const ToastItem = memo(({ toast, onClose }) => {
  const getIcon = () => {
    switch (toast.type) {
      case 'success': return '✅';
      case 'error': return '❌';
      case 'warning': return '⚠️';
      case 'info':
      default: return 'ℹ️';
    }
  };

  return (
    <div className={`toast toast-${toast.type || 'info'}`}>
      <div className="toast-content">
        <span className="toast-icon">{getIcon()}</span>
        <span>{toast.message}</span>
      </div>
      <button className="toast-close-btn" onClick={() => onClose(toast.id)}>
        ✕
      </button>
    </div>
  );
});

export const ToastContainer = memo(({ toasts, onClose }) => {
  if (!toasts || toasts.length === 0) return null;

  return (
    <div className="toast-container">
      {toasts.map((toast) => (
        <ToastItem key={toast.id} toast={toast} onClose={onClose} />
      ))}
    </div>
  );
});

export default ToastContainer;
