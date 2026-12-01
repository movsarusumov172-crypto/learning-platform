import Link from "next/link";
import { PageIntro } from "@/components/ui";

export default function NotFound() {
  return (
    <main className="shell preview-shell" id="main">
      <PageIntro label="404" title="Кажется, мы свернули с пути.">
        Такой страницы нет. Начнём с точки старта?
      </PageIntro>
      <Link className="button button-primary" href="/">
        На главную ↗
      </Link>
    </main>
  );
}
