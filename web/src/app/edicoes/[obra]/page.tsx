import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { AddBookForm } from "@/components/AddBookForm";
import { Cover } from "@/components/BookCard";
import { TopBar } from "@/components/TopBar";
import { getEditions } from "@/lib/api";
import { editionDetails, editionsPath, isBrazilianEdition } from "@/lib/editions";
import { bookPath } from "@/lib/format";

type Props = { params: Promise<{ obra: string }> };

export const metadata: Metadata = {
  title: "Escolha a edição",
  robots: { index: false, follow: false },
};

/** A work's editions, Brazilian first; the picked one gets its prices (6e-5b). */
export default async function EditionsPage({ params }: Props) {
  const { obra } = await params;
  if (!/^OL\d+W$/.test(obra)) notFound();
  const found = await getEditions(obra);
  if (found.status === "not_found") notFound();
  const here = editionsPath(obra);

  return (
    <>
      <TopBar />
      <main className="container">
        <div className="results-header">
          <h1>Escolha a edição</h1>
          <p className="muted">
            As edições brasileiras vêm primeiro. Buscamos os preços da que você escolher.
          </p>
        </div>
        {found.status === "unavailable" ? (
          <div className="empty">
            <p>A busca de edições está fora do ar agora. Tente de novo em instantes.</p>
          </div>
        ) : found.value.length === 0 ? (
          <div className="empty">
            <p>Não encontramos edições com ISBN deste livro.</p>
          </div>
        ) : (
          <ul className="results">
            {found.value.map((edition) => (
              <li key={edition.isbn13} className="book-card edition">
                <Cover url={edition.coverUrl} title={edition.title} />
                <div>
                  <h2>{edition.title}</h2>
                  {edition.subtitle && <p className="muted">{edition.subtitle}</p>}
                  <p className="muted small">{editionDetails(edition)}</p>
                  {isBrazilianEdition(edition.isbn13) && (
                    <span className="badge normal">Edição brasileira</span>
                  )}
                  {edition.inCatalog ? (
                    <Link
                      href={bookPath(edition.isbn13, edition.title)}
                      className="button edition-action"
                    >
                      Ver preços
                    </Link>
                  ) : (
                    <AddBookForm isbn={edition.isbn13} back={here} compact />
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </main>
    </>
  );
}
