"use client";

import { Button, PageIntro } from "@/components/ui";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <main className="shell preview-shell" id="main">
      <PageIntro label="ПОПРОБУЕМ ЕЩЁ РАЗ" title="Не удалось открыть страницу.">
        Повтори попытку. Если ошибка сохраняется, вернись чуть позже.
      </PageIntro>
      <Button onClick={reset}>Повторить ↗</Button>
    </main>
  );
}
