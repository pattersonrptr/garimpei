import "server-only";

import { type Result, toResult } from "@/lib/apiResult";
import { type Session, authedFetch } from "@/lib/session";

/** Adds a book to the catalog by ISBN as the signed-in user (POST /books). */
export async function addBook(session: Session, here: string, isbn: string): Promise<Result> {
  const response = await authedFetch(session, "/books/", here, {
    method: "POST",
    body: JSON.stringify({ data: { type: "books", attributes: { isbn } } }),
  });
  return toResult(response);
}
