import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  getRagStatus,
  syncRagEmbeddings,
  streamRagQuery,
  unloadRagModel,
} from '../services/api';

const DEFAULT_WELCOME_MSG = {
  role: 'assistant',
  content: '¡Hola! Soy tu Copilot de StudentBase. Pregúntame sobre el rendimiento o riesgo de los estudiantes en la base.',
};

export function useRagChat(toast) {
  const [showCopilot, setShowCopilot] = useState(false);
  const [copilotStatus, setCopilotStatus] = useState(null);
  const [selectedModel, setSelectedModel] = useState('');
  const [queryInput, setQueryInput] = useState('');
  const [queryLoading, setQueryLoading] = useState(false);
  const [syncingEmbeddings, setSyncingEmbeddings] = useState(false);

  const [chatMessages, setChatMessages] = useState(() => {
    try {
      const savedChat = localStorage.getItem('studentbase_copilot_chat');
      if (savedChat) {
        const parsed = JSON.parse(savedChat);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed.map((msg) => ({ ...msg, animate: false }));
        }
      }
    } catch (e) {
      console.error('Error loading chat from localStorage', e);
    }
    return [DEFAULT_WELCOME_MSG];
  });

  // Save chat to localStorage
  useEffect(() => {
    try {
      localStorage.setItem('studentbase_copilot_chat', JSON.stringify(chatMessages));
    } catch (e) {
      console.error('Error saving chat to localStorage', e);
    }
  }, [chatMessages]);

  const fetchRagStatus = useCallback(async () => {
    try {
      const status = await getRagStatus();
      setCopilotStatus(status);
      if (status?.llm_model) {
        setSelectedModel((prev) => prev || status.llm_model);
      }
    } catch {
      // Offline or error
    }
  }, []);

  useEffect(() => {
    fetchRagStatus();
  }, [fetchRagStatus]);

  const availableLlmModels = useMemo(() => {
    if (!copilotStatus?.all_models) return [];
    return copilotStatus.all_models.filter(
      (m) => !m.toLowerCase().includes('nomic') && !m.toLowerCase().includes('embed')
    );
  }, [copilotStatus]);

  const handleSyncEmbeddings = useCallback(async () => {
    setSyncingEmbeddings(true);
    try {
      const res = await syncRagEmbeddings();
      toast?.toastSuccess(`Sincronizados ${res.synced_count || 0} embeddings con éxito.`);
      await fetchRagStatus();
    } catch {
      toast?.toastError('Error al sincronizar embeddings con Ollama.');
    } finally {
      setSyncingEmbeddings(false);
    }
  }, [toast, fetchRagStatus]);

  const handleModelChange = useCallback(
    async (newModel) => {
      const previousModel = selectedModel;
      setSelectedModel(newModel);
      try {
        if (previousModel && previousModel !== newModel) {
          await unloadRagModel(previousModel);
        }
        toast?.toastInfo(`Modelo cambiado a ${newModel}`);
      } catch {
        // Handled silently
      }
    },
    [selectedModel, toast]
  );

  const handleClearChat = useCallback(() => {
    setChatMessages([DEFAULT_WELCOME_MSG]);
    localStorage.removeItem('studentbase_copilot_chat');
    toast?.toastInfo('Historial de chat reiniciado.');
  }, [toast]);

  const handleSendMessage = useCallback(
    async (e) => {
      if (e) e.preventDefault();
      const question = queryInput.trim();
      if (!question || queryLoading) return;

      const userMsg = { role: 'user', content: question };
      const currentHistory = chatMessages.slice(-6); // last 6 turns

      // Add user message and empty streaming placeholder
      setChatMessages((prev) => [
        ...prev,
        userMsg,
        { role: 'assistant', content: '', sources: [], showSources: true, streaming: true },
      ]);
      setQueryInput('');
      setQueryLoading(true);

      let accumulatedAnswer = '';
      let detectedSources = [];

      await streamRagQuery({
        question,
        history: currentHistory,
        model: selectedModel,
        onSources: (data) => {
          if (data.sources) {
            detectedSources = data.sources;
            setChatMessages((prev) => {
              const updated = [...prev];
              const lastIdx = updated.length - 1;
              if (lastIdx >= 0 && updated[lastIdx].role === 'assistant') {
                updated[lastIdx] = {
                  ...updated[lastIdx],
                  sources: detectedSources,
                  modelUsed: data.model_used,
                };
              }
              return updated;
            });
          }
        },
        onToken: (token) => {
          accumulatedAnswer += token;
          setChatMessages((prev) => {
            const updated = [...prev];
            const lastIdx = updated.length - 1;
            if (lastIdx >= 0 && updated[lastIdx].role === 'assistant') {
              updated[lastIdx] = {
                ...updated[lastIdx],
                content: accumulatedAnswer,
              };
            }
            return updated;
          });
        },
        onDone: () => {
          setQueryLoading(false);
          setChatMessages((prev) => {
            const updated = [...prev];
            const lastIdx = updated.length - 1;
            if (lastIdx >= 0 && updated[lastIdx].role === 'assistant') {
              updated[lastIdx] = {
                ...updated[lastIdx],
                content: accumulatedAnswer || 'No se pudo generar respuesta.',
                streaming: false,
              };
            }
            return updated;
          });
        },
        onError: (err) => {
          setQueryLoading(false);
          setChatMessages((prev) => {
            const updated = [...prev];
            const lastIdx = updated.length - 1;
            if (lastIdx >= 0 && updated[lastIdx].role === 'assistant') {
              updated[lastIdx] = {
                ...updated[lastIdx],
                content: `⚠️ Error de comunicación con Copilot: ${err}`,
                streaming: false,
              };
            }
            return updated;
          });
          toast?.toastError('Error al consultar el Copilot IA.');
        },
      });
    },
    [queryInput, queryLoading, chatMessages, selectedModel, toast]
  );

  return {
    showCopilot,
    setShowCopilot,
    copilotStatus,
    selectedModel,
    setSelectedModel,
    availableLlmModels,
    chatMessages,
    queryInput,
    setQueryInput,
    queryLoading,
    syncingEmbeddings,
    fetchRagStatus,
    handleSyncEmbeddings,
    handleModelChange,
    handleClearChat,
    handleSendMessage,
  };
}
