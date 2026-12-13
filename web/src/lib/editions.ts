/**
 * Search by title, pick an edition (Phase 6, slice 6e-5b, decisions 14-15):
 * the search offers "Todos os livros e edições de …" (6h), which lists works (Open
 * Library); a work lists its editions; the picked one goes through 6e-4.
 */
import { safeNextPath } from "@/lib/nextPath";
import { plural } from "@/lib/format";

const BRAZILIAN_PREFIXES = ["97885", "97865"];

/** The works search for the same text, or null when it is too short. */
export function otherEditionsHref(query: string): string | null {
  const q = query.trim();
  return q.length >= 2 ? `/edicoes?${new URLSearchParams({ q })}` : null;
}

/** The call to the works search: "Todos os livros e edições de “dom casmurro”" (6h). */
export function otherEditionsLabel(query: string): string {
  return `Todos os livros e edições de “${query.trim()}”`;
}

export function editionsPath(workId: string): string {
  return `/edicoes/${workId}`;
}

/** "Machado de Assis · 114 edições". */
export function workDetails(work: { authors: string[]; editionCount: number }): string {
  const count = plural(work.editionCount, "edição", "edições");
  return work.authors.length > 0 ? `${work.authors.join(", ")} · ${count}` : count;
}

/** "Antofágica · 2020 · ISBN 9786586490084". */
export function editionDetails(edition: {
  publisher: string | null;
  year: number | null;
  isbn13: string;
}): string {
  return [edition.publisher, edition.year, `ISBN ${edition.isbn13}`]
    .filter((part) => part != null && part !== "")
    .join(" · ");
}

export function isBrazilianEdition(isbn13: string): boolean {
  return BRAZILIAN_PREFIXES.some((prefix) => isbn13.startsWith(prefix));
}

/** The page "Buscar preços" was pressed on, for sign-in to come back to. */
export function addBookReturnPath(raw: string | null, isbn: string): string {
  return safeNextPath(raw) ?? `/busca?${new URLSearchParams({ q: isbn })}`;
}
