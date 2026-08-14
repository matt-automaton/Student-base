import { useState, useEffect, useCallback, useMemo, useRef, memo } from 'react'
import ReactMarkdown from 'react-markdown'
import StudentDetail from './components/StudentDetail'
import StatBar from './components/StatBar'
import StudentModal from './components/StudentModal'
import Dashboard from './components/Dashboard'
import './App.css'
import { getStudents, uploadStudentsExcel, getRagStatus, syncRagEmbeddings, queryRag, unloadRagModel, createStudent, updateStudent, deleteStudent } from './services/api'

// Memoized individual Student List Item
const StudentListItem = memo(({ s, isSelected, onClick }) => {
  return (
    <div 
      className={`list-item ${isSelected ? 'selected' : ''}`}
      onClick={onClick}
    >
      <div className="list-item-header">
        <strong className="list-item-name">{s.last_name}, {s.first_name}</strong>
        {s.predicted_risk_score > 0.5 && <span className="list-item-risk-badge">⚠ RIESGO</span>}
      </div>
      
      <div className="list-item-stat-container">
         <StatBar label="Asist." value={s.stats?.attendance || 0} color="#6c757d" />
      </div>
    </div>
  );
});

// Memoized Student List Scrollable Container
const StudentList = memo(({ visibleStudents, selectedId, onSelect, onScroll }) => {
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

// Memoized Chat Message Item with word-by-word Typewriter streaming animation
const ChatMessageItem = memo(({ msg, onSelectStudent, onScrollToBottom }) => {
  const [displayedText, setDisplayedText] = useState(msg.animate ? '' : msg.content);
  const [isTyping, setIsTyping] = useState(!!msg.animate);

  useEffect(() => {
    if (!msg.animate) {
      setDisplayedText(msg.content);
      setIsTyping(false);
      return;
    }

    setIsTyping(true);
    const words = msg.content.split(' ');
    let currentWordIndex = 0;

    // Typewriter effect speed: ~20ms per word
    const timer = setInterval(() => {
      currentWordIndex++;
      if (currentWordIndex <= words.length) {
        setDisplayedText(words.slice(0, currentWordIndex).join(' '));
        if (onScrollToBottom) onScrollToBottom();
      } else {
        clearInterval(timer);
        setIsTyping(false);
        if (onScrollToBottom) onScrollToBottom();
      }
    }, 20);

    return () => clearInterval(timer);
  }, [msg.content, msg.animate, onScrollToBottom]);

  return (
    <div className={`chat-message ${msg.role}`}>
      <div className={`message-content ${isTyping ? 'typing-cursor' : ''}`}>
        <ReactMarkdown>{displayedText}</ReactMarkdown>
      </div>
      {!isTyping && msg.sources && msg.sources.length > 0 && msg.showSources && (
        <div className="message-sources">
          <span className="sources-title">Soldados consultados (Contexto):</span>
          <div className="sources-list">
            {msg.sources.map((s, idx) => (
              <div 
                key={idx} 
                className="source-badge"
                onClick={() => onSelectStudent(s.student_id)}
              >
                👤 {s.last_name}, {s.first_name} ({Math.round(s.predicted_risk_score * 100)}% riesgo)
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
});

function App() {
  const [students, setStudents] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [searchTerm, setSearchTerm] = useState('')
  const [visibleCount, setVisibleCount] = useState(50)
  const [viewMode, setViewMode] = useState('student') // 'student' | 'dashboard'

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

  // Initial welcome message
  const DEFAULT_CHAT_MESSAGE = useMemo(() => [
    { role: 'assistant', content: '¡Hola, Boss! Soy tu Copilot de StudentBase. Pregúntame sobre el rendimiento o riesgo de los estudiantes en la base.' }
  ], []);

  // Copilot RAG States with LocalStorage Persistence
  const [showCopilot, setShowCopilot] = useState(false)
  const [copilotStatus, setCopilotStatus] = useState(null)
  const [selectedModel, setSelectedModel] = useState('')
  const [chatMessages, setChatMessages] = useState(() => {
    try {
      const savedChat = localStorage.getItem('studentbase_copilot_chat');
      if (savedChat) {
        const parsed = JSON.parse(savedChat);
        if (Array.isArray(parsed) && parsed.length > 0) {
          // Remove animate flag for loaded messages
          return parsed.map(msg => ({ ...msg, animate: false }));
        }
      }
    } catch (e) {
      console.error("Error loading chat from localStorage", e);
    }
    return [{ role: 'assistant', content: '¡Hola, Boss! Soy tu Copilot de StudentBase. Pregúntame sobre el rendimiento o riesgo de los estudiantes en la base.' }];
  });
  const [queryInput, setQueryInput] = useState('')
  const [queryLoading, setQueryLoading] = useState(false)
  const [syncingEmbeddings, setSyncingEmbeddings] = useState(false)

  // Save chat to localStorage whenever chatMessages changes
  useEffect(() => {
    try {
      localStorage.setItem('studentbase_copilot_chat', JSON.stringify(chatMessages));
    } catch (e) {
      console.error("Error saving chat to localStorage", e);
    }
  }, [chatMessages]);

  // Modal States
  const [showModal, setShowModal] = useState(false)
  const [modalMode, setModalMode] = useState('create') // 'create' | 'edit'
  const [editingStudentData, setEditingStudentData] = useState(null)

  const chatContainerRef = useRef(null);

  const scrollToBottom = useCallback(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [chatMessages, queryLoading, scrollToBottom]);

  useEffect(() => {
    getStudents().then((data) => {
      setStudents(data);
      if(data.length > 0) setSelectedId(data[0].student_id);
    })

    // Check local Ollama and Embeddings status
    getRagStatus().then((status) => {
      setCopilotStatus(status);
      if (status?.llm_model) {
        setSelectedModel(prev => prev || status.llm_model);
      }
    })
  }, [])

  // Filter available LLM models (excluding embedding models)
  const availableLlmModels = useMemo(() => {
    if (!copilotStatus?.all_models) return [];
    return copilotStatus.all_models.filter(m => !m.toLowerCase().includes('nomic') && !m.toLowerCase().includes('embed'));
  }, [copilotStatus]);

  // Filter students based on search term
  const filteredStudents = useMemo(() => {
    const cleanSearch = searchTerm.toLowerCase().trim();
    if (!cleanSearch) return students;
    return students.filter(s => {
      const fullName = `${s.first_name} ${s.last_name}`.toLowerCase();
      return fullName.includes(cleanSearch) || s.student_id.toLowerCase().includes(cleanSearch);
    });
  }, [students, searchTerm]);

  // Slice visible students list (lazy rendering / infinite scroll)
  const visibleStudents = useMemo(() => {
    return filteredStudents.slice(0, visibleCount);
  }, [filteredStudents, visibleCount]);

  const selectedStudent = useMemo(() => {
    return students.find(s => s.student_id === selectedId);
  }, [students, selectedId]);

  const handleSelectStudent = useCallback((id) => {
    setSelectedId(id);
    setViewMode('student');
  }, []);

  const handleScroll = useCallback((e) => {
    const { scrollTop, clientHeight, scrollHeight } = e.currentTarget;
    if (scrollHeight - scrollTop - clientHeight < 100) {
      setVisibleCount(prev => Math.min(prev + 50, filteredStudents.length));
    }
  }, [filteredStudents.length]);

  const fileInputRef = useRef(null); // Referencia al input invisible

const handleFileUpload = async (e) => {
  const file = e.target.files[0];
  if (!file) return;

  if (!file.name.endsWith('.xlsx')) {
    alert("⚠️ Solo aceptamos archivos Excel (.xlsx)");
    return;
  }

  const confirmUpload = window.confirm(`¿Seguro que quieres cargar el archivo "${file.name}"?`);
  if (!confirmUpload) return;

  try {
    const result = await uploadStudentsExcel(file);
    alert(`✅ Éxito: ${result.message}`);

    // Recargar la lista automáticamente para ver a los nuevos
    const data = await getStudents();
    setStudents(data);

  } catch (error) {
    console.error("Error al subir archivo:", error);
    alert("❌ Error al subir el archivo. Revisa que el Excel tenga el formato correcto.");
  }

  // Limpiar el input para permitir subir el mismo archivo de nuevo si se corrige
  e.target.value = null; 
};

const handleModelChange = async (newModel) => {
  const oldModel = selectedModel;
  setSelectedModel(newModel);
  if (oldModel && oldModel !== newModel) {
    console.log(`Liberando modelo anterior '${oldModel}' de la memoria...`);
    await unloadRagModel(oldModel);
  }
};

const handleSyncEmbeddings = async () => {
  setSyncingEmbeddings(true);
  try {
    const result = await syncRagEmbeddings();
    alert(`✅ Éxito: ${result.message} (${result.synced_count} nuevos embeddings creados).`);
    const status = await getRagStatus();
    setCopilotStatus(status);
  } catch (error) {
    console.error("Error al sincronizar embeddings:", error);
    alert("❌ Error al sincronizar embeddings. Asegúrate de tener Ollama corriendo con el modelo nomic-embed-text.");
  } finally {
    setSyncingEmbeddings(false);
  }
};

const handleSendQuery = async (e) => {
  e.preventDefault();
  if (!queryInput.trim() || queryLoading) return;

  const userQuestion = queryInput;
  setQueryInput('');
  
  const history = chatMessages.map(msg => ({
    role: msg.role,
    content: msg.content
  }));

  setChatMessages((prev) => [...prev, { role: 'user', content: userQuestion }]);
  setQueryLoading(true);

  try {
    const result = await queryRag(userQuestion, history, selectedModel);
    setChatMessages((prev) => [...prev, { 
      role: 'assistant', 
      content: result.answer,
      sources: result.sources,
      showSources: result.show_sources !== false,
      animate: true
    }]);
  } catch (error) {
    setChatMessages((prev) => [...prev, { 
      role: 'assistant', 
      content: `❌ Error al conectar con el servicio RAG: ${error.message || 'Error de red'}. Asegúrate de tener Ollama activo y los modelos requeridos instalados.`,
      animate: true
    }]);
  } finally {
    setQueryLoading(false);
  }
};

const handleClearChat = () => {
  if (chatMessages.length > 1) {
    const confirmClear = window.confirm("¿Deseas reiniciar la conversación con el Copilot?");
    if (!confirmClear) return;
  }
  const initial = [{ role: 'assistant', content: '¡Hola, Boss! Soy tu Copilot de StudentBase. Pregúntame sobre el rendimiento o riesgo de los estudiantes en la base.' }];
  setChatMessages(initial);
  try {
    localStorage.setItem('studentbase_copilot_chat', JSON.stringify(initial));
  } catch (e) {
    console.error(e);
  }
};

const handleExportChat = () => {
  if (chatMessages.length === 0) return;
  const now = new Date();
  const timestamp = now.toISOString().replace(/[:.]/g, '-');
  let mdContent = `# Registro de Sesión - Copilot IA StudentBase\n`;
  mdContent += `**Fecha:** ${now.toLocaleString()}\n`;
  mdContent += `**Modelo Utilizado:** ${selectedModel || 'Default'}\n\n---\n\n`;

  chatMessages.forEach((msg) => {
    const roleName = msg.role === 'user' ? '🧑 Director / Usuario' : '🤖 Copilot IA';
    mdContent += `### ${roleName}\n\n${msg.content}\n\n`;
    if (msg.sources && msg.sources.length > 0) {
      mdContent += `*Contexto de alumnos consultados:*\n`;
      msg.sources.forEach(s => {
        mdContent += `- **${s.last_name}, ${s.first_name}** (RUT: ${s.student_id}) - Riesgo: ${Math.round((s.predicted_risk_score || 0) * 100)}%\n`;
      });
      mdContent += `\n`;
    }
    mdContent += `---\n\n`;
  });

  const blob = new Blob([mdContent], { type: 'text/markdown;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', `copilot_chat_${timestamp}.md`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
};

const handleOpenCreateModal = () => {
  setModalMode('create');
  setEditingStudentData(null);
  setShowModal(true);
};

const handleOpenEditModal = (student) => {
  setModalMode('edit');
  setEditingStudentData(student);
  setShowModal(true);
};

const handleDeleteStudent = async (studentId) => {
  const confirmDelete = window.confirm(`¿Estás seguro de que deseas dar de baja al alumno con ID/RUT ${studentId}?`);
  if (!confirmDelete) return;

  try {
    await deleteStudent(studentId);
    alert("✅ Alumno dado de baja exitosamente.");
    
    // Refresh student list
    const data = await getStudents();
    setStudents(data);
    
    // Clear selection if deleted student was active
    if (selectedId === studentId) {
      if (data.length > 0) {
        setSelectedId(data[0].student_id);
      } else {
        setSelectedId(null);
      }
    }
    
    // Refresh embeddings count
    const status = await getRagStatus();
    setCopilotStatus(status);
  } catch (err) {
    alert(`❌ Error al dar de baja: ${err.message || 'Error desconocido'}`);
  }
};

const handleSaveStudent = async (formData) => {
  try {
    if (modalMode === 'create') {
      const response = await createStudent(formData);
      alert(`✅ Alumno inscrito exitosamente: ${response.message || 'Éxito'}`);
      
      // Refresh list and select new student
      const data = await getStudents();
      setStudents(data);
      setSelectedId(formData.student_id);
    } else {
      const response = await updateStudent(formData.student_id, formData);
      alert(`✅ Datos actualizados exitosamente: ${response.message || 'Éxito'}`);
      
      // Refresh list
      const data = await getStudents();
      setStudents(data);
    }
    
    setShowModal(false);
    
    // Refresh embeddings status
    const status = await getRagStatus();
    setCopilotStatus(status);
  } catch (err) {
    alert(`❌ Error al guardar datos: ${err.message || 'Error de red'}`);
  }
};

return (
    <div className="container">
      
      <div className="sidebar">
        <div className="sidebar-header">
          <div className="sidebar-header-info">
            <h2 className="sidebar-title">StudentBase</h2>
            <span className="sidebar-subtitle">Sistema de Gestión Académica</span>
          </div>
          <button 
            className="theme-toggle-btn"
            onClick={() => setDarkMode(prev => !prev)}
            title={darkMode ? "Cambiar a Modo Claro" : "Cambiar a Modo Oscuro"}
          >
            {darkMode ? '☀️' : '🌙'}
          </button>
        </div>

        <div className="sidebar-actions">
            
            <button 
                className="btn-primary"
                onClick={handleOpenCreateModal} 
            >
                + Nuevo Alumno
            </button>

            <input 
                type="file" 
                ref={fileInputRef} 
                style={{ display: 'none' }} 
                onChange={handleFileUpload} 
                accept=".xlsx"
            />
            <button 
                onClick={() => fileInputRef.current.click()}
                className="btn-secondary"
            >
                <span>📂</span> Importar Excel
            </button>

            <button 
                onClick={() => setViewMode(viewMode === 'dashboard' ? 'student' : 'dashboard')}
                className={`btn-dashboard ${viewMode === 'dashboard' ? 'active' : ''}`}
            >
                <span>📈</span> Dashboard General
            </button>

            <button 
                onClick={() => setShowCopilot(!showCopilot)}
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
        />
      </div>

      {/* MAIN CONTENT: Detalle o Dashboard */}
      <div className="main-content">
        {viewMode === 'dashboard' ? (
          <Dashboard />
        ) : (
          <StudentDetail 
            student={selectedStudent} 
            onEdit={handleOpenEditModal}
            onDelete={handleDeleteStudent}
          />
        )}
      </div>

      {/* COPILOT RAG PANEL */}
      {showCopilot && (
        <div className="copilot-panel">
          <div className="copilot-header">
            <div className="copilot-header-title">
              <h3>🤖 Copilot IA</h3>
              <span className="copilot-header-subtitle">Outer Heaven Retention</span>
            </div>
            <div className="copilot-header-actions">
              <button 
                className="btn-copilot-header-action" 
                onClick={handleExportChat} 
                title="Exportar conversación (.md)"
              >
                📥
              </button>
              <button 
                className="btn-copilot-header-action" 
                onClick={handleClearChat} 
                title="Limpiar conversación"
              >
                🗑️
              </button>
              <button className="btn-close" onClick={() => setShowCopilot(false)} title="Cerrar panel">✕</button>
            </div>
          </div>
          
          <div className="copilot-status-bar">
            {copilotStatus ? (
              <div className="status-info">
                <span className={`status-dot ${copilotStatus.status && copilotStatus.status.includes('Online') ? 'online' : 'offline'}`}></span>
                <div className="model-selector-wrapper">
                  <span className="status-label">LLM:</span>
                  <select 
                    className="model-select"
                    value={selectedModel}
                    onChange={(e) => handleModelChange(e.target.value)}
                    disabled={!copilotStatus.status || !copilotStatus.status.includes('Online')}
                    title="Seleccionar modelo Ollama"
                  >
                    {availableLlmModels.length > 0 ? (
                      availableLlmModels.map(m => (
                        <option key={m} value={m}>{m}</option>
                      ))
                    ) : (
                      <option value="">{copilotStatus.llm_model || 'Desconectado'}</option>
                    )}
                  </select>
                </div>
                <span className="embedding-badge">{copilotStatus.cached_embeddings_count || 0} Embeds</span>
              </div>
            ) : (
              <span>Cargando estado...</span>
            )}
            
            {copilotStatus && copilotStatus.status && copilotStatus.status.includes('Online') && (
              <button 
                className="btn-sync-small" 
                disabled={syncingEmbeddings}
                onClick={handleSyncEmbeddings}
              >
                {syncingEmbeddings ? 'Sincronizando...' : '🔄 Sync'}
              </button>
            )}
          </div>

          <div className="chat-messages-container" ref={chatContainerRef}>
            {chatMessages.map((msg, index) => (
              <ChatMessageItem 
                key={index} 
                msg={msg} 
                onSelectStudent={setSelectedId}
                onScrollToBottom={scrollToBottom}
              />
            ))}
            {queryLoading && (
              <div className="chat-message assistant loading">
                <div className="message-content">
                  <span className="dot-flashing">Generando respuesta...</span>
                </div>
              </div>
            )}
          </div>

          <form onSubmit={handleSendQuery} className="chat-input-form">
            <input 
              type="text" 
              placeholder="Pregunta sobre estudiantes..."
              value={queryInput}
              onChange={(e) => setQueryInput(e.target.value)}
              disabled={queryLoading}
            />
            <button type="submit" disabled={queryLoading || !queryInput.trim()}>
              Enviar
            </button>
          </form>
        </div>
      )}

      <StudentModal 
        isOpen={showModal}
        mode={modalMode}
        studentData={editingStudentData}
        onClose={() => setShowModal(false)}
        onSave={handleSaveStudent}
      />
    </div>
  )
}

export default App