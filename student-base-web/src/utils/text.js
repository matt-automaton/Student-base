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
