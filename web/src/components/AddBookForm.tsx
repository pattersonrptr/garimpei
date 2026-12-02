"use client";

import { useActionState } from "react";

import { type AddBookFormState, addBookAction } from "@/app/actions/books";

/** A search for an ISBN outside the catalog: ask the stores for it (6e-4). */
export function AddBookForm({ isbn }: { isbn: string }) {
  const [state, action, pending] = useActionState<AddBookFormState, FormData>(addBookAction, {});
  return (
    <form action={action} className="notice">
      <p>Este livro ainda não está no Garimpei.</p>
      <p className="muted small">
        Buscamos os preços dele nas lojas agora. Leva cerca de um minuto.
      </p>
      <input type="hidden" name="isbn" value={isbn} />
      <button type="submit" className="button" disabled={pending}>
        {pending ? "Buscando…" : "Buscar preços deste livro"}
      </button>
      {state.error && (
        <p className="form-error" role="alert">
          {state.error}
        </p>
      )}
    </form>
  );
}
