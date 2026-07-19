// src/services/api.js
const API_URL = "http://127.0.0.1:8000";

// Datos Falsos para desarrollo en la pega
// src/services/api.js

const MOCK_STUDENTS = [
    { 
        student_id: "18231671-6", 
        first_name: "Leandro", 
        last_name: "Albornoz", 
        socioeconomic_level: "E", 
        entry_score: 698, 
        predicted_risk_score: 0.30,
        // Nuevos Stats para las barras (0 a 100)
        stats: { math: 85, prog: 90, db: 40, eng: 60, attendance: 75 },
        skill: "Gunsmith (Handguns)", // Flavor text
        status: "Active"
    },
    { 
        student_id: "testing", 
        first_name: "Solid", 
        last_name: "Snake", 
        socioeconomic_level: "A", 
        entry_score: 450, 
        predicted_risk_score: 0.60,
        stats: { math: 30, prog: 95, db: 80, eng: 100, attendance: 20 },
        skill: "CQC Expert",
        status: "Wounded"
    },
    { 
        student_id: "17544371-7", 
        first_name: "María", 
        last_name: "Bahamonde", 
        socioeconomic_level: "C", 
        entry_score: 594, 
        predicted_risk_score: 0.09,
        stats: { math: 70, prog: 75, db: 90, eng: 80, attendance: 98 },
        skill: "Medic",
        status: "Active"
    }
];

// ... resto del archivo igual (getStudents, etc.)

// Cambia a 'false' cuando estés en tu casa con el backend encendido
const USE_MOCK = false; 

export const getStudents = async () => {
    if (USE_MOCK) {
        console.log("⚠️ MODO MOCK: Cargando datos simulados...");
        return new Promise((resolve) => {
            setTimeout(() => resolve(MOCK_STUDENTS), 800); // Simulamos 0.8s de carga
        });
    } else {
        try {
            const response = await fetch(`${API_URL}/students`);
            if (!response.ok) throw new Error("Error en la red");
            const data = await response.json();
            // Ajustamos por si tu API devuelve { data: [...] } o directo [...]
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
      body: formData,
      // OJO: No pongas 'Content-Type': 'application/json' aquí.
      // El navegador lo pone automático como 'multipart/form-data'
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
    const response = await fetch(`${API_URL}/rag/status`);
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
      method: 'POST'
    });
    if (!response.ok) throw new Error("Error syncing embeddings");
    return await response.json();
  } catch (error) {
    console.error("Error al sincronizar embeddings RAG:", error);
    throw error;
  }
};

export const queryRag = async (question) => {
  try {
    const response = await fetch(`${API_URL}/rag/query`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: jsonRequestHelper({ question })
    });
    if (!response.ok) throw new Error("Error querying RAG");
    return await response.json();
  } catch (error) {
    console.error("Error en consulta RAG:", error);
    throw error;
  }
};

// Helper since JSON is native in browsers
function jsonRequestHelper(obj) {
  return JSON.stringify(obj);
}