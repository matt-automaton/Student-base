import { useState, useEffect, useCallback, useRef } from 'react';
import StudentDetail from './components/StudentDetail';
import StudentModal from './components/StudentModal';
import Dashboard from './components/Dashboard';
import StudentList from './components/StudentList';
import ChatDrawer from './components/ChatDrawer';
import ToastContainer from './components/Toast';
import AuthModal from './components/AuthModal';
import LoginScreen from './components/LoginScreen';
import { useToasts } from './hooks/useToasts';
import { useStudents } from './hooks/useStudents';
import { useRagChat } from './hooks/useRagChat';
import { usePasskeyAuth } from './hooks/usePasskeyAuth';
import './App.css';

function App() {
  const [viewMode, setViewMode] = useState('student'); // 'student' | 'dashboard'
  const fileInputRef = useRef(null);

  // Dark Mode State with LocalStorage Persistence
  const [darkMode, setDarkMode] = useState(() => {
    const savedTheme = localStorage.getItem('theme');
    return savedTheme ? savedTheme === 'dark' : false;
  });

  useEffect(() => {
    if (darkMode) {
      document.documentElement.setAttribute('data-theme', 'dark');
      localStorage.setItem('theme', 'dark');
    } else {
      document.documentElement.setAttribute('data-theme', 'light');
      localStorage.setItem('theme', 'light');
    }
  }, [darkMode]);

  // Toast Notification System
  const toastsHook = useToasts();
  const { toasts, removeToast } = toastsHook;

  // Students Management Hook
  const {
    students,
    loading: studentsLoading,
    selectedId,
    setSelectedId,
    searchTerm,
    setSearchTerm,
    setVisibleCount,
    visibleStudents,
    selectedStudent,
    showModal,
    setShowModal,
    modalMode,
    editingStudentData,
    openCreateModal,
    openEditModal,
    handleSaveStudent,
    handleDelete,
    handleExcelUpload,
  } = useStudents(toastsHook);

  // Copilot RAG Hook
  const {
    showCopilot,
    setShowCopilot,
    copilotStatus,
    selectedModel,
    availableLlmModels,
    chatMessages,
    queryInput,
    setQueryInput,
    queryLoading,
    syncingEmbeddings,
    handleSyncEmbeddings,
    handleModelChange,
    handleClearChat,
    handleSendMessage,
  } = useRagChat(toastsHook);

  // Passkey Authentication Hook
  const {
    user,
    isAuthenticated,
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
  } = usePasskeyAuth(toastsHook);

  const handleSelectStudent = useCallback(
    (id) => {
      setSelectedId(id);
      setViewMode('student');
    },
    [setSelectedId]
  );

  const handleScroll = useCallback(
    (e) => {
      const { scrollTop, clientHeight, scrollHeight } = e.currentTarget;
      if (scrollHeight - scrollTop - clientHeight < 100) {
        setVisibleCount((prev) => Math.min(prev + 50, (students || []).length));
      }
    },
    [students, setVisibleCount]
  );

  const onFileInputChange = useCallback(
    (e) => {
      const file = e.target.files[0];
      if (file) {
        handleExcelUpload(file);
      }
      e.target.value = null;
    },
    [handleExcelUpload]
  );

  // Require Passkey authentication before entering the application
  if (!isAuthenticated) {
    return (
      <>
        <ToastContainer toasts={toasts} onClose={removeToast} />
        <LoginScreen
          onLogin={loginWithPasskey}
          onRegister={registerWithPasskey}
          authenticating={authenticating}
          authLoading={authLoading}
          isWebAuthnSupported={isWebAuthnSupported}
          darkMode={darkMode}
          onToggleDarkMode={() => setDarkMode((prev) => !prev)}
        />
      </>
    );
  }

  return (
    <div className="container">
      {/* Toast Notification Layer */}
      <ToastContainer toasts={toasts} onClose={removeToast} />

      {/* Sidebar: Navigation, Actions, Search, Student List */}
      <div className="sidebar">
        <div className="sidebar-header">
          <div className="sidebar-header-info">
            <h2 className="sidebar-title">StudentBase</h2>
            <span className="sidebar-subtitle">Sistema de Gestión Académica</span>
          </div>
          <button
            className="theme-toggle-btn"
            onClick={() => setDarkMode((prev) => !prev)}
            title={darkMode ? 'Cambiar a Modo Claro' : 'Cambiar a Modo Oscuro'}
          >
            {darkMode ? '☀️' : '🌙'}
          </button>
        </div>

        {/* User Profile & Passkey Status */}
        <div className="sidebar-auth-section">
          <div
            className="auth-user-card"
            onClick={() => {
              setAuthMode('manage');
              setShowAuthModal(true);
            }}
            title="Administrar mis Passkeys / Cerrar sesión"
          >
            <div className="auth-user-meta">
              <div className="auth-avatar">
                {(user?.display_name || user?.email || 'U').charAt(0).toUpperCase()}
              </div>
              <div className="auth-user-texts">
                <span className="auth-user-name">{user?.display_name || user?.email}</span>
                <span className="auth-user-badge">🟢 Passkey Activo</span>
              </div>
            </div>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }} title="Configuración de Passkeys">⚙️</span>
          </div>
        </div>

        <div className="sidebar-actions">
          <button className="btn-primary" onClick={openCreateModal}>
            + Nuevo Alumno
          </button>

          <input
            type="file"
            ref={fileInputRef}
            style={{ display: 'none' }}
            onChange={onFileInputChange}
            accept=".xlsx"
          />
          <button
            onClick={() => fileInputRef.current && fileInputRef.current.click()}
            className="btn-secondary"
          >
            <span>📂</span> Importar Excel
          </button>

          <button
            onClick={() => setViewMode((prev) => (prev === 'dashboard' ? 'student' : 'dashboard'))}
            className={`btn-dashboard ${viewMode === 'dashboard' ? 'active' : ''}`}
          >
            <span>📈</span> Dashboard General
          </button>

          <button
            onClick={() => setShowCopilot((prev) => !prev)}
            className={`btn-copilot ${showCopilot ? 'active' : ''}`}
          >
            <span>🤖</span> Copilot IA (RAG)
          </button>
        </div>

        <div className="search-container">
          <input
            type="text"
            className="search-input"
            placeholder="🔍 Buscar por nombre o RUT..."
            value={searchTerm}
            onChange={(e) => {
              setSearchTerm(e.target.value);
              setVisibleCount(50);
            }}
          />
        </div>

        <StudentList
          visibleStudents={visibleStudents}
          selectedId={selectedId}
          onSelect={handleSelectStudent}
          onScroll={handleScroll}
          loading={studentsLoading}
        />
      </div>

      {/* Main Content: Student Detail or Dashboard Analytics */}
      <div className="main-content">
        {viewMode === 'dashboard' ? (
          <Dashboard />
        ) : (
          <StudentDetail
            student={selectedStudent}
            onEdit={openEditModal}
            onDelete={handleDelete}
          />
        )}
      </div>

      {/* RAG Copilot Panel Drawer */}
      <ChatDrawer
        isOpen={showCopilot}
        onClose={() => setShowCopilot(false)}
        copilotStatus={copilotStatus}
        availableLlmModels={availableLlmModels}
        selectedModel={selectedModel}
        onModelChange={handleModelChange}
        chatMessages={chatMessages}
        queryInput={queryInput}
        onQueryInputChange={setQueryInput}
        queryLoading={queryLoading}
        syncingEmbeddings={syncingEmbeddings}
        onSyncEmbeddings={handleSyncEmbeddings}
        onClearChat={handleClearChat}
        onSendMessage={handleSendMessage}
        onSelectStudent={handleSelectStudent}
      />

      {/* Modal for Student Creation & Edition */}
      <StudentModal
        isOpen={showModal}
        mode={modalMode}
        studentData={editingStudentData}
        onClose={() => setShowModal(false)}
        onSave={handleSaveStudent}
      />

      {/* Modal for Passkey / Phone WebAuthn Authentication */}
      <AuthModal
        isOpen={showAuthModal}
        onClose={() => setShowAuthModal(false)}
        mode={authMode}
        onModeChange={setAuthMode}
        user={user}
        authenticating={authenticating}
        onLogin={loginWithPasskey}
        onRegister={registerWithPasskey}
        onLogout={logout}
        onRevokePasskey={revokePasskey}
        isWebAuthnSupported={isWebAuthnSupported}
      />
    </div>
  );
}

export default App;