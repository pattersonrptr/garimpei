import { describe, expect, it } from "vitest";

import {
  addBookReturnPath,
  editionDetails,
  editionsPath,
  isBrazilianEdition,
  otherEditionsHref,
  otherEditionsLabel,
  workDetails,
} from "@/lib/editions";

describe("otherEditionsHref (the search offers other editions, 6e-5b)", () => {
  it("searches the works for the same text", () => {
    expect(otherEditionsHref("dom casmurro")).toBe("/edicoes?q=dom+casmurro");
  });

  it("trims the text", () => {
    expect(otherEditionsHref("  ghost in the wires ")).toBe("/edicoes?q=ghost+in+the+wires");
  });

  it("offers nothing for a search shorter than two characters", () => {
    expect(otherEditionsHref("d")).toBeNull();
    expect(otherEditionsHref("   ")).toBeNull();
  });
});

describe("otherEditionsLabel (a clear call to every book and edition, 6h)", () => {
  it("names the search text", () => {
    expect(otherEditionsLabel("kevin mitnick")).toBe("Todos os livros e edições de “kevin mitnick”");
  });

  it("trims the text", () => {
    expect(otherEditionsLabel("  dom casmurro ")).toBe("Todos os livros e edições de “dom casmurro”");
  });
});

describe("editionsPath (a work's editions page)", () => {
  it("is the work's page", () => {
    expect(editionsPath("OL1003040W")).toBe("/edicoes/OL1003040W");
  });
});

describe("workDetails (the line under a work's title)", () => {
  it("names the authors and counts the editions", () => {
    expect(workDetails({ authors: ["Machado de Assis"], editionCount: 114 })).toBe(
      "Machado de Assis · 114 edições",
    );
  });

  it("says one edition in the singular", () => {
    expect(workDetails({ authors: ["Kevin D. Mitnick", "William L. Simon"], editionCount: 1 })).toBe(
      "Kevin D. Mitnick, William L. Simon · 1 edição",
    );
  });

  it("leaves out unknown authors", () => {
    expect(workDetails({ authors: [], editionCount: 2 })).toBe("2 edições");
  });
});

describe("editionDetails (the line under an edition's title)", () => {
  it("shows the publisher, the year and the ISBN", () => {
    expect(
      editionDetails({ publisher: "Antofágica", year: 2020, isbn13: "9786586490084" }),
    ).toBe("Antofágica · 2020 · ISBN 9786586490084");
  });

  it("leaves out what is unknown", () => {
    expect(editionDetails({ publisher: null, year: null, isbn13: "9780316037709" })).toBe(
      "ISBN 9780316037709",
    );
  });
});

describe("isBrazilianEdition", () => {
  it("is Brazilian for ISBNs 978-85 and 978-65", () => {
    expect(isBrazilianEdition("9788582850350")).toBe(true);
    expect(isBrazilianEdition("9786586490084")).toBe(true);
  });

  it("is not Brazilian for other ISBNs", () => {
    expect(isBrazilianEdition("9780316037709")).toBe(false);
  });
});

describe("addBookReturnPath (where sign-in sends the user back to)", () => {
  it("is the page the form was on", () => {
    expect(addBookReturnPath("/edicoes/OL1003040W", "9788582850350")).toBe(
      "/edicoes/OL1003040W",
    );
  });

  it("is the ISBN search when the form did not say", () => {
    expect(addBookReturnPath(null, "9788582850350")).toBe("/busca?q=9788582850350");
  });

  it("never leaves the site", () => {
    expect(addBookReturnPath("https://evil.example", "9788582850350")).toBe(
      "/busca?q=9788582850350",
    );
    expect(addBookReturnPath("//evil.example", "9788582850350")).toBe(
      "/busca?q=9788582850350",
    );
  });
});
