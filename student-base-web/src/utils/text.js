/**
 * Utilidades para manejo de texto insensible a tildes, acentos y mayúsculas/minúsculas.
 */

/**
 * Normaliza un texto eliminando diacríticos/tildes y convirtiéndolo a minúsculas.
 * Ejemplo: "Matías GONZÁLEZ" -> "matias gonzalez"
 */
export const normalizeText = (text) => {
  if (!text && text !== 0) return '';
  return text
    .toString()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
};

/**
 * Comprueba si target contiene search, ignorando tildes y mayúsculas.
 */
export const includesIgnoreCaseAndAccents = (target, search) => {
  if (!target && target !== 0) return false;
  if (!search && search !== 0) return true;
  return normalizeText(target).includes(normalizeText(search));
};

/**
 * Evalúa si un estudiante coincide con una búsqueda, insensible a tildes y orden de palabras.
 * Ejemplo: "gonzalez matias" o "Matías" o "GONZÁLEZ" coinciden con Matías González.
 */
export const matchesStudentQuery = (student, search) => {
  if (!search || !search.trim()) return true;
  if (!student) return false;

  const cleanSearch = search.trim();
  const studentId = student.student_id || '';
  if (includesIgnoreCaseAndAccents(studentId, cleanSearch)) {
    return true;
  }

  const fullName1 = `${student.first_name || ''} ${student.last_name || ''}`;
  const fullName2 = `${student.last_name || ''} ${student.first_name || ''}`;
  const searchWords = cleanSearch.replace(/[^\w\s]/g, ' ').split(/\s+/).filter(Boolean);

  if (searchWords.length === 0) return true;

  return searchWords.every((word) =>
    includesIgnoreCaseAndAccents(fullName1, word) || includesIgnoreCaseAndAccents(fullName2, word)
  );
};
