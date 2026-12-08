import type { Metadata } from "next";
import Link from "next/link";

import { Cover } from "@/components/BookCard";
import { TopBar } from "@/components/TopBar";
import { searchWorks } from "@/lib/api";
import { editionsPath, workDetails } from "@/lib/editions";

type Props = { searchParams: Promise<{ q?: string }> };

export const metadata: Metadata = {
  title: "Escolha o livro",
  // Open Library's data, not Garimpei's pages: keep them out of indexes.
  robots: { index: false, follow: false },
};

/** A title search in Open Library: pick the book, then its edition (6e-5b). */
export default async function WorksPage({ searchParams }: Props) {
  const query = ((await searchParams).q ?? "").trim();
  const found = query.length >= 2 ? await searchWorks(query) : null;

  return (
    <>
      <TopBar query={query} />
      <main className="container">
        <div className="results-header">
          <h1>Escolha o livro</h1>
          <p className="muted">
            Livros com {query ? `“${query}”` : "esse título"} em todas as edições. Depois você
            escolhe a edição.
          </p>
        </div>
        {found === null ? (
          <div className="empty">
            <p>Digite pelo menos duas letras do título ou do autor.</p>
          </div>
        ) : found.status !== "ok" ? (
          <div className="empty">
            <p>A busca de edições está fora do ar agora. Tente de novo em instantes.</p>
          </div>
        ) : found.value.length === 0 ? (
          <div className="empty">
            <p>Não encontramos nenhum livro com esse título. Tente o sobrenome do autor.</p>
          </div>
        ) : (
          <ul className="results">
            {found.value.map((work) => (
              <li key={work.workId}>
                <Link href={editionsPath(work.workId)} className="book-card">
                  <Cover url={work.coverUrl} title={work.title} />
                  <div>
                    <h2>{work.title}</h2>
                    <p className="muted">{workDetails(work)}</p>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </main>
    </>
  );
}
