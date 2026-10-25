// src/services/api.js
import { matchesStudentQuery } from '../utils/text';

const API_URL = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
const API_KEY = import.meta.env.VITE_API_KEY || "";

export const getAuthToken = () => {
  return localStorage.getItem('passkey_auth_token') || '';
};

export const setAuthToken = (token) => {
  if (token) {
    localStorage.setItem('passkey_auth_token', token);
  } else {
    localStorage.removeItem('passkey_auth_token');
  }
};

// Helper para adjuntar X-API-Key y JWT Bearer de forma segura en las peticiones
const getAuthHeaders = (extra = {}) => {
  const headers = { ...extra };
  if (API_KEY) {
    headers["X-API-Key"] = API_KEY;
  }
  const token = getAuthToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
};

// Control dinámico de modo simulado (Mock) desde variable de entorno
const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";

// Datos simulados para desarrollo y testing sin backend
const MOCK_STUDENTS = [
    { 
        student_id: "18231671-6", 
        first_name: "Leandro", 
        last_name: "Albornoz", 
        email: "l.albornoz@duocuc.cl",
        socioeconomic_level: "E", 
        entry_score: 698, 
        predicted_risk_score: 0.30,
        risk_factors: ["Vulnerabilidad socioeconómica (Tramo E)", "Rendimiento deficiente en Base de Datos (40 pts)"],
        stats: { math: 85, prog: 90, db: 40, eng: 60, attendance: 75 },
        status: "Active"
    },
    { 
        student_id: "19482103-2", 
        first_name: "Camila", 
        last_name: "Santander", 
        email: "c.santander@duocuc.cl",
        socioeconomic_level: "D", 
        entry_score: 450, 
        predicted_risk_score: 0.78,
        risk_factors: ["Asistencia crítica (42%)", "Reprobación en Matemáticas (30 pts)", "Puntaje de admisión bajo (450 pts)"],
        stats: { math: 30, prog: 45, db: 38, eng: 55, attendance: 42 },
        status: "Active"
    },
    { 
        student_id: "17544371-7", 
        first_name: "María", 
        last_name: "Bahamonde", 
        email: "m.bahamonde@duocuc.cl",
        socioeconomic_level: "B", 
        entry_score: 594, 
        predicted_risk_score: 0.08,
        risk_factors: ["Rendimiento académico y asistencia estables"],
        stats: { math: 70, prog: 75, db: 90, eng: 80, attendance: 98 },
        status: "Active"
    }
]; 

export const getStudents = async (search = "") => {
    if (USE_MOCK) {
        console.log("⚠️ MODO MOCK: Cargando datos simulados...");
        return new Promise((resolve) => {
            const filtered = search
                ? MOCK_STUDENTS.filter(s => matchesStudentQuery(s, search))
                : MOCK_STUDENTS;
            setTimeout(() => resolve(filtered), 200);
        });
    } else {
        try {
            const params = new URLSearchParams();
            if (search && search.trim()) {
                params.append("search", search.trim());
            }
            const queryString = params.toString() ? `?${params.toString()}` : "";
            const response = await fetch(`${API_URL}/students${queryString}`, {
                headers: getAuthHeaders()
            });
            if (!response.ok) throw new Error("Error en la red");
            const data = await response.json();
            return data.data || data; 
        } catch (error) {
            console.error("Fallo de conexión:", error);
            return [];
        }
    }
};

export const uploadStudentsExcel = async (file) => {
  const formData = new FormData();
  formData.append('file', file); // 'file' debe coincidir con el nombre en Python

  try {
    const response = await fetch(`${API_URL}/upload-students`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: formData,
    });
    
    if (!response.ok) throw new Error("Error en la subida");
    return await response.json();
  } catch (error) {
    console.error("Fallo táctico:", error);
    throw error;
  }
};

export const getRagStatus = async () => {
  try {
    const response = await fetch(`${API_URL}/rag/status`, {
      headers: getAuthHeaders()
    });
    if (!response.ok) throw new Error("Error fetching RAG status");
    return await response.json();
  } catch (error) {
    console.error("Error al obtener estado RAG:", error);
    return { status: "Offline", message: error.message };
  }
};

export const syncRagEmbeddings = async () => {
  try {
    const response = await fetch(`${API_URL}/rag/sync`, {
      method: 'POST',
      headers: getAuthHeaders()
    });
    if (!response.ok) throw new Error("Error syncing embeddings");
    return await response.json();
  } catch (error) {
    console.error("Error al sincronizar embeddings RAG:", error);
    throw error;
  }
};

export const queryRag = async (question, history = [], model = null) => {
  try {
    const response = await fetch(`${API_URL}/rag/query`, {
      method: 'POST',
      headers: getAuthHeaders({
        'Content-Type': 'application/json'
      }),
      body: jsonRequestHelper({ question, history, model })
    });
    if (!response.ok) throw new Error("Error querying RAG");
    return await response.json();
  } catch (error) {
    console.error("Error en consulta RAG:", error);
    throw error;
  }
};

export const streamRagQuery = async ({
  question,
  history = [],
  model = null,
  onToken,
  onSources,
  onDone,
  onError
}) => {
  try {
    const response = await fetch(`${API_URL}/rag/stream`, {
      method: 'POST',
      headers: getAuthHeaders({
        'Content-Type': 'application/json'
      }),
      body: JSON.stringify({ question, history, model })
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      let currentEvent = null;

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) {
          currentEvent = null;
          continue;
        }

        if (trimmed.startsWith('event:')) {
          currentEvent = trimmed.replace('event:', '').trim();
        } else if (trimmed.startsWith('data:')) {
          const rawData = trimmed.replace('data:', '').trim();
          try {
            const parsed = JSON.parse(rawData);
            if (currentEvent === 'sources' && onSources) {
              onSources(parsed);
            } else if (currentEvent === 'token' && onToken) {
              onToken(parsed.token);
            } else if (currentEvent === 'error' && onError) {
              onError(parsed.error);
            } else if (currentEvent === 'done' && onDone) {
              onDone(parsed);
            }
          } catch {
            // ignore malformed JSON chunk
          }
        }
      }
    }

    if (onDone) onDone({ done: true });
  } catch (error) {
    console.error("Error en streaming RAG:", error);
    if (onError) onError(error.message || String(error));
  }
};

export const unloadRagModel = async (model = null) => {
  try {
    const response = await fetch(`${API_URL}/rag/unload-model`, {
      method: 'POST',
      headers: getAuthHeaders({
        'Content-Type': 'application/json'
      }),
      body: jsonRequestHelper({ model })
    });
    if (!response.ok) throw new Error("Error unloading model");
    return await response.json();
  } catch (error) {
    console.error("Error liberando modelo RAG:", error);
  }
};

export const createStudent = async (studentData) => {
  try {
    const response = await fetch(`${API_URL}/students`, {
      method: 'POST',
      headers: getAuthHeaders({
        'Content-Type': 'application/json'
      }),
      body: JSON.stringify(studentData)
    });
    if (!response.ok) {
      const errData = await response.json();
      throw new Error(errData.detail || "Error al crear el estudiante");
    }
    return await response.json();
  } catch (error) {
    console.error("Error en createStudent:", error);
    throw error;
  }
};

export const updateStudent = async (studentId, studentData) => {
  try {
    const response = await fetch(`${API_URL}/students/${studentId}`, {
      method: 'PUT',
      headers: getAuthHeaders({
        'Content-Type': 'application/json'
      }),
      body: JSON.stringify(studentData)
    });
    if (!response.ok) {
      const errData = await response.json();
      throw new Error(errData.detail || "Error al actualizar el estudiante");
    }
    return await response.json();
  } catch (error) {
    console.error("Error en updateStudent:", error);
    throw error;
  }
};

export const deleteStudent = async (studentId) => {
  try {
    const response = await fetch(`${API_URL}/students/${studentId}`, {
      method: 'DELETE',
      headers: getAuthHeaders()
    });
    if (!response.ok) {
      const errData = await response.json();
      throw new Error(errData.detail || "Error al eliminar el estudiante");
    }
    return await response.json();
  } catch (error) {
    console.error("Error en deleteStudent:", error);
    throw error;
  }
};

export const getDashboardStats = async () => {
  if (USE_MOCK) {
    return {
      total_students: 3,
      risk_distribution: { critical: 0, high: 2, medium: 1, low: 0 },
      averages: { risk: 0.33, attendance: 64.3, entry_score: 580.7 },
      subjects: { math: 61.6, prog: 86.6, db: 70.0, eng: 80.0 },
      attendance_by_risk: { critical: 0.0, high: 47.5, medium: 75.0, low: 0.0 }
    };
  } else {
    try {
      const response = await fetch(`${API_URL}/admin/dashboard-stats`, {
        headers: getAuthHeaders()
      });
      if (!response.ok) throw new Error("Error fetching dashboard stats");
      return await response.json();
    } catch (error) {
      console.error("Error al obtener estadísticas del dashboard:", error);
      throw error;
    }
  }
};
// Helper since JSON is native in browsers
function jsonRequestHelper(obj) {
  return JSON.stringify(obj);
}

// --- WEBAUTHN / PASSKEY SERVICES ---

export const getPasskeyRegisterOptions = async (email, displayName) => {
  const response = await fetch(`${API_URL}/api/v1/auth/register/options`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: jsonRequestHelper({ email, display_name: displayName }),
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Error al generar opciones de registro de Passkey");
  }
  return await response.json();
};

export const verifyPasskeyRegister = async (email, credential, deviceName, displayName) => {
  const response = await fetch(`${API_URL}/api/v1/auth/register/verify`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: jsonRequestHelper({
      email,
      credential,
      device_name: deviceName || "Teléfono / Dispositivo",
      display_name: displayName,
    }),
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Error al verificar y guardar el Passkey");
  }
  return await response.json();
};

export const getPasskeyLoginOptions = async (email) => {
  const response = await fetch(`${API_URL}/api/v1/auth/login/options`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: jsonRequestHelper({ email: email || null }),
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Error al generar opciones de inicio de sesión");
  }
  return await response.json();
};

export const verifyPasskeyLogin = async (credential, email) => {
  const response = await fetch(`${API_URL}/api/v1/auth/login/verify`, {
    method: "POST",
    headers: getAuthHeaders({ "Content-Type": "application/json" }),
    body: jsonRequestHelper({ credential, email: email || null }),
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Error al validar el Passkey");
  }
  return await response.json();
};

export const getCurrentUser = async () => {
  const response = await fetch(`${API_URL}/api/v1/auth/me`, {
    headers: getAuthHeaders(),
  });
  if (!response.ok) {
    if (response.status === 401) {
      setAuthToken(null);
      return null;
    }
    throw new Error("No se pudo obtener el usuario actual");
  }
  return await response.json();
};

export const deletePasskey = async (passkeyId) => {
  const response = await fetch(`${API_URL}/api/v1/auth/passkeys/${passkeyId}`, {
    method: "DELETE",
    headers: getAuthHeaders(),
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Error al revocar el Passkey");
  }
  return await response.json();
};
