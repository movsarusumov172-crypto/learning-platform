"use client";

import Link from "next/link";
import { BookOpen, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui";
import { useDirections } from "@/lib/use-directions";

export function DirectionCatalog() {
  const { catalog, reload } = useDirections();
  return (
    <section
      id="directions"
      className="directions-section"
      aria-labelledby="topics-title"
    >
      <div className="section-heading">
        <h2 id="topics-title">Выбрать направление</h2>
      </div>
      {catalog.kind === "loading" && (
        <p role="status">Загружаем направления…</p>
      )}
      {catalog.kind === "error" && (
        <div className="catalog-state">
          <p>Каталог пока недоступен. Можно ввести тему вручную.</p>
          <Button variant="secondary" onClick={reload}>
            Обновить каталог
          </Button>
        </div>
      )}
      {catalog.kind === "ready" &&
        (catalog.directions.length ? (
          <div className="topic-grid">
            {catalog.directions.map((direction) => (
              <Link
                className="topic-card"
                href={{
                  pathname: "/onboarding",
                  query: { direction: direction.id },
                }}
                key={direction.id}
              >
                <span className="topic-icon">
                  <BookOpen size={20} strokeWidth={1.8} />
                </span>
                <span className="topic-copy">
                  <strong>{direction.title}</strong>
                </span>
                <ChevronRight className="topic-arrow" size={18} />
              </Link>
            ))}
          </div>
        ) : (
          <p>В каталоге пока нет направлений. Можно ввести тему вручную.</p>
        ))}
    </section>
  );
}
