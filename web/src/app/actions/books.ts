"use server";

import { redirect } from "next/navigation";

import { addBookMessage, isbnQuery } from "@/lib/addBook";
import { addBook } from "@/lib/booksApi";
import { requireSession } from "@/lib/session";

export interface AddBookFormState {
  error?: string;
}

/** "Buscar preços deste livro": add the book, then open its page (6e-4). */
export async function addBookAction(_: AddBookFormState, form: FormData): Promise<AddBookFormState> {
  const isbn = isbnQuery(String(form.get("isbn") ?? ""));
  if (!isbn) return { error: "Esse ISBN não é válido. Confira os números." };
  const here = `/busca?${new URLSearchParams({ q: isbn })}`;
  const session = await requireSession(here);
  const added = await addBook(session, here, isbn);
  if (!added.ok) return { error: addBookMessage(added.error) };
  redirect(`/livro/${isbn}`);
}
