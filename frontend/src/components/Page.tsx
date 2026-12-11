import { useEffect, type ReactNode } from "react";

/** A screen's title and the question it answers. */
export function Page({
  title,
  question,
  children,
  actions,
}: {
  title: string;
  question: string;
  children: ReactNode;
  actions?: ReactNode;
}) {
  useEffect(() => {
    document.title = `${title} · Job Release Gate`;
  }, [title]);
  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h1>{title}</h1>
          <p className="question">{question}</p>
        </div>
        {actions && <div className="page-actions">{actions}</div>}
      </header>
      {children}
    </section>
  );
}
