import { describe, expect, it } from "vitest";

import { addBookMessage, isbnQuery } from "@/lib/addBook";

describe("isbnQuery (a search that is an ISBN, 6e-4)", () => {
  it("reads an ISBN-13 with hyphens or spaces", () => {
    expect(isbnQuery("978-85-359-1484-9")).toBe("9788535914849");
    expect(isbnQuery(" 978 85 359 1484 9 ")).toBe("9788535914849");
  });

  it("turns an ISBN-10 into its ISBN-13", () => {
    expect(isbnQuery("85-359-1484-6")).toBe("9788535914849");
  });

  it("takes an ISBN-10 ending in X", () => {
    expect(isbnQuery("0-8044-2957-X")).toBe("9780804429573");
  });

  it("is not an ISBN when the check digit is wrong", () => {
    expect(isbnQuery("9788535914840")).toBeNull();
  });

  it("is not an ISBN for a title, even one made of digits", () => {
    expect(isbnQuery("1984")).toBeNull();
    expect(isbnQuery("o hobbit")).toBeNull();
  });
});

describe("addBookMessage (why a book could not be added)", () => {
  it("explains an ISBN no book source knows", () => {
    expect(addBookMessage({ status: 422, code: "UNKNOWN_ISBN" })).toBe(
      "Não encontramos nenhum livro com esse ISBN. Confira os números.",
    );
  });

  it("explains an invalid ISBN", () => {
    expect(addBookMessage({ status: 422, code: "INVALID_ISBN" })).toBe(
      "Esse ISBN não é válido. Confira os números.",
    );
  });

  it("explains the user's daily limit", () => {
    expect(addBookMessage({ status: 429, code: "DAILY_ADD_LIMIT" })).toBe(
      "Você já pediu 10 livros novos hoje. Amanhã dá para pedir mais.",
    );
  });

  it("explains the daily cap for everyone", () => {
    expect(addBookMessage({ status: 429, code: "DAILY_ADD_CAP" })).toBe(
      "O Garimpei não está buscando livros novos hoje. Tente de novo amanhã.",
    );
  });

  it("asks to try again for anything else", () => {
    expect(addBookMessage({ status: 503 })).toBe(
      "Não foi possível buscar agora. Tente de novo em instantes.",
    );
  });
});
