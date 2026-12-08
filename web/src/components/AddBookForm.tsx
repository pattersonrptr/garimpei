"use client";

import { useActionState } from "react";

import { type AddBookFormState, addBookAction } from "@/app/actions/books";

/**
 * Ask the stores for a book outside the catalog: a searched ISBN (6e-4) or
 * an edition picked from a work (6e-5b, ``compact``). ``back`` is the page
 * sign-in returns to.
 */
export function AddBookForm({
  isbn,
  back,
  compact = false,
}: {
  isbn: string;
  back?: string;
  compact?: boolean;
}) {
  const [state, action, pending] = useActionState<AddBookFormState, FormData>(addBookAction, {});
  const fields = (
    <>
      <input type="hidden" name="isbn" value={isbn} />
      {back && <input type="hidden" name="back" value={back} />}
    </>
  );
  const error = state.error && (
    <p className="form-error" role="alert">
      {state.error}
    </p>
  );
  if (compact) {
    return (
      <form action={action} className="edition-action">
        {fields}
        <button type="submit" className="button" disabled={pending}>
          {pending ? "Buscando…" : "Buscar preços"}
        </button>
        {error}
      </form>
    );
  }
  return (
    <form action={action} className="notice">
      <p>Este livro ainda não está no Garimpei.</p>
      <p className="muted small">
        Buscamos os preços dele nas lojas agora. Leva cerca de um minuto.
      </p>
      {fields}
      <button type="submit" className="button" disabled={pending}>
        {pending ? "Buscando…" : "Buscar preços deste livro"}
      </button>
      {error}
    </form>
  );
}
