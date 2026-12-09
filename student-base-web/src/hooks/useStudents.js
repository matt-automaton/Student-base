import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  getStudents,
  createStudent,
  updateStudent,
  deleteStudent,
  uploadStudentsExcel,
} from '../services/api';

export function useStudents(toast, enabled = true) {
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(false);
  const [selectedId, setSelectedId] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [visibleCount, setVisibleCount] = useState(50);

  const toastRef = useRef(toast);
  useEffect(() => {
    toastRef.current = toast;
  }, [toast]);

  // Modal State
  const [showModal, setShowModal] = useState(false);
  const [modalMode, setModalMode] = useState('create');
  const [editingStudentData, setEditingStudentData] = useState(null);

  // Debounce search input by 300ms
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchTerm);
      setVisibleCount(50);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  // Single fetch query per search change (only when authenticated / enabled)
  const fetchStudents = useCallback(async (searchQuery = debouncedSearch) => {
    if (!enabled) return;
    setLoading(true);
    try {
      const data = await getStudents(searchQuery);
      setStudents(data || []);
      if (data && data.length > 0) {
        setSelectedId((prevId) => {
          const exists = data.some((s) => s.student_id === prevId);
          return exists ? prevId : data[0].student_id;
        });
      } else {
        setSelectedId(null);
      }
    } catch {
      toastRef.current?.toastError('Error al cargar la lista de estudiantes.');
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, enabled]);

  // Effect triggers only when debouncedSearch or enabled changes
  useEffect(() => {
    if (!enabled) {
      setStudents([]);
      setSelectedId(null);
      setLoading(false);
      return;
    }
    fetchStudents(debouncedSearch);
  }, [debouncedSearch, enabled, fetchStudents]);

  const visibleStudents = useMemo(() => {
    return (students || []).slice(0, visibleCount);
  }, [students, visibleCount]);

  const selectedStudent = useMemo(() => {
    if (!students || students.length === 0 || !selectedId) return null;
    return students.find((s) => s.student_id === selectedId) || null;
  }, [students, selectedId]);

  const openCreateModal = useCallback(() => {
    setModalMode('create');
    setEditingStudentData(null);
    setShowModal(true);
  }, []);

  const openEditModal = useCallback((student) => {
    setModalMode('edit');
    setEditingStudentData(student);
    setShowModal(true);
  }, []);

  const handleSaveStudent = useCallback(
    async (formData) => {
      try {
        if (modalMode === 'create') {
          await createStudent(formData);
          toastRef.current?.toastSuccess(`Soldado ${formData.first_name} ${formData.last_name} inscrito exitosamente.`);
        } else {
          await updateStudent(formData.student_id, formData);
          toastRef.current?.toastSuccess('Datos del soldado actualizados correctamente.');
        }
        setShowModal(false);
        await fetchStudents(debouncedSearch);
        setSelectedId(formData.student_id);
      } catch (err) {
        toastRef.current?.toastError(err.message || 'Error al guardar el estudiante.');
      }
    },
    [modalMode, debouncedSearch, fetchStudents]
  );

  const handleDelete = useCallback(
    async (studentId) => {
      const confirmed = window.confirm(`¿Confirmas la baja deshonrosa del soldado con ID ${studentId}?`);
      if (!confirmed) return;

      try {
        await deleteStudent(studentId);
        toastRef.current?.toastSuccess('Soldado eliminado permanentemente.');
        await fetchStudents(debouncedSearch);
      } catch (err) {
        toastRef.current?.toastError(err.message || 'Error al eliminar el estudiante.');
      }
    },
    [debouncedSearch, fetchStudents]
  );

  const handleExcelUpload = useCallback(
    async (file) => {
      if (!file) return;
      if (!file.name.endsWith('.xlsx')) {
        toastRef.current?.toastWarning('Solo se admiten archivos Excel en formato .xlsx');
        return;
      }

      try {
        const result = await uploadStudentsExcel(file);
        toastRef.current?.toastSuccess(`Carga masiva completada: ${result.count_inserted || 0} reclutas añadidos.`);
        await fetchStudents(debouncedSearch);
      } catch {
        toastRef.current?.toastError('Fallo al procesar el archivo Excel.');
      }
    },
    [debouncedSearch, fetchStudents]
  );

  return {
    students,
    loading,
    selectedId,
    setSelectedId,
    searchTerm,
    setSearchTerm,
    visibleCount,
    setVisibleCount,
    visibleStudents,
    selectedStudent,
    fetchStudents,
    showModal,
    setShowModal,
    modalMode,
    editingStudentData,
    openCreateModal,
    openEditModal,
    handleSaveStudent,
    handleDelete,
    handleExcelUpload,
  };
}
