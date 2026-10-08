import { memo, useRef, useEffect, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';

export const ChatMessageItem = memo(({ msg, onSelectStudent, onScrollToBottom }) => {
  useEffect(() => {
    if (onScrollToBottom) {
      onScrollToBottom();
    }
  }, [msg.content, onScrollToBottom]);

  return (
    <div className={`chat-message ${msg.role}`}>
      <div className={`message-content ${msg.streaming ? 'typing-cursor' : ''}`}>
        <ReactMarkdown>{msg.content || (msg.streaming ? '...' : '')}</ReactMarkdown>
      </div>
      {!msg.streaming && msg.sources && msg.sources.length > 0 && msg.showSources && (
        <div className="message-sources">
          <span className="sources-title">Estudiantes consultados (Contexto):</span>
          <div className="sources-list">
            {msg.sources.map((s, idx) => (
              <div
                key={idx}
                className="source-badge"
                onClick={() => onSelectStudent(s.student_id)}
                title="Ver perfil de este estudiante"
              >
                👤 {s.last_name}, {s.first_name} ({Math.round((s.predicted_risk_score || 0) * 100)}% riesgo)
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
});

export const ChatDrawer = memo(({
  isOpen,
  onClose,
  copilotStatus,
  availableLlmModels,
  selectedModel,
  onModelChange,
  chatMessages,
  queryInput,
  onQueryInputChange,
  queryLoading,
  syncingEmbeddings,
  onSyncEmbeddings,
  onClearChat,
  onSendMessage,
  onSelectStudent,
}) => {
  const chatContainerRef = useRef(null);

  const scrollToBottom = useCallback(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [chatMessages, queryLoading, scrollToBottom]);

  const handleExportChat = useCallback(() => {
    if (!chatMessages || chatMessages.length === 0) return;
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
        msg.sources.forEach((s) => {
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
  }, [chatMessages, selectedModel]);

  if (!isOpen) return null;

  const isOnline = copilotStatus?.status && copilotStatus.status.includes('Online');

  return (
    <div className="copilot-panel">
      <div className="copilot-header">
        <div className="copilot-header-title">
          <h3>🤖 Copilot IA</h3>
          <span className="copilot-header-subtitle">Retención Académica</span>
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
            onClick={onClearChat}
            title="Limpiar conversación"
          >
            🗑️
          </button>
          <button className="btn-close" onClick={onClose} title="Cerrar panel">
            ✕
          </button>
        </div>
      </div>

      <div className="copilot-status-bar">
        {copilotStatus ? (
          <div className="status-info">
            <span className={`status-dot ${isOnline ? 'online' : 'offline'}`}></span>
            <div className="model-selector-wrapper">
              <span className="status-label">LLM:</span>
              <select
                className="model-select"
                value={selectedModel}
                onChange={(e) => onModelChange(e.target.value)}
                disabled={!isOnline}
                title="Seleccionar modelo Ollama"
              >
                {availableLlmModels.length > 0 ? (
                  availableLlmModels.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))
                ) : (
                  <option value="">{copilotStatus.llm_model || 'Desconectado'}</option>
                )}
              </select>
            </div>
            <span className="embedding-badge">
              {copilotStatus.cached_embeddings_count || 0} Embeds
            </span>
          </div>
        ) : (
          <span>Cargando estado...</span>
        )}

        {isOnline && (
          <button
            className="btn-sync-small"
            disabled={syncingEmbeddings}
            onClick={onSyncEmbeddings}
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
            onSelectStudent={onSelectStudent}
            onScrollToBottom={scrollToBottom}
          />
        ))}

        {queryLoading && chatMessages[chatMessages.length - 1]?.role !== 'assistant' && (
          <div className="chat-message assistant loading">
            <div className="message-content">
              <span className="dot-flashing">Generando respuesta...</span>
            </div>
          </div>
        )}
      </div>

      <form onSubmit={onSendMessage} className="chat-input-form">
        <input
          type="text"
          placeholder="Pregunta sobre estudiantes..."
          value={queryInput}
          onChange={(e) => onQueryInputChange(e.target.value)}
          disabled={queryLoading}
        />
        <button type="submit" disabled={queryLoading || !queryInput.trim()}>
          {queryLoading ? '...' : 'Enviar'}
        </button>
      </form>
    </div>
  );
});

export default ChatDrawer;
