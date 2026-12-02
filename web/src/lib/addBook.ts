/**
 * Adding a book from the search (Phase 6, slice 6e-4): a search that is an
 * ISBN outside the catalog offers "Buscar preços deste livro".
 */
import type { ApiError } from "@/lib/authMessages";

function isbn13CheckDigit(first12: string): string {
  const total = [...first12].reduce((sum, d, i) => sum + Number(d) * (i % 2 ? 3 : 1), 0);
  return String((10 - (total % 10)) % 10);
}

function validIsbn10(isbn: string): boolean {
  const total = [...isbn].reduce(
    (sum, c, i) => sum + (c === "X" ? 10 : Number(c)) * (10 - i),
    0,
  );
  return total % 11 === 0;
}

/** The ISBN-13 when the search is a valid ISBN-10 or ISBN-13; else null. */
export function isbnQuery(query: string): string | null {
  const isbn = query.replace(/[\s-]/g, "").toUpperCase();
  if (/^97[89]\d{10}$/.test(isbn)) {
    return isbn13CheckDigit(isbn.slice(0, 12)) === isbn[12] ? isbn : null;
  }
  if (/^\d{9}[\dX]$/.test(isbn) && validIsbn10(isbn)) {
    const first12 = `978${isbn.slice(0, 9)}`;
    return first12 + isbn13CheckDigit(first12);
  }
  return null;
}

/** Why the backend did not add the book, for the person who asked. */
export function addBookMessage(error: ApiError): string {
  switch (error.code) {
    case "UNKNOWN_ISBN":
      return "Não encontramos nenhum livro com esse ISBN. Confira os números.";
    case "INVALID_ISBN":
      return "Esse ISBN não é válido. Confira os números.";
    case "DAILY_ADD_LIMIT":
      return "Você já pediu 10 livros novos hoje. Amanhã dá para pedir mais.";
    case "DAILY_ADD_CAP":
      return "O Garimpei não está buscando livros novos hoje. Tente de novo amanhã.";
    default:
      return "Não foi possível buscar agora. Tente de novo em instantes.";
  }
}
