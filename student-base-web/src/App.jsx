import { useState, useEffect, useCallback, useMemo, useRef, memo } from 'react'
import StudentDetail from './components/StudentDetail'
import StatBar from './components/StatBar'
import './App.css'
import { getStudents, uploadStudentsExcel, getRagStatus, syncRagEmbeddings, queryRag } from './services/api' // <--- Agrega la nueva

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

function App() {
  const [students, setStudents] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [searchTerm, setSearchTerm] = useState('')
  const [visibleCount, setVisibleCount] = useState(50)

  // Copilot RAG States
  const [showCopilot, setShowCopilot] = useState(false)
  const [copilotStatus, setCopilotStatus] = useState(null)
  const [chatMessages, setChatMessages] = useState([
    { role: 'assistant', content: '¡Hola, Boss! Soy tu Copilot de StudentBase. Pregúntame sobre el rendimiento o riesgo de los estudiantes en la base.' }
  ])
  const [queryInput, setQueryInput] = useState('')
  const [queryLoading, setQueryLoading] = useState(false)
  const [syncingEmbeddings, setSyncingEmbeddings] = useState(false)

  useEffect(() => {
    getStudents().then((data) => {
      setStudents(data);
      if(data.length > 0) setSelectedId(data[0].student_id);
    })

    // Check local Ollama and Embeddings status
    getRagStatus().then((status) => {
      setCopilotStatus(status);
    })
  }, [])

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
  setChatMessages((prev) => [...prev, { role: 'user', content: userQuestion }]);
  setQueryLoading(true);

  try {
    const result = await queryRag(userQuestion);
    setChatMessages((prev) => [...prev, { 
      role: 'assistant', 
      content: result.answer,
      sources: result.sources,
      showSources: result.show_sources !== false  // default true if not provided
    }]);
  } catch (error) {
    setChatMessages((prev) => [...prev, { 
      role: 'assistant', 
      content: `❌ Error al conectar con el servicio RAG: ${error.message || 'Error de red'}. Asegúrate de tener Ollama activo y los modelos requeridos instalados.`
    }]);
  } finally {
    setQueryLoading(false);
  }
};

return (
    <div className="container">
      
      <div className="sidebar">
        <div className="sidebar-header">
          <h2 className="sidebar-title">StudentBase</h2>
          <span className="sidebar-subtitle">Sistema de Gestión Académica</span>
        </div>

        <div className="sidebar-actions">
            
            <button 
                className="btn-primary"
                onClick={() => alert("Función de creación manual en construcción...")} 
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

      {/* MAIN CONTENT: Detalle */}
      <div className="main-content">
          <StudentDetail student={selectedStudent} />
      </div>

      {/* COPILOT RAG PANEL */}
      {showCopilot && (
        <div className="copilot-panel">
          <div className="copilot-header">
            <div className="copilot-header-title">
              <h3>🤖 Copilot IA</h3>
              <span className="copilot-header-subtitle">Outer Heaven Retention</span>
            </div>
            <button className="btn-close" onClick={() => setShowCopilot(false)}>✕</button>
          </div>
          
          <div className="copilot-status-bar">
            {copilotStatus ? (
              <div className="status-info">
                <span className={`status-dot ${copilotStatus.status && copilotStatus.status.includes('Online') ? 'online' : 'offline'}`}></span>
                <span className="status-text">Ollama: {copilotStatus.llm_model || 'Desconectado'}</span>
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

          <div className="chat-messages-container">
            {chatMessages.map((msg, index) => (
              <div key={index} className={`chat-message ${msg.role}`}>
                <div className="message-content">{msg.content}</div>
                {msg.sources && msg.sources.length > 0 && msg.showSources && (
                  <div className="message-sources">
                    <span className="sources-title">Soldados consultados (Contexto):</span>
                    <div className="sources-list">
                      {msg.sources.map((s, idx) => (
                        <div 
                          key={idx} 
                          className="source-badge"
                          onClick={() => setSelectedId(s.student_id)}
                        >
                          👤 {s.last_name}, {s.first_name} ({Math.round(s.predicted_risk_score * 100)}% riesgo)
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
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
    </div>
  )
}

export default App